import pytest

from services.tc_generator import TcGenerationError, load_skill_md, parse_llm_output


def test_parse_llm_output_csv_and_questions():
    text = (
        "```csv\n"
        '"No.","제목","1Depth","2Depth","3Depth","사전조건","절차","예상결과","비고"\n'
        '"1","로그인 페이지 진입","로그인","정상 케이스",,"1. 비로그인 상태","1. 메인 URL 접속","로그인 페이지 노출",\n'
        "```\n"
        "```questions\n"
        "# 로그인 요구사항 확인 질문\n"
        "```\n"
    )
    result = parse_llm_output(text)
    assert result.csv_text.startswith('"No.","제목"')
    assert "로그인 페이지 진입" in result.csv_text
    assert result.questions_md == "# 로그인 요구사항 확인 질문"


def test_parse_llm_output_without_questions():
    text = '```csv\n"No.","제목"\n"1","t"\n```\n'
    result = parse_llm_output(text)
    assert result.questions_md is None


def test_parse_llm_output_missing_csv_raises():
    with pytest.raises(TcGenerationError):
        parse_llm_output("CSV 없이 설명만 있는 응답")


def test_load_skill_md_bundled_copy():
    content = load_skill_md()
    assert "qa-testcase-writer" in content
    assert "9컬럼" in content
