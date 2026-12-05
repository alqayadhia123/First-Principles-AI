from first_principles_ai.pdf_quality import analyze_page


def test_clean_arabic_page_has_no_flags():
    text = ("هذه فقرة عربية سليمة تحتوي على كلمات واضحة ومترابطة. " * 8)
    result = analyze_page(text, min_chars=50)
    assert result.status == "ok"
    assert result.arabic_letter_ratio > 0.8


def test_replacement_character_is_flagged():
    result = analyze_page(("نص عربي سليم " * 12) + "\ufffd", min_chars=50)
    assert "replacement_or_control_characters" in result.flags
    assert result.status == "warn"


def test_presentation_forms_are_flagged():
    result = analyze_page(("ﻣﺮﺣﺒﺎ " * 20), min_chars=20)
    assert "arabic_presentation_forms" in result.flags


def test_low_text_volume_is_warning_not_automatic_rejection():
    result = analyze_page("عنوان", min_chars=80)
    assert result.status == "warn"
    assert "low_text_volume_possible_scan_or_sparse_page" in result.flags


def test_invalid_thresholds_raise():
    import pytest
    with pytest.raises(ValueError):
        analyze_page("text", expected_arabic_ratio=1.5)
