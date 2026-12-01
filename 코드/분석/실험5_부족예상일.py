"""최초 부족 예상일의 30일 구간과 단일 제조소 품목군의 크기를 맞춰 비교한다."""
import csv
import json
import math
import random
import statistics
from collections import Counter, defaultdict
from dataclasses import dataclass
from datetime import date, timedelta
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "데이터" / "입력"
OUT = ROOT / "데이터" / "결과" / "05_부족예상일"

START, END = date(2023, 1, 1), date(2026, 11, 3)
DAY = timedelta(days=1)
SCENARIOS = (
    ("primary_30", 30, 0, 2),
    ("shift_15", 30, 15, 2),
    ("holder_only", 30, 0, 1),
    ("include_spec", 30, 0, 3),
)
FEATURES = ("holder_spread", "ingredient_repeat", "ingredient_spec_repeat")


@dataclass(frozen=True)
class Profile:
    holder: str
    ingredient: str
    spec: str

    def usable(self, dimensions):
        return bool(self.holder and (dimensions < 2 or self.ingredient)
                    and (dimensions < 3 or self.spec))


@dataclass(frozen=True)
class Event:
    day: date
    item: str
    name: str
    profile: Profile
    report_id: str


def save_csv(out, name, columns, rows):
    with (out / name).open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(columns)
        writer.writerows(rows)


def parse_date(s):
    if len(s) != 8 or not s.isdigit():
        return None
    try:
        return date(int(s[:4]), int(s[4:6]), int(s[6:]))
    except ValueError:
        return None


def require_unique(rows, key):
    keys = [row[key] for row in rows]
    if len(keys) != len(set(keys)) or any(not k for k in keys):
        raise ValueError("Missing or duplicated identifier in " + key)


def load_network(rows):
    # 관찰기간 동안 허가가 유효하고, 업체·성분·규격·경로가 있는 단일 제조소 품목만 남긴다.
    require_unique(rows, "item")
    groups = defaultdict(list)
    flow = Counter()
    specs = {}
    for r in rows:
        specs[r["item"]] = r["spec"]
        sites = json.loads(r["sites"])
        permit, cancel = parse_date(r["permit"]), parse_date(r["cancel"])
        if len(sites) != 1 or not sites[0].strip():
            reason = "zero_or_multiple_site_labels"
        elif not permit or permit > START or (r["cancel"] and (not cancel or cancel <= END)):
            reason = "outside_permit_period"
        elif not all(r[k].strip() for k in ("holder", "ingredient", "spec", "route")):
            reason = "incomplete_network_metadata"
        else:
            reason = "eligible"
            groups[sites[0]].append(Profile(r["holder"], r["ingredient"], r["spec"]))
        flow[reason] += 1
    return groups, specs, flow


def load_events(rows, ingredients, specs):
    # 보고일과 예상일이 모두 관찰기간 안에 있을 때 품목별 최초 예상일 한 건을 고른다.
    require_unique(rows, "SHORT_SUPPLY_REPORT_SEQ")
    history = defaultdict(list)
    flow = Counter()
    for r in rows:
        reported, expected = map(parse_date, (r["REPORT_DATE"], r["SHORT_SUPPLY_EXPT_DATE"]))
        if not reported or not START <= reported <= END:
            reason = "report_date_missing_or_outside"
        elif not expected or not START <= expected <= END:
            reason = "expected_date_missing_or_outside"
        elif not r["ITEM_SEQ"]:
            reason = "item_id_missing"
        else:
            reason = "qualifying_report_rows"
            history[r["ITEM_SEQ"]].append((expected, reported, r["SHORT_SUPPLY_REPORT_SEQ"], r))
        flow[reason] += 1
    events = []
    for item, records in sorted(history.items()):
        expected, _, report_id, r = min(records, key=lambda record: record[:3])
        profile = Profile(r["ENTP_SEQ"], ingredients.get(item, ""), specs.get(item, ""))
        events.append(Event(expected, item, r["ITEM_NAME"], profile, report_id))
    return events, flow


def repeat_fraction(labels):
    counts = Counter(labels)
    n = sum(counts.values())
    return sum(k * (k - 1) for k in counts.values()) / (n * (n - 1))


def features(profiles, dimensions):
    # 품목 수의 영향을 줄이기 위해 업체 수와 성분이 일치하는 쌍 수를 각각 정규화한다.
    n = len(profiles)
    holders = len({p.holder for p in profiles})
    values = [(holders - 1) / (n - 1)]
    if dimensions >= 2:
        values.append(repeat_fraction(p.ingredient for p in profiles))
    if dimensions >= 3:
        values.append(repeat_fraction((p.ingredient, p.spec) for p in profiles))
    return tuple(values)


def rms_distance(a, b):
    return math.dist(a, b) / math.sqrt(len(a))


def mean_distance(left, right):
    return sum(rms_distance(x, y) for x in left for y in right) / (len(left) * len(right))


def make_calendar(events, width, offset):
    start = START + offset * DAY
    count = (END - start + DAY).days // width
    dates = [start + i * width * DAY for i in range(count)]
    slots = [[] for _ in dates]
    kept = []
    for e in events:
        j = (e.day - start).days // width
        if 0 <= j < count:
            slots[j].append(len(kept))
            kept.append(e)
    return dates, slots, kept


def summarize_shapes(shapes, factory_vectors, within_factory):
    """1 minus half the empirical energy statistic, weighted by number of windows at each n."""
    by_size = defaultdict(list)
    for n, vector in shapes:
        if n in factory_vectors:
            by_size[n].append(vector)
    used = sum(map(len, by_size.values()))
    if not used:
        return None, []
    score = 0.0
    details = []
    # 같은 규모 안에서 집단 사이의 거리와 각 집단 내부 거리를 구한 뒤 보고 구간 수로 가중한다.
    for n, real in sorted(by_size.items()):
        factory = factory_vectors[n]
        gap = (mean_distance(real, factory)
               - 0.5 * mean_distance(real, real) - 0.5 * within_factory[n])
        if not -1e-10 <= gap <= 1 + 1e-10:
            raise ArithmeticError("Unexpected distribution distance")
        s = 1.0 - min(1.0, max(0.0, gap))
        score += len(real) / used * s
        details.append((n, len(real), len(factory), s))
    return score, details


def shuffle_pools(events, dimensions):
    pools = defaultdict(list)
    for j, e in enumerate(events):
        # 연도·분기 및 정보 완전성이 같은 품목끼리 업체와 성분을 묶어서 재배치한다.
        key = (e.day.year, (e.day.month - 1) // 3, e.profile.usable(dimensions))
        pools[key].append(j)
    return list(pools.values())


def quantile(values, q):
    a = sorted(values)
    x = (len(a) - 1) * q
    lo = math.floor(x)
    return a[lo] + (x - lo) * (a[math.ceil(x)] - a[lo])


def scenario_analysis(config, groups, events, repeats, seed, tables):
    tag, width, offset, dims = config
    dates, windows, kept = make_calendar(events, width, offset)
    site_vectors = defaultdict(list)
    for group in groups.values():
        if len(group) >= 2:
            site_vectors[len(group)].append(features(group, dims))
    profiles = [e.profile for e in kept]
    usable_slots = [[i for i in win if profiles[i].usable(dims)] for win in windows]
    included = [slot for slot in usable_slots if len(slot) in site_vectors]
    sizes = sorted({len(slot) for slot in included})
    within = {n: mean_distance(site_vectors[n], site_vectors[n]) for n in sizes}
    shapes = [(len(slot), features([profiles[i] for i in slot], dims)) for slot in included]
    score, strata = summarize_shapes(shapes, site_vectors, within)
    for n, nw, nf, s in strata:
        tables["sizes"].append((tag, n, nw, nf, s))
    raw_sizes = Counter(map(len, windows))
    usable_sizes = Counter(map(len, usable_slots))
    factory_sizes = Counter(map(len, groups.values()))
    for n in sorted(set(raw_sizes) | set(usable_sizes) | set(factory_sizes)):
        tables["size_profile"].append((tag, n, factory_sizes[n], raw_sizes[n], usable_sizes[n]))
    for d, win, slot in zip(dates, windows, usable_slots):
        n = len(slot)
        v = features([profiles[i] for i in slot], dims) if n >= 2 else ()
        status = "used" if n in site_vectors else ("fewer_than_two" if n < 2 else "no_equal_size_site")
        tables["windows"].append((tag, d, d + (width-1)*DAY, len(win), n, status,
                                  len(site_vectors.get(n, [])), *v, *([""] * (3-len(v)))))
    ref = []
    shuffled_means = [[] for _ in range(dims)]
    pools = shuffle_pools(kept, dims)
    rng = random.Random(seed)
    if score is not None:
        for rep in range(1, repeats + 1):
            shuffled = profiles.copy()
            for pool in pools:
                values = [profiles[i] for i in pool]
                rng.shuffle(values)
                for i, p in zip(pool, values):
                    shuffled[i] = p
            fake = [(len(slot), features([shuffled[i] for i in slot], dims)) for slot in included]
            trial, _ = summarize_shapes(fake, site_vectors, within)
            ref.append(trial)
            tables["null"].append((tag, rep, trial))
            for f in range(dims):
                shuffled_means[f].append(statistics.mean(v[f] for _, v in fake))
        for f in range(dims):
            obs_mean = statistics.mean(v[f] for _, v in shapes)
            factory_mean = sum(nw * statistics.mean(v[f] for v in site_vectors[n])
                               for n, nw, _, _ in strata) / len(included)
            tables["means"].append((tag, FEATURES[f], obs_mean, factory_mean,
                                    statistics.mean(shuffled_means[f])))
    summary = dict(scenario=tag, width_days=width, offset_days=offset, features=FEATURES[:dims],
                   observation_windows=len(windows), used_windows=len(included),
                   all_sites=len(groups), compared_sites=sum(len(site_vectors[n]) for n in sizes),
                   complete_window_items=len(kept), metadata_complete_items=sum(map(len, usable_slots)),
                   scored_items=sum(map(len, included)), outside_complete_windows=len(events)-len(kept),
                   too_small_windows=sum(len(x)<2 for x in usable_slots),
                   no_equal_size_windows=sum(len(x)>=2 and len(x) not in site_vectors for x in usable_slots),
                   observed=score, repeats=len(ref))
    if ref:
        exceed = sum(x >= score - 1e-12 for x in ref)
        active = max(ref) - min(ref) > 1e-12
        summary.update(null_mean=statistics.mean(ref), null_q025=quantile(ref, .025),
                       null_q975=quantile(ref, .975), excess_over_null=score-statistics.mean(ref),
                       null_at_least_observed=exceed, p_one_sided=(1+exceed)/(len(ref)+1),
                       variable_reference=active)
    return summary


def run(network, reports, ingredients, out, seed=20261118, repeats=100):
    """기본 분석과 세 가지 민감도 분석을 같은 시드로 재계산한다."""
    groups, specs, network_flow = load_network(network)
    events, report_flow = load_events(reports, ingredients, specs)
    tables = defaultdict(list)
    results = [scenario_analysis(config, groups, events, repeats, seed, tables)
               for config in SCENARIOS]
    out.mkdir(parents=True, exist_ok=True)
    report_metadata = dict(unique_items=len(events), with_holder=sum(bool(e.profile.holder) for e in events),
                           with_ingredient=sum(bool(e.profile.ingredient) for e in events),
                           with_ingredient_and_spec=sum(bool(e.profile.ingredient and e.profile.spec) for e in events))
    summary = dict(period=[START.isoformat(), END.isoformat()], seed=seed, requested_repeats=repeats,
                   network_flow=network_flow, report_flow=report_flow, report_metadata=report_metadata,
                   scenarios=results)
    (out / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    flat = [dict(r, features="|".join(r["features"])) for r in results]
    cols = list(dict.fromkeys(k for r in flat for k in r))
    save_csv(out, "comparison.csv", cols, ([r.get(k, "") for k in cols] for r in flat))
    save_csv(out, "factory_groups.csv", ["registered_site","n","distinct_holders",*FEATURES],
             ((site, len(g), len({p.holder for p in g}), *(features(g, 3) if len(g)>=2 else ("","","")))
              for site,g in sorted(groups.items())))
    save_csv(out, "events.csv", ["item","name","first_expected_date","source_report_id","report_holder","ingredient","spec"],
             ((e.item,e.name,e.day,e.report_id,e.profile.holder,e.profile.ingredient,e.profile.spec) for e in events))
    save_csv(out, "windows.csv", ["scenario","start","end","all_items","usable_items","status","same_size_sites",*FEATURES], tables["windows"])
    save_csv(out, "size_comparison.csv", ["scenario","usable_items","windows","same_size_sites","similarity"], tables["sizes"])
    save_csv(out, "size_profile.csv", ["scenario","group_size","factory_groups","calendar_windows_all_items","calendar_windows_usable_items"], tables["size_profile"])
    save_csv(out, "feature_means.csv", ["scenario","feature","report_window_mean","size_matched_factory_mean","shuffled_window_mean"], tables["means"])
    save_csv(out, "permutations.csv", ["scenario","iteration","similarity"], tables["null"])


def main():
    folder = OUT
    folder.mkdir(parents=True, exist_ok=True)
    inputs = json.loads((DATA / "calendar_counts.json").read_text(encoding="utf-8"))
    factories = pd.read_csv(DATA / "factory_profiles.csv", float_precision="round_trip")
    windows = pd.read_csv(DATA / "window_counts.csv")
    profiles = pd.read_csv(DATA / "window_profiles.csv", float_precision="round_trip")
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


if __name__ == "__main__":
    main()
