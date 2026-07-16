"""TC의 절차/예상결과(자연어)를 자동화 코드 스캐폴드로 변환한다.

절차/예상결과는 자유 텍스트이므로 완전 자동화는 불가능하다. 키워드 휴리스틱으로
액션 종류(클릭/입력/이동)를 추정해 TODO placeholder가 포함된 스캐폴드를 만들고,
사람이 셀렉터를 채워 넣는 것을 전제로 한다.
"""
import re
from dataclasses import dataclass

from config import settings

_NUMBERED_LINE_RE = re.compile(r"^\s*\d+\.\s*(.+)$")
_CLICK_KEYWORDS = ("클릭", "탭", "선택", "누르")
_INPUT_KEYWORDS = ("입력", "작성", "타이핑")
_NAV_KEYWORDS = ("진입", "이동", "접속")

SUPPORTED_FRAMEWORKS = ("playwright-pytest", "maestro")


@dataclass
class CodegenInput:
    no: int
    title: str
    precondition: str | None
    steps: str | None
    expected: str | None


def _split_lines(text: str | None) -> list[str]:
    if not text:
        return []
    lines: list[str] = []
    for raw in text.split("\n"):
        raw = raw.strip()
        if not raw:
            continue
        m = _NUMBERED_LINE_RE.match(raw)
        lines.append(m.group(1) if m else raw)
    return lines


def _slug(no: int) -> str:
    return f"tc_{no:03d}"


def generate_playwright_pytest(tc: CodegenInput) -> str:
    steps = _split_lines(tc.steps)
    preconditions = _split_lines(tc.precondition)
    expected = _split_lines(tc.expected)

    lines = [
        "from playwright.sync_api import expect",
        "",
        "",
        f"def test_{_slug(tc.no)}(page):",
        f'    """{tc.title}"""',
    ]
    if preconditions:
        lines.append("    # 사전조건")
        for p in preconditions:
            lines.append(f"    # - {p}")

    lines += [
        "",
        "    # TODO: 실제 base URL/경로로 교체",
        '    page.goto("/")',
        "",
        "    # 절차",
    ]
    for i, step in enumerate(steps, start=1):
        lines.append(f"    # {i}. {step}")
        if any(k in step for k in _CLICK_KEYWORDS):
            lines.append("    # TODO: 셀렉터 확인")
            lines.append('    page.click("TODO_SELECTOR")')
        elif any(k in step for k in _INPUT_KEYWORDS):
            lines.append("    # TODO: 셀렉터 확인")
            lines.append('    page.fill("TODO_SELECTOR", "TODO_VALUE")')
        elif any(k in step for k in _NAV_KEYWORDS):
            lines.append("    # TODO: 실제 경로로 교체")
            lines.append('    page.goto("TODO_PATH")')
        else:
            lines.append("    # TODO: 액션 구현")

    if expected:
        lines.append("")
        lines.append("    # 예상결과")
        for e in expected:
            lines.append(f"    # - {e}")
            lines.append("    # TODO: 셀렉터/조건 확인")
            lines.append('    expect(page.locator("TODO_SELECTOR")).to_be_visible()')

    return "\n".join(lines) + "\n"


def generate_maestro_flow(tc: CodegenInput) -> str:
    steps = _split_lines(tc.steps)
    expected = _split_lines(tc.expected)

    lines = [
        f"# {tc.title}",
        "appId: TODO_APP_ID",
        "---",
        "- launchApp",
    ]
    for i, step in enumerate(steps, start=1):
        lines.append(f"# {i}. {step}")
        if any(k in step for k in _CLICK_KEYWORDS):
            lines.append('- tapOn: "TODO_SELECTOR"')
        elif any(k in step for k in _INPUT_KEYWORDS):
            lines.append('- inputText: "TODO_VALUE"')
        else:
            lines.append("# TODO: 액션 구현")

    for e in expected:
        lines.append(f"# 예상결과: {e}")
        lines.append('- assertVisible: "TODO_SELECTOR"')

    return "\n".join(lines) + "\n"


def generate_code(tc: CodegenInput, framework: str) -> str:
    if framework not in SUPPORTED_FRAMEWORKS:
        raise ValueError(f"지원하지 않는 프레임워크입니다: {framework}")

    if settings.anthropic_api_key:
        llm_code = _try_generate_with_llm(tc, framework)
        if llm_code:
            return llm_code

    if framework == "playwright-pytest":
        return generate_playwright_pytest(tc)
    return generate_maestro_flow(tc)


def _try_generate_with_llm(tc: CodegenInput, framework: str) -> str | None:
    """ANTHROPIC_API_KEY가 설정된 경우에만 시도하는 선택적 보강 경로.
    실패하면 None을 반환해 규칙 기반 생성으로 폴백한다."""
    try:
        import anthropic
    except ImportError:
        return None

    fallback = generate_playwright_pytest(tc) if framework == "playwright-pytest" else generate_maestro_flow(tc)
    prompt = (
        f"다음 QA 테스트케이스를 {framework} 자동화 코드로 정교화해줘. "
        f"셀렉터를 알 수 없는 부분은 TODO 주석으로 남겨줘.\n\n"
        f"제목: {tc.title}\n사전조건: {tc.precondition}\n절차: {tc.steps}\n예상결과: {tc.expected}\n\n"
        f"아래는 규칙 기반으로 만든 초안이야. 이 구조를 참고해서 더 구체화해줘:\n{fallback}"
    )
    try:
        client = anthropic.Anthropic(api_key=settings.anthropic_api_key)
        resp = client.messages.create(
            model="claude-opus-4-8",
            max_tokens=1024,
            messages=[{"role": "user", "content": prompt}],
        )
        text = "".join(block.text for block in resp.content if hasattr(block, "text"))
        return text.strip() or None
    except Exception:
        return None
