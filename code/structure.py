"""논문 2.1~2.2절. 성분군·규격군의 제조소 분포와 등록 연결 상실을 계산한다."""
import argparse
import csv
import gzip
import json
import math
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np


ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "results" / "source"
OUTPUT = ROOT / "results" / "structure"
SEED = 20261109
REPETITIONS = 1000


def write_rows(name, rows):
    with (OUTPUT / name).open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def group_statistics(products, key, prefix):
    """제조소를 확인한 품목으로 HHI를 계산하고 같은 군의 미기재 품목 수를 센다."""
    all_counts = Counter(row[key] for row in products if row[key])
    observed = defaultdict(list)
    for row in products:
        if row[key] and row["sites"]:
            observed[row[key]].append(row)

    groups = []
    scenarios = []
    for number, definition in enumerate(sorted(observed), start=1):
        members = observed[definition]
        holders = {row["holder_id"] for row in members}
        weights = Counter()
        site_holders = defaultdict(set)
        for row in members:
            # 하나의 품목은 총 가중치가 1이며 여러 제조소에 균등하게 나눈다.
            for site in row["sites"]:
                weights[site] += 1 / len(row["sites"])
                site_holders[site].add(row["holder_id"])
        count = len(members)
        denominator = all_counts[definition]
        missing = denominator - count
        hhi = sum((weight / count) ** 2 for weight in weights.values())
        group_id = f"{prefix}_G{number:04d}"
        groups.append({
            "group_id": group_id, "definition": definition, "products": count,
            "holders": len(holders), "site_labels": len(weights),
            "cross_holder_shared_sites": sum(len(values) >= 2 for values in site_holders.values()),
            "registration_hhi": hhi, "eligible_registry_products": denominator,
            "product_coverage": count / denominator,
        })
        # 미기재 품목을 각각 새 제조소에 배정하거나 기존 최다 제조소에 모두 배정한다.
        # 두 가정 모두 이미 확인된 품목-제조소 연결은 고정한다.
        observed_squared = sum(weight ** 2 for weight in weights.values())
        scenarios.append({
            "group_id": group_id, "observed_products": count,
            "unmapped_eligible_products": missing, "observed_hhi": hhi,
            "each_missing_product_new_distinct_site_hhi": (observed_squared + missing) / denominator ** 2,
            "all_missing_products_largest_observed_site_hhi": (
                observed_squared + 2 * max(weights.values()) * missing + missing ** 2
            ) / denominator ** 2,
        })
    return groups, scenarios


def remove_sites(oral):
    # 행은 품목 또는 규격군, 열은 문자열 기준 정렬을 적용한 등록 제조소다.
    sites = sorted({site for row in oral for site in row["sites"]})
    groups = sorted({row["refined_group_key"] for row in oral})
    site_index = {site: i for i, site in enumerate(sites)}
    group_index = {group: i for i, group in enumerate(groups)}
    product_links = np.zeros((len(oral), len(sites)), dtype=bool)
    group_links = np.zeros((len(groups), len(sites)), dtype=bool)
    for i, row in enumerate(oral):
        for site in row["sites"]:
            j = site_index[site]
            product_links[i, j] = True
            group_links[group_index[row["refined_group_key"]], j] = True

    product_degree = product_links.sum(axis=1)
    group_degree = group_links.sum(axis=1)
    site_counts = product_links.sum(axis=0)
    ranking = sorted(range(len(sites)), key=lambda j: (-site_counts[j], sites[j]))
    write_rows("site_ranking.csv", [
        {"rank": rank, "site_label": sites[index], "registered_products": int(site_counts[index])}
        for rank, index in enumerate(ranking, 1)
    ])

    def loss(indices):
        lost = product_links[:, indices].sum(axis=1)
        group_lost = group_links[:, indices].sum(axis=1)
        any_product = lost > 0
        full_product = lost == product_degree
        return {
            "products_partial": int(np.count_nonzero(any_product & ~full_product)),
            "products_full": int(full_product.sum()), "products_any": int(any_product.sum()),
            "products_unaffected": int((~any_product).sum()),
            "groups_any": int(np.count_nonzero(group_lost)),
            "groups_full": int(np.count_nonzero(group_lost == group_degree)),
        }

    # 모든 연결이 관측된 표본이므로 제조소 0곳/전체를 지운 경곗값도 검증할 수 있다.
    assert loss([])["products_any"] == 0
    assert loss(ranking)["products_full"] == len(oral)
    assert loss(ranking)["groups_full"] == len(groups)

    summary, draws, affected = [], [], []
    rng = np.random.default_rng(SEED)
    for k in sorted({1, math.ceil(len(sites) * 0.05), math.ceil(len(sites) * 0.10)}):
        target = ranking[:k]
        targeted = loss(target)
        for row, degree, lost in zip(oral, product_degree, product_links[:, target].sum(axis=1)):
            if lost:
                affected.append({
                    "k": k, "item_seq": row["item_seq"], "refined_group_key": row["refined_group_key"],
                    "sites_before": int(degree), "sites_removed": int(lost),
                    "loss_type": "full" if lost == degree else "partial",
                })
        values = []
        for repetition in range(1, REPETITIONS + 1):
            # 같은 k의 무작위 비교마다 전체 제조소에서 비복원 추출한다.
            selected = rng.choice(len(sites), k, replace=False)
            result = loss(selected)
            values.append(result)
            draws.append({"k": k, "replicate": repetition, **result})
        for metric, value in targeted.items():
            simulated = [result[metric] for result in values]
            summary.append({
                "k": k, "metric": metric, "targeted": value,
                "random_mean": float(np.mean(simulated)),
                "random_q025": float(np.quantile(simulated, .025)),
                "random_q975": float(np.quantile(simulated, .975)),
            })
    write_rows("removals.csv", summary)
    write_rows("random_removals.csv", draws)
    write_rows("targeted_affected_products.csv", affected)
    return len(sites)


def main(public=False):
    OUTPUT.mkdir(parents=True, exist_ok=True)
    public_data = ROOT / "data" / "source"
    if public:
        stream = gzip.open(public_data / "registry_links.csv.gz", "rt", encoding="utf-8-sig", newline="")
        counts_path = public_data / "selection_counts.json"
    else:
        stream = (SOURCE / "products.csv").open(encoding="utf-8-sig", newline="")
        counts_path = SOURCE / "stats.json"
    with stream:
        products = list(csv.DictReader(stream))
    for row in products:
        row["sites"] = tuple(sorted(set(row["bundle_site_labels"].split(" | ")))) if row["bundle_site_labels"] else ()
    codes, _ = group_statistics(products, "active_code_key", "active_code")
    groups, sensitivity = group_statistics(products, "refined_group_key", "oral_solid_refined")
    write_rows("ingredient_groups.csv", codes)
    write_rows("oral_groups.csv", groups)
    write_rows("oral_solid_refined_missing_product_scenarios.csv", sensitivity)

    oral_eligible = [row for row in products if row["refined_group_key"]]
    oral_observed = [row for row in oral_eligible if row["sites"]]
    site_count = remove_sites(oral_observed)
    source_stats = json.loads(counts_path.read_text(encoding="utf-8"))
    stages = [
        ("finished", source_stats["finished_products"], "품목"),
        ("base", len(products), "품목"),
        ("site_observed", sum(bool(row["sites"]) for row in products), "품목"),
        ("active_code_observed", sum(group["products"] for group in codes), "품목"),
        ("ingredient_groups", len(codes), "성분군"),
        ("oral_eligible", len(oral_eligible), "품목"),
        ("oral_observed", len(oral_observed), "품목"),
        ("oral_groups", len(groups), "규격군"),
        ("oral_sites", site_count, "등록 제조소"),
    ]
    write_rows("cohorts.csv", [{"stage": s, "count": n, "unit": u} for s, n, u in stages])
    selected = [
        ("기본 분석 대상", len(products)),
        ("규격 조건 충족", len(oral_eligible)),
        ("제조소 연결 확인", len(oral_observed)),
    ]
    write_rows("table1_selection.csv", [
        {"선정 단계": label, "남은 품목": count, "단계별 제외": selected[i - 1][1] - count if i else ""}
        for i, (label, count) in enumerate(selected)
    ])
    five = [group for group in codes if group["holders"] >= 5]
    single = sum(group["site_labels"] == 1 for group in five)
    single_oral = sum(np.isclose(row["observed_hhi"], 1) for row in sensitivity)
    summary = {
        "ingredient_groups_with_at_least_five_holders": len(five),
        "among_them_single_site_groups": single, "single_site_percent": 100 * single / len(five),
        "oral_hhi_equal_to_one": int(single_oral), "oral_hhi_equal_to_one_percent": float(100 * single_oral / len(groups)),
        "oral_missing_products_in_observed_groups": sum(r["unmapped_eligible_products"] for r in sensitivity),
        "oral_missing_products_outside_observed_groups": len(oral_eligible) - sum(r["eligible_registry_products"] for r in groups),
        "median_hhi_observed": float(np.median([r["observed_hhi"] for r in sensitivity])),
        "median_hhi_distinct_site_scenario": float(np.median([r["each_missing_product_new_distinct_site_hhi"] for r in sensitivity])),
        "median_hhi_largest_site_scenario": float(np.median([r["all_missing_products_largest_observed_site_hhi"] for r in sensitivity])),
        "removal_seed": SEED, "random_repetitions_per_k": REPETITIONS,
    }
    (OUTPUT / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--public", action="store_true", help="공개용 품목 연결표에서 시작")
    main(public=parser.parse_args().public)
