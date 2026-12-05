import json
import sys
from pathlib import Path

import fitz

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


def test_pdf_api_parses_multipart_and_analyzes_real_pdf():
    document = fitz.open()
    page = document.new_page()
    page.insert_text((72, 72), "Research PDF extraction test")
    pdf_bytes = document.tobytes()
    document.close()

    boundary = "fpai-test-boundary"
    body = (
        f"--{boundary}\r\n"
        'Content-Disposition: form-data; name="file"; filename="sample.pdf"\r\n'
        "Content-Type: application/pdf\r\n\r\n"
    ).encode("ascii") + pdf_bytes + f"\r\n--{boundary}--\r\n".encode("ascii")

    instance, captured = _capture_handler()
    instance._handle_pdf(body, f"multipart/form-data; boundary={boundary}")

    assert captured["status"] == 200
    payload = captured["payload"]
    assert payload["mode"] == "pdf"
    assert payload["filename"] == "sample.pdf"
    assert payload["page_count"] == 1
    assert payload["total_chars"] > 0
    assert len(payload["sha256"]) == 64
    assert payload["limitations"]
    assert payload["warning_types_count"] == len(payload["warnings"])
    assert isinstance(payload["warning_counts"], dict)
    page_report = payload["pages"][0]
    assert 0.0 <= page_report["arabic_letter_ratio"] <= 1.0
    assert 0.0 <= page_report["presentation_ratio"] <= 1.0
    assert page_report["replacement_chars"] >= 0
    assert page_report["control_chars"] >= 0
    assert page_report["bidi_control_chars"] >= 0


def test_upload_and_page_limits_are_explicit():
    from api.analyze import MAX_PAGES, MAX_UPLOAD_BYTES

    assert MAX_UPLOAD_BYTES == 4 * 1024 * 1024
    assert MAX_PAGES == 30


def test_health_endpoint_confirms_pdf_runtime_dependency():
    instance, captured = _capture_handler()
    instance.path = "/api/analyze"
    instance.do_GET()

    assert captured["status"] == 200
    assert captured["payload"]["status"] == "ok"
    assert captured["payload"]["pdf_dependency"] is True
    assert captured["payload"]["pdf_engine_version"]
