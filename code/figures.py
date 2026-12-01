"""최종 논문 그림 1~4와 발표용 그래프를 재계산한 표에서 그린다."""

from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib import font_manager
from matplotlib.lines import Line2D

import figures_slides

ROOT = Path(__file__).resolve().parents[1]
STRUCTURE = ROOT / "results" / "structure"
REPORTS = ROOT / "results" / "reports"
OUT = ROOT / "visualization" / "figures"
NAVY = "#215665"
AMBER = "#AD552A"
GRAY = "#849498"
GRID = "#DDE4E3"
DPI = 720


def korean_font():
    fonts = ["Noto Sans CJK KR", "Noto Sans CJK JP", "Noto Sans KR",
             "Malgun Gothic", "Apple SD Gothic Neo", "NanumGothic", "Research Figure Sans"]
    for name in fonts:
        try:
            font_manager.findfont(name, fallback_to_default=False)
            return name
        except ValueError:
            continue
    # 한글 글꼴이 없는 환경에서는 이 연구 도판에 쓰이는 글자를 담은 글꼴을 등록한다.
    folder = Path(__file__).resolve().parent / "fonts"
    for weight in ["Regular", "Bold"]:
        font_manager.fontManager.addfont(folder / f"ResearchFigureSans-{weight}.otf")
    return "Research Figure Sans"


def configure_paper(font):
    plt.rcParams.update({
        "font.family": font, "font.size": 8, "axes.linewidth": 0.6,
        "axes.spines.top": False, "axes.spines.right": False,
        "axes.edgecolor": "#637277", "axes.labelcolor": "#203236",
        "axes.axisbelow": True, "xtick.color": "#233538", "ytick.color": "#233538",
        "xtick.major.size": 2.2, "ytick.major.size": 2.2,
    })


def finish(fig, name):
    fig.savefig(OUT / name, dpi=DPI, facecolor="white")
    plt.close(fig)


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


def patterns(means):
    # 같은 30일 분석에서 산출한 세 비교군을, 단위가 다른 두 패널에 따로 표시한다.
    fig, axes = plt.subplots(2, 1, figsize=(2.80, 2.55))
    fig.subplots_adjust(left=.15, right=.98, bottom=.16, top=.90, hspace=1.12)
    measures = [
        ("holder_spread", "업체 다양성", 1, [0, .5, 1], 1.18),
        ("ingredient_repeat", "동일 성분 조합 비율(%)", 100, [0, 20, 40], 54),
    ]
    categories = ["날짜 재배치", "보고 예상일", "제조소 제거"]
    for ax, (feature, title, factor, ticks, upper) in zip(axes, measures):
        values = means.loc[feature] * factor
        ax.bar(range(3), values, color=[GRAY, AMBER, NAVY], width=.51)
        ax.set_title(title, loc="left", fontsize=8.4, pad=4, fontweight="normal")
        ax.set_xticks(range(3), categories, fontsize=7.5)
        ax.set_yticks(ticks)
        ax.set_ylim(0, upper)
        ax.tick_params(length=0, pad=2)
        ax.grid(axis="y", color=GRID, lw=.5)
        ax.spines["left"].set_visible(False)
        for x, value in enumerate(values):
            label = format(value, ".3f" if factor == 1 else ".2f")
            ax.text(x, value + upper * .015, label, ha="center", va="bottom", fontsize=7.8)
    axes[-1].set_xlabel("비교 집단", fontsize=7.8, labelpad=2)
    finish(fig, "fig04.png")


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    calendar = REPORTS / "calendar"
    rows = pd.read_csv(calendar / "feature_means.csv")
    columns = ["shuffled_window_mean", "report_window_mean", "size_matched_factory_mean"]
    means = rows.loc[rows["scenario"] == "primary_30"].set_index("feature")[columns]

    font = korean_font()
    with plt.rc_context():
        configure_paper(font)
        holders_sites(pd.read_csv(STRUCTURE / "ingredient_groups.csv"))
        removal(pd.read_csv(STRUCTURE / "removals.csv"))
        report_groups(pd.read_csv(REPORTS / "figure3.csv"))
        patterns(means)

    with plt.rc_context():
        figures_slides.draw_all(STRUCTURE, calendar, OUT, means, font)


if __name__ == "__main__":
    main()
