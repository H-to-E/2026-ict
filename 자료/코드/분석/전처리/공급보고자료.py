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

import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from 실험4_최대상실률 import compare_group_frames
import 실험5_부족예상일 as report_calendar


ROOT = Path(__file__).resolve().parents[3]
DATA = ROOT / "데이터/개별원자료/공급보고"
OUT = ROOT / "데이터/비공개결과/공급보고"
SOURCE = ROOT / "데이터/비공개결과/허가/products.csv"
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


def removal_analysis(network, out):
    frames = [describe_groups(network, mode) for mode in ("기본", "부분일치 제외")]
    pd.concat(frames).to_csv(out / "linked_groups.csv", index=False, encoding="utf-8-sig")
    compare_group_frames(frames, out)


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
