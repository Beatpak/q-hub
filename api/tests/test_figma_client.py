import pytest

from services.figma_client import FigmaFetchError, _collect_text, parse_figma_url


def test_parse_figma_url_design_with_node_id():
    url = (
        "https://www.figma.com/design/eXk2uamZKpmxOuQRfpeDTe/"
        "-%ED%8C%8C%ED%8A%B8%EB%84%88%EC%8A%A4?node-id=987-11559&m=dev"
    )
    file_key, node_id = parse_figma_url(url)
    assert file_key == "eXk2uamZKpmxOuQRfpeDTe"
    assert node_id == "987:11559"


def test_parse_figma_url_file_without_node_id():
    file_key, node_id = parse_figma_url("https://www.figma.com/file/abc123XYZ/some-file")
    assert file_key == "abc123XYZ"
    assert node_id is None


def test_parse_figma_url_invalid():
    with pytest.raises(FigmaFetchError):
        parse_figma_url("https://example.com/not-figma")


def test_collect_text_walks_frames_and_text_nodes():
    node = {
        "type": "FRAME",
        "name": "[Description]",
        "children": [
            {"type": "TEXT", "characters": "헤더 및 타이틀 요구사항"},
            {
                "type": "FRAME",
                "name": "상세",
                "children": [{"type": "TEXT", "characters": "타이틀은 페이지별로 변경된다"}],
            },
        ],
    }
    out: list[str] = []
    _collect_text(node, out)
    assert out == [
        "[[Description]]",
        "헤더 및 타이틀 요구사항",
        "[상세]",
        "타이틀은 페이지별로 변경된다",
    ]
