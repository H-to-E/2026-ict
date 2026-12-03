"""그림 4와 발표의 업체·성분 구성 및 날짜 재배치 그림."""
import matplotlib.pyplot as plt

import make_figures as paper
import report_charts as slides
from plot_style import OUT, SHORTAGE


def main():
    with plt.rc_context():
        paper.configure()
        paper.patterns()
    with plt.rc_context():
        slides.set_style()
        slides.group_metrics(SHORTAGE, OUT)
        slides.similarity_histogram(SHORTAGE, OUT)


if __name__ == "__main__":
    main()
