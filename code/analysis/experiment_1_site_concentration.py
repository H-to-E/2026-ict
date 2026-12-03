"""허가업체 수, 제조소 공유와 경구 고형제 집중도를 계산한다."""
import json
from collections import Counter, defaultdict

import numpy as np
from products import read_products, write_rows
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "data" / "results" / "01_site_concentration"


def group_statistics(products, key, prefix):
    """detail_analysis.py의 build와 missingness_sensitivity에서 사용한 제조소 HHI와 미기재 시나리오를 계산한다."""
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


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    products = read_products()
    counts_path = OUT.parent / "preprocessing" / "stats.json"
    codes, _ = group_statistics(products, "active_code_key", "active_code")
    groups, sensitivity = group_statistics(products, "refined_group_key", "oral_solid_refined")
    write_rows(OUT / "ingredient_groups.csv", codes)
    write_rows(OUT / "oral_groups.csv", groups)
    write_rows(OUT / "oral_solid_refined_missing_product_scenarios.csv", sensitivity)

    oral_eligible = [row for row in products if row["refined_group_key"]]
    oral_observed = [row for row in oral_eligible if row["sites"]]
    site_count = len({site for row in oral_observed for site in row["sites"]})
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
    write_rows(OUT / "cohorts.csv", [{"stage": s, "count": n, "unit": u} for s, n, u in stages])
    selected = [
        ("기본 분석 대상", len(products)),
        ("규격 조건 충족", len(oral_eligible)),
        ("제조소 연결 확인", len(oral_observed)),
    ]
    write_rows(OUT / "table1_selection.csv", [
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
    }
    (OUT / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
