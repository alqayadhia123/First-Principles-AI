import pytest

from first_principles_ai.arabic_text import analyze, clean_text, fix_text, scan_pdf, tokens


def test_clean_text_removes_diacritics_tatweel_and_bidi():
    assert clean_text("مُـرْحَبًا\\u200f") == "مرحبا"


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
    original = "مرحبا بالعالم\\nهذا اختبار"
    assert fix_text(original) == original


def test_scan_pdf_missing_dependency_has_actionable_error(monkeypatch):
    # Exercise the public contract without requiring PyMuPDF in the test environment.
    import builtins
    original_import = builtins.__import__

    def blocked(name, *args, **kwargs):
        if name == "fitz":
            raise ImportError("blocked for test")
        return original_import(name, *args, **kwargs)

    monkeypatch.setattr(builtins, "__import__", blocked)
    with pytest.raises(RuntimeError, match="PyMuPDF"):
        scan_pdf("missing.pdf")
