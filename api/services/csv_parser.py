"""tc-writer 스킬이 생성하는 표준 CSV(9컬럼)와, 사내 툴에 업로드되며
BOM/HYPERLINK/워크플로 컬럼이 붙는 확장본(16컬럼)을 모두 헤더 이름 기준으로 파싱한다.
"""
import csv
import io
import re
from dataclasses import dataclass

_HYPERLINK_RE = re.compile(r'^=HYPERLINK\(\s*"([^"]*)"\s*,\s*"(.*)"\s*\)$', re.DOTALL)

# CSV 헤더(한글) -> 내부 필드명
_FIELD_MAP = {
    "No.": "no",
    "제목": "title",
    "1Depth": "depth1",
    "2Depth": "depth2",
    "3Depth": "depth3",
    "사전조건": "precondition",
    "절차": "steps",
    "예상결과": "expected",
    "비고": "notes",
}

REQUIRED_FIELDS = {"no", "title"}


@dataclass
class ParsedTestCase:
    no: int
    title: str
    depth1: str | None
    depth2: str | None
    depth3: str | None
    precondition: str | None
    steps: str | None
    expected: str | None
    notes: str | None


@dataclass
class ParseResult:
    test_cases: list[ParsedTestCase]
    source_figma_url: str | None


class CsvParseError(ValueError):
    pass


def parse_tc_csv(raw_bytes: bytes) -> ParseResult:
    text = raw_bytes.decode("utf-8-sig")  # utf-8-sig strips a leading BOM if present
    rows = list(csv.reader(io.StringIO(text)))
    if not rows:
        raise CsvParseError("빈 CSV 파일입니다.")

    header = rows[0]
    col_index: dict[str, int] = {}
    for idx, raw_h in enumerate(header):
        h = raw_h.strip()
        if h in _FIELD_MAP and _FIELD_MAP[h] not in col_index:
            col_index[_FIELD_MAP[h]] = idx

    missing = REQUIRED_FIELDS - col_index.keys()
    if missing:
        raise CsvParseError(f"CSV 헤더에서 필수 컬럼을 찾을 수 없습니다: {sorted(missing)}")

    test_cases: list[ParsedTestCase] = []
    source_figma_url: str | None = None
    # 엑셀 병합 셀을 CSV로 내보내면 그룹의 첫 행에만 값이 채워지고 나머지는 빈 칸으로 남는다.
    # 열별로 마지막 값을 이어받아(forward-fill) 채운다.
    last_depth: dict[str, str | None] = {"depth1": None, "depth2": None, "depth3": None}

    for row in rows[1:]:
        if not any(cell.strip() for cell in row):
            continue

        def cell(field: str) -> str | None:
            idx = col_index.get(field)
            if idx is None or idx >= len(row):
                return None
            value = row[idx]
            return value if value != "" else None

        title_raw = cell("title") or ""
        link_url, link_title = _extract_hyperlink(title_raw)
        if link_url and source_figma_url is None:
            source_figma_url = link_url

        no_raw = cell("no")
        try:
            no = int(no_raw) if no_raw else len(test_cases) + 1
        except ValueError:
            no = len(test_cases) + 1

        depths: dict[str, str | None] = {}
        for field in ("depth1", "depth2", "depth3"):
            value = cell(field)
            if value is None:
                value = last_depth[field]
            else:
                last_depth[field] = value
            depths[field] = value

        test_cases.append(
            ParsedTestCase(
                no=no,
                title=(link_title or title_raw).strip(),
                depth1=depths["depth1"],
                depth2=depths["depth2"],
                depth3=depths["depth3"],
                precondition=cell("precondition"),
                steps=cell("steps"),
                expected=cell("expected"),
                notes=cell("notes"),
            )
        )

    if not test_cases:
        raise CsvParseError("CSV에서 유효한 테스트케이스 행을 찾을 수 없습니다.")

    return ParseResult(test_cases=test_cases, source_figma_url=source_figma_url)


def _extract_hyperlink(value: str) -> tuple[str | None, str | None]:
    m = _HYPERLINK_RE.match(value.strip())
    if not m:
        return None, None
    return m.group(1), m.group(2)
