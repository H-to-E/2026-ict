"""Generate the figures for slides 8, 12 and 13 at their PowerPoint sizes."""
from pathlib import Path
import argparse

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
import numpy as np
import pandas as pd

from plot_style import OUT, SHORTAGE, korean_font, report_rows


DPI = 600
EMU_PER_INCH = 914400
REPORT_EXTENT = (5095875, 3459421)
METRIC_EXTENT = (5285880, 2980080)
HISTOGRAM_EXTENT = (8572320, 3551040)
INK = "#203236"
NAVY = "#215665"
AMBER = "#AD552A"
GRAY = "#849498"
GRID = "#DDE4E3"
AXIS_SIZE = 13
TICK_SIZE = 12
DATA_SIZE = 12


def set_style():
    family = korean_font()
    plt.rcParams.update({
        "font.family": family, "font.size": TICK_SIZE, "axes.labelsize": AXIS_SIZE,
        "legend.fontsize": AXIS_SIZE, "xtick.labelsize": TICK_SIZE,
        "ytick.labelsize": TICK_SIZE, "axes.unicode_minus": False,
        "axes.axisbelow": True, "axes.spines.top": False, "axes.spines.right": False,
        "axes.linewidth": .7, "axes.edgecolor": "#637277", "axes.labelcolor": INK,
        "text.color": INK, "xtick.color": INK, "ytick.color": INK,
    })


def canvas(extent):
    return plt.subplots(figsize=tuple(length / EMU_PER_INCH for length in extent))


def export(fig, path):
    fig.savefig(path, dpi=DPI, facecolor="white")
    plt.close(fig)


def report_groups(output):
    table = report_rows()
    table["percent"] = 100 * table["numerator"] / table["denominator"]
    features = ["single_holder", "observed_sharing", "site_reported"]
    labels = ["단일 허가업체군", "제조소 공유군", "제조소 기재 품목"]
    fig, ax = canvas(REPORT_EXTENT)
    fig.subplots_adjust(left=.304, right=.963, top=.824, bottom=.215)
    for y, feature in zip([2, 1, 0], features):
        percent = table[table["indicator"] == feature].set_index("cohort")["percent"]
        linked, unlinked = percent["linked"], percent["unlinked"]
        ax.plot([linked, unlinked], [y, y], lw=1.6, color="#A8B4B4", zorder=1)
        for x, color, marker in [(linked, NAVY, "o"), (unlinked, AMBER, "s")]:
            ax.plot(x, y, marker, c=color, ms=6.2, zorder=3)
            ax.annotate(f"{x:.1f}", (x,y), xytext=(0,5), textcoords="offset points",
                        ha="center", va="bottom", fontsize=DATA_SIZE, color=color)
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
    export(fig, output / "slide08_report_groups.png")


def group_metrics(data, output):
    table = pd.read_csv(data / "feature_means.csv").query("scenario == 'primary_30'").set_index("feature")
    columns = ["shuffled_window_mean", "report_window_mean", "size_matched_factory_mean"]
    labels = ["날짜 재배치", "실제 부족 예상일", "제조소 제거"]
    charts = [
        ("holder_spread", "업체 다양성", 1, 1.1, [0, .5, 1], 3, "slide12_holders.png"),
        ("ingredient_repeat", "동일 성분 품목 쌍의 비율(%)", 100, 50, [0,10,20,30,40,50], 2, "slide12_ingredients.png"),
    ]
    for feature, title, scale, upper, ticks, decimals, filename in charts:
        values = table.loc[feature,columns].astype(float).to_numpy() * scale
        fig, ax = canvas(METRIC_EXTENT)
        fig.subplots_adjust(left=.111, right=.98, bottom=.185, top=.835)
        bars = ax.bar(labels, values, width=.51, color=[GRAY, AMBER, NAVY])
        ax.set_title(title, loc="left", fontsize=AXIS_SIZE, pad=6)
        upper = max(upper, values.max() * 1.08)
        ax.set(ylim=(0, upper), yticks=ticks)
        ax.tick_params(length=0, pad=6)
        ax.spines["left"].set_visible(False)
        ax.grid(axis="y", color=GRID, linewidth=.65)
        ax.bar_label(bars, labels=[f"{v:.{decimals}f}" for v in values], padding=3, fontsize=DATA_SIZE)
        export(fig, output / filename)


def similarity_histogram(data, output):
    trials = pd.read_csv(data / "permutations.csv").query("scenario == 'primary_30'")
    strata = pd.read_csv(data / "size_comparison.csv").query("scenario == 'primary_30'")
    scores = trials["similarity"].to_numpy()
    observed = np.average(strata["similarity"], weights=strata["windows"])
    average = scores.mean()
    width = .005
    lower = np.floor(min(scores.min(), observed) / width) * width
    upper = np.ceil(max(scores.max(), observed) / width) * width
    if lower == upper:
        upper += width
    bins = np.linspace(lower, upper, round((upper-lower)/width)+1)
    fig, ax = canvas(HISTOGRAM_EXTENT)
    fig.subplots_adjust(left=.10, right=.955, bottom=.213, top=.854)
    counts, _, _ = ax.hist(scores, bins=bins, color=GRAY, edgecolor="white", linewidth=.75)
    maximum = np.ceil((counts.max()+1)/5)*5
    ticks = np.arange(np.ceil(lower * 100), np.floor((upper + width) * 100) + 1) / 100
    ax.set(ylim=(0,maximum), xlim=(lower-width*.5,upper+width),
           yticks=np.arange(0,maximum+1,5), xticks=ticks,
           xlabel="제조소 제거군과의 구성 유사도", ylabel="날짜 재배치 횟수")
    ax.tick_params(length=3)
    ax.axvline(average, color=NAVY, ls="--", lw=1.6)
    ax.axvline(observed, color=AMBER, lw=1.9)
    for x,txt,color in [(average, "재배치 평균", NAVY), (observed, "실제 예상일", AMBER)]:
        ax.text(x, 1.029, f"{txt} {x:.4f}", transform=ax.get_xaxis_transform(),
                ha="center", va="bottom", fontsize=AXIS_SIZE, color=color)
    ax.grid(axis="y", color=GRID, lw=.65)
    export(fig, output / "slide13_similarity.png")


def main(output=None):
    target = OUT if output is None else Path(output)
    target.mkdir(parents=True, exist_ok=True)
    set_style()
    report_groups(target)
    group_metrics(SHORTAGE, target)
    similarity_histogram(SHORTAGE, target)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", help="생성된 그림을 저장할 폴더")
    main(parser.parse_args().output)
