"""그림 2와 발표의 제조소 제거 그림."""
import matplotlib.pyplot as plt

import make_figures as paper
import draw_charts as slides


def main():
    with plt.rc_context():
        paper.configure()
        paper.removal()
    with plt.rc_context():
        slides.setup()
        slides.removal()


if __name__ == "__main__":
    main()
