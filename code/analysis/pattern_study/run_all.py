"""Compare shapes of independent factory-removal and shortage-calendar groups. Python 3.9+."""
import argparse
import csv
import hashlib
import json
import math
import random
import statistics
from collections import Counter, defaultdict
from dataclasses import dataclass
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent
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


def read_csv(path):
    with path.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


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


def load_network(folder):
    rows = read_csv(folder / "network_products.csv")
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


def load_events(folder, specs):
    codes = read_csv(folder / "report_ingredient_lookup.csv")
    require_unique(codes, "item")
    ingredients = {r["item"]: r["ingredient"] for r in codes}
    rows = read_csv(folder / "shortage_reports.csv")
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
        # Slots are immutable. Moving an entire profile preserves its internal relationships.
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


def plot_primary(out, primary, tables):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    x = [s for tag, _, s in tables["null"] if tag == "primary_30"]
    if not x:
        return
    fig, (left, ax) = plt.subplots(2, 1, figsize=(6.6, 5.9), constrained_layout=True)
    means = [row for row in tables["means"] if row[0] == "primary_30"]
    for col, shift, label, color, marker in (
            (3, 0.13, "Site removal", "#146477", "o"),
            (2, 0, "Observed dates", "#a63820", "s"),
            (4, -0.13, "Shuffled dates", "#555555", "^")):
        left.scatter([r[col] for r in means], [i+shift for i in (1, 0)], label=label,
                     color=color, marker=marker, s=44)
    left.set(yticks=[1, 0], yticklabels=["Holder diversity", "Same ingredient fraction"],
             xlim=(-.02, 1.02), ylim=(-.48, 1.65), xlabel="Mean across size-matched groups")
    left.set_title("a   Composition of medicine groups", loc="left", fontweight="bold")
    left.legend(frameon=False, loc="upper center", ncol=3, fontsize=9)
    left.spines[["right","top"]].set_visible(False)
    ax.hist(x, bins="auto", color="#82aab8", edgecolor="white", label="Dates shuffled within quarters")
    ax.axvline(primary["observed"], color="#a63820", linewidth=2.5, label="Observed")
    ax.set(xlabel="Size-matched pattern similarity (0 to 1)", ylabel="Number of shuffles")
    ax.set_title("b   Observed similarity and the timing reference", loc="left", fontweight="bold")
    ax.spines[["right","top"]].set_visible(False)
    ax.legend(frameon=False)
    fig.savefig(out / "pattern_similarity.png", dpi=650)
    fig.savefig(out / "pattern_similarity.pdf")
    plt.close(fig)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, default=ROOT / "data")
    parser.add_argument("--out", type=Path, default=ROOT / "results")
    parser.add_argument("--repeats", type=int, default=100)
    parser.add_argument("--seed", type=int, default=20261118)
    parser.add_argument("--figure", action="store_true", help="Also draw PNG/PDF (requires matplotlib>=3.6)")
    args = parser.parse_args()
    if args.repeats < 1:
        parser.error("--repeats must be positive")
    if args.figure:
        try:
            import matplotlib
        except ImportError:
            parser.error("For --figure install matplotlib>=3.6, or run without --figure.")
    groups, specs, network_flow = load_network(args.data)
    events, report_flow = load_events(args.data, specs)
    tables = defaultdict(list)
    results = [scenario_analysis(config, groups, events, args.repeats, args.seed, tables)
               for config in SCENARIOS]
    out = args.out
    out.mkdir(parents=True, exist_ok=True)
    report_metadata = dict(unique_items=len(events), with_holder=sum(bool(e.profile.holder) for e in events),
                           with_ingredient=sum(bool(e.profile.ingredient) for e in events),
                           with_ingredient_and_spec=sum(bool(e.profile.ingredient and e.profile.spec) for e in events))
    input_files = ["network_products.csv", "shortage_reports.csv", "report_ingredient_lookup.csv"]
    summary = dict(period=[START.isoformat(), END.isoformat()], seed=args.seed, requested_repeats=args.repeats,
                   network_flow=network_flow, report_flow=report_flow, report_metadata=report_metadata,
                   source_sha256={p:hashlib.sha256((args.data/p).read_bytes()).hexdigest() for p in input_files},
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
    primary = results[0]
    if args.figure:
        plot_primary(out, primary, tables)
    if primary["observed"] is None:
        print("No comparable primary windows. See windows.csv for reasons.")
    else:
        print("Primary: {} windows, similarity {:.4f}, null mean {:.4f}, one-sided p {:.4f}".format(
            primary["used_windows"], primary["observed"], primary["null_mean"], primary["p_one_sided"]))
    print("Results:", out.resolve())


if __name__ == "__main__":
    main()
