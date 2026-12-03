"""실험 3. 보고군구성 분석 결과에서 논문과 발표에 사용한 그래프를 그린다."""
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.lines import Line2D

from plot_style import (OUT, RESULTS, configure_paper, finish, korean_font, save_chart,
                    AMBER, GRID, NAVY, reporting_style, reporting_canvas, AXIS_SIZE, TICK)


def report_groups(data):
    # 각 지표의 분모를 유지한다. 마지막 행의 단위는 품목군이 아니라 개별 품목이다.
    rates = data.assign(percent=100 * data["numerator"] / data["denominator"])
    indicators = ["single_holder", "observed_sharing", "site_reported"]
    labels = ["단일 허가업체군", "제조소 공유군", "제조소 기재 품목"]
    fig, ax = plt.subplots(figsize=(2.80, 1.90))
    fig.subplots_adjust(left=.37, right=.93, top=.78, bottom=.23)
    for y, indicator in zip([2, 1, 0], indicators):
        part = rates.loc[rates["metric"] == indicator].set_index("cohort").percent
        linked, unlinked = part["연결"], part["미연결"]
        ax.plot([linked, unlinked], [y, y], lw=1.4, color="#A8B4B4", zorder=1)
        for x, color, marker in [(linked, NAVY, "o"), (unlinked, AMBER, "s")]:
            ax.plot(x, y, marker, c=color, ms=4.1, zorder=3)
            ax.text(x, y + .17, f"{x:.1f}", color=color,
                    ha="center", va="bottom", fontsize=7.6)
    ax.set_xlim(-2, 100)
    ax.set_ylim(-.29, 2.62)
    ax.set_xticks([0, 25, 50, 75, 100])
    ax.set_xlabel("해당 비율(%)")
    ax.set_yticks([2, 1, 0], labels, fontsize=7.7)
    ax.spines["left"].set_visible(False)
    ax.tick_params(axis="y", length=0)
    ax.grid(axis="x", color=GRID, lw=.5)
    legend = [
        Line2D([], [], color=NAVY, marker="o", linestyle="None", ms=5, label="보고 연결군"),
        Line2D([], [], color=AMBER, marker="s", linestyle="None", ms=5, label="미연결군"),
    ]
    fig.legend(handles=legend, loc="upper center", bbox_to_anchor=(.53, 1.01),
               ncol=2, frameon=False, fontsize=7.7, handletextpad=.15)
    finish(fig, "fig03.png")


def slide_report_groups(data):
    table = data.copy()
    table["percent"] = 100 * table["numerator"] / table["denominator"]
    features = ["single_holder", "observed_sharing", "site_reported"]
    labels = ["단일 허가업체군", "제조소 공유군", "제조소 기재 품목"]
    fig, ax = reporting_canvas((5095875, 3459421))
    fig.subplots_adjust(left=.304, right=.963, top=.824, bottom=.215)
    for y, feature in zip([2, 1, 0], features):
        percent = table[table["metric"] == feature].set_index("cohort")["percent"]
        linked, unlinked = percent["연결"], percent["미연결"]
        ax.plot([linked, unlinked], [y, y], lw=1.6, color="#A8B4B4", zorder=1)
        for x, color, marker in [(linked, NAVY, "o"), (unlinked, AMBER, "s")]:
            ax.plot(x, y, marker, c=color, ms=6.2, zorder=3)
            ax.annotate(f"{x:.1f}", (x,y), xytext=(0,5), textcoords="offset points",
                        ha="center", va="bottom", fontsize=TICK, color=color)
    ax.set(xlim=(-2,100), ylim=(-.29,2.62), xticks=[0,25,50,75,100],
           xlabel="해당 비율(%)")
    ax.set_yticks([2,1,0], labels)
    ax.spines["left"].set_visible(False)
    ax.tick_params(axis="y", length=0, pad=5)
    ax.tick_params(axis="x", length=3)
    ax.grid(axis="x", color=GRID, lw=.65)
    legend = [Line2D([], [], color=NAVY, marker="o", linestyle="None", ms=7, label="보고 연결군"),
              Line2D([], [], color=AMBER, marker="s", linestyle="None", ms=7, label="미연결군")]
    fig.legend(handles=legend, loc="upper center", bbox_to_anchor=(.53,.992),
               ncol=2, frameon=False, handlelength=1, handletextpad=.3, columnspacing=1.6)
    save_chart(fig, OUT / "slide08_report_groups.png")


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    data = pd.read_csv(RESULTS / "03_report_groups" / "figure3.csv")
    with plt.rc_context():
        configure_paper(korean_font())
        report_groups(data)
    with plt.rc_context():
        reporting_style()
        slide_report_groups(data)


if __name__ == "__main__":
    main()
