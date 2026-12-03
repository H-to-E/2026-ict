"""표·그림을 다시 만든 결과를 논문·발표에 인쇄된 값의 정밀도로 대조한다."""
import csv
import json
import math
from pathlib import Path

import pandas as pd
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "data" / "results"


def table(path):
    return pd.read_csv(RESULTS / path, encoding="utf-8-sig")


def record(path):
    return json.loads((RESULTS / path).read_text(encoding="utf-8"))


def check_structure(check):
    flow = table("01_site_concentration/cohorts.csv").set_index("stage")
    expected = {"finished": 42711, "base": 31205, "site_observed": 13391,
                "active_code_observed": 12897, "ingredient_groups": 1149, "oral_eligible": 4102,
                "oral_observed": 2145, "oral_groups": 285, "oral_sites": 128}
    for stage, count in expected.items():
        check("2.1 모집단", stage, flow.at[stage, "count"], count)
    selection = table("01_site_concentration/table1_selection.csv").set_index("선정 단계")
    for step, remaining, excluded in [("규격 조건 충족", 4102, 27103), ("제조소 연결 확인", 2145, 1957)]:
        check("표 1", step + " 남은 품목", selection.at[step, "남은 품목"], remaining)
        check("표 1", step + " 단계별 제외", selection.at[step, "단계별 제외"], excluded)

    groups = table("01_site_concentration/ingredient_groups.csv")
    five = groups.loc[groups["holders"] >= 5]
    check("그림 1", "허가업체 다섯 곳 이상", len(five), 443)
    check("그림 1", "그중 제조소 한 곳", five["site_labels"].eq(1).sum(), 76)
    hhi = record("01_site_concentration/summary.json")
    check("2.1 HHI", "HHI가 1인 규격군 수", hhi["oral_hhi_equal_to_one"], 136)
    for key, expected in [("median_hhi_observed", .7025), ("median_hhi_distinct_site_scenario", .2800),
                          ("median_hhi_largest_site_scenario", .8347)]:
        check("2.1 HHI", key, hhi[key], expected, 4)

    summary = table("02_site_removal/removals.csv").set_index(["k", "metric"])
    trials = table("02_site_removal/random_removals.csv").groupby("k")
    for k, target, random_avg, all_groups, random_groups in [
            (1, 120, 16.8, 5, 1.0), (7, 513, 116.2, 18, 7.7), (13, 808, 216.7, 41, 14.5)]:
        check("그림 2", f"상위 {k}곳 제거 품목 전부상실 수", summary.at[(k, "products_full"), "targeted"], target)
        check("그림 2", f"무작위 {k}곳 제거 시행 수", trials.size()[k], 1000)
        check("그림 2", f"무작위 {k}곳 제거 전부상실 품목 평균", trials["products_full"].mean()[k], random_avg, 1)
        check("발표 7쪽", f"상위 {k}곳 제거 규격군 전부상실 수", summary.at[(k, "groups_full"), "targeted"], all_groups)
        check("발표 7쪽", f"무작위 {k}곳 제거 전부상실 규격군 평균", trials["groups_full"].mean()[k], random_groups, 1)


def check_reports(check):
    fractions = table("03_report_groups/figure3.csv").set_index(["metric", "cohort"])
    counts = [("single_holder", (252, 333), (2212, 3879)),
              ("observed_sharing", (10, 81), (868, 1667)),
              ("site_reported", (33, 213), (9643, 17759))]
    for metric, linked, unlinked in counts:
        for label, (numerator, denominator) in [("연결", linked), ("미연결", unlinked)]:
            check("그림 3", f"{metric} {label} 분자", fractions.at[(metric, label), "numerator"], numerator)
            check("그림 3", f"{metric} {label} 분모", fractions.at[(metric, label), "denominator"], denominator)

    groups = record("04_max_loss/group_summary.json")["기본"]
    expected = {"eligible_products": 19057, "groups": 841, "shared": 812, "unshared": 29,
                "shared_lose_two": 809, "shared_median": 4, "shared_min": 1, "shared_max": 35,
                "linked": 12, "unlinked": 829}
    for key, value in expected.items():
        check("2.4", key, groups[key], value)
    contrasts = table("04_max_loss/linked_contrasts.csv")
    structural = contrasts.loc[(contrasts["mode"] == "기본") & (contrasts["comparison"] == "structure")
                               & (contrasts["metric"] == "loss")].iloc[0]
    check("2.4", "공유 관측군 평균 최대 상실률(%)", structural["ref"] * 100, 89.8, 1)
    check("2.4", "공유 미관측군 평균 최대 상실률(%)", structural["focal"] * 100, 45.7, 1)
    matched = table("04_max_loss/table2.csv").set_index("condition")
    for mode, controls, unlinked_rate in [("동일 구간", 231, 88.5), ("정확히 일치", 93, 92.6)]:
        check("표 2", mode + " 연결군 수", matched.at[mode, "linked_groups"], 11)
        check("표 2", mode + " 미연결군 수", matched.at[mode, "unlinked_groups"], controls)
        check("표 2", mode + " 연결군 최대 상실률(%)", 100 * matched.at[mode, "linked_rate"], 95.5, 1)
        check("표 2", mode + " 미연결군 최대 상실률(%)", 100 * matched.at[mode, "unlinked_rate"], unlinked_rate, 1)
    check("2.4", "동일 구간 p값", matched.at["동일 구간", "permutation_p"], .234, 3)
    check("2.4", "정확히 일치 조건 p>0.05", int(matched.at["정확히 일치", "permutation_p"] > .05), 1)


def check_calendar(check):
    calendar = record("05_shortage_dates/summary.json")
    check("2.5", "공급부족 자료 보고 행", sum(calendar["report_flow"].values()), 775)
    check("2.5", "보고일·예상일 조건 충족 보고 행", calendar["report_flow"]["qualifying_report_rows"], 391)
    check("2.5", "기간 내 고유 품목", calendar["report_metadata"]["unique_items"], 253)
    comp = table("05_shortage_dates/comparison.csv").set_index("scenario").loc["primary_30"]
    for field, expected in [("used_windows", 43), ("scored_items", 226), ("compared_sites", 69),
                            ("repeats", 100), ("null_at_least_observed", 1)]:
        check("2.5", field, comp[field], expected)
    for field, expected in [("observed", .8018), ("null_mean", .7680), ("p_one_sided", .0198)]:
        check("2.5", field, comp[field], expected, 4)
    metrics = table("05_shortage_dates/feature_means.csv").set_index(["scenario", "feature"])
    for feature, scale, decimals, expected in [("holder_spread", 1, 3, [.838, .878, .600]),
                                                ("ingredient_repeat", 100, 2, [4.25, 1.71, 41.96])]:
        for key, value in zip(["report_window_mean", "shuffled_window_mean", "size_matched_factory_mean"], expected):
            check("그림 4", f"{feature} {key}", metrics.at[("primary_30", feature), key] * scale, value, decimals)


def main():
    rows = []

    def check(section, item, actual, expected, decimals=None):
        # 도표가 반올림해 표시한 값은 마지막 기재 자릿수의 절반까지 허용한다.
        tolerance = 0 if decimals is None else 0.5 * 10 ** (-decimals) + 1e-12
        passed = math.isclose(float(actual), expected, rel_tol=0, abs_tol=tolerance)
        rows.append({"논문·발표": section, "항목": item, "기준값": expected, "계산값": actual,
                     "판정": "일치" if passed else "불일치"})

    check_structure(check)
    check_reports(check)
    check_calendar(check)
    figures = {"fig01": 720, "fig02": 720, "fig03": 720, "fig04": 720,
               "slide04_scatter": 600, "slide05_cohort": 600, "slide05_hhi_distribution": 600,
               "slide06_hhi_sensitivity": 600, "slide07_removal": 600, "slide08_report_groups": 600,
               "slide12_holders": 600, "slide12_ingredients": 600, "slide13_similarity": 600}
    for name, expected_dpi in figures.items():
        # 원고에서 읽은 기준값은 위에서 대조하고, 저장한 그림 파일의 무결성과 해상도도 확인한다.
        path = ROOT / "visualization" / (name + ".png")
        with Image.open(path) as image:
            dpi = min(image.info.get("dpi", (0, 0)))
            image.verify()
        check("그림 파일", f"{name} (DPI)", round(dpi), expected_dpi)

    with (RESULTS / "verification.csv").open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    failed = [row["항목"] for row in rows if row["판정"] == "불일치"]
    if failed:
        raise SystemExit("불일치 항목: " + ", ".join(failed))
    print(f"검증 통과 {len(rows)}개. data/results/verification.csv")


if __name__ == "__main__":
    main()
