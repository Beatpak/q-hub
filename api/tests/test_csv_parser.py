from pathlib import Path

from services.csv_parser import parse_tc_csv

FIXTURES = Path(__file__).parent / "fixtures"


def test_parses_clean_9_column_csv():
    raw = (FIXTURES / "주문관리_TC.csv").read_bytes()
    result = parse_tc_csv(raw)

    assert len(result.test_cases) > 0
    first = result.test_cases[0]
    assert first.no == 1
    assert first.depth1 == "주문관리"
    assert first.title
    assert "\n" in (first.precondition or "") or first.precondition is not None


def test_parses_enriched_16_column_csv_with_bom_and_hyperlink():
    raw = (FIXTURES / "대시보드_TC.csv").read_bytes()
    result = parse_tc_csv(raw)

    assert len(result.test_cases) > 0
    assert result.source_figma_url is not None
    assert result.source_figma_url.startswith("https://www.figma.com")

    first = result.test_cases[0]
    # HYPERLINK(...) formula must be unwrapped to plain title text
    assert not first.title.startswith("=HYPERLINK")
    assert first.no == 1


def test_multiline_quoted_fields_preserved():
    raw = (FIXTURES / "주문관리_TC.csv").read_bytes()
    result = parse_tc_csv(raw)

    multiline_found = any("\n" in (tc.steps or "") or "\n" in (tc.precondition or "") for tc in result.test_cases)
    assert multiline_found


def test_merged_cell_depth_columns_are_forward_filled():
    """엑셀 병합 셀을 내보낸 CSV는 그룹 첫 행에만 1/2/3Depth가 채워지고 나머지는 빈 칸이다.
    이후 TC 필터/커버리지 집계가 동작하려면 빈 칸을 직전 값으로 채워야 한다."""
    raw = (FIXTURES / "주문관리_TC.csv").read_bytes()
    result = parse_tc_csv(raw)

    assert all(tc.depth1 == "주문관리" for tc in result.test_cases)
    assert not any(tc.depth1 is None for tc in result.test_cases)
    # 3Depth는 소그룹마다 바뀌므로 실제로 값이 이어받아지는지도 확인
    assert result.test_cases[3].depth3 == "주문 상태 표기"
