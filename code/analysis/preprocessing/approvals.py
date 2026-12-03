"""허가·성분·묶음의약품 원자료를 연결해 분석 대상 품목을 구성한다."""

import argparse
import csv
import gzip
import hashlib
import html
import io
import json
import lzma
import os
import re
import shutil
import sys
from collections import Counter, defaultdict
from decimal import Decimal, InvalidOperation
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import BadZipFile, ZipFile

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "code"))  # 이 파일을 단독 실행할 때도 원래 수집기의 응답 해석기를 사용한다.
from src.api_clients.client import APIError, decode_payload

DATA = ROOT / "data" / "raw"
ARCHIVE = ROOT / "data" / "archive_2026-11-06"
OUT = ROOT / "data" / "results" / "preprocessing"

# 연구에서 읽는 열만 보존한다. 모든 식별자와 용량 문자열은 원문 그대로 읽는다.
SOURCE_COLUMNS = {
    "01_approval_list.csv": (
        "ITEM_SEQ", "ITEM_NAME", "ENTP_NAME", "ENTP_SEQ", "CANCEL_NAME",
        "ITEM_PERMIT_DATE", "CANCEL_DATE", "EDI_CODE", "ITEM_INGR_NAME",
    ),
    "02_ingredients.csv": ("ITEM_SEQ", "MTRAL_CODE", "MTRAL_NM", "QNT", "INGD_UNIT_CD"),
    "03_manufacturing_bundle.csv": (
        "trustIndutyCode", "trustItemName", "trustEntpName", "trustManuf", "trustCancelName",
        "cnsgnItemSeq", "cnsgnItemName", "cnsgnEntpName", "cnsgnManuf", "cnsgnCancelName",
    ),
    "04_shortage_reports.csv": (
        "SHORT_SUPPLY_REPORT_SEQ", "ENTP_SEQ", "ITEM_SEQ", "ITEM_NAME", "SHORT_SUPPLY_EXPT_DATE", "REPORT_DATE",
    ),
    "05_approval_detail_full.csv": (
        "ITEM_SEQ", "ITEM_NAME", "ENTP_NAME", "EDI_CODE", "CANCEL_NAME", "MAKE_MATERIAL_FLAG",
        "MAIN_ITEM_INGR", "MATERIAL_NAME", "CHART", "UD_DOC_DATA", "CNSGN_MANUF",
    ),
}
# 전체 수집 원본에서 각 서비스의 결과를 저장하는 폴더 이름
COLLECTION_SERVICES = {
    "01_approval_list.csv": "approval_list",
    "02_ingredients.csv": "ingredients",
    "03_manufacturing_bundle.csv": "bundle",
    "04_shortage_reports.csv": "shortage",
    "05_approval_detail_full.csv": "approval_detail",
}
DETAIL_PARTS = tuple(f"approval_detail_part_{part:03d}.zip" for part in range(1, 10))
ARCHIVE_FILES = tuple(f"full_{service}.zip" for service in COLLECTION_SERVICES.values()
                      if service != "approval_detail") + DETAIL_PARTS
PRODUCT_COLUMNS = [
    "item_seq", "item_name", "holder_name", "holder_id", "active_code_key",
    "bundle_site_labels", "refined_group_key", "edi_code", "permit_date", "cancel_date",
]


def projection_path(filename, directory=None):
    # 긴 용법용량 문서가 있는 허가상세 표는 XZ로 압축해 개별 파일 크기를 줄인다.
    suffix = ".xz" if filename == "05_approval_detail_full.csv" else ".gz"
    if directory is None:
        directory = Path(os.environ.get("MFDS_INPUT_DIR", DATA))
    return directory / (filename + suffix)


def complete_collection(directory):
    return all((directory / service / "records.jsonl.gz").is_file()
               for service in COLLECTION_SERVICES.values())


def complete_archive(directory, *, check_missing=False):
    missing = [name for name in ARCHIVE_FILES if not (directory / name).is_file()]
    if check_missing and missing and (directory == ARCHIVE or len(missing) < len(ARCHIVE_FILES)):
        raise FileNotFoundError(f"보관 자료 {directory}에 누락된 ZIP: {', '.join(missing)}")
    return not missing


def complete_sources(directory):
    return all(projection_path(name, directory).is_file() for name in SOURCE_COLUMNS)


def prepare_paper_sources(required=True):
    """기존 연구 당시의 다섯 표를 읽거나 보관한 ZIP에서 모두 복원한다."""
    for directory in (DATA, ROOT / "데이터/원자료"):
        if complete_sources(directory):
            return directory
    archive = ROOT / "원자료_2026-11-06_API.zip"
    if not archive.is_file():
        if required:
            raise FileNotFoundError(f"논문 수치를 대조하려면 연구 당시의 표 5개 또는 {archive.name}이 필요합니다.")
        return None
    targets = [projection_path(name, DATA) for name in SOURCE_COLUMNS]
    targets.sort(key=lambda path: not path.exists())
    DATA.mkdir(parents=True, exist_ok=True)
    # 기존의 일부 파일과 버전이 섞이지 않도록 같은 ZIP의 다섯 표를 함께 꺼낸다.
    try:
        with ZipFile(archive) as bundle, TemporaryDirectory(dir=DATA) as temp:
            for target in targets:
                member = f"데이터/원자료/{target.name}"  # 기존 배포 ZIP 내부 경로
                if bundle.namelist().count(member) != 1:
                    raise ValueError(f"{archive.name}에서 {member} 파일 한 개를 찾을 수 없습니다.")
                with bundle.open(member) as source, (Path(temp) / target.name).open("wb") as dest:
                    shutil.copyfileobj(source, dest)
            for target in targets:
                (Path(temp) / target.name).replace(target)
    except BadZipFile as exc:
        raise ValueError(f"{archive.name}이 손상되었습니다. 수집본 ZIP을 다시 확인하세요.") from exc
    return DATA


def project_sources(raw_directory):
    """선택 실행. 같은 스냅샷의 원 CSV 다섯 개에서 배포용 사용 열의 압축본을 다시 만든다."""
    csv.field_size_limit(16_000_000)
    DATA.mkdir(parents=True, exist_ok=True)
    for filename, columns in SOURCE_COLUMNS.items():
        with (raw_directory / filename).open(encoding="utf-8-sig", newline="") as source:
            reader = csv.DictReader(source)
            missing = set(columns).difference(reader.fieldnames or [])
            if missing:
                raise ValueError(f"{filename} 누락 열 {sorted(missing)}")
            path = projection_path(filename, DATA)
            if path.suffix == ".xz":
                output = lzma.open(path, "wb", preset=3)
            else:
                output = gzip.GzipFile(path, "wb", mtime=0)
            with output as compressed:
                with io.TextIOWrapper(compressed, encoding="utf-8", newline="") as stream:
                    writer = csv.DictWriter(stream, columns, extrasaction="ignore")
                    writer.writeheader()
                    writer.writerows(reader)


def archived_pages(archive, service):
    manifest = json.loads(archive.read(f"{service}/manifest.json"))
    count = 0
    for number, page in enumerate(manifest["pages"], 1):
        name = f"page_{number:06d}.response.gz"
        if page["page"] != number or page["file"] != name:
            raise ValueError(f"{service} 보관본의 {number}번째 페이지 순서가 다릅니다.")
        raw = gzip.decompress(archive.read(f"{service}/{name}"))
        if hashlib.sha256(raw).hexdigest() != page["sha256"]:
            raise ValueError(f"{service}/{name}의 SHA-256이 수집 기록과 다릅니다.")
        rows, total = decode_payload(raw)
        if len(rows) != page["rows"] or total != manifest["totalCount"]:
            raise ValueError(f"{service}/{name}의 행 수가 수집 기록과 다릅니다.")
        count += len(rows)
        yield from rows
    if not manifest["complete"] or count != manifest["rows"] or count != manifest["totalCount"]:
        raise ValueError(f"{service} 보관본의 전체 행 수 또는 수집 완료 기록이 다릅니다.")


def archived_rows(directory, service):
    # 새 API 호출 대신 연구 당시에 저장된 응답을 읽는다.
    # 허가상세는 원 응답에서 사용 열을 보존한 당시의 분할 JSONL을 순서대로 읽는다.
    names = DETAIL_PARTS if service == "approval_detail" else (f"full_{service}.zip",)
    total = 0
    for number, name in enumerate(names, 1):
        try:
            with ZipFile(directory / name) as archive:
                if service != "approval_detail":
                    yield from archived_pages(archive, service)
                    return
                if number == 1:
                    manifest = json.loads(archive.read("source_manifest.json"))
                info = json.loads(archive.read("upload_info.json"))
                if info["part"] != number or info["source_file"] != "full_approval_detail.zip":
                    raise ValueError(f"{name}의 원본 파일 또는 분할 번호가 다릅니다.")
                count = 0
                with archive.open("records.jsonl") as records:
                    for line in records:
                        row = json.loads(line)
                        if not isinstance(row, dict):
                            raise ValueError(f"{name}의 {count + 1}번째 행 형식이 다릅니다.")
                        yield row
                        count += 1
                if count != info["rows"]:
                    raise ValueError(f"{name}의 행 수가 분할 기록과 다릅니다.")
                total += count
        except (BadZipFile, EOFError, OSError, KeyError, ValueError, APIError) as exc:
            raise ValueError(f"보관 자료 {name}을 읽을 수 없습니다. {exc}") from exc
    if not manifest.get("complete") or total != manifest.get("rows") or total != manifest.get("totalCount"):
        raise ValueError("허가상세 분할본의 전체 행 수 또는 수집 완료 기록이 다릅니다.")


def source_rows(filename):
    directory = Path(os.environ.get("MFDS_INPUT_DIR", ARCHIVE if ARCHIVE.exists() else DATA))
    service = COLLECTION_SERVICES[filename]
    if complete_archive(directory, check_missing=True):
        for row in archived_rows(directory, service):
            yield project_row(row, filename)
        return
    records = directory / service / "records.jsonl.gz"
    if records.is_file():
        with gzip.open(records, "rt", encoding="utf-8") as stream:
            for line in stream:
                yield project_row(json.loads(line), filename)
        return
    # 긴 허가 상세 문서와 CSV 내부의 줄바꿈을 보존한다.
    path = projection_path(filename, directory)
    opener = lzma.open if path.suffix == ".xz" else gzip.open
    with opener(path, "rt", encoding="utf-8-sig", newline="") as stream:
        yield from csv.DictReader(stream)


def project_row(row, filename):
    return {field: "" if row.get(field) is None else str(row[field])
            for field in SOURCE_COLUMNS[filename]}


# detail_analysis.py의 성분 코드 해석과 경구 고형제 규격 판정.
def NORM(value):
    return " ".join(str(value or "").split())


def codes(s):
    parts = NORM(s).split("|")
    out = []
    for p in parts:
        m = re.fullmatch(r"\[(M\d+)\](.+)", p)
        if not m:
            return None
        out.append((m[1], NORM(m[2])))
    if len(set(c for c, _ in out)) != len(out):
        return None
    return sorted(out)


def xmltext(s):
    return NORM(
        html.unescape(
            re.sub(r"<[^>]+>", " ", str(s or "").replace("<![CDATA[", " ").replace("]]>", " "))
        )
    )


def mg(q, u):
    units = {
        "그램": Decimal(1000),
        "그람": Decimal(1000),
        "g": Decimal(1000),
        "밀리그램": Decimal(1),
        "밀리그람": Decimal(1),
        "mg": Decimal(1),
        "마이크로그램": Decimal(".001"),
        "mcg": Decimal(".001"),
        "μg": Decimal(".001"),
        "ug": Decimal(".001"),
    }
    if NORM(u) not in units or not re.fullmatch(r"(?:\d+(?:\.\d*)?|\.\d+)", NORM(q)):
        return None
    try:
        v = Decimal(NORM(q)) * units[NORM(u)]
    except InvalidOperation:
        return None
    return v if v > 0 else None


def refine(row, ingredient_rows):
    """Conservative one-ingredient, mass-per-unit, text-qualified oral solid subgroup.
    No inference of biological interchangeability, salt equivalence, or immediate release.
    """
    cs = codes(row.get("MAIN_ITEM_INGR"))
    if not cs or len(cs) != 1:
        return None, "not_single_coded_active"
    if len(ingredient_rows) != 1:
        return None, "not_one_ingredient_api_row"
    ir = ingredient_rows[0]
    if NORM(ir.get("MTRAL_CODE")) != cs[0][0]:
        return None, "ingredient_code_disagreement"
    mass = mg(ir.get("QNT"), ir.get("INGD_UNIT_CD"))
    if mass is None:
        return None, "nonpositive_or_nonmass_quantity"
    material = NORM(row.get("MATERIAL_NAME"))
    # Exactly one material block, with a full single-unit basis and same coded ingredient name.
    if material.count("성분명") != 1 or material.count("총량") != 1:
        return None, "multiple_or_unparsed_material_blocks"
    fields = {}
    for bit in material.split("|"):
        if ":" in bit:
            k, v = bit.split(":", 1)
            fields[NORM(k)] = NORM(v)
    if NORM(fields.get("성분명")) != cs[0][1] or NORM(ir.get("MTRAL_NM")) != cs[0][1]:
        return None, "ingredient_name_disagreement"
    if mg(fields.get("분량"), fields.get("단위")) != mass:
        return None, "material_quantity_disagreement"
    basis = NORM(fields.get("총량"))
    bm = re.fullmatch(
        r"(?:이\s*약\s*)?1\s*(정|캡슐)\s*(?:\([^()]+\)|\d+(?:\.\d+)?\s*(?:밀리그램|밀리그람|mg|그램|그람|g))?\s*(?:중)?",
        basis,
    )
    if not bm:
        return None, "unconfirmed_one_unit_basis"
    chart = NORM(row.get("CHART"))
    combined = NORM(row.get("ITEM_NAME")) + " " + chart
    special = r"서방|장용|지속성|지연방출|구강붕해|구강내붕해|붕해정|분산정|츄어블|씹어|설하|트로키|발포|저작|질정|흡입"
    if re.search(special, combined):
        return None, "special_release_or_presentation_marker"
    form = None
    if (
        bm[1] == "정"
        and re.search(r"필름\s*(?:코팅|코트|코오팅)", chart)
        and re.search(r"정(?:제)?", chart)
    ):
        form = "film_coated_tablet_text"
    elif bm[1] == "캡슐" and re.search(r"경질\s*캡슐", chart):
        form = "hard_capsule_text"
    elif bm[1] == "캡슐" and re.search(r"연질\s*캡슐", chart):
        form = "soft_capsule_text"
    if not form:
        return None, "presentation_not_explicit_in_chart"
    ud = xmltext(row.get("UD_DOC_DATA"))
    route = re.search(r"경구\s*(?:로\s*)?투여|경구\s*복용|복용한다|복용합니다", ud)
    if not route:
        return None, "no_oral_dosing_text_marker"
    amount = format(mass.normalize(), "f")
    key = json.dumps(
        [cs[0][0], amount, "mg_per_unit", form, "no_special_marker_observed"],
        ensure_ascii=False,
        separators=(",", ":"),
    )
    return {
        "group_key": key,
        "active_code": cs[0][0],
        "active_name": cs[0][1],
        "amount_mg_per_unit": amount,
        "presentation_rule": form,
        "basis_raw": basis,
        "route_evidence": ud[max(0, route.start() - 60) : route.end() + 100],
        "chart_raw": chart,
        "material_raw": material,
    }, "included"


def observed_sites(approvals):
    # 두 품목 각각 자기 쪽 제조소만 수집한다. 대표품목 제조소를 상대 품목으로 넘기지 않는다.
    records = defaultdict(lambda: defaultdict(set))
    for row in source_rows("03_manufacturing_bundle.csv"):
        for prefix, key in (("trust", "trustIndutyCode"), ("cnsgn", "cnsgnItemSeq")):
            evidence = records[row[key]]
            for suffix in ("ItemName", "Manuf", "CancelName", "EntpName"):
                value = NORM(row[prefix + suffix])
                if value:
                    evidence[suffix].add(value)

    sites = {}
    for item, evidence in records.items():
        approval = approvals.get(item)
        if approval is None or approval["CANCEL_NAME"] != "정상":
            continue
        if evidence["CancelName"] != {"정상"}:
            continue
        if any("수출" in name for name in evidence["ItemName"] | {approval["ITEM_NAME"]}):
            continue
        if evidence["EntpName"] != {NORM(approval["ENTP_NAME"])} or not evidence["Manuf"]:
            continue
        sites[item] = sorted(evidence["Manuf"])
    return sites


def main():
    selected = os.environ.get("MFDS_INPUT_DIR")
    if selected:
        directory = Path(selected)
        if not (complete_archive(directory, check_missing=True)
                or complete_collection(directory) or complete_sources(directory)):
            raise FileNotFoundError(f"선택한 수집 폴더에 API 표 5개가 모두 있어야 합니다: {selected}")
    else:
        os.environ["MFDS_INPUT_DIR"] = str(ARCHIVE if ARCHIVE.exists() else prepare_paper_sources())
    csv.field_size_limit(16_000_000)
    OUT.mkdir(parents=True, exist_ok=True)
    approvals = {}
    for row in source_rows("01_approval_list.csv"):
        if row["ITEM_SEQ"] in approvals:
            raise ValueError("허가목록에 품목기준코드 중복")
        approvals[row["ITEM_SEQ"]] = row

    ingredients = defaultdict(list)
    for row in source_rows("02_ingredients.csv"):
        ingredients[row["ITEM_SEQ"]].append(row)
    sites = observed_sites(approvals)
    stats = Counter()
    reasons = Counter()
    seen = set()
    active_groups = set()
    refined_groups = set()
    with (OUT / "products.csv").open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.DictWriter(stream, PRODUCT_COLUMNS)
        writer.writeheader()
        for detail in source_rows("05_approval_detail_full.csv"):
            item = detail["ITEM_SEQ"]
            if item in seen or item not in approvals:
                raise ValueError(f"허가목록·허가상세 연결 오류 {item}")
            seen.add(item)
            if detail["MAKE_MATERIAL_FLAG"] != "완제의약품":
                continue
            stats["finished_products"] += 1
            if detail["CANCEL_NAME"] != "정상" or "수출" in detail["ITEM_NAME"]:
                continue
            stats["normal_non_export_finished"] += 1
            approval = approvals[item]
            entries = codes(detail["MAIN_ITEM_INGR"]) or []
            active = "|".join(code for code, name in entries)
            refined, reason = refine(detail, ingredients[item])
            group = refined["group_key"] if refined else ""
            reasons[reason] += 1
            if group:
                stats["refined_eligible_products"] += 1
            if item in sites:
                stats["observed_site_products"] += 1
                if active:
                    stats["observed_coded_products"] += 1
                    active_groups.add(active)
                if group:
                    stats["refined_observed_products"] += 1
                    refined_groups.add(group)
            writer.writerow({
                "item_seq": item, "item_name": detail["ITEM_NAME"], "holder_name": approval["ENTP_NAME"],
                "holder_id": approval["ENTP_SEQ"], "active_code_key": active,
                "bundle_site_labels": " | ".join(sites.get(item, [])), "refined_group_key": group,
                "edi_code": approval["EDI_CODE"], "permit_date": approval["ITEM_PERMIT_DATE"],
                "cancel_date": approval["CANCEL_DATE"],
            })
    if seen != approvals.keys():
        raise ValueError("허가목록과 상세파일의 품목기준코드 집합이 다릅니다.")
    summary = dict(stats, detail_rows=len(seen), observed_active_groups=len(active_groups),
                   refined_observed_groups=len(refined_groups), refinement_reasons=dict(sorted(reasons.items())))
    (OUT / "stats.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return summary


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project-from", type=Path, help="같은 수집본의 원 CSV 5개가 있는 폴더")
    args = parser.parse_args()
    if args.project_from:
        project_sources(args.project_from)
        os.environ.setdefault("MFDS_INPUT_DIR", str(DATA))
    print(json.dumps(main(), ensure_ascii=False, indent=2))
