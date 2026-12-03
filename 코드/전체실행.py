"""연구에 사용한 원자료로 전처리, 분석, 그림 생성을 순서대로 실행한다."""
import os
from pathlib import Path
import subprocess
import sys

CODE = Path(__file__).resolve().parent


def run(path):
    print(path.relative_to(CODE), flush=True)
    subprocess.run(
        [sys.executable, str(path)], cwd=CODE.parent, check=True,
        env=dict(os.environ, MPLBACKEND="Agg", PYTHONUTF8="1"),
    )


if __name__ == "__main__":
    for name in ["허가자료.py", "공급보고자료.py"]:
        run(CODE / "분석" / "전처리" / name)
    for folder in ["분석", "그래프"]:
        for script in sorted((CODE / folder).glob("실험*.py")):
            run(script)
    run(CODE / "결과검증.py")
