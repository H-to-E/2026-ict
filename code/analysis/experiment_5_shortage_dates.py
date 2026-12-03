"""부족 예상일 실험의 입력 세 표를 준비하고 연구 당시 스크립트를 실행한다."""
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

import pandas as pd

from preprocessing.approvals import source_rows

ANALYSIS = Path(__file__).resolve().parent
RESULTS = ANALYSIS.parents[1] / "data/results"


def main():
    prepared = RESULTS / "preprocessing"
    reports = pd.DataFrame(source_rows("04_shortage_reports.csv"))
    products = pd.read_csv(prepared / "products.csv", dtype=str, keep_default_na=False,
                           usecols=["item_seq", "active_code_key"])
    ingredients = products.set_index("item_seq")["active_code_key"]
    report_items = pd.Index(sorted(set(reports["ITEM_SEQ"]) - {""}), name="item")
    lookup = pd.DataFrame({"ingredient": ingredients.reindex(report_items).fillna(""),
                           "in_provenance": report_items.isin(ingredients.index).astype(int)},
                          index=report_items)
    network_columns = ["item", "name", "holder", "route", "spec", "ingredient", "sites", "permit", "cancel"]
    network = pd.read_csv(prepared / "linked_products.csv", dtype=str, keep_default_na=False,
                          usecols=network_columns)

    with TemporaryDirectory() as directory:
        inputs = Path(directory)
        network.to_csv(inputs / "network_products.csv", columns=network_columns, index=False, encoding="utf-8-sig")
        reports.to_csv(inputs / "shortage_reports.csv", index=False, encoding="utf-8-sig")
        lookup.to_csv(inputs / "report_ingredient_lookup.csv", encoding="utf-8-sig")
        subprocess.run([sys.executable, str(ANALYSIS / "pattern_study/run_all.py"),
                        "--data", str(inputs), "--out", str(RESULTS / "05_shortage_dates")], check=True)


if __name__ == "__main__":
    main()
