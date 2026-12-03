"""그림 3과 발표의 보고 연결군 비교 그림."""
import matplotlib.pyplot as plt

import make_figures as paper
import report_charts as slides
from plot_style import OUT


def main():
    with plt.rc_context():
        paper.configure()
        paper.report_groups()
    with plt.rc_context():
        slides.set_style()
        slides.report_groups(OUT)


if __name__ == "__main__":
    main()
