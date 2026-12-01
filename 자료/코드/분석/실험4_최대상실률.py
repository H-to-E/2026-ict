"""품목군별 최대 상실률을 조건별로 비교하고 층 내 재배치 검정을 수행한다."""
import json

import numpy as np
import pandas as pd
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "데이터" / "입력"
OUT = ROOT / "데이터" / "결과" / "04_최대상실률"
SEED = 20261118
REPEATS = 20_000


def stratified(sample, keys, flag, outcomes, compare_reports):
    """양쪽 군이 있는 층만 남겨 기준군 분포로 표준화하고, 층 내 보고 표지를 재배치한다."""
    strata = []
    for key, members in sample.groupby(keys, sort=True):
        mask = members[flag].to_numpy(dtype=bool)
        if mask.any() and (~mask).any():
            strata.append((key, members[outcomes].to_numpy(dtype=float), mask))
    n_focus = sum(int(m.sum()) for _, _, m in strata)
    n_ref = sum(int((~m).sum()) for _, _, m in strata)
    means = np.zeros((2, len(outcomes)))
    differences = np.zeros((REPEATS, len(outcomes)))
    rng = np.random.default_rng(SEED)
    cells = []
    for key, values, mask in strata:
        count, size = int(mask.sum()), len(mask)
        weight = count / n_focus
        a = values[mask].mean(axis=0)
        b = values[~mask].mean(axis=0)
        means[0] += weight * a
        means[1] += weight * b
        cells.extend(dict(stratum=" / ".join(map(str, key if isinstance(key, tuple) else (key,))),
                          metric=name, n_focal=count, n_ref=size-count, focal=a[i], ref=b[i])
                     for i, name in enumerate(outcomes))
        if compare_reports:
            # 층의 보고 연결군 수는 유지한다. 동일한 난수 추출을 모든 결과 변수에 적용한다.
            selections = np.array([rng.choice(size, count, replace=False) for _ in range(REPEATS)])
            chosen = values[selections].sum(axis=1)
            differences += weight * (chosen / count - (values.sum(axis=0) - chosen) / (size - count))
    results = []
    for i, metric in enumerate(outcomes):
        diff = means[0, i] - means[1, i]
        row = dict(metric=metric, n_focal=n_focus, n_ref=n_ref, focal=means[0, i], ref=means[1, i],
                   difference=diff, strata=len(strata))
        if compare_reports:
            exceed = np.count_nonzero(np.abs(differences[:, i]) >= abs(diff) - 1e-12)
            row.update(null025=np.quantile(differences[:, i], .025),
                       null975=np.quantile(differences[:, i], .975),
                       permutation_p=(1 + exceed) / (REPEATS + 1))
        results.append(row)
    return results, cells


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
            results, details = stratified(sample, keys, flag, outcomes, flag == "report")
            estimates.extend(dict(mode=mode, comparison=comparison, **r) for r in results)
            cells.extend(dict(mode=mode, comparison=comparison, **r) for r in details)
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
    OUT.mkdir(parents=True, exist_ok=True)
    groups = pd.read_csv(DATA / "group_counts.csv", float_precision="round_trip")
    # 분자와 분모에서 원래 연구 코드와 같은 정밀도로 최대 상실률을 복원한다.
    groups["loss"] = groups.max_full.div(groups.obs.where(groups.obs > 0))
    frames = [frame for _, frame in groups.groupby("mode", sort=False)]
    compare_group_frames(frames, OUT)


if __name__ == "__main__":
    main()
