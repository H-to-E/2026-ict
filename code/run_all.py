"""API 자료를 수집하거나 이전 수집본을 열어 전처리, 분석, 그림 생성을 실행한다."""
import argparse
import os
from pathlib import Path
import subprocess
import sys

from collect_api import CollectionError, prepare_inputs

CODE = Path(__file__).resolve().parent


def run(path, inputs):
    print(path.relative_to(CODE), flush=True)
    subprocess.run(
        [sys.executable, str(path)], cwd=CODE.parent, check=True,
        env=dict(os.environ, MFDS_INPUT_DIR=str(inputs), MPLBACKEND="Agg", PYTHONUTF8="1"),
    )


def start(mode="auto"):
    inputs = prepare_inputs(mode)
    print(f"분석에 사용할 API 자료: {inputs}", flush=True)
    # 검증표는 바로 뒤에 실행할 분석과 같은 입력으로 작성해야 한다.
    (CODE.parent / "data/results/verification.csv").unlink(missing_ok=True)
    return inputs


def is_paper_input(inputs):
    return inputs in (CODE.parent / "data/raw", CODE.parent / "데이터/원자료")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group()
    source.add_argument("--refresh", "--새수집", dest="mode", action="store_const", const="live", help="API를 다시 조회해 분석")
    source.add_argument("--verify-paper", "--논문검증", dest="mode", action="store_const", const="paper", help="연구 당시 수집본으로 논문 수치 대조")
    parser.set_defaults(mode="auto")
    inputs = start(parser.parse_args().mode)
    for name in ["approvals.py", "report_linkage.py"]:
        run(CODE / "analysis" / "preprocessing" / name, inputs)
    for folder in ["analysis", "graphs"]:
        for script in sorted((CODE / folder).glob("experiment_*.py")):
            run(script, inputs)
    run(CODE / "analysis" / "supplementary_monthly_sites.py", inputs)
    if is_paper_input(inputs):
        run(CODE / "verify_results.py", inputs)
    print("완료. 결과표는 data/results, 그림은 visualization 폴더에 있습니다.")


if __name__ == "__main__":
    try:
        main()
    except CollectionError as exc:
        raise SystemExit(str(exc)) from None
