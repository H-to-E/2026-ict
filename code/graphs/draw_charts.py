"""논문·발표의 원래 그래프를 실제 슬라이드 배치에서 12–13pt로 그린다.

전처리와 분석을 마친 뒤 python code/graphs/draw_charts.py 실행.
기반 코드: 논문 그림 make_figures.py, graphs_추가피드백.ipynb의 draw_selection,
graphs_HHI.ipynb의 concentration_line·scenario_chart.
"""

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.ticker import StrMethodFormatter

from plot_style import CONCENTRATION, OUT, korean_font, removal_rows, scatter_limits

DPI = 600
TICK = 12
AXIS = 13
TEAL, RUST, GREY = "#215665", "#AD552A", "#849498"
GRID, INK, LINE = "#DDE4E3", "#203236", "#637277"
OBSERVED = "observed_hhi"
DISTINCT = "each_missing_product_new_distinct_site_hhi"
LARGEST = "all_missing_products_largest_observed_site_hhi"
# EMU 12,700 = 실제 배치의 1 pt. 원래 PPTX의 그림 프레임에서 가져온 값.
FRAMES = {
    "s04_scatter": (4, "image2.png", (6123960,1676520,5334480,3904920), (2015,1475)),
    "s05_selection": (5, "image3.png", (6660720,1873080,4799520,1819080), (4464,1692)),
    "s05_hhi": (5, "image4.png", (5103360,3990960,6356880,2314080), (5040,1835)),
    "s06_scenarios": (6, "image5.png", (1125360,1685880,9941040,3619080), (5040,1835)),
    "s07_removal": (7, "image6.png", (5587920,1790640,5596920,4219200), (2015,1519)),
}


def setup():
    family = korean_font()
    plt.rcParams.update({
        "font.family": family, "font.size": TICK, "axes.labelsize": AXIS,
        "xtick.labelsize": TICK, "ytick.labelsize": TICK,
        "legend.fontsize": AXIS, "axes.unicode_minus": False,
        "axes.axisbelow": True, "axes.spines.top": False, "axes.spines.right": False,
        "axes.edgecolor": LINE, "axes.linewidth": .8, "axes.labelcolor": INK,
        "xtick.color": INK, "ytick.color": INK, "text.color": INK,
        "xtick.major.size": 3, "ytick.major.size": 3,
    })
    OUT.mkdir(exist_ok=True)


def canvas(key, left, right, bottom, top):
    """고정된 그림 프레임에서 축 바깥 여백을 포인트 단위로 정한다."""
    _, _, frame, _ = FRAMES[key]
    w, h = frame[2] / 12700, frame[3] / 12700
    fig, ax = plt.subplots(figsize=(w/72, h/72), dpi=144)
    fig.subplots_adjust(left=left/w, right=1-right/w, bottom=bottom/h, top=1-top/h)
    return fig, ax


def save(fig, key):
    # bbox_inches='tight'는 인쇄 크기를 바꾸므로 사용하지 않는다.
    files = {"s04_scatter": "slide04_scatter", "s05_selection": "slide05_cohort",
             "s05_hhi": "slide05_hhi_distribution", "s06_scenarios": "slide06_hhi_sensitivity",
             "s07_removal": "slide07_removal"}
    fig.savefig(OUT / f"{files[key]}.png", dpi=DPI, facecolor="white")
    plt.close(fig)


def scatter():
    groups = pd.read_csv(CONCENTRATION / "ingredient_groups.csv")
    counts = groups.groupby(["holders", "site_labels"]).size().rename("n").reset_index()
    fig, ax = canvas("s04_scatter", 51, 9, 44, 46)
    for lo, hi, area, label in [(1,1,18,"1"), (2,9,50,"2–9"), (10,np.inf,117,"10 이상")]:
        part = counts[counts.n.between(lo, hi)]
        focus = (part.holders >= 5) & (part.site_labels == 1)
        ax.scatter(part.holders, part.site_labels, s=area, c=np.where(focus,RUST,TEAL),
                   alpha=.8, edgecolors="white", linewidths=.3, label=label)
    ax.set_xscale("log", base=2)
    ax.set_yscale("log", base=2)
    x_max, y_max, xticks, yticks = scatter_limits(groups)
    diagonal = [1, min(xticks[-1], yticks[-1])]
    ax.plot(diagonal, diagonal, ls="--", lw=.85, color=GREY, zorder=0)
    ax.set(xlim=(.80,x_max), ylim=(.72,y_max), xlabel="허가업체 수(곳)", ylabel="등록 제조소 수(곳)")
    ax.set_xticks(xticks, map(str,xticks))
    ax.set_yticks(yticks, map(str,yticks))
    ax.minorticks_off()
    ax.grid(color=GRID, linewidth=.65)
    ax.legend(title="같은 좌표의 성분군 수", title_fontsize=AXIS, loc="lower center",
              bbox_to_anchor=(.52,1.012), ncol=3, frameon=False, borderaxespad=0,
              handlelength=.9, handletextpad=.24, columnspacing=1.1, borderpad=0,
              labelspacing=.18)
    save(fig, "s04_scatter")


def selection():
    stages = pd.read_csv(CONCENTRATION / "table1_selection.csv")
    counts = stages["남은 품목"]
    fig, ax = canvas("s05_selection", 88, 9, 39, 4)
    bars = ax.barh(stages["선정 단계"], counts, height=.53, color=[GREY,GREY,TEAL])
    ax.invert_yaxis()
    ax.bar_label(bars, labels=[f"{v:,}" for v in counts], padding=4, fontsize=TICK)
    ax.set_xlim(0, counts.max()*1.22)
    ax.set_xticks([0,10000,20000,30000])
    ax.xaxis.set_major_formatter(StrMethodFormatter("{x:,.0f}"))
    ax.spines["left"].set_visible(False)
    ax.tick_params(length=0, pad=3)
    ax.set_xlabel("남은 품목 수(개)", labelpad=1.5)
    ax.grid(axis="x", color=GRID, linewidth=.65)
    save(fig, "s05_selection")


def observed_hhi(groups):
    ordered = groups[OBSERVED].sort_values().to_numpy()
    ranks = np.arange(1, len(ordered)+1)
    median = np.median(ordered)
    median_rank = (len(ordered)+1)/2
    single = int(np.count_nonzero(ordered==1))
    n = len(ordered)
    fig, ax = canvas("s05_hhi", 63, 14, 42, 6)
    ax.step(ranks, ordered, where="post", color=TEAL, linewidth=1.8)
    ax.scatter(median_rank, median, s=30, color=RUST, zorder=3)
    ax.annotate(f"중앙값 {median:.4f}", (median_rank,median),
                xytext=(-15,14), textcoords="offset points", ha="right",
                color=RUST, fontsize=TICK, arrowprops={"arrowstyle":"-", "color":RUST, "lw":.75})
    center_rank = (n-single+1+n)/2
    ax.annotate(f"HHI = 1\n{single}개 규격군 ({single/n:.1%})", (center_rank,1),
                xytext=(0,-14), textcoords="offset points", ha="center", va="top",
                fontsize=TICK, color=TEAL, linespacing=1.0,
                arrowprops={"arrowstyle":"-", "color":TEAL, "lw":.75})
    ax.set(xlim=(1,n), ylim=(0,1.075), xlabel="규격군 순위 (HHI가 낮은 순)", ylabel="제조소 집중도 (HHI)")
    ax.set_xticks(sorted({1,*range(50,n-14,50),n}))
    ax.set_yticks([0,.25,.5,.75,1], ["0","0.25","0.50","0.75","1.00"])
    ax.tick_params(pad=2.5)
    ax.xaxis.labelpad = 2
    ax.grid(axis="y", color=GRID, linewidth=.65)
    save(fig, "s05_hhi")


def scenario_hhi(groups):
    medians = groups[[OBSERVED,DISTINCT,LARGEST]].median()
    labels = ["제조소 기재 품목만", "미기재 품목마다 새 제조소 배정", "미기재 품목을 최다 등록 제조소에 배정"]
    fig, ax = canvas("s06_scenarios", 216, 17, 44, 10)
    bars = ax.barh(labels, medians, color=[TEAL,GREY,RUST], height=.50)
    ax.invert_yaxis()
    ax.bar_label(bars, fmt="%.4f", padding=5, fontsize=TICK)
    ax.set(xlim=(0,1), xlabel="규격군별 HHI 중앙값")
    ax.set_xticks([0,.25,.5,.75,1], ["0","0.25","0.50","0.75","1.00"])
    ax.tick_params(axis="y", length=0, pad=6, labelsize=TICK)
    ax.margins(y=.17)
    ax.grid(axis="x", color=GRID, linewidth=.65)
    save(fig, "s06_scenarios")


def removal():
    d = removal_rows()
    fig, ax = canvas("s07_removal", 63, 12, 48, 39)
    x = np.arange(len(d))
    for offset, color, values, label, fmt in [
            (-.18,TEAL,d.targeted,"연결 품목 수 상위",".0f"),
            (.18,GREY,d.random_mean,"무작위 평균",".1f")]:
        bars = ax.bar(x+offset, values, width=.33, color=color, label=label)
        ax.bar_label(bars, labels=[format(v,fmt) for v in values], padding=3, fontsize=TICK)
    ax.set_xticks(x, d.k.astype(str))
    ax.set_xlabel("제거한 등록 제조소 수(곳)")
    ax.set_ylabel("모든 연결을 잃은 품목 수(개)")
    upper = max(950, d[["targeted", "random_mean"]].max().max() * 1.15)
    ax.set_yticks(np.arange(0, upper, 200))
    ax.set_ylim(0, upper)
    ax.grid(axis="y", color=GRID, linewidth=.65)
    ax.legend(loc="lower center", bbox_to_anchor=(.50,1.03), ncol=2, frameon=False,
              handlelength=1.05, columnspacing=1.15, handletextpad=.48, borderaxespad=0)
    save(fig, "s07_removal")


def main():
    setup()
    groups = pd.read_csv(CONCENTRATION / "oral_solid_refined_missing_product_scenarios.csv")
    scatter()
    selection()
    observed_hhi(groups)
    scenario_hhi(groups)
    removal()


if __name__ == "__main__":
    main()
