"""등록 품목 수 상위 제조소 제거와 같은 수의 무작위 제거를 비교한다."""
import math

import numpy as np
from products import read_products, write_rows
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "data" / "results" / "02_site_removal"
SEED = 20261109
REPETITIONS = 1000


def remove_sites(rows):
    # 원본 calculate.py에서 논문에 사용한 경구 고형제 집단을 선택한다.
    key = "refined_group_key"
    sites = sorted({site for row in rows for site in row["sites"]})
    groups = sorted({row[key] for row in rows})
    si = {site: i for i, site in enumerate(sites)}
    gi = {group: i for i, group in enumerate(groups)}
    P = np.zeros((len(rows), len(sites)), dtype=np.int16)
    G = np.zeros((len(groups), len(sites)), dtype=np.int16)
    for i, row in enumerate(rows):
        for site in row["sites"]:
            P[i, si[site]] = 1
            G[gi[row[key]], si[site]] = 1
    degree, gd = P.sum(1), G.sum(1)
    counts = P.sum(0)
    order = sorted(range(len(sites)), key=lambda j: (-counts[j], sites[j]))
    write_rows(OUT / "site_ranking.csv", [
        {"rank": rank, "site_label": sites[index], "registered_products": int(counts[index])}
        for rank, index in enumerate(order, 1)
    ])

    # 품목·규격군×제조소 행렬에서 부분·전체 상실을 세는 원본 함수.
    def outcome(mask):
        lost=P@mask; glost=G@mask
        anyloss=lost>0;full=lost==degree;partial=anyloss & ~full
        res={'products_partial':int(partial.sum()),'products_full':int(full.sum()),'products_any':int(anyloss.sum()),'products_unaffected':int((~anyloss).sum()),'groups_any':int((glost>0).sum()),'groups_full':int((glost==gd).sum())}
        assert res['products_partial']+res['products_full']+res['products_unaffected']==len(rows)
        return res,lost

    zero, _ = outcome(np.zeros(len(sites), dtype=np.int16))
    allgone, _ = outcome(np.ones(len(sites), dtype=np.int16))
    assert zero["products_any"] == 0
    assert allgone["products_full"] == len(rows) and allgone["groups_full"] == len(groups)

    summary, draws, affected = [], [], []
    rng = np.random.default_rng(SEED)
    for k in sorted({1, math.ceil(len(sites) * .05), math.ceil(len(sites) * .1)}):
        values = []
        for repetition in range(1, REPETITIONS + 1):
            chosen = rng.choice(len(sites), k, replace=False)
            mask = np.zeros(len(sites), dtype=np.int16)
            mask[chosen] = 1
            result, _ = outcome(mask)
            values.append(result)
            draws.append({"k": k, "replicate": repetition, **result})
        mask = np.zeros(len(sites), dtype=np.int16)
        mask[order[:k]] = 1
        targeted, lost = outcome(mask)
        for metric, value in targeted.items():
            simulated = np.array([result[metric] for result in values])
            summary.append({
                "k": k, "metric": metric, "targeted": value,
                "random_mean": float(simulated.mean()),
                "random_q025": float(np.quantile(simulated, .025)),
                "random_q975": float(np.quantile(simulated, .975)),
            })
        for i, row in enumerate(rows):
            if lost[i]:
                affected.append({
                    "k": k, "item_seq": row["item_seq"], "refined_group_key": row[key],
                    "sites_before": int(degree[i]), "sites_removed": int(lost[i]),
                    "loss_type": "full" if lost[i] == degree[i] else "partial",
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
