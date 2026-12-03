"""실험 5. 부족예상일 분석 결과에서 논문과 발표에 사용한 그래프를 그린다."""
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from plot_style import (OUT, RESULTS, configure_paper, finish, korean_font, save_chart,
                    GRAY, NAVY, AMBER, GRID, reporting_style, reporting_canvas, AXIS_SIZE, TICK)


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
        if values.max() > upper * .92:
            upper = values.max() * 1.10
        ax.set_ylim(0, upper)
        ax.tick_params(length=0, pad=2)
        ax.grid(axis="y", color=GRID, lw=.5)
        ax.spines["left"].set_visible(False)
        for x, value in enumerate(values):
            label = format(value, ".3f" if factor == 1 else ".2f")
            ax.text(x, value + upper * .015, label, ha="center", va="bottom", fontsize=7.8)
    axes[-1].set_xlabel("비교 집단", fontsize=7.8, labelpad=2)
    finish(fig, "fig04.png")


def slide_group_metrics(table):
    columns = ["shuffled_window_mean", "report_window_mean", "size_matched_factory_mean"]
    labels = ["날짜 재배치", "실제 부족 예상일", "제조소 제거"]
    charts = [
        ("holder_spread", "업체 다양성", 1, 1.1, [0, .5, 1], 3, "slide12_holders.png"),
        ("ingredient_repeat", "동일 성분 품목 쌍의 비율(%)", 100, 50, [0,10,20,30,40,50], 2, "slide12_ingredients.png"),
    ]
    for feature, title, scale, upper, ticks, decimals, filename in charts:
        values = table.loc[feature,columns].astype(float).to_numpy() * scale
        fig, ax = reporting_canvas((5285880, 2980080))
        fig.subplots_adjust(left=.111, right=.98, bottom=.185, top=.835)
        bars = ax.bar(labels, values, width=.51, color=[GRAY, AMBER, NAVY])
        ax.set_title(title, loc="left", fontsize=AXIS_SIZE, pad=6)
        upper = max(upper, values.max() * 1.08)
        ax.set(ylim=(0, upper), yticks=ticks)
        ax.tick_params(length=0, pad=6)
        ax.spines["left"].set_visible(False)
        ax.grid(axis="y", color=GRID, linewidth=.65)
        ax.bar_label(bars, labels=[f"{v:.{decimals}f}" for v in values], padding=3, fontsize=TICK)
        save_chart(fig, OUT / filename)


def slide_histogram(data):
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
    fig, ax = reporting_canvas((8572320, 3551040))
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
    save_chart(fig, OUT / "slide13_similarity.png")


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    folder = RESULTS / "05_shortage_dates"
    rows = pd.read_csv(folder / "feature_means.csv")
    columns = ["shuffled_window_mean", "report_window_mean", "size_matched_factory_mean"]
    means = rows.loc[rows["scenario"] == "primary_30"].set_index("feature")[columns]
    font = korean_font()
    with plt.rc_context():
        configure_paper(font)
        patterns(means)
    with plt.rc_context():
        reporting_style()
        slide_group_metrics(means)
        slide_histogram(folder)


if __name__ == "__main__":
    main()
