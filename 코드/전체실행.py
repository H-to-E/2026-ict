"""논문과 발표의 표·그림을 재생성하고 수탁업체 분석 노트북 두 개를 실행한다."""
from contextlib import chdir
from pathlib import Path
import os
import subprocess
import sys

from IPython.core.interactiveshell import InteractiveShell

CODE = Path(__file__).resolve().parent


def run(path):
    print(f"{path.parent.name}/{path.name}", flush=True)
    subprocess.run([sys.executable, str(path)], cwd=CODE.parent, check=True,
                   env=dict(os.environ, MPLBACKEND="Agg", PYTHONUTF8="1"))


def run_contractor_notebooks():
    # 각 노트북은 빈 사용자 네임스페이스에서 실행하고, 셀 오류가 나면 즉시 알린다.
    shell = InteractiveShell.instance()
    with chdir(CODE.parent):
        for name in ["spec_analysis.ipynb", "main_analysis.ipynb"]:
            path = CODE / "분석" / name
            if not path.is_file():
                raise FileNotFoundError(path)
            print(f"분석/{name}", flush=True)
            shell.reset(new_session=False)
            shell.safe_execfile_ipy(path, raise_exceptions=True)


if __name__ == "__main__":
    for folder in ["분석", "그래프"]:
        for path in sorted((CODE / folder).glob("실험*.py")):
            run(path)
    run_contractor_notebooks()
    run(CODE / "결과검증.py")
