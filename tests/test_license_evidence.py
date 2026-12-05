from unittest.mock import patch

from first_principles_ai.license_evidence import (
    _license_from_text, inspect_missing_license, inspect_pdf_license,
)


def test_detects_explicit_cc_by_url():
    found = _license_from_text("Licensed under https://creativecommons.org/licenses/by/4.0/")
    assert found[0]["license"] == "cc-by"
    assert found[0]["evidence_type"] == "explicit_license_url"


def test_detects_restrictive_license_instead_of_treating_as_open():
    found = _license_from_text("Creative Commons CC BY-NC 4.0")
    assert any(item["license"] == "cc-by-nc" for item in found)


def test_arabic_generic_mention_is_unclear():
    found = _license_from_text("هذا العمل يخضع لترخيص المشاع الإبداعي")
    assert found[0]["license"] == "unclear"


def test_no_evidence_remains_manual_review():
    with patch("first_principles_ai.license_evidence.inspect_article_page",
               return_value={"evidence": [], "status": "no_explicit_license_found"}):
        result = inspect_missing_license(article_url="https://example.org/article")
    assert result["status"] == "manual_review"
    assert result["decision"] == "not_automatically_accepted"


def test_pdf_missing_is_not_accepted(tmp_path):
    result = inspect_pdf_license(tmp_path / "absent.pdf")
    assert result["status"] == "file_missing"
