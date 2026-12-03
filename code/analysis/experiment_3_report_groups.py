"""보고 연결·미연결군의 단일 허가업체 비율, 공유 관측률, 기재율을 비교한다."""
from openpyxl import load_workbook
import pandas as pd

from preprocessing.report_linkage import review_path, workbook_rows
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "data" / "results" / "03_report_groups"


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


def main():
    book = load_workbook(review_path(), read_only=True, data_only=True)
    try:
        rows = figure3(book)
    finally:
        book.close()
    OUT.mkdir(parents=True, exist_ok=True)
    rows.to_csv(OUT / "figure3.csv", index=False, encoding="utf-8-sig")


if __name__ == "__main__":
    main()
