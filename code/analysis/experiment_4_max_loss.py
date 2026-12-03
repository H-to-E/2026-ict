"""품목군별 최대 상실률을 조건별로 비교하고 층 내 재배치 검정을 수행한다."""
import json
from collections import Counter, defaultdict
from itertools import combinations

import numpy as np
import pandas as pd
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "data" / "results" / "04_max_loss"
REPEATS = 20_000


# 연구 당시 linked_analysis.py의 품목군 계산, 분류, 층화 비교 함수.
def describe_group(code, products):
    site_holders = defaultdict(set)
    sole_site = Counter()
    observed_holders = set()
    for row in products.itertuples():
        if row.sites:
            observed_holders.add(row.h)
        for site in row.sites:
            site_holders[site].add(row.h)
        if len(row.sites) == 1:
            sole_site[row.sites[0]] += 1
    n_obs = sum(bool(s) for s in products.sites)
    n_holders = products.h.nunique()
    sh = {s for s, owners in site_holders.items() if len(owners) >= 2}
    pairs = {pair for s in sh for pair in combinations(sorted(site_holders[s]), 2)}
    n_pairs = len(observed_holders) * (len(observed_holders) - 1) // 2
    worst = max(sole_site.values(), default=0)
    worst_shared = max((sole_site[s] for s in sh), default=0)
    # Count products losing ALL recorded sites at a single removal (multisite products survive).
    if n_obs:
        winner = max(site_holders, key=lambda s: sole_site[s])
        assert worst == sum(bool(s) and set(s) <= {winner} for s in products.sites)
    assert products.tag.nunique() == products.route.nunique() == 1
    return dict(g=code, tag=products.tag.iloc[0], route=products.route.iloc[0],
                h=n_holders,n=len(products),obs=n_obs,obs_h=len(observed_holders),
                site=len(site_holders),shared=bool(sh),shared_sites=len(sh),shared_pairs=len(pairs),
                observed_pairs=n_pairs,pair_fraction=len(pairs)/n_pairs if n_pairs else np.nan,
                coverage=n_obs/len(products),max_full=worst if n_obs else np.nan,
                loss=worst/n_obs if n_obs else np.nan,
                max_full_shared=worst_shared if n_obs else np.nan)


def classify(groups):
    groups['band'] = pd.cut(groups.h,[0,1,2,4,9,np.inf],labels=['1','2','3–4','5–9','10+']).astype(str)
    groups['coverage_band'] = np.select([groups.coverage==1,groups.coverage>.5],['100%','>50–<100%'],default='0–50%')
    return groups


def compare(data, by, flag, outcomes, name, mode):
    """Average within-stratum differences using focal-group counts on common support."""
    cells, eligible = [], []
    for key, group in data.groupby(by,sort=True):
        focal = group[flag].to_numpy(dtype=bool)
        if not focal.any() or focal.all():
            continue
        key = key if isinstance(key,tuple) else (key,)
        eligible.append((group,focal))
        for outcome in outcomes:
            vals = group[outcome].to_numpy(dtype=float)
            cells.append(dict(mode=mode,comparison=name,metric=outcome,
                              stratum=' / '.join(map(str,key)),n_focal=focal.sum(),n_ref=(~focal).sum(),
                              focal=vals[focal].mean(),ref=vals[~focal].mean()))
    summary=[]
    for outcome in outcomes:
        c=pd.DataFrame([r for r in cells if r['metric']==outcome])
        if c.empty:
            continue
        weights=c.n_focal/c.n_focal.sum()
        a=np.average(c.focal,weights=weights); b=np.average(c.ref,weights=weights)
        result=dict(mode=mode,comparison=name,metric=outcome,
                    eligible_focal=int(data[flag].sum()),eligible_ref=int((~data[flag]).sum()),
                    strata=len(c),n_focal=c.n_focal.sum(),n_ref=c.n_ref.sum(),
                    focal=a,ref=b,difference=a-b)
        if name.startswith('report'):
            # Conditional reference distribution only; no population-sampling CI is assumed.
            rng=np.random.default_rng(20261118)
            differences=np.zeros(REPEATS)
            for weight,(group,mask) in zip(weights,eligible):
                vals=group[outcome].to_numpy(dtype=float); k=mask.sum(); total=vals.sum()
                for i in range(REPEATS):
                    drawn=vals[rng.choice(len(vals),k,replace=False)].sum()
                    differences[i]+=weight*(drawn/k-(total-drawn)/(len(vals)-k))
            result.update(null025=np.quantile(differences,.025),null975=np.quantile(differences,.975),
                          permutation_p=(1+sum(np.abs(differences)>=abs(a-b)-1e-12))/(REPEATS+1))
        summary.append(result)
    return cells,summary


def compare_group_frames(frames, out):
    """품목군별 집계에서 층화 평균과 재배치 검정을 계산한다."""
    estimates, cells = [], []
    overview = {}
    for groups in frames:
        mode = groups["mode"].iloc[0]
        sample = groups[(groups.tag != "보류") & (groups.obs_h >= 2)].copy()
        sample["report"] = sample.tag.eq("연결")
        sample["no_sharing"] = ~sample.shared
        lost = sample.loc[sample.shared, "max_full_shared"]
        overview[mode] = dict(eligible_products=int(groups.n.sum()), groups=len(sample),
                              shared=int(sample.shared.sum()), unshared=int((~sample.shared).sum()),
                              linked=int(sample.report.sum()), unlinked=int((~sample.report).sum()),
                              shared_median=float(lost.median()), shared_min=int(lost.min()),
                              shared_max=int(lost.max()), shared_lose_two=int((lost >= 2).sum()))
        for comparison, keys, flag, outcomes in [
            ("structure", ["band"], "no_sharing", ["loss"]),
            ("report_band_coverage", ["route", "band", "coverage_band"], "report", ["shared", "loss", "pair_fraction"]),
            ("report_exact_coverage", ["route", "h", "coverage_band"], "report", ["shared", "loss", "pair_fraction"]),
        ]:
            details, results = compare(sample, keys, flag, outcomes, comparison, mode)
            estimates.extend(results)
            cells.extend(details)
    all_results = pd.DataFrame(estimates)
    all_results.to_csv(out / "linked_contrasts.csv", index=False, encoding="utf-8-sig")
    pd.DataFrame(cells).to_csv(out / "linked_cells.csv", index=False, encoding="utf-8-sig")
    # 논문 표 2에서는 최대 상실률만 골라 기본 분석 두 조건을 대조한다.
    table = all_results[(all_results["mode"] == "기본") & (all_results.metric == "loss")
                        & all_results.comparison.str.startswith("report")].copy()
    table["condition"] = table.comparison.map({"report_band_coverage": "동일 구간",
                                               "report_exact_coverage": "정확히 일치"})
    table = table.rename(columns={"n_focal": "linked_groups", "n_ref": "unlinked_groups",
                                  "focal": "linked_rate", "ref": "unlinked_rate"})
    table[["condition", "linked_groups", "unlinked_groups", "linked_rate", "unlinked_rate",
           "permutation_p"]].to_csv(out / "table2.csv", index=False, encoding="utf-8-sig")
    (out / "group_summary.json").write_text(json.dumps(overview, ensure_ascii=False, indent=2),
                                             encoding="utf-8")


def main():
    network = pd.read_csv(OUT.parent / "preprocessing/linked_products.csv", dtype=str, keep_default_na=False)
    if network.empty or network.tag.eq("").any():
        raise ValueError("실험 4에는 공급보고 연결 집계표로 전처리한 연결·미연결 표지가 필요합니다.")
    # 원본 함수의 품목·규격·허가업체 열 이름으로 읽는다.
    network = network.rename(columns={"item": "i", "spec": "g", "holder": "h"})
    network["sites"] = network["sites"].map(json.loads)
    network["partial"] = network.partial.eq("True")
    if not network.i.is_unique or network.h.eq("").any():
        raise ValueError("품목코드와 허가업체 식별자를 확인하세요.")
    frames = []
    for mode, products in [("기본", network), ("부분일치 제외", network.loc[~network.partial])]:
        groups = classify(pd.DataFrame(describe_group(code, rows) for code, rows in products.groupby("g")))
        groups["mode"] = mode
        frames.append(groups)
    OUT.mkdir(parents=True, exist_ok=True)
    compare_group_frames(frames, OUT)


if __name__ == "__main__":
    main()
