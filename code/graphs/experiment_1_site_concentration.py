"""실험 1. 제조소집중도 분석 결과에서 논문과 발표에 사용한 그래프를 그린다."""
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.ticker import StrMethodFormatter

from plot_style import (OUT, RESULTS, configure_paper, finish, korean_font, save_chart,
                    AMBER, GRAY, GRID, NAVY, RUST, TEAL, GREY, TICK, AXIS_SIZE, structure_style, structure_canvas)


def scatter_limits(groups):
    x_max = max(126, groups.holders.max() * 1.08)
    y_max = max(36, groups.site_labels.max() * 1.08)
    xticks = 2 ** np.arange(int(np.log2(x_max)) + 1)
    yticks = 2 ** np.arange(int(np.log2(y_max)) + 1)
    return x_max, y_max, xticks, yticks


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
    x_max, y_max, xticks, yticks = scatter_limits(groups)
    diagonal = [1, min(xticks[-1], yticks[-1])]
    ax.plot(diagonal, diagonal, ls="--", lw=.65, c=GRAY, zorder=0)
    ax.set_xlim(.80, x_max)
    ax.set_ylim(.72, y_max)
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


def slide_scatter(groups):
    counts = groups.groupby(["holders", "site_labels"]).size().rename("n").reset_index()
    fig, ax = structure_canvas("s04_scatter", 51, 9, 44, 46)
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
    ax.legend(title="같은 좌표의 성분군 수", title_fontsize=AXIS_SIZE, loc="lower center",
              bbox_to_anchor=(.52,1.012), ncol=3, frameon=False, borderaxespad=0,
              handlelength=.9, handletextpad=.24, columnspacing=1.1, borderpad=0,
              labelspacing=.18)
    save_chart(fig, OUT / "slide04_scatter.png")


def slide_selection(stages):
    counts = stages["남은 품목"]
    fig, ax = structure_canvas("s05_selection", 88, 9, 39, 4)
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
    save_chart(fig, OUT / "slide05_cohort.png")


def observed_hhi(groups):
    ordered = groups["observed_hhi"].sort_values().to_numpy()
    ranks = np.arange(1, len(ordered)+1)
    median = np.median(ordered)
    median_rank = (len(ordered)+1)/2
    single = int(np.count_nonzero(ordered==1))
    n = len(ordered)
    fig, ax = structure_canvas("s05_hhi", 63, 14, 42, 6)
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
    save_chart(fig, OUT / "slide05_hhi_distribution.png")


def scenario_hhi(groups):
    medians = groups[["observed_hhi", "each_missing_product_new_distinct_site_hhi",
                      "all_missing_products_largest_observed_site_hhi"]].median()
    labels = ["제조소 기재 품목만", "미기재 품목마다 새 제조소 배정", "미기재 품목을 최다 등록 제조소에 배정"]
    fig, ax = structure_canvas("s06_scenarios", 216, 17, 44, 10)
    bars = ax.barh(labels, medians, color=[TEAL,GREY,RUST], height=.50)
    ax.invert_yaxis()
    ax.bar_label(bars, fmt="%.4f", padding=5, fontsize=TICK)
    ax.set(xlim=(0,1), xlabel="규격군별 HHI 중앙값")
    ax.set_xticks([0,.25,.5,.75,1], ["0","0.25","0.50","0.75","1.00"])
    ax.tick_params(axis="y", length=0, pad=6, labelsize=TICK)
    ax.margins(y=.17)
    ax.grid(axis="x", color=GRID, linewidth=.65)
    save_chart(fig, OUT / "slide06_hhi_sensitivity.png")


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    source = RESULTS / "01_site_concentration"
    groups = pd.read_csv(source / "ingredient_groups.csv")
    with plt.rc_context():
        configure_paper(korean_font())
        holders_sites(groups)
    with plt.rc_context():
        structure_style()
        slide_scatter(groups)
        slide_selection(pd.read_csv(source / "table1_selection.csv"))
        hhi = pd.read_csv(source / "oral_solid_refined_missing_product_scenarios.csv")
        observed_hhi(hhi)
        scenario_hhi(hhi)


if __name__ == "__main__":
    main()
