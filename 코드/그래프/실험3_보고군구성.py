"""실험 3. 보고군구성 분석 결과에서 논문과 발표에 사용한 그래프를 그린다."""
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.lines import Line2D

from 그림설정 import OUT, RESULTS, configure_paper, finish, korean_font, AMBER, GRID, NAVY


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


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    font = korean_font()
    with plt.rc_context():
        configure_paper(font)
        report_groups(pd.read_csv(RESULTS / "03_보고군구성" / "figure3.csv"))


if __name__ == "__main__":
    main()
