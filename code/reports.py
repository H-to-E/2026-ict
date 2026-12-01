"""논문 2.3~2.5. 보고 집계표, 급여 품목군별 제조소 제거, 부족 예상일 재배치."""

import csv
import json
import re
from collections import Counter, defaultdict
from itertools import combinations
from pathlib import Path

import numpy as np
import pandas as pd
from openpyxl import load_workbook

import report_calendar


ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data" / "reports"
OUT = ROOT / "results" / "reports"
SOURCE = ROOT / "results" / "source" / "products.csv"
SEED = 20261118
REPEATS = 20_000
EDI_PATTERN = re.compile(r"(?<!\d)\d{9}(?!\d)")


def workbook_rows(book, sheet):
    values = iter(book[sheet].values)
    headers = next(values)
    return [dict(zip(headers, row)) for row in values]


def figure3(book):
    """보고 연결 집계표의 서로 다른 세 분모를 확인한다."""
    linked = workbook_rows(book, "규격군_주")
    totals = dict((r[0], r) for r in list(book["요약_비교"].values)[1:])
    if len({r["주성분코드"] for r in linked}) != len(linked):
        raise ValueError("규격군_주에 중복 주성분코드가 있습니다.")
    # 이 시트는 복수 업체군만 싣는다. 각 행에는 투여경로 × 업체 수 구간의 집계가 있다.
    cells = list(book["층화_투여x업체구간"].values)[3:]
    rows = []
    for label, column, total in [
        ("연결", 2, len(linked)),
        ("미연결", 8, int(totals["규격군"][4])),
    ]:
        multi = sum(row[column] for row in cells)
        shared = sum(row[column + 1] for row in cells)
        recorded = sum(row[column + 3] for row in cells)
        items = sum(row[column + 5] for row in cells)
        # 연결군은 품목군별 원시트에서도 같은 수가 나오는지 교차 확인한다.
        if label == "연결":
            multi_groups = [r for r in linked if int(r["허가업체수"]) > 1]
            assert multi == len(multi_groups)
            assert shared == sum(r["제조소_공유"] == "True" for r in multi_groups)
            assert recorded == sum(int(r["제조소_관측품목"]) for r in multi_groups)
            assert items == sum(int(r["품목수"]) for r in multi_groups)
        for metric, num, den in [
            ("single_holder", total - multi, total),
            ("observed_sharing", shared, multi),
            ("site_reported", recorded, items),
        ]:
            rows.append(dict(metric=metric, cohort=label, numerator=num, denominator=den,
                             proportion=num / den))
    return pd.DataFrame(rows)


def linked_products(products, review_book, tariff):
    """EDI를 급여목록의 제품코드와 대조해, 주성분코드가 하나로 정해지는 품목을 찾는다."""
    code_groups = defaultdict(set)
    routes = {}
    for row in list(tariff.active.values)[1:]:
        spec = str(row[5]).strip() if row[5] else ""
        if spec and re.fullmatch(r"\d{9}", str(row[8])):
            code_groups[str(row[8])].add(spec)
        if row[5]:
            routes[spec] = row[1]

    def codes(sheet, column=0):
        return {str(r[column]) for r in list(review_book[sheet].values)[1:]}

    linked = codes("규격군_주")
    held = (codes("규격군_보조") | codes("규격군_민감도") | codes("제외규격군", 1)
            | codes("연결검토", 7))
    excluded = defaultdict(set)
    for row in workbook_rows(review_book, "연결검토"):
        if row["판정"] == "다른 품목 코드(제외)":
            excluded[str(row["ITEM_SEQ"])].add(str(row["연결 제품코드"]))

    # 한 EDI가 여러 허가 품목에 걸치면 품목별 연결을 확정할 수 없어 제외한다.
    edi = {r.item_seq: set(EDI_PATTERN.findall(r.edi_code)) for r in products.itertuples()}
    owners = Counter(code for codes_of_item in edi.values() for code in codes_of_item)
    rows = []
    for r in products.itertuples():
        all_codes = edi[r.item_seq]
        matched = {c for c in all_codes if c in code_groups} - excluded[r.item_seq]
        candidates = {g for c in matched for g in code_groups[c]}
        if len(candidates) != 1 or any(owners[c] != 1 for c in matched):
            continue
        spec = next(iter(candidates))
        tag = "연결" if spec in linked else ("보류" if spec in held else "미연결")
        sites = sorted(set(r.bundle_site_labels.split(" | "))) if r.bundle_site_labels else []
        rows.append(dict(item=r.item_seq, name=r.item_name, holder=r.holder_id, route=routes[spec],
                         spec=spec, ingredient=r.active_code_key, sites=json.dumps(sites, ensure_ascii=False),
                         permit=r.permit_date, cancel=r.cancel_date, tag=tag, partial=all_codes != matched))
    return rows


def describe_groups(network, mode):
    """한 제조소만 제거했을 때 품목군 안에서 모든 관측 연결을 잃는 최대 품목 수를 계산한다."""
    by_spec = defaultdict(list)
    for row in network:
        if mode == "부분일치 제외" and row["partial"]:
            continue
        by_spec[row["spec"]].append(row)
    summaries = []
    for spec, rows in sorted(by_spec.items()):
        site_holders = defaultdict(set)
        observed_holders = set()
        sole = Counter()
        n_obs = 0
        for row in rows:
            sites = json.loads(row["sites"])
            if sites:
                n_obs += 1
                observed_holders.add(row["holder"])
            for site in sites:
                site_holders[site].add(row["holder"])
            if len(sites) == 1:
                sole[sites[0]] += 1
        shared_sites = {s for s, owners in site_holders.items() if len(owners) >= 2}
        shared_pairs = {pair for s in shared_sites for pair in combinations(sorted(site_holders[s]), 2)}
        total_pairs = len(observed_holders) * (len(observed_holders) - 1) // 2
        max_full = max(sole.values(), default=0)
        # 최대 상실률의 분모는 이 품목군에서 제조소를 한 곳 이상 확인한 품목 수다.
        summaries.append(dict(mode=mode, spec=spec, tag=rows[0]["tag"], route=rows[0]["route"],
                              n=len(rows), h=len({r["holder"] for r in rows}), obs=n_obs,
                              obs_h=len(observed_holders), shared=bool(shared_sites),
                              max_full=max_full, loss=max_full / n_obs if n_obs else np.nan,
                              max_full_shared=max((sole[s] for s in shared_sites), default=0),
                              coverage=n_obs / len(rows),
                              pair_fraction=len(shared_pairs) / total_pairs if total_pairs else np.nan))
    groups = pd.DataFrame(summaries)
    groups["band"] = pd.cut(groups.h, [0, 1, 2, 4, 9, np.inf], labels=["1", "2", "3–4", "5–9", "10+"]).astype(str)
    groups["coverage_band"] = np.select([groups.coverage == 1, groups.coverage > .5],
                                        ["100%", ">50–<100%"], default="0–50%")
    return groups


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


def removal_analysis(network, out):
    frames = [describe_groups(network, mode) for mode in ("기본", "부분일치 제외")]
    pd.concat(frames).to_csv(out / "linked_groups.csv", index=False, encoding="utf-8-sig")
    compare_group_frames(frames, out)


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


def main(source=SOURCE, out=OUT):
    out.mkdir(parents=True, exist_ok=True)
    products = pd.read_csv(source, dtype=str, keep_default_na=False)
    if not products.item_seq.is_unique:
        raise ValueError("품목기준코드가 중복되었습니다.")
    review = load_workbook(DATA / "공급보고_연결집계.xlsx", read_only=True, data_only=True)
    tariff = load_workbook(DATA / "급여목록_20261101.xlsx", read_only=True, data_only=True)
    try:
        figure3(review).to_csv(out / "figure3.csv", index=False, encoding="utf-8-sig")
        network = linked_products(products, review, tariff)
    finally:
        review.close()
        tariff.close()
    pd.DataFrame(network).to_csv(out / "linked_products.csv", index=False, encoding="utf-8-sig")
    removal_analysis(network, out)

    # 최초 부족 예상일 비교는 별도 API의 보고 775행을 사용한다.
    with (DATA / "shortage_reports.csv").open(encoding="utf-8-sig", newline="") as f:
        reports = list(csv.DictReader(f))
    ingredients = dict(zip(products.item_seq, products.active_code_key))
    report_calendar.run(network, reports, ingredients, out / "calendar")


if __name__ == "__main__":
    main()
