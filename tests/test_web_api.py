import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from api.analyze import handler


def _capture_handler():
    instance = object.__new__(handler)
    captured = {}
    instance._send = lambda status, payload: captured.update(
        status=status, payload=payload
    )
    return instance, captured


def test_chunk_api_uses_existing_structure_aware_engine():
    instance, captured = _capture_handler()
    source = "## العنوان\n\nفقرة عربية أولى.\n\n## قسم آخر\n\nفقرة ثانية."
    instance._handle_chunk(json.dumps({
        "text": source,
        "max_chars": 900,
        "overlap_units": 1,
    }).encode("utf-8"))

    assert captured["status"] == 200
    payload = captured["payload"]
    assert payload["mode"] == "chunk"
    assert payload["method"] == "structure-aware"
    assert payload["chunk_count"] == len(payload["chunks"])
    assert payload["chunks"]
    assert payload["chunks"][0]["section_path"] == ["العنوان"]


def test_chunk_api_rejects_empty_text():
    instance, _ = _capture_handler()
    try:
        instance._handle_chunk(b'{"text":"   "}')
    except ValueError as exc:
        assert "أدخل نصاً صالحاً" in str(exc)
    else:
        raise AssertionError("empty text should be rejected")


def test_upload_and_page_limits_are_explicit():
    from api.analyze import MAX_PAGES, MAX_UPLOAD_BYTES

    assert MAX_UPLOAD_BYTES == 4 * 1024 * 1024
    assert MAX_PAGES == 30
