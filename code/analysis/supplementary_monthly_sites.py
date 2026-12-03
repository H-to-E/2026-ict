"""논문 이전 보충 실험. 보고일 기준 달력월과 월초 30일 구간의 제조소 공유를 재계산한다."""
import itertools
import json
import math
import random
from collections import Counter
from pathlib import Path

import pandas as pd

from preprocessing.approvals import projection_path


ROOT = Path(__file__).resolve().parents[2]
OUTPUT = ROOT / "data/results/06_monthly_sites"
SEED = 20261118


def main():
    output = OUTPUT
    reports = pd.read_csv(projection_path("04_shortage_reports.csv"), dtype=str, keep_default_na=False)
    registry = pd.read_csv(ROOT / "data/results/preprocessing/products.csv", dtype=str, keep_default_na=False,
                           usecols=["item_seq", "bundle_site_labels"])
    # 당시 '775건 품목 매칭' 시트의 제조소 표기는 같은 품목기준코드의 등록 제조소와 일치한다.
    reports = reports.merge(registry, how="left", left_on="ITEM_SEQ", right_on="item_seq", validate="many_to_one")
    reports["site"] = reports["bundle_site_labels"].fillna("")
    reports["sites"] = reports["site"].map(lambda text: set(text.split(" | ")) if text else set())
    reports["date"] = pd.to_datetime(reports["REPORT_DATE"], format="%Y%m%d")
    reports = reports.loc[reports.date.between("2023-01-01", "2026-10-31")].copy()
    reports["month"] = reports.date.dt.to_period("M")
    months = pd.period_range("2023-01", "2026-10", freq="M")
    # 기간에 보고가 1건 이상 있는 달만 모집단으로 삼고 40개를 비복원 추출한다.
    sampled = random.Random(SEED).sample(sorted(reports.month.unique()), 40)
    order = sampled + [month for month in months if month not in sampled]
    monthly, pairs, windows = [], [], []
    for i, month in enumerate(order, 1):
        selected = i <= len(sampled)
        chunk = reports.loc[reports.month == month]
        # 같은 달의 같은 품목이 반복 보고되어도 한 품목으로 센다.
        items = chunk.sort_values(["ITEM_SEQ", "date"]).drop_duplicates("ITEM_SEQ")
        known = items.loc[items.site != ""]
        possible = math.comb(len(items), 2)
        observable = matches = held = 0
        for first, second in itertools.combinations(known.itertuples(index=False), 2):
            # 원 연구의 월별 비교는 두 품목의 제조소가 각각 한 곳일 때만 정의된다.
            if len(first.sites) == len(second.sites) == 1:
                equal = first.site == second.site
                observable += 1
                matches += int(equal)
                judgement = "일치" if equal else "불일치"
            else:
                held += 1
                judgement = "보류 (복수 제조소)"
            pairs.append({"보고 연월": str(month), "추첨 순서": i if selected else None,
                          "품목코드 A": first.ITEM_SEQ, "품목코드 B": second.ITEM_SEQ,
                          "제조소 A": first.site, "제조소 B": second.site, "제조소": judgement})
        status = "계산 가능" if observable else ("제조소 확인 2품목 미만" if len(chunk) else "보고 없음")
        if held:
            status = ("계산 가능" if observable else "비교 가능 쌍 없음") + f" (복수 제조소 {held}쌍 보류)"
        monthly.append({"보고 연월": str(month), "추첨 순서": i if selected else None,
                        "보고 건수": len(chunk), "고유 품목": len(items), "제조소 확인 품목": len(known),
                        "모든 품목쌍": possible, "제조소 확인 쌍": observable, "제조소 일치 쌍": matches,
                        "월별 일치율": matches / observable if observable else None, "계산 상태": status})
        if not selected:
            continue
        # 독립 보충 실험에서는 같은 추첨 달의 첫날부터 30일을 세므로 달력월과 경계가 다르다.
        start = month.start_time
        end = start + pd.Timedelta(days=29)
        period = reports.loc[reports.date.between(start, end)]
        products = period.drop_duplicates("ITEM_SEQ")
        counts = Counter(site for sites in products.sites for site in sites)
        shared = {site for site, n in counts.items() if n > 1}
        windows.append({"구간": i, "시작일": start.date(), "종료일": end.date(), "보고 건수": len(period),
                        "전체 품목": len(products), "제조소 확인 품목": int(products.sites.map(bool).sum()),
                        "관측 제조소": len(counts), "공유 제조소": len(shared), "제조소 공유 품목": sum(bool(sites & shared) for sites in products.sites),
                        "제조소 공유 관측률": len(shared) / len(counts) if counts else None})
    output.mkdir(exist_ok=True, parents=True)
    data = pd.DataFrame(monthly)
    window_data = pd.DataFrame(windows)
    pair_columns = ["보고 연월", "추첨 순서", "품목코드 A", "품목코드 B", "제조소 A", "제조소 B", "제조소"]
    pd.DataFrame(pairs, columns=pair_columns).sort_values("보고 연월").to_csv(
        output / "observed_pairs.csv", index=False, encoding="utf-8-sig")
    save_summary(data, window_data, output)


def save_summary(data, window_data, output=OUTPUT):
    output.mkdir(exist_ok=True, parents=True)
    data.to_csv(output / "calendar_months.csv", index=False, encoding="utf-8-sig")
    window_data.to_csv(output / "rolling_30_days.csv", index=False, encoding="utf-8-sig")
    sample = data.loc[data["추첨 순서"].notna()]
    # 단일 제조소를 비교할 수 있는 달과 공유를 관측할 수 있는 30일 구간별로 평균을 낸다.
    monthly_rates = sample["월별 일치율"].dropna()
    window_rates = window_data["제조소 공유 관측률"].dropna()
    summary = {"seed": SEED, "eligible_reporting_months": int((data["보고 건수"] > 0).sum()),
               "sampled_months": len(sample), "sampled_reports": int(sample["보고 건수"].sum()),
               "calendar_evaluable_months": len(monthly_rates),
               "calendar_same_site_pairs": int(sample["제조소 일치 쌍"].sum()),
               "calendar_known_pairs": int(sample["제조소 확인 쌍"].sum()),
               "calendar_possible_pairs": int(sample["모든 품목쌍"].sum()),
               "calendar_mean_monthly_pair_agreement": float(monthly_rates.mean()) if len(monthly_rates) else None,
               "days30_evaluable_windows": len(window_rates),
               "days30_mean_shared_site_fraction": float(window_rates.mean()) if len(window_rates) else None}
    (output / "summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
