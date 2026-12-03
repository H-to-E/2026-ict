"""식품의약품안전처 API 3종의 조회 기능 5개에서 연구에 쓰는 열을 수집한다."""
import argparse
import builtins
import csv
from datetime import datetime, timezone
import getpass
import gzip
import hashlib
from http.client import HTTPException
import json
import lzma
import os
from pathlib import Path
import re
import sys
import tempfile
import time
from urllib.error import HTTPError, URLError
from urllib.parse import unquote, urlencode
from urllib.request import HTTPRedirectHandler, Request, build_opener
import warnings
from xml.etree import ElementTree

from analysis.preprocessing.approvals import SOURCE_COLUMNS, complete_sources, prepare_paper_sources


ROOT = Path(__file__).resolve().parents[1]
HOST = "https://apis.data.go.kr/1471000/"
APPROVAL = "DrugPrdtPrmsnInfoService08/"
# 연구에서 수집한 오퍼레이션, 승인 키 환경변수, CSV 원본명, 필수 식별 열.
SERVICES = {
    "approval_list": (APPROVAL + "getDrugPrdtPrmsnInq08", "MFDS_APPROVAL_KEY",
                      "01_approval_list.csv", "ITEM_SEQ"),
    "ingredients": (APPROVAL + "getDrugPrdtMcpnDtlInq08", "MFDS_APPROVAL_KEY",
                    "02_ingredients.csv", "ITEM_SEQ"),
    "bundle": ("DrbBundleInfoService02/getDrbBundleList02", "MFDS_BUNDLE_KEY",
               "03_manufacturing_bundle.csv", "trustIndutyCode"),
    "shortage": ("MdcinSuplyLackService03/getMdcinSuplyLackList01", "MFDS_SHORTAGE_KEY",
                 "04_shortage_reports.csv", "SHORT_SUPPLY_REPORT_SEQ"),
    "approval_detail": (APPROVAL + "getDrugPrdtPrmsnDtlInq08", "MFDS_APPROVAL_KEY",
                        "05_approval_detail_full.csv", "ITEM_SEQ"),
}


class CollectionError(RuntimeError):
    """키, 요청 URL, 응답 원문을 포함하지 않는 수집 오류."""


class NoRedirects(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        # 인증키가 들어간 요청은 다른 주소로 전달하지 않는다.
        return None


def normalize_key(value):
    # 포털의 일반 키와 한 번 URL 인코딩된 키를 모두 한 번만 전송 인코딩한다.
    key = unquote(value.strip())
    if not key or "%" in key or any(char.isspace() for char in key):
        raise CollectionError("공공데이터포털의 일반 인증키 또는 인코딩 인증키를 확인하세요.")
    return key


def prompt_key(prompt, variable):
    shell = getattr(builtins, "get_ipython", lambda: None)()
    kernel = getattr(shell, "kernel", None)
    if getattr(kernel, "_allow_stdin", False) and callable(getattr(kernel, "getpass", None)):
        return kernel.getpass(prompt).strip()
    if not sys.stdin.isatty():
        raise CollectionError(f"공공데이터포털 인증키를 {variable} 환경변수에 설정하세요.")
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error", getpass.GetPassWarning)
            return getpass.getpass(prompt).strip()
    except (getpass.GetPassWarning, EOFError, OSError):
        raise CollectionError(f"숨김 입력을 사용할 수 없습니다. {variable}를 설정하세요.") from None


def read_key(service):
    variable = SERVICES[service][1]
    key = os.getenv(variable) or os.getenv("MFDS_SERVICE_KEY")
    if not key:
        key = prompt_key(f"{variable} 인증키 (입력 숨김): ", variable)
    return normalize_key(key)


def unpack_items(value):
    if value is None or value == "" or value == {}:
        return []
    if isinstance(value, list):
        return [row for part in value for row in unpack_items(part)]
    if isinstance(value, dict):
        return unpack_items(value["item"]) if set(value) == {"item"} else [value]
    raise CollectionError("응답의 품목 목록 형식을 확인할 수 없습니다.")


def decode_page(payload, requested_page):
    # 자료는 JSON으로 요청한다. 포털의 XML 오류 응답도 내용을 출력하지 않고 처리한다.
    if payload.removeprefix(b"\xef\xbb\xbf").lstrip().startswith(b"<"):
        root = ElementTree.fromstring(payload)
        for node in root.iter():
            node.tag = node.tag.split("}")[-1]
        code = root.findtext(".//resultCode")
        if code not in {"00", "0", "0000"}:
            raise CollectionError("API가 요청을 거절했습니다. 해당 서비스의 활용 승인과 키를 확인하세요.")
        body = root.find(".//body")
        if body is None:
            raise CollectionError("API 응답 본문이 없습니다.")
        rows = []
        for record in body.findall("./items/item"):
            rows.append({node.tag: node.text if not len(node) else ElementTree.tostring(node, encoding="unicode")
                         for node in record})
        total = int(body.findtext("totalCount"))
        page = body.findtext("pageNo")
    else:
        obj = json.loads(payload)
        obj = obj.get("response", obj)
        if str(obj["header"]["resultCode"]) not in {"00", "0", "0000"}:
            raise CollectionError("API가 요청을 거절했습니다. 해당 서비스의 활용 승인과 키를 확인하세요.")
        body = obj["body"]
        rows = unpack_items(body.get("items"))
        total = int(body["totalCount"])
        page = body.get("pageNo")
    if total < 0 or (page is not None and int(page) != requested_page):
        raise CollectionError("API가 반환한 전체 건수 또는 페이지 번호가 맞지 않습니다.")
    return rows, total


def get_page(service, key, page=1, page_size=100, *, item_seq=None, opener=None):
    """지정한 공식 조회 기능 한 페이지의 연구 열과 전체 건수를 반환한다."""
    operation, _, filename, id_field = SERVICES[service]
    if page < 1 or not 1 <= page_size <= 100:
        raise CollectionError("페이지 크기는 1~100, 페이지 번호는 1 이상이어야 합니다.")
    key = normalize_key(key)
    params = {"serviceKey": key, "pageNo": page, "numOfRows": page_size, "type": "json"}
    if item_seq is not None:
        if service != "approval_detail" or not re.fullmatch(r"[0-9]+", str(item_seq)):
            raise CollectionError("허가 상세 조회에는 숫자로 된 품목기준코드를 사용하세요.")
        params["item_seq"] = item_seq
    request = Request(HOST + operation + "?" + urlencode(params), headers={"Accept": "application/json"})
    transport = opener or build_opener(NoRedirects()).open
    for attempt in range(3):
        try:
            with transport(request, timeout=45) as response:
                if response.status != 200:
                    raise CollectionError("공식 API에서 정상 응답을 받지 못했습니다.")
                payload = response.read()
            break
        except HTTPError as exc:
            status = exc.code
            exc.close()
            if status not in (429, 500, 502, 503, 504) or attempt == 2:
                raise CollectionError(f"API 요청 실패 (HTTP {status:d}). 활용 승인과 잔여 호출량을 확인하세요.") from None
        except (URLError, TimeoutError, OSError, HTTPException):
            if attempt == 2:
                raise CollectionError("공식 API에 연결할 수 없습니다.") from None
        time.sleep(2 ** attempt)
    try:
        rows, total = decode_page(payload, page)
        fields = SOURCE_COLUMNS[filename]
        selected = []
        for row in rows:
            if not row.get(id_field):
                raise CollectionError("연구 식별 열이 누락된 API 응답입니다.")
            # 서비스 오류나 응답 반사로 키가 결과 열에 들어오면 저장하지 않는다.
            record = {field: row.get(field) for field in fields}
            for value in record.values():
                if value is not None and not isinstance(value, (str, int, float)):
                    raise CollectionError("API 응답 열의 자료형이 달라졌습니다.")
                text = str(value or "")
                if key in text or ("%" in text and key in unquote(text)):
                    raise CollectionError("응답에 인증 정보가 포함되어 중단했습니다.")
            selected.append(record)
        if len(selected) != min(page_size, max(0, total - (page - 1) * page_size)):
            raise CollectionError("전체 건수와 현재 페이지의 행 수가 일치하지 않습니다.")
        return selected, total
    except (AttributeError, KeyError, TypeError, ValueError, ElementTree.ParseError):
        raise CollectionError("응답을 해석할 수 없습니다. 해당 서비스의 활용 승인과 응답 형식을 확인하세요.") from None


def collect_table(service, key, destination, page_size=100):
    _, _, filename, id_field = SERVICES[service]
    detail = service == "approval_detail"
    path = destination / (filename + (".xz" if detail else ".gz"))
    compressed = lzma.open if detail else gzip.open
    # 성분과 묶음 자료는 같은 품목이 여러 행에 나올 수 있다.
    unique_ids = service in {"approval_list", "approval_detail", "shortage"}
    identifiers, pages = set(), set()
    count, page, expected = 0, 1, None
    with compressed(path, "wt", encoding="utf-8", newline="") as output:
        writer = csv.DictWriter(output, SOURCE_COLUMNS[filename])
        writer.writeheader()
        while True:
            records, total = get_page(service, key, page, page_size)
            if expected is None:
                expected = total
            if total != expected:
                raise CollectionError("수집 중 전체 건수가 바뀌었습니다. 새로 수집하세요.")
            signature = hashlib.sha256(json.dumps(records, ensure_ascii=False).encode()).digest()
            if records and signature in pages:
                raise CollectionError("같은 페이지가 반복돼 수집을 중단했습니다.")
            pages.add(signature)
            if unique_ids:
                for row in records:
                    identifier = str(row[id_field])
                    if identifier in identifiers:
                        raise CollectionError("단일 행이어야 하는 식별자가 중복되었습니다.")
                    identifiers.add(identifier)
            writer.writerows(records)
            count += len(records)
            if count == expected:
                return count
            page += 1
            time.sleep(0.35)


def service_keys(selected):
    variables = dict.fromkeys(SERVICES[service][1] for service in selected)
    common = os.getenv("MFDS_SERVICE_KEY")
    missing = [variable for variable in variables if not os.getenv(variable)]
    if not common and len(missing) > 1:
        common = prompt_key("공공데이터포털 공통 인증키 (서비스별로 입력하려면 Enter): ", "MFDS_SERVICE_KEY")
    for variable in variables:
        key = os.getenv(variable) or common
        if not key:
            key = prompt_key(f"{variable} 인증키 (입력 숨김): ", variable)
        variables[variable] = normalize_key(key)
    return {service: variables[SERVICES[service][1]] for service in selected}


def collect_sources(selected, keys):
    directory = ROOT / "data" / "collections"
    directory.mkdir(parents=True, exist_ok=True)
    # 선택한 표를 모두 받은 뒤 한 번에 공개해 중단되거나 섞인 스냅샷을 남기지 않는다.
    with tempfile.TemporaryDirectory(dir=directory) as temp:
        staging = Path(temp) / "snapshot"
        staging.mkdir()
        for service in selected:
            count = collect_table(service, keys[service], staging)
            print(f"{service}: {count:,}행")
        target = directory / datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
        staging.rename(target)
    print(f"저장 위치: {target.relative_to(ROOT)}")
    return target


def prepare_inputs(mode="auto"):
    """다섯 API 표가 모두 들어 있는 한 수집 폴더를 반환한다."""
    if mode not in {"auto", "live", "paper"}:
        raise ValueError(f"알 수 없는 입력 선택: {mode}")
    if mode == "auto":
        candidates = []
        for directory in (ROOT / "data/collections", ROOT / "데이터/새수집"):
            if directory.is_dir():
                candidates.extend(directory.iterdir())
        for folder in sorted(candidates, key=lambda path: path.name, reverse=True):
            if re.fullmatch(r"\d{8}T\d{12}Z", folder.name) and complete_sources(folder):
                return folder
    if mode != "live":
        paper = prepare_paper_sources(required=(mode == "paper"))
        if paper is not None:
            return paper
    selected = list(SERVICES)
    return collect_sources(selected, service_keys(selected))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--service", choices=SERVICES, help="한 조회 기능만 실행")
    parser.add_argument("--check", "--확인", action="store_true", help="첫 페이지 한 건으로 인증과 응답 형식 확인")
    args = parser.parse_args()
    selected = [args.service] if args.service else list(SERVICES)
    keys = service_keys(selected)
    if args.check:
        for service in selected:
            rows, total = get_page(service, keys[service], page_size=1)
            print(f"{service}: 인증 성공, 조회 {len(rows)}행 / 전체 {total:,}행")
    else:
        collect_sources(selected, keys)


if __name__ == "__main__":
    try:
        main()
    except CollectionError as exc:
        raise SystemExit(str(exc)) from None
    except OSError:
        raise SystemExit("수집 파일을 읽거나 쓸 수 없습니다.") from None
