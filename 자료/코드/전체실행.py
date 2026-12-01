"""실험 번호순으로 분석을 실행하고 논문·발표 그래프를 다시 만든다."""
from pathlib import Path
import os
import subprocess
import sys

CODE = Path(__file__).resolve().parent


def run(path):
    print(f"{path.parent.name}/{path.name}", flush=True)
    subprocess.run([sys.executable, str(path)], cwd=CODE.parent, check=True,
                   env=dict(os.environ, MPLBACKEND="Agg", PYTHONUTF8="1"))


if __name__ == "__main__":
    for folder in ["분석", "그래프"]:
        for path in sorted((CODE / folder).glob("실험*.py")):
            run(path)
    run(CODE / "결과검증.py")
