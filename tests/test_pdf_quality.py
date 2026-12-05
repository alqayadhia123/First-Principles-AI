from first_principles_ai.pdf_quality import analyze_page


def test_clean_arabic_page_has_no_flags():
    text = ("هذه فقرة عربية سليمة تحتوي على كلمات واضحة ومترابطة. " * 8)
    result = analyze_page(text, min_chars=50)
    assert result.status == "ok"
    assert result.arabic_letter_ratio > 0.8
    assert result.arabic_integrity_verdict == "ok"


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


def test_common_mojibake_is_reported_as_heuristic_alert():
    result = analyze_page("ظپظٹ " * 10, min_chars=10)
    assert result.mojibake_signals > 0
    assert "arabic_integrity_heuristic_alert" in result.flags


def test_lam_alef_suspicion_is_warning_not_automatic_failure():
    result = analyze_page("ط§ط§ظ„ " * 10, min_chars=10)
    assert result.lam_alef_suspicious > 0
    assert "possible_lam_alef_order_issue" in result.flags
    assert result.status == "warn"


def test_short_text_does_not_become_automatic_rejection():
    result = analyze_page("عنوان قصير", min_chars=100)
    assert result.status == "warn"


def test_cp1256_mojibake_is_flagged_with_review_only_recovery_candidate():
    result = analyze_page("ظ…ظ‚ط¯ظ…ط©: ظٹظ‡ط¯ظپ " * 4, min_chars=10)
    assert result.encoding_recovery_available is True
    assert result.encoding_recovery_encoding == "cp1256->utf-8"
    assert result.mojibake_signals > 0
    assert result.arabic_integrity_verdict == "possible_mojibake"
    assert "encoding_recovery_candidate_available" in result.flags
    assert result.status == "warn"
