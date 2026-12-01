"""등록 품목 수 상위 제조소 제거와 같은 수의 무작위 제거를 비교한다."""
import math

import numpy as np
from 품목자료 import read_products, write_rows
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "데이터" / "입력"
OUT = ROOT / "데이터" / "결과" / "02_제조소제거"
SEED = 20261109
REPETITIONS = 1000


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
    write_rows(OUT / "site_ranking.csv", [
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
    write_rows(OUT / "removals.csv", summary)
    write_rows(OUT / "random_removals.csv", draws)
    write_rows(OUT / "targeted_affected_products.csv", affected)
    return len(sites)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    # 규격과 제조소가 모두 확인된 경구 고형제만 제거 실험에 넣는다.
    oral = [r for r in read_products() if r["refined_group_key"] and r["sites"]]
    remove_sites(oral)


if __name__ == "__main__":
    main()
