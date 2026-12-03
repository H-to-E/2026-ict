"""논문·발표 그래프에서 함께 사용하는 글꼴, 색과 저장 설정."""
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import font_manager

ROOT = Path(__file__).resolve().parents[2]
RESULTS = ROOT / "data" / "results"
OUT = ROOT / "visualization"
NAVY = TEAL = "#215665"
AMBER = RUST = "#AD552A"
GRAY = GREY = "#849498"
GRID = "#DDE4E3"
AXIS = "#637277"
INK = "#203236"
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


# 발표에 쓰인 그림 프레임의 너비와 높이 (EMU).
SLIDE_FRAMES = {
    "s04_scatter": (5334480, 3904920),
    "s05_selection": (4799520, 1819080),
    "s05_hhi": (6356880, 2314080),
    "s06_scenarios": (9941040, 3619080),
    "s07_removal": (5596920, 4219200),
}
TICK = 12
AXIS_SIZE = 13


def structure_style():
    family = korean_font()
    plt.rcParams.update({
        "font.family": family, "font.size": TICK, "axes.labelsize": AXIS_SIZE,
        "xtick.labelsize": TICK, "ytick.labelsize": TICK,
        "legend.fontsize": AXIS_SIZE, "axes.unicode_minus": False,
        "axes.axisbelow": True, "axes.spines.top": False, "axes.spines.right": False,
        "axes.edgecolor": "#637277", "axes.linewidth": .8, "axes.labelcolor": INK,
        "xtick.color": INK, "ytick.color": INK, "text.color": INK,
        "xtick.major.size": 3, "ytick.major.size": 3,
    })


def reporting_style():
    family = korean_font()
    plt.rcParams.update({
        "font.family": family, "font.size": TICK, "axes.labelsize": AXIS_SIZE,
        "legend.fontsize": AXIS_SIZE, "xtick.labelsize": TICK,
        "ytick.labelsize": TICK, "axes.unicode_minus": False,
        "axes.axisbelow": True, "axes.spines.top": False, "axes.spines.right": False,
        "axes.linewidth": .7, "axes.edgecolor": "#637277", "axes.labelcolor": INK,
        "text.color": INK, "xtick.color": INK, "ytick.color": INK,
    })


def structure_canvas(key, left, right, bottom, top):
    """고정된 그림 프레임에서 축 바깥 여백을 포인트 단위로 정한다."""
    width, height = SLIDE_FRAMES[key]
    w, h = width / 12700, height / 12700
    fig, ax = plt.subplots(figsize=(w/72, h/72), dpi=144)
    fig.subplots_adjust(left=left/w, right=1-right/w, bottom=bottom/h, top=1-top/h)
    return fig, ax


def reporting_canvas(extent):
    return plt.subplots(figsize=tuple(length / 914400 for length in extent))


def save_chart(fig, path):
    fig.savefig(path, dpi=600, facecolor="white")
    plt.close(fig)
