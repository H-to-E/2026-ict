"""실험 2. 제조소제거 분석 결과에서 논문과 발표에 사용한 그래프를 그린다."""
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd


from 그림설정 import OUT, RESULTS, configure_paper, finish, korean_font, GRAY, NAVY, GRID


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
    ax.set_yticks([0, 200, 400, 600, 800])
    ax.set_ylim(0, 950)
    ax.grid(axis="y", color=GRID, lw=.45)
    ax.legend(loc="lower center", bbox_to_anchor=(.50, 1.0), ncol=2,
              frameon=False, fontsize=7.3, handlelength=1, columnspacing=.8)
    finish(fig, "fig02.png")


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    font = korean_font()
    with plt.rc_context():
        configure_paper(font)
        removal(pd.read_csv(RESULTS / "02_제조소제거" / "removals.csv"))


if __name__ == "__main__":
    main()
