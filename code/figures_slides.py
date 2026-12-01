"""최종 발표 5·6·12·13쪽의 그래프를 같은 분석 결과에서 그린다."""

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.ticker import StrMethodFormatter


TEAL = "#215665"
GREY = "#849498"
RUST = "#AD552A"
GRID = "#DDE4E3"
AXIS = "#637277"
INK = "#203236"


def save_chart(fig, file):
    fig.savefig(file, dpi=720, facecolor="white")
    plt.close(fig)


def concentration_line(hhi, file):
    # 규격군별 HHI를 정렬해 중앙값 및 한 제조소에 집중된 군의 비율을 표시한다.
    ordered = hhi.sort_values().to_numpy()
    ranks = np.arange(1, len(ordered) + 1)
    median_hhi = np.median(ordered)
    median_rank = (len(ordered) + 1) / 2
    single = int(np.count_nonzero(ordered == 1))
    n = len(ordered)

    fig, ax = plt.subplots(figsize=(7.0, 2.55))
    fig.subplots_adjust(left=0.13, right=0.973, bottom=0.242, top=0.94)
    ax.step(ranks, ordered, where="post", color=TEAL, linewidth=2.0)
    ax.scatter(median_rank, median_hhi, s=29, color=RUST, zorder=3)
    ax.annotate(f"중앙값 {median_hhi:.4f}", xy=(median_rank, median_hhi),
                xytext=(-15, 16), textcoords="offset points", ha="right",
                color=RUST, fontsize=10, arrowprops=dict(arrowstyle="-", color=RUST, lw=0.8))
    if single:
        center_rank = (n - single + 1 + n) / 2
        ax.annotate(f"HHI = 1\n{single}개 규격군 ({single / n:.1%})",
                    xy=(center_rank, 1), xytext=(0, -16), textcoords="offset points",
                    ha="center", va="top", fontsize=9.8, color=TEAL,
                    arrowprops=dict(arrowstyle="-", color=TEAL, lw=0.7))
    ax.set(xlim=(1, n), ylim=(0, 1.075), xlabel="규격군 순위 (HHI가 낮은 순)",
           ylabel="제조소 집중도 (HHI)")
    ax.set_xticks(sorted({1, *range(50, n - 14, 50), n}))
    ax.set_yticks([0, 0.25, 0.50, 0.75, 1], ["0", "0.25", "0.50", "0.75", "1.00"])
    ax.grid(axis="y", color=GRID, linewidth=0.65)
    save_chart(fig, file)


def scenario_chart(groups, file):
    # 미기재 품목의 제조소를 두 방식으로 배정한 뒤 같은 규격군들에서 중앙값을 비교한다.
    columns = ["observed_hhi", "each_missing_product_new_distinct_site_hhi",
               "all_missing_products_largest_observed_site_hhi"]
    medians = groups[columns].median()
    labels = ["제조소 기재 품목만", "미기재 품목마다 새 제조소 배정", "미기재 품목을 최다 등록 제조소에 배정"]

    fig, ax = plt.subplots(figsize=(7.0, 2.55), layout="constrained")
    bars = ax.barh(labels, medians, color=[TEAL, GREY, RUST], height=0.50)
    ax.invert_yaxis()
    ax.bar_label(bars, fmt="%.4f", padding=4, fontsize=10.5, color=INK)
    ax.set(xlim=(0, 1.0), xlabel="규격군별 HHI 중앙값")
    ax.set_xticks([0, 0.25, 0.50, 0.75, 1], ["0", "0.25", "0.50", "0.75", "1.00"])
    ax.tick_params(axis="y", length=0, pad=6)
    ax.margins(y=0.17)
    ax.grid(axis="x", color=GRID, linewidth=0.65)
    save_chart(fig, file)


def set_style(font):
    plt.rcParams.update({
        "font.family": "sans-serif",
        "font.sans-serif": ["Noto Sans CJK KR", "Malgun Gothic", "Apple SD Gothic Neo",
                            "NanumGothic", "Noto Sans CJK JP", font, "DejaVu Sans"],
        "font.size": 10, "axes.unicode_minus": False, "axes.axisbelow": True,
        "axes.spines.top": False, "axes.spines.right": False,
        "axes.edgecolor": AXIS, "axes.linewidth": 0.7, "axes.labelcolor": INK,
        "xtick.color": INK, "ytick.color": INK, "text.color": INK,
        "xtick.major.size": 3, "ytick.major.size": 3,
    })


def histogram(reassigned, observed, file):
    # 막대에는 날짜를 섞은 100회 결과만 넣고 실제 관측값을 독립된 선으로 표시한다.
    mean = reassigned.mean()
    width = 0.005
    lo = np.floor(min(reassigned.min(), observed) / width) * width
    hi = np.ceil(max(reassigned.max(), observed) / width) * width
    bins = np.linspace(lo, hi, round((hi-lo) / width) + 1)
    fig, ax = plt.subplots(figsize=(7, 2.90))
    fig.subplots_adjust(left=0.115, right=0.965, bottom=0.235, top=0.865)
    counts, _, _ = ax.hist(reassigned, bins=bins, color="#849498", edgecolor="white", linewidth=0.75)
    ax.set_ylim(0, np.ceil((max(counts)+1)/5)*5)
    ax.axvline(mean, color="#215665", ls="--", lw=1.6)
    ax.axvline(observed, color="#AD552A", lw=1.9)
    trans = ax.get_xaxis_transform()
    ax.text(mean, 1.015, f"재배치 평균 {mean:.4f}", transform=trans,
            ha="center", va="bottom", fontsize=10.8, color="#215665")
    ax.text(observed, 1.015, f"실제 예상일 {observed:.4f}", transform=trans,
            ha="center", va="bottom", fontsize=10.8, color="#AD552A")
    ax.set(xlim=(lo-width*0.5, hi+width), xlabel="제조소 제거군과의 구성 유사도",
           ylabel="날짜 재배치 횟수")
    ax.set_yticks(np.arange(0, ax.get_ylim()[1]+1, 5))
    ax.grid(axis="y", color="#DDE4E3", lw=0.65)
    save_chart(fig, file)


def selection(stages, file):
    # 논문 표 1의 남은 품목 수를 선정 순서대로 표시한다.
    counts = stages.set_index("stage").loc[["base", "oral_eligible", "oral_observed"], "count"]
    fig, ax = plt.subplots(figsize=(6.2, 2.35), layout="constrained")
    bars = ax.barh(["기본 분석 대상", "규격 조건 충족", "제조소 연결 확인"], counts, height=0.53,
                   color=["#849498", "#849498", "#215665"])
    ax.invert_yaxis()
    ax.bar_label(bars, labels=[f"{n:,}" for n in counts], padding=5)
    ax.set_xlim(0, counts.max() * 1.20)
    ax.set_xticks([0, 10000, 20000, 30000])
    ax.xaxis.set_major_formatter(StrMethodFormatter("{x:,.0f}"))
    ax.tick_params(length=0)
    ax.set_xlabel("남은 품목 수(개)")
    ax.grid(axis="x", color="#DDE4E3", linewidth=0.6)
    save_chart(fig, file)


def pattern_panels(means, folder):
    # 발표 화면에서 두 지표의 이름과 단위를 구별할 수 있도록 각각 저장한다.
    panels = [
        ("holder_spread", "업체 다양성", 1, 1.1, [0, .5, 1], ".3f", "slide12_holders.png"),
        ("ingredient_repeat", "동일 성분 품목 쌍의 비율(%)", 100, 50,
         [0, 10, 20, 30, 40, 50], ".2f", "slide12_ingredients.png"),
    ]
    labels = ["날짜 재배치", "실제 부족 예상일", "제조소 제거"]
    for feature, title, factor, upper, ticks, fmt, filename in panels:
        values = means.loc[feature] * factor
        fig, ax = plt.subplots(figsize=(4.7, 2.65))
        fig.subplots_adjust(left=.11, right=.98, bottom=.17, top=.88)
        bars = ax.bar(labels, values, color=[GREY, RUST, TEAL], width=.51)
        ax.set_title(title, loc="left", fontsize=12, pad=4)
        ax.set_ylim(0, upper)
        ax.set_yticks(ticks)
        ax.tick_params(length=0, pad=4)
        ax.grid(axis="y", color=GRID, linewidth=.65)
        ax.bar_label(bars, labels=[format(v, fmt) for v in values], padding=3, fontsize=11)
        save_chart(fig, folder / filename)


def draw_all(structure, calendar, folder, means, font):
    set_style(font)
    hhi = pd.read_csv(structure / "oral_solid_refined_missing_product_scenarios.csv")
    concentration_line(hhi["observed_hhi"], folder / "slide05_hhi_distribution.png")
    scenario_chart(hhi, folder / "slide06_hhi_sensitivity.png")

    draws = pd.read_csv(calendar / "permutations.csv")
    trials = draws.loc[draws["scenario"] == "primary_30", "similarity"].to_numpy()
    comparison = pd.read_csv(calendar / "comparison.csv").set_index("scenario")
    observed = comparison.at["primary_30", "observed"]
    histogram(trials, observed, folder / "slide13_similarity.png")

    # 선정 단계 그래프는 발표 원본과 같은 축 너비·글꼴 설정으로 그린다.
    with plt.rc_context():
        plt.rcdefaults()
        plt.rcParams.update({
            "font.family": "sans-serif", "font.size": 11,
            "font.sans-serif": ["Malgun Gothic", "Apple SD Gothic Neo", "NanumGothic",
                                "Noto Sans CJK KR", "Noto Sans CJK JP", font, "DejaVu Sans"],
            "axes.unicode_minus": False, "axes.axisbelow": True,
            "axes.spines.top": False, "axes.spines.right": False, "axes.spines.left": False,
            "axes.edgecolor": AXIS, "axes.labelcolor": INK, "text.color": INK,
            "xtick.color": INK, "ytick.color": INK,
        })
        selection(pd.read_csv(structure / "cohorts.csv"), folder / "slide05_cohort.png")
    plt.rcParams.update({"axes.spines.left": False, "font.size": 11})
    pattern_panels(means, folder)
