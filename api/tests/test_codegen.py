from services.codegen import CodegenInput, generate_maestro_flow, generate_playwright_pytest

TC = CodegenInput(
    no=1,
    title="로그인 성공 시 대시보드 랜딩 확인",
    precondition="1. 가입된 파트너 계정 존재",
    steps="1. 로그인 페이지에서 파트너 계정으로 로그인\n2. 로그인 버튼 클릭",
    expected="'대시보드' 페이지(/main) 화면 전환",
)


def test_playwright_pytest_generation_has_test_function_and_todos():
    code = generate_playwright_pytest(TC)
    assert "def test_tc_001(page):" in code
    assert "page.click(" in code
    assert "TODO_SELECTOR" in code
    assert "expect(page.locator(" in code


def test_maestro_generation_has_flow_structure():
    code = generate_maestro_flow(TC)
    assert "appId: TODO_APP_ID" in code
    assert "- launchApp" in code
    assert "tapOn" in code
    assert "assertVisible" in code
