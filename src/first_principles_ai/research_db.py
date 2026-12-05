"""SQLite research registry with explicit human license approval and run provenance.

This module stores evidence and experiment metadata. It does not determine legal
permission, repair source text, or execute retrieval experiments.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Sequence

from .arabic_retrieval_experiment import holm_adjust, paired_bootstrap, paired_permutation_p

ROOT = Path(__file__).resolve().parents[2]
SCHEMA = ROOT / "research" / "schema.sql"
SEED = ROOT / "research" / "seed.sql"
METRICS = {"hit", "recall", "mrr", "ndcg"}
SOURCES = {
    "crossref", "openalex", "doaj", "pdf", "article_page",
    "journal_policy", "publisher_email", "manual",
}


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def sha256_file(path: str | Path) -> str:
    digest = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def connect_database(path: str | Path) -> sqlite3.Connection:
    con = sqlite3.connect(path)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA foreign_keys=ON")
    return con


def initialize_database(path: str | Path) -> Path:
    if not SCHEMA.is_file() or not SEED.is_file():
        raise FileNotFoundError("research/schema.sql and research/seed.sql must exist")
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    with connect_database(target) as con:
        con.executescript(SCHEMA.read_text(encoding="utf-8"))
        con.executescript(SEED.read_text(encoding="utf-8"))
    return target


def register_pdf(
    con: sqlite3.Connection,
    pdf_path: str | Path,
    *,
    title: str | None = None,
    split: str = "unassigned",
    provenance_path: str | Path | None = None,
) -> int:
    """Register a PDF as a candidate; provenance JSON is never self-approving."""
    pdf = Path(pdf_path)
    if not pdf.is_file() or pdf.suffix.lower() != ".pdf":
        raise ValueError("pdf_path must point to an existing PDF file")
    if split not in {"dev", "test", "unassigned"}:
        raise ValueError("split must be dev, test, or unassigned")
    digest = sha256_file(pdf)
    stored_path = str(pdf.resolve())
    if provenance_path is None:
        evidence = {"source": "manual", "license_spdx": "UNKNOWN",
                    "confidence": "low", "evidence_text": "No provenance supplied"}
    else:
        evidence = json.loads(Path(provenance_path).read_text(encoding="utf-8"))
        if not isinstance(evidence, dict):
            raise ValueError("provenance JSON must contain an object")
    source = evidence.get("source", "manual")
    license_spdx = evidence.get("license_spdx", "UNKNOWN")
    confidence = evidence.get("confidence", "low")
    if source not in SOURCES:
        raise ValueError(f"unsupported evidence source: {source}")
    if confidence not in {"high", "medium", "low"}:
        raise ValueError("confidence must be high, medium, or low")
    policy = con.execute(
        "SELECT 1 FROM license_policy WHERE spdx=?", (license_spdx,)
    ).fetchone()
    if not policy:
        license_spdx = "UNKNOWN"
        confidence = "low"

    existing = con.execute(
        "SELECT doc_id FROM document WHERE sha256=?", (digest,)
    ).fetchone()
    if existing:
        return int(existing["doc_id"])

    cur = con.execute(
        """INSERT INTO document(title,pdf_path,sha256,split,status)
           VALUES (?,?,?,?,'candidate')""",
        (title or pdf.stem, stored_path, digest, split),
    )
    doc_id = int(cur.lastrowid)
    con.execute(
        """INSERT INTO license_evidence
           (doc_id,source,license_spdx,evidence_text,evidence_url,snapshot_path,
            confidence,human_verified,checked_at)
           VALUES (?,?,?,?,?,?,?,0,?)""",
        (doc_id, source, license_spdx, evidence.get("evidence_text"),
         evidence.get("evidence_url"), evidence.get("snapshot_path"),
         confidence, utc_now()),
    )
    return doc_id


def verify_license_evidence(
    con: sqlite3.Connection, evidence_id: int, *, reviewer: str
) -> None:
    if not reviewer.strip():
        raise ValueError("reviewer must be a non-empty human identifier")
    cur = con.execute(
        """UPDATE license_evidence SET human_verified=1,verified_by=?,checked_at=?
           WHERE evidence_id=?""",
        (reviewer.strip(), utc_now(), evidence_id),
    )
    if cur.rowcount != 1:
        raise ValueError(f"license evidence {evidence_id} not found")


def accept_document(con: sqlite3.Connection, doc_id: int) -> None:
    """Accept only when the schema trigger finds human-verified local-use evidence."""
    cur = con.execute(
        "UPDATE document SET status='accepted' WHERE doc_id=?", (doc_id,)
    )
    if cur.rowcount != 1:
        raise ValueError(f"document {doc_id} not found")


def add_experiment_run(
    con: sqlite3.Connection,
    *,
    exp_id: int,
    condition_id: str,
    repair_id: str,
    chunker_id: str,
    retriever_id: str,
    seed: int,
    k: int,
    split: str,
    git_commit: str,
    environment: dict,
) -> int:
    if not re.fullmatch(r"[0-9a-f]{7,40}", git_commit):
        raise ValueError("git_commit must be a real hexadecimal commit identifier")
    if k < 1 or split not in {"dev", "test"}:
        raise ValueError("k must be positive and split must be dev or test")
    payload = json.dumps(environment, ensure_ascii=False, sort_keys=True)
    cur = con.execute(
        """INSERT INTO experiment_run
           (exp_id,cond_id,repair_id,chunker_id,retriever_id,seed,k,split,
            git_commit,env_json,started_at)
           VALUES (?,?,?,?,?,?,?,?,?,?,?)""",
        (exp_id, condition_id, repair_id, chunker_id, retriever_id, seed,
         k, split, git_commit, payload, utc_now()),
    )
    return int(cur.lastrowid)


def save_query_result(
    con: sqlite3.Connection,
    *,
    run_id: int,
    query_id: int,
    hit: float,
    recall: float,
    mrr: float,
    ndcg: float,
    first_rel_rank: int | None = None,
    latency_ms: float | None = None,
) -> None:
    values = (hit, recall, mrr, ndcg)
    if any(not 0.0 <= value <= 1.0 for value in values):
        raise ValueError("hit, recall, mrr, and ndcg must be in [0,1]")
    if latency_ms is not None and latency_ms < 0:
        raise ValueError("latency_ms must be nonnegative")
    con.execute(
        """INSERT INTO run_query_result
           (run_id,query_id,hit,recall,mrr,ndcg,first_rel_rank,latency_ms)
           VALUES (?,?,?,?,?,?,?,?)""",
        (run_id, query_id, hit, recall, mrr, ndcg, first_rel_rank, latency_ms),
    )


def store_paired_comparison(
    con: sqlite3.Connection,
    *,
    exp_id: int,
    comparison_key: str,
    group_a: str,
    group_b: str,
    metric: str,
    values_a: Sequence[float],
    values_b: Sequence[float],
    bootstrap_iterations: int = 10000,
    permutation_iterations: int = 10000,
    seed: int = 42,
) -> int:
    if metric not in METRICS:
        raise ValueError(f"unsupported metric: {metric}")
    if len(values_a) != len(values_b) or len(values_a) < 5:
        raise ValueError("paired comparison requires at least five matched queries")
    mean_diff, ci_low, ci_high = paired_bootstrap(
        list(values_a), list(values_b), iterations=bootstrap_iterations, seed=seed
    )
    p_raw = paired_permutation_p(
        list(values_a), list(values_b), iterations=permutation_iterations, seed=seed
    )
    con.execute(
        """INSERT INTO stat_test
           (exp_id,comparison_key,group_a,group_b,metric,n_queries,mean_diff,
            ci_low,ci_high,p_raw,p_adj,correction,n_boot)
           VALUES (?,?,?,?,?,?,?,?,?,?,NULL,'holm',?)
           ON CONFLICT(exp_id,comparison_key,metric) DO UPDATE SET
             group_a=excluded.group_a, group_b=excluded.group_b,
             n_queries=excluded.n_queries, mean_diff=excluded.mean_diff,
             ci_low=excluded.ci_low, ci_high=excluded.ci_high,
             p_raw=excluded.p_raw, p_adj=NULL,
             correction=excluded.correction, n_boot=excluded.n_boot""",
        (exp_id, comparison_key, group_a, group_b, metric, len(values_a),
         mean_diff, ci_low, ci_high, p_raw, bootstrap_iterations),
    )
    row = con.execute(
        "SELECT test_id FROM stat_test WHERE exp_id=? AND comparison_key=? AND metric=?",
        (exp_id, comparison_key, metric),
    ).fetchone()
    return int(row["test_id"])


def apply_holm(con: sqlite3.Connection, *, exp_id: int, metric: str) -> None:
    """Apply Holm within one explicitly selected experiment/metric family."""
    if metric not in METRICS:
        raise ValueError(f"unsupported metric: {metric}")
    rows = con.execute(
        "SELECT test_id,p_raw FROM stat_test WHERE exp_id=? AND metric=? ORDER BY test_id",
        (exp_id, metric),
    ).fetchall()
    if not rows:
        return
    adjusted = holm_adjust([float(row["p_raw"]) for row in rows])
    con.executemany(
        "UPDATE stat_test SET p_adj=? WHERE test_id=?",
        [(value, int(row["test_id"])) for row, value in zip(rows, adjusted)],
    )


def main() -> None:
    parser = argparse.ArgumentParser(prog="fpai-research-db")
    sub = parser.add_subparsers(dest="command", required=True)
    init_parser = sub.add_parser("init", help="initialize the research SQLite database")
    init_parser.add_argument("--db", type=Path, default=ROOT / "research.db")
    args = parser.parse_args()
    if args.command == "init":
        print(initialize_database(args.db))


if __name__ == "__main__":
    main()
