"""Figma REST API로 디자인 노드의 텍스트(디스크립션 등)를 가져온다.

FIGMA_TOKEN(개인 액세스 토큰)이 설정된 경우에만 동작한다.
"""
import re
import urllib.parse

from config import settings

_FILE_KEY_RE = re.compile(r"figma\.com/(?:design|file|proto)/([A-Za-z0-9]+)")
_MAX_TEXT_CHARS = 20000


class FigmaFetchError(RuntimeError):
    pass


def parse_figma_url(url: str) -> tuple[str, str | None]:
    """Figma URL에서 (file_key, node_id)를 추출한다. node_id는 API 형식(987:11559)으로 변환."""
    m = _FILE_KEY_RE.search(url)
    if not m:
        raise FigmaFetchError("Figma 링크 형식을 인식할 수 없습니다. (예: https://www.figma.com/design/<key>/...)")
    file_key = m.group(1)

    node_id = None
    query = urllib.parse.urlparse(url).query
    params = urllib.parse.parse_qs(query)
    if params.get("node-id"):
        node_id = params["node-id"][0].replace("-", ":")
    return file_key, node_id


def _collect_text(node: dict, out: list[str]) -> None:
    node_type = node.get("type")
    name = (node.get("name") or "").strip()
    if node_type in ("FRAME", "SECTION", "COMPONENT", "INSTANCE") and name:
        out.append(f"[{name}]")
    if node_type == "TEXT":
        characters = (node.get("characters") or "").strip()
        if characters:
            out.append(characters)
    for child in node.get("children", []):
        _collect_text(child, out)


def fetch_figma_text(url: str) -> str:
    """지정한 Figma 노드(없으면 파일 1페이지)의 텍스트 콘텐츠를 수집해 반환한다."""
    if not settings.figma_token:
        raise FigmaFetchError("FIGMA_TOKEN이 설정되지 않았습니다.")

    import httpx

    file_key, node_id = parse_figma_url(url)
    headers = {"X-Figma-Token": settings.figma_token}

    if node_id:
        api_url = f"https://api.figma.com/v1/files/{file_key}/nodes?ids={urllib.parse.quote(node_id)}"
    else:
        api_url = f"https://api.figma.com/v1/files/{file_key}?depth=3"

    try:
        resp = httpx.get(api_url, headers=headers, timeout=30)
    except httpx.HTTPError as e:
        raise FigmaFetchError(f"Figma API 호출에 실패했습니다: {e}")

    if resp.status_code == 403:
        raise FigmaFetchError("Figma API 인증에 실패했습니다. FIGMA_TOKEN을 확인해주세요.")
    if resp.status_code == 404:
        raise FigmaFetchError("Figma 파일을 찾을 수 없습니다. 링크와 토큰의 파일 접근 권한을 확인해주세요.")
    if resp.status_code != 200:
        raise FigmaFetchError(f"Figma API 오류 (HTTP {resp.status_code})")

    body = resp.json()
    texts: list[str] = []
    if node_id:
        nodes = body.get("nodes") or {}
        entry = nodes.get(node_id)
        if not entry or not entry.get("document"):
            raise FigmaFetchError("Figma 링크의 node-id에 해당하는 노드를 찾을 수 없습니다.")
        _collect_text(entry["document"], texts)
    else:
        document = body.get("document")
        if not document:
            raise FigmaFetchError("Figma 파일 응답에 문서가 없습니다.")
        _collect_text(document, texts)

    combined = "\n".join(texts).strip()
    if not combined:
        raise FigmaFetchError("Figma 노드에서 텍스트를 찾지 못했습니다. 디스크립션이 있는 프레임을 선택했는지 확인해주세요.")
    return combined[:_MAX_TEXT_CHARS]
