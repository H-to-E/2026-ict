"""실험 1. 제조소집중도 분석 결과에서 논문과 발표에 사용한 그래프를 그린다."""
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.ticker import StrMethodFormatter

from 그림설정 import OUT, RESULTS, configure_paper, finish, korean_font, AMBER, GRAY, GRID, NAVY, TEAL, GREY, RUST, AXIS, INK, save_chart, set_style


def holders_sites(groups):
    # 같은 좌표에 해당하는 성분군 수를 세 구간으로 나누어 점 크기로 표시한다.
    counts = groups.groupby(["holders", "site_labels"]).size().rename("n").reset_index()
    fig, ax = plt.subplots(figsize=(2.80, 2.05))
    fig.subplots_adjust(left=.16, right=.97, top=.84, bottom=.22)
    bands = [(1, 1, 8, "1"), (2, 9, 22, "2–9"), (10, np.inf, 52, "10 이상")]
    for low, high, area, label in bands:
        part = counts[counts.n.between(low, high)]
        focus = (part.holders >= 5) & (part.site_labels == 1)
        ax.scatter(part.holders, part.site_labels, s=area, c=np.where(focus, AMBER, NAVY),
                   alpha=.8, edgecolors="white", linewidth=.2, label=label)
    ax.set_xscale("log", base=2)
    ax.set_yscale("log", base=2)
    ax.plot([1, 32], [1, 32], ls="--", lw=.65, c=GRAY, zorder=0)
    ax.set_xlim(.80, 126)
    ax.set_ylim(.72, 36)
    xticks = [1, 2, 4, 8, 16, 32, 64]
    yticks = [1, 2, 4, 8, 16, 32]
    ax.set_xticks(xticks, [str(x) for x in xticks])
    ax.set_yticks(yticks, [str(y) for y in yticks])
    ax.minorticks_off()
    ax.grid(color=GRID, lw=.45)
    ax.set_xlabel("허가업체 수(곳)")
    ax.set_ylabel("등록 제조소 수(곳)")
    ax.legend(title="같은 좌표의 성분군 수", title_fontsize=7.4, loc="lower center",
              bbox_to_anchor=(.53, .99), ncol=3, frameon=False, fontsize=7.2,
              handletextpad=.08, columnspacing=.8, borderpad=0)
    finish(fig, "fig01.png")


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


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    structure = RESULTS / "01_제조소집중도"
    font = korean_font()
    with plt.rc_context():
        configure_paper(font)
        holders_sites(pd.read_csv(structure / "ingredient_groups.csv"))
    with plt.rc_context():
        set_style(font)
        hhi = pd.read_csv(structure / "oral_solid_refined_missing_product_scenarios.csv")
        concentration_line(hhi["observed_hhi"], OUT / "slide05_hhi_distribution.png")
        scenario_chart(hhi, OUT / "slide06_hhi_sensitivity.png")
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
        selection(pd.read_csv(structure / "cohorts.csv"), OUT / "slide05_cohort.png")


if __name__ == "__main__":
    main()
