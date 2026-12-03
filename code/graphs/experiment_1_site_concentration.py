"""그림 1과 발표의 제조소 집중도 그림."""
import matplotlib.pyplot as plt

import make_figures as paper
import draw_charts as slides
import pandas as pd
from plot_style import CONCENTRATION


def main():
    with plt.rc_context():
        paper.configure()
        paper.holders_sites()
    with plt.rc_context():
        slides.setup()
        slides.scatter()
        slides.selection()
        groups = pd.read_csv(CONCENTRATION / "oral_solid_refined_missing_product_scenarios.csv")
        slides.observed_hhi(groups)
        slides.scenario_hhi(groups)


if __name__ == "__main__":
    main()
