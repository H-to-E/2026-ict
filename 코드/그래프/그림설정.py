"""논문·발표 그래프에서 함께 사용하는 글꼴, 색과 저장 설정."""
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import font_manager

ROOT = Path(__file__).resolve().parents[2]
RESULTS = ROOT / "데이터" / "결과"
OUT = ROOT / "시각화"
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
    folder = Path(__file__).resolve().parent / "글꼴"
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


def set_style(font):
    plt.rcParams.update({
        "font.family": "sans-serif",
        "font.sans-serif": ["Noto Sans CJK KR", "Malgun Gothic", "Apple SD Gothic Neo",
                            "NanumGothic", "Noto Sans CJK JP", font, "DejaVu Sans"],
        "font.size": 10, "axes.unicode_minus": False, "axes.axisbelow": True,
        "axes.spines.top": False, "axes.spines.right": False,
        "axes.edgecolor": AXIS, "axes.linewidth": 0.7, "axes.labelcolor": INK,
        "xtick.color": INK, "ytick.color": INK, "text.color": INK,
        "xtick.major.size": 3, "ytick.major.size": 3,
    })


def finish(fig, name):
    fig.savefig(OUT / name, dpi=DPI, facecolor="white")
    plt.close(fig)


def save_chart(fig, file):
    fig.savefig(file, dpi=720, facecolor="white")
    plt.close(fig)
