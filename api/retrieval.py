"""Stateless BM25 retrieval and qrels-based evaluation API."""
from __future__ import annotations

import json
import math
import re
import unicodedata
from collections import Counter
from http.server import BaseHTTPRequestHandler

MAX_BODY_BYTES = 3 * 1024 * 1024
MAX_DOCUMENTS = 500
MAX_QUERIES = 100
MAX_TEXT_CHARS = 1_000_000
DEFAULT_K = 5
ARABIC_DIACRITICS = re.compile(r"[\u0610-\u061A\u064B-\u065F\u0670\u06D6-\u06ED]")
TOKEN_PATTERN = re.compile(r"[\w\u0600-\u06FF]+", re.UNICODE)
ALEF_MAP = str.maketrans({"أ": "ا", "إ": "ا", "آ": "ا", "ٱ": "ا", "ى": "ي"})


def tokenize(text: str) -> list[str]:
    """Conservative Arabic-aware lexical normalization for BM25."""
    normalized = unicodedata.normalize("NFKC", text).translate(ALEF_MAP)
    normalized = ARABIC_DIACRITICS.sub("", normalized).replace("ـ", "").lower()
    return TOKEN_PATTERN.findall(normalized)


def bm25_search(documents: list[dict], query: str, *, k: int = DEFAULT_K,
                k1: float = 1.5, b: float = 0.75) -> list[dict]:
    if not documents:
        return []
    tokenized = [tokenize(doc["text"]) for doc in documents]
    doc_freq: Counter[str] = Counter()
    for terms in tokenized:
        doc_freq.update(set(terms))
    n_docs = len(documents)
    avgdl = sum(map(len, tokenized)) / n_docs or 1.0
    query_terms = tokenize(query)
    scored = []
    for doc, terms in zip(documents, tokenized):
        frequencies = Counter(terms)
        score = 0.0
        for term in query_terms:
            tf = frequencies.get(term, 0)
            if not tf:
                continue
            df = doc_freq[term]
            idf = math.log(1.0 + (n_docs - df + 0.5) / (df + 0.5))
            denominator = tf + k1 * (1.0 - b + b * len(terms) / avgdl)
            score += idf * (tf * (k1 + 1.0)) / denominator
        scored.append({
            "id": doc["id"],
            "score": round(score, 8),
            "snippet": doc["text"][:420],
        })
    scored.sort(key=lambda item: (-item["score"], item["id"]))
    return scored[:k]


def _dcg(relevances: list[int]) -> float:
    return sum((2 ** rel - 1) / math.log2(index + 2)
               for index, rel in enumerate(relevances))


def evaluate_retrieval(documents: list[dict], queries: list[dict], *, k: int = DEFAULT_K) -> dict:
    per_query = []
    for query in queries:
        relevant = set(query["relevant_ids"])
        ranked = bm25_search(documents, query["text"], k=max(k, 1))
        ranked_ids = [item["id"] for item in ranked]
        hits = [doc_id for doc_id in ranked_ids if doc_id in relevant]
        first_rank = next((i + 1 for i, doc_id in enumerate(ranked_ids)
                           if doc_id in relevant), None)
        recall = len(hits) / len(relevant) if relevant else 0.0
        reciprocal_rank = 1.0 / first_rank if first_rank else 0.0
        relevance_vector = [1 if doc_id in relevant else 0 for doc_id in ranked_ids]
        ideal = [1] * min(len(relevant), k)
        ideal_dcg = _dcg(ideal)
        ndcg = _dcg(relevance_vector) / ideal_dcg if ideal_dcg else 0.0
        per_query.append({
            "query_id": query["id"],
            "query": query["text"],
            "relevant_count": len(relevant),
            "retrieved_ids": ranked_ids,
            "hits": hits,
            "recall_at_k": round(recall, 6),
            "reciprocal_rank": round(reciprocal_rank, 6),
            "ndcg_at_k": round(ndcg, 6),
            "ranked": ranked,
        })
    count = len(per_query) or 1
    metrics = {
        "recall_at_k": round(sum(row["recall_at_k"] for row in per_query) / count, 6),
        "mrr": round(sum(row["reciprocal_rank"] for row in per_query) / count, 6),
        "ndcg_at_k": round(sum(row["ndcg_at_k"] for row in per_query) / count, 6),
        "query_count": len(per_query),
        "document_count": len(documents),
        "k": k,
    }
    return {"metrics": metrics, "queries": per_query}


def validate_payload(payload: object) -> tuple[list[dict], list[dict], int]:
    if not isinstance(payload, dict):
        raise ValueError("Request body must be a JSON object.")
    documents = payload.get("documents")
    queries = payload.get("queries")
    if not isinstance(documents, list) or not 2 <= len(documents) <= MAX_DOCUMENTS:
        raise ValueError(f"documents must contain 2–{MAX_DOCUMENTS} items.")
    if not isinstance(queries, list) or not 1 <= len(queries) <= MAX_QUERIES:
        raise ValueError(f"queries must contain 1–{MAX_QUERIES} items.")
    seen = set()
    clean_documents = []
    total_chars = 0
    for index, item in enumerate(documents):
        if not isinstance(item, dict):
            raise ValueError(f"documents[{index}] must be an object.")
        doc_id, text = item.get("id"), item.get("text")
        if not isinstance(doc_id, str) or not doc_id.strip() or len(doc_id) > 120:
            raise ValueError(f"documents[{index}].id is invalid.")
        if doc_id in seen:
            raise ValueError(f"Duplicate document id: {doc_id}")
        if not isinstance(text, str) or not text.strip():
            raise ValueError(f"documents[{index}].text must not be empty.")
        seen.add(doc_id)
        total_chars += len(text)
        clean_documents.append({"id": doc_id, "text": text})
    if total_chars > MAX_TEXT_CHARS:
        raise ValueError(f"Total document text exceeds {MAX_TEXT_CHARS:,} characters.")
    clean_queries = []
    query_ids = set()
    for index, item in enumerate(queries):
        if not isinstance(item, dict):
            raise ValueError(f"queries[{index}] must be an object.")
        query_id, text, relevant = item.get("id"), item.get("text"), item.get("relevant_ids")
        if not isinstance(query_id, str) or not query_id.strip() or len(query_id) > 120:
            raise ValueError(f"queries[{index}].id is invalid.")
        if query_id in query_ids:
            raise ValueError(f"Duplicate query id: {query_id}")
        query_ids.add(query_id)
        if not isinstance(text, str) or not text.strip():
            raise ValueError(f"queries[{index}].text must not be empty.")
        if not isinstance(relevant, list) or not relevant:
            raise ValueError(f"queries[{index}].relevant_ids must contain at least one judged document id.")
        if any(not isinstance(value, str) or value not in seen for value in relevant):
            raise ValueError(f"queries[{index}].relevant_ids contains an unknown document id.")
        clean_queries.append({"id": query_id, "text": text, "relevant_ids": list(dict.fromkeys(relevant))})
    k = payload.get("k", DEFAULT_K)
    if not isinstance(k, int) or isinstance(k, bool) or not 1 <= k <= 20:
        raise ValueError("k must be an integer between 1 and 20.")
    return clean_documents, clean_queries, k


class handler(BaseHTTPRequestHandler):
    def _send(self, status: int, payload: object) -> None:
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self) -> None:
        self._send(200, {
            "status": "ok",
            "service": "first-principles-ai-bm25",
            "retriever": "BM25 Okapi",
            "evaluation": ["Recall@k", "MRR", "nDCG@k"],
            "persistence": "stateless",
        })

    def do_POST(self) -> None:
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if length < 1 or length > MAX_BODY_BYTES:
                self._send(413, {"error": "Request body is empty or exceeds the 3 MiB limit."})
                return
            payload = json.loads(self.rfile.read(length).decode("utf-8"))
            documents, queries, k = validate_payload(payload)
            result = evaluate_retrieval(documents, queries, k=k)
            result.update({
                "mode": "bm25-evaluation",
                "retriever": "BM25 Okapi",
                "normalization": "NFKC + conservative Arabic alef/diacritic normalization",
                "limitations": [
                    "Lexical BM25 only; dense and hybrid retrieval are not implemented in this release.",
                    "Binary qrels supplied by the user; relevance judgments are not independently verified.",
                    "Macro-averaged metrics over the submitted queries; no confidence intervals or significance tests.",
                    "No benchmark corpus is bundled and no scientific performance claim is implied.",
                    "This endpoint is stateless; request content is not retained.",
                ],
            })
            self._send(200, result)
        except (ValueError, UnicodeDecodeError, json.JSONDecodeError) as exc:
            self._send(400, {"error": str(exc)})
        except Exception:
            self._send(500, {"error": "Retrieval evaluation failed unexpectedly."})


if __name__ == "__main__":
    from http.server import HTTPServer
    HTTPServer(("127.0.0.1", 8001), handler).serve_forever()
