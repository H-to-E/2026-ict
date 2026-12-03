"""API 자료를 수집하거나 이전 수집본을 열어 전처리, 분석, 그림 생성을 실행한다."""
import argparse
import os
from pathlib import Path
import subprocess
import sys

from 수집 import CollectionError, prepare_inputs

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
    (CODE.parent / "데이터/결과/검증.csv").unlink(missing_ok=True)
    return inputs


def is_paper_input(inputs):
    return inputs == CODE.parent / "데이터/원자료"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group()
    source.add_argument("--새수집", dest="mode", action="store_const", const="live", help="API를 다시 조회해 분석")
    source.add_argument("--논문검증", dest="mode", action="store_const", const="paper", help="연구 당시 수집본으로 논문 수치 대조")
    parser.set_defaults(mode="auto")
    inputs = start(parser.parse_args().mode)
    for name in ["허가자료.py", "공급보고자료.py"]:
        run(CODE / "분석" / "전처리" / name, inputs)
    for folder in ["분석", "그래프"]:
        for script in sorted((CODE / folder).glob("실험*.py")):
            run(script, inputs)
    if is_paper_input(inputs):
        run(CODE / "결과검증.py", inputs)
    print("완료. 결과표는 데이터/결과, 그림은 시각화 폴더에 있습니다.")


if __name__ == "__main__":
    try:
        main()
    except CollectionError as exc:
        raise SystemExit(str(exc)) from None
