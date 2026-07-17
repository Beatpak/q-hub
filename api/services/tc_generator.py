"""요구사항 텍스트를 qa-testcase-writer 스킬(SKILL.md) 기준으로 LLM에 전달해
회사 표준 9컬럼 CSV 테스트케이스를 생성한다.

SKILL.md는 기본적으로 레포에 번들된 사본(api/skills/qa-testcase-writer/SKILL.md)을
사용하고, TC_SKILL_PATH 환경변수로 외부 경로를 지정할 수 있다.
"""
import re
from dataclasses import dataclass
from pathlib import Path

from config import settings

# 닫는 펜스가 없어도(응답 잘림) 본문을 건질 수 있도록 (```|끝) 허용
_CSV_BLOCK_RE = re.compile(r"```csv\s*\n(.*?)(?:```|\Z)", re.DOTALL)
_ANY_BLOCK_RE = re.compile(r"```[^\n]*\n(.*?)(?:```|\Z)", re.DOTALL)
_QUESTIONS_BLOCK_RE = re.compile(r"```questions\s*\n(.*?)(?:```|\Z)", re.DOTALL)
_CSV_HEADER = '"No.","제목"'


class TcGenerationError(RuntimeError):
    pass


@dataclass
class GeneratedTc:
    csv_text: str
    questions_md: str | None


def load_skill_md() -> str:
    path = Path(settings.tc_skill_path)
    if not path.is_absolute():
        path = Path(__file__).resolve().parent.parent / path
    if not path.exists():
        raise TcGenerationError(f"TC 스킬 파일을 찾을 수 없습니다: {path}")
    return path.read_text(encoding="utf-8")


def _build_user_prompt(
    feature_name: str,
    requirement_text: str,
    figma_url: str | None,
    figma_text: str | None = None,
) -> str:
    parts = [
        f"기능명: {feature_name}",
    ]
    if figma_url:
        parts.append(
            f"요구사항 출처(Figma): {figma_url}\n"
            "(질문.md 헤더의 요청 출처에 이 URL을 기재하라.)"
        )
    if figma_text:
        parts.append(
            "Figma 디자인에서 추출한 텍스트(프레임명/디스크립션/화면 문구):\n"
            f"{figma_text}"
        )
    elif figma_url:
        parts.append("(Figma URL 내용은 조회하지 못했다. 아래 요구사항 텍스트만 근거로 사용하라.)")
    parts.append(f"요구사항:\n{requirement_text}")
    parts.append(
        "위 요구사항으로 테스트케이스를 작성하라. 출력 형식:\n"
        "1. 회사 표준 9컬럼 CSV 전체를 ```csv 코드블록 하나에 담아 출력\n"
        "2. 불명확한 요구사항은 별도 질문 문서 대신, 관련 TC의 비고 컬럼에 "
        "'확인 필요: ...' 형식으로 간결히 기재하라\n"
        "3. TC를 하나도 작성할 수 없을 정도로 요구사항이 부족한 경우에만 "
        "```questions 코드블록에 확인 질문을 출력하라\n"
        "코드블록 외의 다른 설명은 출력하지 마라."
    )
    return "\n\n".join(parts)


def generate_tc_csv(feature_name: str, requirement_text: str, figma_url: str | None = None) -> GeneratedTc:
    if not settings.anthropic_api_key:
        raise TcGenerationError(
            "ANTHROPIC_API_KEY가 설정되지 않았습니다. 백엔드 .env에 키를 추가한 뒤 다시 시도해주세요."
        )

    try:
        import anthropic
    except ImportError:
        raise TcGenerationError("anthropic 패키지가 설치되어 있지 않습니다. (pip install anthropic)")

    skill_md = load_skill_md()

    figma_text = None
    if figma_url and settings.figma_token:
        from services.figma_client import FigmaFetchError, fetch_figma_text

        try:
            figma_text = fetch_figma_text(figma_url)
        except FigmaFetchError as e:
            raise TcGenerationError(str(e))

    client = anthropic.Anthropic(api_key=settings.anthropic_api_key)
    try:
        resp = client.messages.create(
            model=settings.tc_generation_model,
            max_tokens=16384,
            system=(
                "너는 QA 테스트케이스 작성 도구다. 아래 스킬 문서의 규칙을 반드시 준수해 "
                "회사 표준 9컬럼 CSV 테스트케이스를 작성한다.\n\n" + skill_md
            ),
            messages=[
                {"role": "user", "content": _build_user_prompt(feature_name, requirement_text, figma_url, figma_text)}
            ],
        )
    except anthropic.APIError as e:
        raise TcGenerationError(f"LLM 호출에 실패했습니다: {e}")

    if resp.stop_reason == "max_tokens":
        raise TcGenerationError(
            "LLM 응답이 최대 길이에서 잘렸습니다. 요구사항을 나눠서(기능 단위로) 생성해주세요."
        )

    text = "".join(block.text for block in resp.content if hasattr(block, "text"))
    return parse_llm_output(text)


def _extract_csv(text: str) -> str | None:
    m = _CSV_BLOCK_RE.search(text)
    if m:
        return m.group(1)

    # 언어 태그 없는 코드블록 중 표준 헤더로 시작하는 것
    for m in _ANY_BLOCK_RE.finditer(text):
        if m.group(1).lstrip().startswith(_CSV_HEADER):
            return m.group(1)

    # 코드블록 없이 CSV를 그대로 출력한 경우: 헤더부터 다음 펜스(또는 끝)까지
    idx = text.find(_CSV_HEADER)
    if idx != -1:
        body = text[idx:]
        fence = body.find("```")
        return body[:fence] if fence != -1 else body

    return None


def parse_llm_output(text: str) -> GeneratedTc:
    q = _QUESTIONS_BLOCK_RE.search(text)
    questions_md = q.group(1).strip() if q else None

    csv_text = _extract_csv(text)
    if csv_text is None:
        if questions_md:
            # CSV 없이 확인 질문만 반환된 경우: 질문을 그대로 사용자에게 보여준다
            raise TcGenerationError(
                "요구사항이 부족해 TC를 생성하지 못했습니다. 아래 확인 질문에 대한 내용을 "
                "요구사항에 보충한 뒤 다시 시도해주세요.\n\n" + questions_md
            )
        raise TcGenerationError("LLM 응답에서 CSV 코드블록을 찾지 못했습니다. 다시 시도해주세요.")
    csv_text = csv_text.strip() + "\n"

    return GeneratedTc(csv_text=csv_text, questions_md=questions_md)
