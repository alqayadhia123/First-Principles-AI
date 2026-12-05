import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from api.retrieval import (
    bm25_search,
    evaluate_retrieval,
    handler,
    tokenize,
    validate_payload,
)


def _capture_handler():
    instance = object.__new__(handler)
    captured = {}
    instance.headers = {"Content-Length": "1"}
    instance.rfile = None
    instance._send = lambda status, payload: captured.update(status=status, payload=payload)
    return instance, captured


def test_arabic_tokenizer_normalizes_presentation_forms_and_alef():
    assert tokenize("ﻣﺮﺣﺒﺎ") == tokenize("مرحبا")
    assert tokenize("إدارة") == tokenize("ادارة")


def test_bm25_retrieves_relevant_arabic_document_first():
    documents = [
        {"id": "irrelevant", "text": "مقدمة عن الاقتصاد والتمويل."},
        {"id": "relevant", "text": "تشرح هذه الورقة استخراج النص العربي من ملفات PDF."},
        {"id": "other", "text": "دراسة في علوم الحاسوب."},
    ]
    ranked = bm25_search(documents, "استخراج النص العربي من PDF", k=3)
    assert ranked[0]["id"] == "relevant"
    assert len(ranked) == 3


def test_metrics_are_computed_from_user_qrels():
    documents = [
        {"id": "d1", "text": "arabic pdf extraction and retrieval"},
        {"id": "d2", "text": "climate and agriculture"},
        {"id": "d3", "text": "arabic retrieval evaluation"},
    ]
    queries = [
        {"id": "q1", "text": "arabic retrieval", "relevant_ids": ["d1", "d3"]},
        {"id": "q2", "text": "climate agriculture", "relevant_ids": ["d2"]},
    ]
    result = evaluate_retrieval(documents, queries, k=3)
    assert result["metrics"]["query_count"] == 2
    assert 0 <= result["metrics"]["recall_at_k"] <= 1
    assert 0 <= result["metrics"]["mrr"] <= 1
    assert 0 <= result["metrics"]["ndcg_at_k"] <= 1
    assert result["queries"][0]["retrieved_ids"]


def test_payload_validation_rejects_unknown_qrel_document():
    payload = {
        "documents": [{"id": "d1", "text": "one"}, {"id": "d2", "text": "two"}],
        "queries": [{"id": "q1", "text": "one", "relevant_ids": ["missing"]}],
        "k": 5,
    }
    try:
        validate_payload(payload)
    except ValueError as exc:
        assert "unknown document id" in str(exc)
    else:
        raise AssertionError("unknown qrels id must be rejected")


def test_payload_validation_rejects_duplicate_document_ids():
    payload = {
        "documents": [{"id": "d1", "text": "one"}, {"id": "d1", "text": "two"}],
        "queries": [{"id": "q1", "text": "one", "relevant_ids": ["d1"]}],
    }
    try:
        validate_payload(payload)
    except ValueError as exc:
        assert "Duplicate document id" in str(exc)
    else:
        raise AssertionError("duplicate document IDs must be rejected")


def test_retrieval_health_endpoint():
    instance, captured = _capture_handler()
    instance.do_GET()
    assert captured["status"] == 200
    assert captured["payload"]["retriever"] == "BM25 Okapi"
    assert "MRR" in captured["payload"]["evaluation"]
