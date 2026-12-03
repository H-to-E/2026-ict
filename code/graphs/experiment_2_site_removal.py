"""실험 2. 제조소제거 분석 결과에서 논문과 발표에 사용한 그래프를 그린다."""
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from plot_style import (OUT, RESULTS, configure_paper, finish, korean_font, save_chart,
                    GRAY, NAVY, GRID, GREY, TEAL, TICK, structure_style, structure_canvas)


def removal(data):
    # 각 실험에서 모든 등록 연결을 잃은 품목 수만 비교한다.
    rows = data.loc[data["metric"] == "products_full"].sort_values("k")
    x = np.arange(len(rows))
    fig, ax = plt.subplots(figsize=(2.80, 2.11))
    fig.subplots_adjust(left=.18, right=.99, top=.82, bottom=.22)
    series = [
        (-.18, NAVY, rows.targeted, "연결 품목 수 상위", ".0f"),
        (.18, GRAY, rows.random_mean, "무작위 평균", ".1f"),
    ]
    for offset, color, values, label, fmt in series:
        ax.bar(x + offset, values, .33, color=color, label=label)
        for at, value in zip(x + offset, values):
            ax.text(at, value + 15, format(value, fmt), ha="center", fontsize=7.4)
    ax.set_xticks(x, rows.k.astype(str))
    ax.set_xlabel("제거한 등록 제조소 수(곳)")
    ax.set_ylabel("모든 연결을 잃은 품목 수(개)", fontsize=7.7)
    upper = max(950, rows[["targeted", "random_mean"]].max().max() * 1.15)
    ax.set_yticks(np.arange(0, upper, 200))
    ax.set_ylim(0, upper)
    ax.grid(axis="y", color=GRID, lw=.45)
    ax.legend(loc="lower center", bbox_to_anchor=(.50, 1.0), ncol=2,
              frameon=False, fontsize=7.3, handlelength=1, columnspacing=.8)
    finish(fig, "fig02.png")


def slide_removal(data):
    d = data.loc[data["metric"] == "products_full"].sort_values("k")
    fig, ax = structure_canvas("s07_removal", 63, 12, 48, 39)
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
    save_chart(fig, OUT / "slide07_removal.png")


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    data = pd.read_csv(RESULTS / "02_site_removal" / "removals.csv")
    with plt.rc_context():
        configure_paper(korean_font())
        removal(data)
    with plt.rc_context():
        structure_style()
        slide_removal(data)


if __name__ == "__main__":
    main()
