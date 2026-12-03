"""허가 품목을 급여 제품코드에 연결하고 연구의 보고 연결 판정을 적용한다."""
import json
import os
import re
from collections import Counter, defaultdict
from pathlib import Path

import pandas as pd
from openpyxl import load_workbook

ROOT = Path(__file__).resolve().parents[3]
DATA = ROOT / "data/raw"
OUT = ROOT / "data/results/preprocessing"
SOURCE = OUT / "products.csv"
EDI_PATTERN = re.compile(r"(?<!\d)\d{9}(?!\d)")


def review_path():
    path = Path(os.getenv("DRUG_REVIEW_FILE", DATA / "공급보고_연결집계.xlsx")).expanduser()
    if not path.is_file():
        raise FileNotFoundError(f"실험에 사용한 공급보고 연결 집계표가 필요합니다: {path}")
    return path


def workbook_rows(book, sheet):
    values = iter(book[sheet].values)
    headers = next(values)
    return [dict(zip(headers, row)) for row in values]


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

    excluded = defaultdict(set)
    linked = codes("규격군_주")
    held = (codes("규격군_보조") | codes("규격군_민감도") | codes("제외규격군", 1)
            | codes("연결검토", 7))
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


def main():
    products = pd.read_csv(SOURCE, dtype=str, keep_default_na=False)
    if not products.item_seq.is_unique:
        raise ValueError("품목기준코드가 중복되었습니다.")
    review = load_workbook(review_path(), read_only=True, data_only=True)
    tariff = load_workbook(DATA / "급여목록_20261101.xlsx", read_only=True, data_only=True)
    try:
        network = linked_products(products, review, tariff)
    finally:
        tariff.close()
        review.close()
    pd.DataFrame(network).to_csv(OUT / "linked_products.csv", index=False, encoding="utf-8-sig")


if __name__ == "__main__":
    main()
