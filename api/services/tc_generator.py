"""요구사항 텍스트를 qa-testcase-writer 스킬(SKILL.md) 기준으로 LLM에 전달해
회사 표준 9컬럼 CSV 테스트케이스를 생성한다.

SKILL.md는 기본적으로 레포에 번들된 사본(api/skills/qa-testcase-writer/SKILL.md)을
사용하고, TC_SKILL_PATH 환경변수로 외부 경로를 지정할 수 있다.
"""
import re
from dataclasses import dataclass
from pathlib import Path

from config import settings

_CSV_BLOCK_RE = re.compile(r"```csv\s*\n(.*?)```", re.DOTALL)
_QUESTIONS_BLOCK_RE = re.compile(r"```questions\s*\n(.*?)```", re.DOTALL)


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


def _build_user_prompt(feature_name: str, requirement_text: str, figma_url: str | None) -> str:
    parts = [
        f"기능명: {feature_name}",
    ]
    if figma_url:
        parts.append(
            f"요구사항 출처(Figma): {figma_url}\n"
            "(URL 내용은 직접 조회할 수 없다. 아래 요구사항 텍스트만 근거로 사용하고, "
            "질문.md 헤더의 요청 출처에 이 URL을 기재하라.)"
        )
    parts.append(f"요구사항:\n{requirement_text}")
    parts.append(
        "위 요구사항으로 테스트케이스를 작성하라. 출력 형식:\n"
        "1. 회사 표준 9컬럼 CSV 전체를 ```csv 코드블록 하나에 담아 출력\n"
        "2. 불명확한 요구사항 질문(질문.md 내용)이 있으면 ```questions 코드블록에 출력 (없으면 생략)\n"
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

    client = anthropic.Anthropic(api_key=settings.anthropic_api_key)
    try:
        resp = client.messages.create(
            model=settings.tc_generation_model,
            max_tokens=8192,
            system=(
                "너는 QA 테스트케이스 작성 도구다. 아래 스킬 문서의 규칙을 반드시 준수해 "
                "회사 표준 9컬럼 CSV 테스트케이스를 작성한다.\n\n" + skill_md
            ),
            messages=[
                {"role": "user", "content": _build_user_prompt(feature_name, requirement_text, figma_url)}
            ],
        )
    except anthropic.APIError as e:
        raise TcGenerationError(f"LLM 호출에 실패했습니다: {e}")

    text = "".join(block.text for block in resp.content if hasattr(block, "text"))
    return parse_llm_output(text)


def parse_llm_output(text: str) -> GeneratedTc:
    m = _CSV_BLOCK_RE.search(text)
    if not m:
        raise TcGenerationError("LLM 응답에서 CSV 코드블록을 찾지 못했습니다. 다시 시도해주세요.")
    csv_text = m.group(1).strip() + "\n"

    q = _QUESTIONS_BLOCK_RE.search(text)
    questions_md = q.group(1).strip() if q else None
    return GeneratedTc(csv_text=csv_text, questions_md=questions_md)
