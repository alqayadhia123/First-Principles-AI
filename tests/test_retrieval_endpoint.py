import io
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from api.retrieval import handler


def _capture_handler(payload=None):
    instance = object.__new__(handler)
    captured = {}
    instance._send = lambda status, value: captured.update(status=status, payload=value)
    if payload is not None:
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        instance.headers = {"Content-Length": str(len(body))}
        instance.rfile = io.BytesIO(body)
    return instance, captured


def _valid_payload():
    return {
        "documents": [
            {"id": "d1", "text": "استخراج النص العربي من ملفات PDF"},
            {"id": "d2", "text": "خوارزمية BM25 تحسب تكرار المصطلحات وطول المستند"},
            {"id": "d3", "text": "أحكام الصلة qrels ومقاييس Recall و MRR"},
        ],
        "queries": [
            {"id": "q1", "text": "استخراج النص العربي PDF", "relevant_ids": ["d1"]},
            {"id": "q2", "text": "BM25 وتكرار المصطلحات", "relevant_ids": ["d2"]},
        ],
        "k": 3,
    }


def test_retrieval_health_endpoint():
    instance, captured = _capture_handler()
    instance.do_GET()
    assert captured["status"] == 200
    assert captured["payload"]["retriever"] == "BM25 Okapi"
    assert captured["payload"]["persistence"] == "stateless"


def test_retrieval_api_returns_metrics_and_per_query_rankings():
    instance, captured = _capture_handler(_valid_payload())
    instance.do_POST()
    assert captured["status"] == 200
    result = captured["payload"]
    assert result["mode"] == "bm25-evaluation"
    assert result["metrics"]["query_count"] == 2
    assert result["metrics"]["document_count"] == 3
    assert set(result["metrics"]) >= {"recall_at_k", "mrr", "ndcg_at_k"}
    assert result["queries"][0]["retrieved_ids"][0] == "d1"
    assert result["queries"][1]["retrieved_ids"][0] == "d2"
    assert result["limitations"]


def test_retrieval_api_rejects_unknown_qrels_ids():
    payload = _valid_payload()
    payload["queries"][0]["relevant_ids"] = ["not-a-document"]
    instance, captured = _capture_handler(payload)
    instance.do_POST()
    assert captured["status"] == 400
    assert "unknown document id" in captured["payload"]["error"]


def test_retrieval_api_rejects_duplicate_document_ids():
    payload = _valid_payload()
    payload["documents"][1]["id"] = "d1"
    instance, captured = _capture_handler(payload)
    instance.do_POST()
    assert captured["status"] == 400
    assert "Duplicate document id" in captured["payload"]["error"]


def test_retrieval_api_rejects_invalid_k():
    payload = _valid_payload()
    payload["k"] = 0
    instance, captured = _capture_handler(payload)
    instance.do_POST()
    assert captured["status"] == 400
    assert "between 1 and 20" in captured["payload"]["error"]
