"""API 자료를 수집하거나 이전 수집본을 열어 전처리, 분석, 그림 생성을 실행한다."""
import argparse
import getpass
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import warnings

from analysis.preprocessing.approvals import (COLLECTION_SERVICES, complete_collection,
                                            complete_sources, prepare_paper_sources)

CODE = Path(__file__).resolve().parent


def run(path, inputs):
    print(path.relative_to(CODE), flush=True)
    subprocess.run(
        [sys.executable, str(path)], cwd=CODE.parent, check=True,
        env=dict(os.environ, MFDS_INPUT_DIR=str(inputs), MPLBACKEND="Agg", PYTHONUTF8="1"),
    )


def current_collection():
    base = CODE / "data/full_collection"
    pointer = base / "current_run.txt"
    if not pointer.is_file():
        return None
    stamp = pointer.read_text(encoding="utf-8").strip()
    if not re.fullmatch(r"\d{8}T\d{12}Z", stamp):
        raise ValueError("수집 기록의 날짜 형식을 확인하세요.")
    status = CODE / "exports" / stamp / "collection_status.json"
    if status.is_file() and complete_collection(base / stamp):
        services = json.loads(status.read_text(encoding="utf-8"))
        if all(services.get(name, {}).get("complete") is True for name in COLLECTION_SERVICES.values()):
            return base / stamp
    return None


def prepare_inputs(mode):
    if mode == "paper":
        return prepare_paper_sources()
    if mode == "auto":
        collected = current_collection()
        if collected is not None:
            return collected
        # 이전 공개본에서 이미 받은 자료는 다시 내려받지 않아도 된다.
        if not (CODE / "data/full_collection/current_run.txt").exists():
            directories = (CODE.parent / "data/collections", CODE.parent / "데이터/새수집")
            candidates = [p for directory in directories if directory.is_dir() for p in directory.iterdir()]
            for p in sorted(candidates, key=lambda p: p.name, reverse=True):
                if re.fullmatch(r"\d{8}T\d{12}Z", p.name) and complete_sources(p):
                    return p
            paper = prepare_paper_sources(required=False)
            if paper is not None:
                return paper
    elif mode != "live":
        raise ValueError(f"알 수 없는 입력 선택: {mode}")

    command = [sys.executable, str(CODE / "collect_full_batch.py")]
    if mode == "live":
        command.append("--new-run")
    env = os.environ.copy()
    for variable, label in [("MFDS_APPROVAL_KEY", "의약품 제품 허가정보"),
                            ("MFDS_BUNDLE_KEY", "묶음의약품정보"),
                            ("MFDS_SHORTAGE_KEY", "의약품 공급부족")]:
        key = env.get(variable) or env.get("MFDS_SERVICE_KEY")
        if not key:
            try:
                with warnings.catch_warnings():
                    warnings.simplefilter("error", getpass.GetPassWarning)
                    key = getpass.getpass(f"{label} Decoding 인증키: ").strip()
            except (getpass.GetPassWarning, EOFError, OSError):
                raise ValueError(f"{label} 키를 {variable} 환경변수에 설정하세요.") from None
        if not key:
            raise ValueError(f"{label} 인증키를 입력하세요.")
        env[variable] = key
    subprocess.run(command, cwd=CODE.parent, env=env, check=True)
    collected = current_collection()
    if collected is None:
        raise ValueError("수집 상태표에서 5개 조회의 완료 여부를 확인하세요.")
    return collected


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
    except (ValueError, EOFError) as exc:
        raise SystemExit(str(exc)) from None
