import pytest

from first_principles_ai.arabic_text import (
    analyze,
    clean_text,
    fix_lam_alef_candidate,
    fix_text,
    scan_pdf,
    tokens,
)


def test_clean_text_removes_diacritics_tatweel_and_bidi():
    assert clean_text("مُـرْحَبًا\u200f") == "مرحبا"


def test_nfkc_normalizes_presentation_forms():
    assert clean_text("ﻻ") == "لا"


def test_tokens_extract_arabic_words():
    assert tokens("Hello مرحبا، بالعالم 123") == ["مرحبا", "بالعالم"]


def test_analyze_short_text_is_insufficient():
    assert analyze("مرحبا").verdict == "insufficient"


def test_analyze_reports_common_mojibake_pattern():
    report = analyze("ظپظٹ " * 8)
    assert report.verdict == "possible_mojibake"
    assert report.forward_mojibake_hits == 8


def test_fix_text_does_not_reverse_words_or_lines():
    original = "مرحبا بالعالم\nهذا اختبار"
    assert fix_text(original) == original


def test_scan_pdf_missing_dependency_has_actionable_error(monkeypatch):
    import builtins
    original_import = builtins.__import__

    def blocked(name, *args, **kwargs):
        if name == "fitz":
            raise ImportError("blocked for test")
        return original_import(name, *args, **kwargs)

    monkeypatch.setattr(builtins, "__import__", blocked)
    with pytest.raises(RuntimeError, match="PyMuPDF"):
        scan_pdf("missing.pdf")


def test_chunker_arabic_normalization_is_opt_in():
    from first_principles_ai.chunking import chunk_document
    source = "مُـرْحَبًا بالعالم."
    preserved = chunk_document(source, normalize_arabic=False, overlap_units=0, min_chars=0)
    normalized = chunk_document(source, normalize_arabic=True, overlap_units=0, min_chars=0)
    assert preserved[0].text == source
    assert normalized[0].text == "مرحبا بالعالم."


def test_lam_alef_candidate_is_review_only_and_preserves_original():
    original = "ظ‡ظ„ظ„ط§"
    result = fix_lam_alef_candidate(original)
    assert result["original"] == original
    assert result["changed"] is True
    assert result["automatic_approval"] is False
    assert result["candidate"] == "ط§ظ„ظ„ظ‡"


def test_lam_alef_candidate_leaves_unmatched_text_unchanged():
    original = "هذا نص عربي طبيعي"
    result = fix_lam_alef_candidate(original)
    assert result["candidate"] == original
    assert result["changed"] is False


def test_analyze_exposes_lam_alef_suspicion_without_repair():
    report = analyze("ط§ط§ظ„")
    assert report.lam_alef_bad_hits > 0
    assert report.lam_alef_suspicious > 0
