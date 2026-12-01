"""논문 이전 보충 실험. 보고일 기준 달력월과 월초 30일 구간의 제조소 공유를 재계산한다."""
import argparse
import itertools
import json
import math
import random
from collections import Counter
from pathlib import Path

import pandas as pd


ROOT = Path(__file__).resolve().parents[2]
OUTPUT = ROOT / "데이터/결과/06_월별제조소"
SEED = 20261118


def raw_analysis():
    output = ROOT / "데이터/비공개결과/월별제조소"
    reports = pd.read_csv(ROOT / "데이터/개별원자료/공급보고/shortage_reports.csv", dtype=str, keep_default_na=False)
    registry = pd.read_csv(ROOT / "데이터/비공개결과/허가/products.csv", dtype=str, keep_default_na=False,
                           usecols=["item_seq", "bundle_site_labels"])
    # 당시 '775건 품목 매칭' 시트의 제조소 표기는 같은 품목기준코드의 등록 제조소와 일치한다.
    reports = reports.merge(registry, how="left", left_on="ITEM_SEQ", right_on="item_seq", validate="many_to_one")
    reports["site"] = reports["bundle_site_labels"].fillna("")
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
        if known.site.str.contains(" \\| ", regex=True).any():
            raise ValueError("월별 원 연구에서는 관측 품목마다 등록 제조소가 한 곳이다.")
        possible = math.comb(len(items), 2)
        observable = math.comb(len(known), 2)
        matches = 0
        for first, second in itertools.combinations(known.itertuples(index=False), 2):
            equal = first.site == second.site
            matches += int(equal)
            pairs.append({"보고 연월": str(month), "추첨 순서": i if selected else None,
                          "품목코드 A": first.ITEM_SEQ, "품목코드 B": second.ITEM_SEQ,
                          "제조소 A": first.site, "제조소 B": second.site, "제조소": "일치" if equal else "불일치"})
        monthly.append({"보고 연월": str(month), "추첨 순서": i if selected else None,
                        "보고 건수": len(chunk), "고유 품목": len(items), "제조소 확인 품목": len(known),
                        "모든 품목쌍": possible, "제조소 확인 쌍": observable, "제조소 일치 쌍": matches,
                        "월별 일치율": matches / observable if observable else None,
                        "계산 상태": "계산 가능" if observable else ("제조소 확인 2품목 미만" if len(chunk) else "보고 없음")})
        if not selected:
            continue
        # 독립 보충 실험에서는 같은 추첨 달의 첫날부터 30일을 세므로 달력월과 경계가 다르다.
        start = month.start_time
        end = start + pd.Timedelta(days=29)
        period = reports.loc[reports.date.between(start, end)]
        products = period.drop_duplicates("ITEM_SEQ")
        counts = Counter(products.loc[products.site != "", "site"])
        shared = [n for n in counts.values() if n > 1]
        windows.append({"구간": i, "시작일": start.date(), "종료일": end.date(), "보고 건수": len(period),
                        "전체 품목": len(products), "제조소 확인 품목": sum(counts.values()),
                        "관측 제조소": len(counts), "공유 제조소": len(shared), "제조소 공유 품목": sum(shared),
                        "제조소 공유 관측률": len(shared) / len(counts) if counts else None})
    output.mkdir(exist_ok=True, parents=True)
    data = pd.DataFrame(monthly)
    window_data = pd.DataFrame(windows)
    pd.DataFrame(pairs).sort_values("보고 연월").to_csv(output / "observed_pairs.csv", index=False, encoding="utf-8-sig")
    save_summary(data, window_data, output)


def save_summary(data, window_data, output=OUTPUT):
    output.mkdir(exist_ok=True, parents=True)
    data.to_csv(output / "calendar_months.csv", index=False, encoding="utf-8-sig")
    window_data.to_csv(output / "rolling_30_days.csv", index=False, encoding="utf-8-sig")
    sample = data.loc[data["추첨 순서"].notna()]
    # 불명확한 달을 0으로 처리하지 않는다. 각 비율을 계산할 수 있는 구간만 평균에 포함한다.
    summary = {"seed": SEED, "eligible_reporting_months": int((data["보고 건수"] > 0).sum()),
               "sampled_months": len(sample), "sampled_reports": int(sample["보고 건수"].sum()),
               "calendar_evaluable_months": int(sample["월별 일치율"].count()),
               "calendar_same_site_pairs": int(sample["제조소 일치 쌍"].sum()),
               "calendar_known_pairs": int(sample["제조소 확인 쌍"].sum()),
               "calendar_possible_pairs": int(sample["모든 품목쌍"].sum()),
               "calendar_mean_monthly_pair_agreement": float(sample["월별 일치율"].mean()),
               "days30_evaluable_windows": int(window_data["제조소 공유 관측률"].count()),
               "days30_mean_shared_site_fraction": float(window_data["제조소 공유 관측률"].mean())}
    (output / "summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")


def main():
    counts = pd.read_csv(ROOT / "데이터/입력/month_counts.csv")
    calendar = counts.loc[counts.window == "calendar"].set_index("month").sort_index()
    windows = counts.loc[counts.window == "30_days"].set_index("month")
    eligible = list(calendar.index[calendar.reports > 0])
    sample = random.Random(SEED).sample(eligible, 40)
    months = sample + [m for m in calendar.index if m not in sample]
    monthly, rolling = [], []
    for i, month in enumerate(months, 1):
        r = calendar.loc[month]
        known_pairs = math.comb(r.known, 2)
        monthly.append({"보고 연월": month, "추첨 순서": i if i <= len(sample) else None,
                        "보고 건수": r.reports, "고유 품목": r.products, "제조소 확인 품목": r.known,
                        "모든 품목쌍": math.comb(r.products, 2), "제조소 확인 쌍": known_pairs,
                        "제조소 일치 쌍": r.matching_pairs,
                        "월별 일치율": r.matching_pairs / known_pairs if known_pairs else None,
                        "계산 상태": "계산 가능" if known_pairs else ("제조소 확인 2품목 미만" if r.reports else "보고 없음")})
        if i <= len(sample):
            w = windows.loc[month]
            start = pd.Period(month, freq="M").start_time
            rolling.append({"구간": i, "시작일": start.date(), "종료일": (start + pd.Timedelta(days=29)).date(),
                            "보고 건수": w.reports, "전체 품목": w.products, "제조소 확인 품목": w.known,
                            "관측 제조소": w.known_sites, "공유 제조소": w.shared_sites,
                            "제조소 공유 품목": w.shared_products,
                            "제조소 공유 관측률": w.shared_sites / w.known_sites if w.known_sites else None})
    save_summary(pd.DataFrame(monthly), pd.DataFrame(rolling))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--raw", action="store_true", help="개별 보고에서 다시 집계")
    if parser.parse_args().raw:
        raw_analysis()
    else:
        main()
