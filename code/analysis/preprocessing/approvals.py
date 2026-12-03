"""허가·성분·묶음의약품 원자료를 연결해 분석 대상 품목을 구성한다."""

import argparse
import csv
import gzip
import html
import io
import json
import lzma
import os
import re
import shutil
from collections import Counter, defaultdict
from decimal import Decimal
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import BadZipFile, ZipFile

ROOT = Path(__file__).resolve().parents[3]
DATA = ROOT / "data" / "raw"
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
UNIT_TO_MG = {
    "그램": "1000", "그람": "1000", "g": "1000",
    "밀리그램": "1", "밀리그람": "1", "mg": "1",
    "마이크로그램": "0.001", "mcg": "0.001", "μg": "0.001", "ug": "0.001",
}
UNIT_BASIS = re.compile(
    r"(?:이\s*약\s*)?1\s*(정|캡슐)\s*"
    r"(?:\([^()]+\)|\d+(?:\.\d+)?\s*(?:밀리그램|밀리그람|mg|그램|그람|g))?\s*(?:중)?"
)
SPECIAL = re.compile(r"서방|장용|지속성|지연방출|구강붕해|구강내붕해|붕해정|분산정|츄어블|씹어|설하|트로키|발포|저작|질정|흡입")
ORAL = re.compile(r"경구\s*(?:로\s*)?투여|경구\s*복용|복용한다|복용합니다")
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


def source_rows(filename):
    # 긴 허가 상세 문서와 CSV 내부의 줄바꿈을 보존한다.
    path = projection_path(filename)
    opener = lzma.open if path.suffix == ".xz" else gzip.open
    with opener(path, "rt", encoding="utf-8-sig", newline="") as stream:
        yield from csv.DictReader(stream)


def norm(value):
    return " ".join((value or "").split())


def coded_ingredients(text):
    # 원문 표기에서 모든 성분 코드를 해석할 수 있고 중복 코드가 없을 때만 채택한다.
    entries = []
    for part in norm(text).split("|"):
        match = re.fullmatch(r"\[(M\d+)\](.+)", part)
        if not match:
            return []
        entries.append((match[1], norm(match[2])))
    if len({code for code, name in entries}) != len(entries):
        return []
    return sorted(entries)


def mass_mg(quantity, unit):
    quantity, unit = norm(quantity), norm(unit)
    if unit not in UNIT_TO_MG or not re.fullmatch(r"(?:\d+(?:\.\d*)?|\.\d+)", quantity):
        return None
    amount = Decimal(quantity) * Decimal(UNIT_TO_MG[unit])
    return amount if amount > 0 else None


def refined_group(detail, ingredients, entries):
    """기존 연구의 제외 순서대로 단일 성분·단위당 함량·제형·경구 투여를 확인한다."""
    if len(entries) != 1:
        return "", "not_single_coded_active"
    if len(ingredients) != 1:
        return "", "not_one_ingredient_api_row"

    code, name = entries[0]
    ingredient = ingredients[0]
    if norm(ingredient["MTRAL_CODE"]) != code:
        return "", "ingredient_code_disagreement"
    mass = mass_mg(ingredient["QNT"], ingredient["INGD_UNIT_CD"])
    if mass is None:
        return "", "nonpositive_or_nonmass_quantity"

    material = norm(detail["MATERIAL_NAME"])
    if material.count("성분명") != 1 or material.count("총량") != 1:
        return "", "multiple_or_unparsed_material_blocks"
    fields = {}
    for part in material.split("|"):
        if ":" in part:
            key, value = part.split(":", 1)
            fields[norm(key)] = norm(value)
    if fields.get("성분명") != name or norm(ingredient["MTRAL_NM"]) != name:
        return "", "ingredient_name_disagreement"
    if mass_mg(fields.get("분량"), fields.get("단위")) != mass:
        return "", "material_quantity_disagreement"
    basis = UNIT_BASIS.fullmatch(fields.get("총량", ""))
    if not basis:
        return "", "unconfirmed_one_unit_basis"

    chart = norm(detail["CHART"])
    if SPECIAL.search(norm(detail["ITEM_NAME"]) + " " + chart):
        return "", "special_release_or_presentation_marker"
    if basis[1] == "정" and re.search(r"필름\s*(?:코팅|코트|코오팅)", chart) and re.search(r"정(?:제)?", chart):
        form = "film_coated_tablet_text"
    elif basis[1] == "캡슐" and re.search(r"경질\s*캡슐", chart):
        form = "hard_capsule_text"
    elif basis[1] == "캡슐" and re.search(r"연질\s*캡슐", chart):
        form = "soft_capsule_text"
    else:
        return "", "presentation_not_explicit_in_chart"
    # 허가문서 XML 표지와 CDATA 구획을 걷어내고 경구 투여 문구를 검색한다.
    document = detail["UD_DOC_DATA"].replace("<![CDATA[", " ").replace("]]>", " ")
    plain = norm(html.unescape(re.sub(r"<[^>]+>", " ", document)))
    if not ORAL.search(plain):
        return "", "no_oral_dosing_text_marker"
    key = [code, format(mass.normalize(), "f"), "mg_per_unit", form, "no_special_marker_observed"]
    return json.dumps(key, ensure_ascii=False, separators=(",", ":")), "included"


def observed_sites(approvals):
    # 두 품목 각각 자기 쪽 제조소만 수집한다. 대표품목 제조소를 상대 품목으로 넘기지 않는다.
    records = defaultdict(lambda: defaultdict(set))
    for row in source_rows("03_manufacturing_bundle.csv"):
        for prefix, key in (("trust", "trustIndutyCode"), ("cnsgn", "cnsgnItemSeq")):
            evidence = records[row[key]]
            for suffix in ("ItemName", "Manuf", "CancelName", "EntpName"):
                value = norm(row[prefix + suffix])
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
        if evidence["EntpName"] != {norm(approval["ENTP_NAME"])} or not evidence["Manuf"]:
            continue
        sites[item] = sorted(evidence["Manuf"])
    return sites


def main():
    selected = os.environ.get("MFDS_INPUT_DIR")
    if selected:
        if not complete_sources(Path(selected)):
            raise FileNotFoundError(f"선택한 수집 폴더에 API 표 5개가 모두 있어야 합니다: {selected}")
    else:
        os.environ["MFDS_INPUT_DIR"] = str(prepare_paper_sources())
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
            entries = coded_ingredients(detail["MAIN_ITEM_INGR"])
            active = "|".join(code for code, name in entries)
            group, reason = refined_group(detail, ingredients[item], entries)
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
    print(json.dumps(main(), ensure_ascii=False, indent=2))
