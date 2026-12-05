import json
from pathlib import Path
import pytest
from first_principles_ai.arabic_retrieval_experiment import (
    BM25, CONDITIONS, chunk_lines, corrupt_lines, demo_data, holm_adjust,
    hit_rate_at_k, ndcg_at_k, normalize_for_retrieval, paired_bootstrap,
    paired_permutation_p, recall_at_k, run_experiment, tokenize,
)

def test_arabic_normalization_and_tokenization():
    assert normalize_for_retrieval("مُـرْحَبًا\u200f") == "مرحبا"
    assert "مرحبا" in tokenize("مُـرْحَبًا بالعالم")

def test_character_reversal_is_seeded_and_tracks_lines():
    lines = ["السطر الأول", "السطر الثاني", "السطر الثالث", "السطر الرابع"]
    first, indices = corrupt_lines(lines, "C2", 13)
    second, indices_again = corrupt_lines(lines, "C2", 13)
    assert first == second and indices == indices_again
    assert len(indices) == 1
    assert first[indices[0]] == lines[indices[0]][::-1]

def test_word_shuffle_is_not_character_reversal():
    lines = ["ألف باء جيم دال"]
    transformed, affected = corrupt_lines(lines, "C4", 2)
    assert affected == [0]
    assert sorted(transformed[0].split()) == sorted(lines[0].split())
    assert transformed[0] != lines[0][::-1]

def test_presentation_forms_are_compatibility_normalized():
    original = "السلام عليكم ورحمة الله"
    transformed, affected = corrupt_lines([original], "C5", 0)
    assert affected == [0]
    assert normalize_for_retrieval(transformed[0]) == normalize_for_retrieval(original)

def test_chunk_spans_and_long_atomic_line():
    chunks = chunk_lines("doc.txt", ["one", "two", "x" * 20], max_chars=5, overlap_lines=1)
    assert chunks[0]["start_line"] == 0
    assert chunks[-1]["end_line"] == 2
    assert chunks[-1]["text"] == "x" * 20

def test_bm25_ranks_exact_term_document_first():
    scores = BM25(["الذكاء الاصطناعي والتعلم", "الطاقة المتجددة"]).scores("الذكاء الاصطناعي")
    assert scores[0] > scores[1]

def test_metrics_have_correct_denominators():
    relevance = [1, 0, 1, 0]
    assert hit_rate_at_k(relevance, 2) == 1.0
    assert recall_at_k(relevance, 2, 2) == 0.5
    assert ndcg_at_k([0, 1], 2, 2) == pytest.approx(
        (1 / 1.5849625007) / (1 + 1 / 1.5849625007))

def test_statistical_helpers_and_holm():
    with pytest.raises(ValueError):
        paired_bootstrap([], [])
    with pytest.raises(ValueError):
        paired_permutation_p([1.0], [])
    assert holm_adjust([0.01, 0.04, 0.03]) == pytest.approx([0.03, 0.06, 0.06])

def test_demo_writes_outputs_and_provenance(tmp_path):
    documents, questions = demo_data(n_docs=3, lines_per_doc=8, seed=9)
    result = run_experiment(documents, questions, k=3, seeds=2,
                            max_chars=220, out_dir=tmp_path)
    assert tuple(result["aggregate"]) == CONDITIONS
    for filename in ("per_query.csv", "aggregate_metrics.csv",
                     "statistical_tests.csv", "provenance.json"):
        assert (tmp_path / filename).is_file()
    provenance = json.loads((tmp_path / "provenance.json").read_text(encoding="utf-8"))
    assert provenance["seeds"] == [0, 1]
    assert "C6 omitted" in provenance["repair_status"]

def test_experiment_rejects_missing_evidence(tmp_path):
    documents, questions = demo_data(n_docs=2, lines_per_doc=5)
    questions[0]["evidence"] = "دليل غير موجود"
    with pytest.raises(ValueError, match="evidence not found"):
        run_experiment(documents, questions, out_dir=tmp_path)
