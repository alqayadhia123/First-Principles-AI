from first_principles_ai.encoding_recovery import propose_cp1256_to_utf8


def test_known_cp1256_mojibake_sample_produces_review_only_candidate():
    damaged = "ظ…ظ‚ط¯ظ…ط©: ظٹظ‡ط¯ظپ"
    result = propose_cp1256_to_utf8(damaged)
    assert result.candidate == "مقدمة: يهدف"
    assert result.changed is True
    assert result.encoding == "cp1256->utf-8"
    assert result.automatic_approval is False
    assert result.reason == "candidate_requires_human_review"


def test_valid_arabic_text_is_not_changed():
    original = "مقدمة: يهدف هذا البحث إلى دراسة أثر الذكاء الاصطناعي."
    result = propose_cp1256_to_utf8(original)
    assert result.candidate is None
    assert result.changed is False
    assert result.automatic_approval is False


def test_latin_text_is_not_changed():
    original = "A reproducible research workflow."
    result = propose_cp1256_to_utf8(original)
    assert result.candidate is None
    assert result.changed is False


def test_non_string_input_is_rejected():
    import pytest
    with pytest.raises(TypeError):
        propose_cp1256_to_utf8(None)


def test_complete_user_sample_recovers_all_eight_paragraphs():
    from pathlib import Path

    fixture = Path(__file__).parent / "fixtures" / "arabic_cp1256_mojibake_sample.txt"
    damaged = fixture.read_text(encoding="utf-8")
    result = propose_cp1256_to_utf8(damaged)
    assert result.changed is True
    assert result.candidate is not None
    recovered = result.candidate
    assert recovered.startswith("مقدمة: يهدف هذا البحث")
    assert "مشكلة الدراسة: تتمثل المشكلة" in recovered
    assert "عينة مكونة من مئتي طالب" in recovered
    assert "معامل ألفا كرونباخ" in recovered
    assert "وجود أثر إيجابي ذي دلالة إحصائية" in recovered
    assert "التعلم المخصص يحسن دافعية الطلاب" in recovered
    assert "سياسات واضحة لحماية بيانات الطلاب" in recovered
    assert recovered.rstrip().endswith("والكوادر المؤهلة.")
