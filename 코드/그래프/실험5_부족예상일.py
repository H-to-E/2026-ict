"""실험 5. 부족예상일 분석 결과에서 논문과 발표에 사용한 그래프를 그린다."""
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd


from 그림설정 import OUT, RESULTS, configure_paper, finish, korean_font, GRAY, NAVY, AMBER, GREY, RUST, TEAL, GRID, save_chart, set_style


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


def histogram(reassigned, observed, file):
    # 막대에는 날짜를 섞은 100회 결과만 넣고 실제 관측값을 독립된 선으로 표시한다.
    mean = reassigned.mean()
    width = 0.005
    lo = np.floor(min(reassigned.min(), observed) / width) * width
    hi = np.ceil(max(reassigned.max(), observed) / width) * width
    bins = np.linspace(lo, hi, round((hi-lo) / width) + 1)
    fig, ax = plt.subplots(figsize=(7, 2.90))
    fig.subplots_adjust(left=0.115, right=0.965, bottom=0.235, top=0.865)
    counts, _, _ = ax.hist(reassigned, bins=bins, color="#849498", edgecolor="white", linewidth=0.75)
    ax.set_ylim(0, np.ceil((max(counts)+1)/5)*5)
    ax.axvline(mean, color="#215665", ls="--", lw=1.6)
    ax.axvline(observed, color="#AD552A", lw=1.9)
    trans = ax.get_xaxis_transform()
    ax.text(mean, 1.015, f"재배치 평균 {mean:.4f}", transform=trans,
            ha="center", va="bottom", fontsize=10.8, color="#215665")
    ax.text(observed, 1.015, f"실제 예상일 {observed:.4f}", transform=trans,
            ha="center", va="bottom", fontsize=10.8, color="#AD552A")
    ax.set(xlim=(lo-width*0.5, hi+width), xlabel="제조소 제거군과의 구성 유사도",
           ylabel="날짜 재배치 횟수")
    ax.set_yticks(np.arange(0, ax.get_ylim()[1]+1, 5))
    ax.grid(axis="y", color="#DDE4E3", lw=0.65)
    save_chart(fig, file)


def pattern_panels(means, folder):
    # 발표 화면에서 두 지표의 이름과 단위를 구별할 수 있도록 각각 저장한다.
    panels = [
        ("holder_spread", "업체 다양성", 1, 1.1, [0, .5, 1], ".3f", "slide12_holders.png"),
        ("ingredient_repeat", "동일 성분 품목 쌍의 비율(%)", 100, 50,
         [0, 10, 20, 30, 40, 50], ".2f", "slide12_ingredients.png"),
    ]
    labels = ["날짜 재배치", "실제 부족 예상일", "제조소 제거"]
    for feature, title, factor, upper, ticks, fmt, filename in panels:
        values = means.loc[feature] * factor
        fig, ax = plt.subplots(figsize=(4.7, 2.65))
        fig.subplots_adjust(left=.11, right=.98, bottom=.17, top=.88)
        bars = ax.bar(labels, values, color=[GREY, RUST, TEAL], width=.51)
        ax.set_title(title, loc="left", fontsize=12, pad=4)
        ax.set_ylim(0, upper)
        ax.set_yticks(ticks)
        ax.tick_params(length=0, pad=4)
        ax.grid(axis="y", color=GRID, linewidth=.65)
        ax.bar_label(bars, labels=[format(v, fmt) for v in values], padding=3, fontsize=11)
        save_chart(fig, folder / filename)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    folder = RESULTS / "05_부족예상일"
    rows = pd.read_csv(folder / "feature_means.csv")
    columns = ["shuffled_window_mean", "report_window_mean", "size_matched_factory_mean"]
    means = rows.loc[rows["scenario"] == "primary_30"].set_index("feature")[columns]
    font = korean_font()
    with plt.rc_context():
        configure_paper(font)
        patterns(means)
    with plt.rc_context():
        set_style(font)
        draws = pd.read_csv(folder / "permutations.csv")
        trials = draws.loc[draws["scenario"] == "primary_30", "similarity"].to_numpy()
        comparison = pd.read_csv(folder / "comparison.csv").set_index("scenario")
        histogram(trials, comparison.at["primary_30", "observed"], OUT / "slide13_similarity.png")
        plt.rcParams.update({"axes.spines.left": False, "font.size": 11})
        pattern_panels(means, OUT)


if __name__ == "__main__":
    main()
