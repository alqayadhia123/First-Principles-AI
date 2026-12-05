import hashlib
import json
from pathlib import Path
from unittest.mock import patch

from first_principles_ai.license_verification import (
    normalize_license, verify_article,
)


def test_normalize_supported_license_urls():
    assert normalize_license("https://creativecommons.org/licenses/by/4.0/") == "cc-by"
    assert normalize_license("https://creativecommons.org/licenses/by-sa/4.0/") == "cc-by-sa"
    assert normalize_license("https://creativecommons.org/publicdomain/zero/1.0/") == "cc0"
    assert normalize_license(None) is None


@patch("first_principles_ai.license_verification.openalex_metadata")
@patch("first_principles_ai.license_verification.crossref_metadata")
def test_accept_requires_agreement_and_version_of_record(mock_crossref, mock_openalex):
    mock_crossref.return_value = [{
        "URL": "https://creativecommons.org/licenses/by/4.0/",
        "content-version": "vor", "delay-in-days": 0,
    }]
    mock_openalex.return_value = {"license": "cc-by", "version": "publishedVersion"}
    result = verify_article("10.1234/example")
    assert result["status"] == "accept"


@patch("first_principles_ai.license_verification.openalex_metadata")
@patch("first_principles_ai.license_verification.crossref_metadata")
def test_missing_openalex_license_requires_manual_review(mock_crossref, mock_openalex):
    mock_crossref.return_value = [{
        "URL": "https://creativecommons.org/licenses/by/4.0/",
        "content-version": "vor", "delay-in-days": 0,
    }]
    mock_openalex.return_value = None
    result = verify_article("10.1234/example")
    assert result["status"] == "manual_review"


@patch("first_principles_ai.license_verification.openalex_metadata")
@patch("first_principles_ai.license_verification.crossref_metadata")
def test_embargo_or_accepted_manuscript_does_not_auto_accept(mock_crossref, mock_openalex):
    mock_crossref.return_value = [{
        "URL": "https://creativecommons.org/licenses/by/4.0/",
        "content-version": "am", "delay-in-days": 180,
    }]
    mock_openalex.return_value = {"license": "cc-by"}
    result = verify_article("10.1234/example")
    assert result["status"] == "manual_review"


@patch("first_principles_ai.license_verification.openalex_metadata")
@patch("first_principles_ai.license_verification.crossref_metadata")
def test_conflicting_license_metadata_requires_manual_review(mock_crossref, mock_openalex):
    mock_crossref.return_value = [{
        "URL": "https://creativecommons.org/licenses/by/4.0/",
        "content-version": "vor", "delay-in-days": 0,
    }]
    mock_openalex.return_value = {"license": "cc-by-sa"}
    result = verify_article("10.1234/example")
    assert result["status"] == "manual_review"


@patch("first_principles_ai.license_verification.openalex_metadata")
@patch("first_principles_ai.license_verification.crossref_metadata")
def test_non_allowlisted_license_is_rejected(mock_crossref, mock_openalex):
    mock_crossref.return_value = [{
        "URL": "https://creativecommons.org/licenses/by-nc/4.0/",
        "content-version": "vor", "delay-in-days": 0,
    }]
    mock_openalex.return_value = {"license": "cc-by-nc"}
    result = verify_article("10.1234/example")
    assert result["status"] == "reject"


@patch("first_principles_ai.license_verification.openalex_metadata")
@patch("first_principles_ai.license_verification.crossref_metadata")
def test_pdf_hash_is_recorded_and_missing_file_is_not_fatal(mock_crossref, mock_openalex, tmp_path):
    pdf = tmp_path / "sample.pdf"
    pdf.write_bytes(b"sample-pdf-bytes")
    mock_crossref.return_value = []
    mock_openalex.return_value = None
    result = verify_article("10.1234/example", pdf_path=str(pdf))
    assert result["pdf_sha256"] == hashlib.sha256(b"sample-pdf-bytes").hexdigest()
    missing = verify_article("10.1234/other", pdf_path=str(tmp_path / "missing.pdf"))
    assert "pdf_hash_warning" in missing


def test_journal_license_never_overrides_article_level_evidence():
    with patch("first_principles_ai.license_verification.crossref_metadata", return_value=[]), \
         patch("first_principles_ai.license_verification.openalex_metadata", return_value=None):
        result = verify_article("10.1234/example", journal_license="cc-by")
    assert result["status"] == "manual_review"


def test_missing_metadata_triggers_page_pdf_evidence_fallback():
    with patch("first_principles_ai.license_verification.crossref_metadata", return_value=[]), \
         patch("first_principles_ai.license_verification.openalex_metadata", return_value=None), \
         patch("first_principles_ai.license_evidence.inspect_missing_license",
               return_value={"status": "manual_review", "candidate_evidence_count": 1}) as fallback:
        result = verify_article("10.1234/example", article_url="https://example.org/article")
    fallback.assert_called_once_with(article_url="https://example.org/article", pdf_path=None)
    assert result["status"] == "manual_review"
    assert result["fallback_evidence"]["candidate_evidence_count"] == 1
