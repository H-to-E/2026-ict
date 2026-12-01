"""보고 연결·미연결군의 단일 허가업체 비율, 공유 관측률, 기재율을 비교한다."""
import pandas as pd
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "데이터" / "입력"
OUT = ROOT / "데이터" / "결과" / "03_보고군구성"


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    # 세 지표의 분모는 각각 전체 군, 복수업체군, 복수업체군 안의 품목이다.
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


if __name__ == "__main__":
    main()
