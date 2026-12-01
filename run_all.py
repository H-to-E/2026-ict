"""공개 입력으로 논문 표·그림과 발표 그래프 10개를 재생성한다."""
import os
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parent
STEPS = [
    ("허가업체·제조소 집중도와 제거 실험", ["structure.py", "--public"]),
    ("보고 연결군·미연결군 비교와 부족 예상일 유사도", ["public_reports.py"]),
    ("보충 실험의 40개월 추첨", ["supplementary_windows.py", "--public"]),
    ("논문·발표 그래프 생성", ["figures.py"]),
    ("논문 기재값과 그림 파일 검증", ["verify.py"]),
]


if __name__ == "__main__":
    env = dict(os.environ, MPLBACKEND="Agg", PYTHONUTF8="1")
    for index, (title, args) in enumerate(STEPS, 1):
        print(f"[{index}/{len(STEPS)}] {title}", flush=True)
        subprocess.run([sys.executable, str(ROOT / "code" / args[0]), *args[1:]],
                       cwd=ROOT, env=env, check=True)
