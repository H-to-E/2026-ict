"""공개 집계표에서 보고 연결군 비교, 구성 유사도, 재배치 검정값을 다시 계산한다."""
import json
from pathlib import Path
import statistics

import pandas as pd

from report_calendar import FEATURES, SCENARIOS, mean_distance, quantile, summarize_shapes
from reports import compare_group_frames

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data" / "reports"
OUT = ROOT / "results" / "reports"


def report_comparisons():
    counts = pd.read_csv(DATA / "figure3_counts.csv")
    rows = []
    for r in counts.itertuples():
        for metric, num, den in [
            ("single_holder", r.groups - r.multi_holder, r.groups),
            ("observed_sharing", r.shared, r.multi_holder),
            ("site_reported", r.site_recorded, r.products),
        ]:
            rows.append(dict(metric=metric, cohort=r.cohort, numerator=num,
                             denominator=den, proportion=num / den))
    pd.DataFrame(rows).to_csv(OUT / "figure3.csv", index=False)

    groups = pd.read_csv(DATA / "group_counts.csv.gz", float_precision="round_trip")
    # 분자와 분모에서 원래 연구 코드와 같은 정밀도로 최대 상실률을 복원한다.
    groups["loss"] = groups.max_full.div(groups.obs.where(groups.obs > 0))
    frames = [frame for _, frame in groups.groupby("mode", sort=False)]
    compare_group_frames(frames, OUT)


def calendar_comparisons():
    folder = OUT / "calendar"
    folder.mkdir(exist_ok=True)
    inputs = json.loads((DATA / "calendar_counts.json").read_text(encoding="utf-8"))
    factories = pd.read_csv(DATA / "factory_profiles.csv", float_precision="round_trip")
    windows = pd.read_csv(DATA / "window_counts.csv")
    profiles = pd.read_csv(DATA / "window_profiles.csv.gz", float_precision="round_trip")
    comparisons, trials, feature_means, sizes = [], [], [], []
    for tag, width, offset, dimension in SCENARIOS:
        features = list(FEATURES[:dimension])
        observed_windows = windows.loc[windows.scenario == tag]
        site_vectors = {
            n: list(frame[features].itertuples(index=False, name=None))
            for n, frame in factories.loc[factories.n >= 2].groupby("n")
        }
        draws = profiles.loc[profiles.scenario == tag].groupby("iteration", sort=True)
        observed_groups = draws.get_group(0)
        within = {n: mean_distance(site_vectors[n], site_vectors[n])
                  for n in observed_groups.usable_items.unique()}
        scores, shuffled_means = [], []
        for iteration, frame in draws:
            shapes = list(zip(frame.usable_items, frame[features].itertuples(index=False, name=None)))
            score, detail = summarize_shapes(shapes, site_vectors, within)
            if iteration == 0:
                observed = score
                strata = detail
            else:
                scores.append(score)
                trials.append(dict(scenario=tag, iteration=iteration, similarity=score))
                shuffled_means.append(frame[features].mean())
        if len(scores) != inputs["requested_repeats"]:
            raise ValueError(f"{tag} 재배치 시행 수를 확인하세요.")
        used = len(observed_groups)
        exceeded = sum(score >= observed - 1e-12 for score in scores)
        for n, nw, nf, sim in strata:
            sizes.append(dict(scenario=tag, usable_items=n, windows=nw, same_size_sites=nf, similarity=sim))
        for i, feature in enumerate(features):
            factory_mean = sum(nw * statistics.mean(v[i] for v in site_vectors[n])
                               for n, nw, _, _ in strata) / used
            feature_means.append(dict(scenario=tag, feature=feature,
                                      report_window_mean=observed_groups[feature].mean(),
                                      size_matched_factory_mean=factory_mean,
                                      shuffled_window_mean=statistics.mean(r[feature] for r in shuffled_means)))
        comparisons.append(dict(
            scenario=tag, width_days=width, offset_days=offset, features="|".join(features),
            observation_windows=len(observed_windows), used_windows=used, all_sites=len(factories),
            compared_sites=sum(nf for _, _, nf, _ in strata),
            complete_window_items=int(observed_windows.all_items.sum()),
            metadata_complete_items=int(observed_windows.usable_items.sum()),
            scored_items=int(observed_groups.usable_items.sum()),
            outside_complete_windows=int(inputs["report_metadata"]["unique_items"] - observed_windows.all_items.sum()),
            too_small_windows=int((observed_windows.usable_items < 2).sum()),
            no_equal_size_windows=int(observed_windows.status.eq("no_equal_size_site").sum()),
            observed=observed, repeats=len(scores), null_mean=statistics.mean(scores),
            null_q025=quantile(scores, .025), null_q975=quantile(scores, .975),
            excess_over_null=observed - statistics.mean(scores), null_at_least_observed=exceeded,
            p_one_sided=(1 + exceeded) / (1 + len(scores)), variable_reference=max(scores) - min(scores) > 1e-12))
    for name, rows in [("comparison", comparisons), ("permutations", trials), ("feature_means", feature_means),
                       ("size_comparison", sizes)]:
        pd.DataFrame(rows).to_csv(folder / (name + ".csv"), index=False)
    (folder / "summary.json").write_text(json.dumps({**inputs, "scenarios": comparisons},
                                                    ensure_ascii=False, indent=2), encoding="utf-8")


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    report_comparisons()
    calendar_comparisons()


if __name__ == "__main__":
    main()
