"""논문과 발표 원본 코드가 읽는 결과표와 한글 글꼴."""
from pathlib import Path

import numpy as np
import pandas as pd
from matplotlib import font_manager

ROOT = Path(__file__).resolve().parents[2]
RESULTS = ROOT / "data" / "results"
OUT = ROOT / "visualization"
CONCENTRATION = RESULTS / "01_site_concentration"
SHORTAGE = RESULTS / "05_shortage_dates"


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


def removal_rows():
    data = pd.read_csv(RESULTS / "02_site_removal" / "removals.csv")
    return data.loc[data["metric"] == "products_full"].sort_values("k")


def report_rows():
    data = pd.read_csv(RESULTS / "03_report_groups" / "figure3.csv")
    return data.rename(columns={"metric": "indicator"}).replace(
        {"cohort": {"연결": "linked", "미연결": "unlinked"}}
    )


def scatter_limits(groups):
    x_max = max(126, groups.holders.max() * 1.08)
    y_max = max(36, groups.site_labels.max() * 1.08)
    xticks = 2 ** np.arange(int(np.log2(x_max)) + 1)
    yticks = 2 ** np.arange(int(np.log2(y_max)) + 1)
    return x_max, y_max, xticks, yticks
