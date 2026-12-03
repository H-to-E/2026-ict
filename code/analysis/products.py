"""허가 품목 연결표를 읽고 제조소 목록을 복원한다."""
import csv
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]


def read_products():
    path = ROOT / "data" / "results" / "preprocessing" / "products.csv"
    with path.open(encoding="utf-8-sig", newline="") as stream:
        products = list(csv.DictReader(stream))
    for row in products:
        labels = row["bundle_site_labels"]
        row["sites"] = tuple(sorted(set(labels.split(" | ")))) if labels else ()
    return products


def write_rows(path, rows):
    with path.open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
