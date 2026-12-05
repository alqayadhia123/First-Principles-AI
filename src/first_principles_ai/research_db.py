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

from . import pdf_quality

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


PAGE_QUALITY_MIGRATION_COLUMNS = {
    "alphabetic_chars": "INTEGER NOT NULL DEFAULT 0",
    "replacement_control_chars": "INTEGER NOT NULL DEFAULT 0",
    "presentation_chars": "INTEGER NOT NULL DEFAULT 0",
    "presentation_ratio": "REAL NOT NULL DEFAULT 0",
    "mojibake_signals": "INTEGER NOT NULL DEFAULT 0",
    "spaced_letter_runs": "INTEGER NOT NULL DEFAULT 0",
    "glued_long_tokens": "INTEGER NOT NULL DEFAULT 0",
    "tashkeel_line_starts": "INTEGER NOT NULL DEFAULT 0",
    "duplicate_line_ratio": "REAL NOT NULL DEFAULT 0",
    "arabic_integrity_verdict": "TEXT NOT NULL DEFAULT 'unknown'",
    "reversal_heuristic_score": "REAL NOT NULL DEFAULT 0",
    "lam_alef_bad_hits": "INTEGER NOT NULL DEFAULT 0",
    "lam_alef_good_hits": "INTEGER NOT NULL DEFAULT 0",
    "lam_alef_suspicious": "INTEGER NOT NULL DEFAULT 0",
    "encoding_recovery_available": "INTEGER NOT NULL DEFAULT 0",
    "encoding_recovery_encoding": "TEXT NOT NULL DEFAULT ''",
    "flags_json": "TEXT NOT NULL DEFAULT '[]'",
}


def _migrate_page_quality_columns(con: sqlite3.Connection) -> None:
    existing = {
        row["name"] for row in con.execute("PRAGMA table_info(page_quality)")
    }
    for name, definition in PAGE_QUALITY_MIGRATION_COLUMNS.items():
        if name not in existing:
            con.execute(f"ALTER TABLE page_quality ADD COLUMN {name} {definition}")


def initialize_database(path: str | Path) -> Path:
    if not SCHEMA.is_file() or not SEED.is_file():
        raise FileNotFoundError("research/schema.sql and research/seed.sql must exist")
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    with connect_database(target) as con:
        con.executescript(SCHEMA.read_text(encoding="utf-8"))
        _migrate_page_quality_columns(con)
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



def _extractor_version(name: str) -> str:
    if name == "pymupdf":
        try:
            import fitz
        except ImportError as exc:
            raise RuntimeError("Install PDF support with: pip install first-principles-ai[pdf]") from exc
        return str(getattr(fitz, "VersionBind", "unknown"))
    if name == "pdfplumber":
        try:
            import pdfplumber
        except ImportError as exc:
            raise RuntimeError("Install pdfplumber to use this extractor") from exc
        return str(getattr(pdfplumber, "__version__", "unknown"))
    raise ValueError("extractor must be pymupdf or pdfplumber")


def ingest_pdf(
    con: sqlite3.Connection,
    pdf_path: str | Path,
    *,
    title: str | None = None,
    split: str = "unassigned",
    provenance_path: str | Path | None = None,
    extractor: str = "pymupdf",
    min_chars: int = pdf_quality.DEFAULT_MIN_CHARS,
    expected_arabic_ratio: float = 0.15,
    raw_text_dir: str | Path | None = None,
) -> tuple[int, int, dict]:
    """Extract and persist page diagnostics without accepting the document.

    Defect mappings are heuristic flags, never confirmed labels. A PDF remains
    a candidate until a human separately verifies its license evidence.
    """
    pdf = Path(pdf_path)
    if not pdf.is_file() or pdf.suffix.lower() != ".pdf":
        raise ValueError("pdf_path must point to an existing PDF file")
    version = _extractor_version(extractor)
    if min_chars < 0 or not 0 <= expected_arabic_ratio <= 1:
        raise ValueError("invalid page-quality thresholds")

    doc_id = register_pdf(
        con, pdf, title=title, split=split, provenance_path=provenance_path
    )
    params = {
        "extractor": extractor,
        "extractor_version": version,
        "checker_version": "pdf-quality-v0.1.0",
        "min_chars": min_chars,
        "expected_arabic_ratio": expected_arabic_ratio,
    }
    params_json = json.dumps(params, sort_keys=True, separators=(",", ":"))
    con.execute(
        "INSERT OR IGNORE INTO extractor(name,version,notes) VALUES (?,?,?)",
        (extractor, version, "Version reported by installed extraction library"),
    )
    extractor_id = int(con.execute(
        "SELECT extractor_id FROM extractor WHERE name=? AND version=?",
        (extractor, version),
    ).fetchone()["extractor_id"])

    pages = pdf_quality._extract_pages(pdf, extractor)
    page_reports = [
        pdf_quality.analyze_page(
            page_text, index + 1, min_chars=min_chars,
            expected_arabic_ratio=expected_arabic_ratio,
        )
        for index, page_text in enumerate(pages)
    ]
    digest = sha256_file(pdf)
    raw_path = None
    if raw_text_dir is not None:
        output_dir = Path(raw_text_dir)
        output_dir.mkdir(parents=True, exist_ok=True)
        raw_file = output_dir / f"{doc_id}-{digest[:12]}.txt"
        raw_file.write_text(
            "\n\n".join(pages), encoding="utf-8"
        )
        raw_path = str(raw_file.resolve())

    existing = con.execute(
        """SELECT ex_run_id FROM extraction_run
           WHERE doc_id=? AND extractor_id=? AND params_json=?""",
        (doc_id, extractor_id, params_json),
    ).fetchone()
    if existing:
        ex_run_id = int(existing["ex_run_id"])
    else:
        cur = con.execute(
            """INSERT INTO extraction_run
               (doc_id,extractor_id,params_json,raw_text_path)
               VALUES (?,?,?,?)""",
            (doc_id, extractor_id, params_json, raw_path),
        )
        ex_run_id = int(cur.lastrowid)

    if raw_path:
        con.execute(
            "UPDATE extraction_run SET raw_text_path=? WHERE ex_run_id=?",
            (raw_path, ex_run_id),
        )

    defect_mapping = {
        "possible_mojibake_fragments": "MOJIBAKE",
        "arabic_integrity_heuristic_alert": "MOJIBAKE",
        "arabic_presentation_forms": "PRESENTATION_FORMS",
        "possible_disconnected_arabic_letters": "LETTER_SPACING",
        "unusually_long_arabic_tokens": "GLUED_WORDS",
        "low_text_volume_possible_scan_or_sparse_page": "SCANNED_PAGE",
        "possible_lam_alef_order_issue": "LAM_ALEF_SWAP",
    }
    for report in page_reports:
        con.execute(
            """INSERT OR IGNORE INTO page_quality
               (ex_run_id,page_no,chars,arabic_ratio,alphabetic_chars,
                replacement_control_chars,presentation_chars,presentation_ratio,
                mojibake_signals,spaced_letter_runs,glued_long_tokens,
                tashkeel_line_starts,duplicate_line_ratio,arabic_integrity_verdict,
                reversal_heuristic_score,lam_alef_bad_hits,lam_alef_good_hits,
                lam_alef_suspicious,encoding_recovery_available,
                encoding_recovery_encoding,flags_json,status,checker_version)
               VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
            (ex_run_id, report.page, report.chars,
             report.arabic_letter_ratio, report.alphabetic_chars,
             report.replacement_control_chars, report.presentation_chars,
             report.presentation_ratio, report.mojibake_signals,
             report.spaced_letter_runs, report.glued_long_tokens,
             report.tashkeel_line_starts, report.duplicate_line_ratio,
             report.arabic_integrity_verdict, report.reversal_heuristic_score,
             report.lam_alef_bad_hits, report.lam_alef_good_hits,
             report.lam_alef_suspicious, int(report.encoding_recovery_available),
             report.encoding_recovery_encoding,
             json.dumps(report.flags, ensure_ascii=False),
             report.status, "pdf-quality-v0.1.0"),
        )
        pq = con.execute(
            """SELECT pq_id FROM page_quality
               WHERE ex_run_id=? AND page_no=? AND checker_version=?""",
            (ex_run_id, report.page, "pdf-quality-v0.1.0"),
        ).fetchone()
        pq_id = int(pq["pq_id"])
        for flag in report.flags:
            defect_code = defect_mapping.get(flag)
            if defect_code:
                con.execute(
                    """INSERT OR IGNORE INTO page_flag(pq_id,defect_code,score)
                       VALUES (?,?,NULL)""",
                    (pq_id, defect_code),
                )

    con.execute(
        "UPDATE document SET n_pages=? WHERE doc_id=?", (len(pages), doc_id)
    )
    counts = {
        status: sum(report.status == status for report in page_reports)
        for status in ("ok", "warn")
    }
    result = {
        "file": str(pdf),
        "sha256": digest,
        "extractor": extractor,
        "extractor_version": version,
        "page_count": len(pages),
        "status_counts": counts,
        "document_status": (
            "no_text" if not pages or not any(page.strip() for page in pages)
            else ("review_required" if counts["warn"] else "no_flags_detected")
        ),
        "pages": [
            {**pdf_quality.asdict(report)} for report in page_reports
        ],
        "raw_text_path": raw_path,
        "license_status": "candidate_not_accepted",
        "limitations": [
            "Defect flags are heuristic candidates, not human-confirmed labels.",
            "Low text volume is not proof that a page is scanned.",
            "No OCR, automatic repair, or legal license decision is performed.",
        ],
    }
    return doc_id, ex_run_id, result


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

    ingest_parser = sub.add_parser(
        "ingest-pdf", help="extract a PDF and persist page-level quality diagnostics"
    )
    ingest_parser.add_argument("pdf", type=Path)
    ingest_parser.add_argument("--db", type=Path, default=ROOT / "research.db")
    ingest_parser.add_argument("--title")
    ingest_parser.add_argument("--split", choices=("dev", "test", "unassigned"), default="unassigned")
    ingest_parser.add_argument("--provenance", type=Path)
    ingest_parser.add_argument("--extractor", choices=("pymupdf", "pdfplumber"), default="pymupdf")
    ingest_parser.add_argument("--min-chars", type=int, default=pdf_quality.DEFAULT_MIN_CHARS)
    ingest_parser.add_argument("--expected-arabic-ratio", type=float, default=0.15)
    ingest_parser.add_argument("--raw-text-dir", type=Path, default=Path("research-output/raw-text"))

    args = parser.parse_args()
    if args.command == "init":
        print(initialize_database(args.db))
        return
    if args.command == "ingest-pdf":
        if not args.db.exists():
            initialize_database(args.db)
        with connect_database(args.db) as con:
            doc_id, ex_run_id, report = ingest_pdf(
                con, args.pdf, title=args.title, split=args.split,
                provenance_path=args.provenance, extractor=args.extractor,
                min_chars=args.min_chars,
                expected_arabic_ratio=args.expected_arabic_ratio,
                raw_text_dir=args.raw_text_dir,
            )
        print(json.dumps({
            "doc_id": doc_id,
            "ex_run_id": ex_run_id,
            "page_count": report["page_count"],
            "document_status": report["document_status"],
            "license_status": report["license_status"],
            "raw_text_path": report["raw_text_path"],
        }, ensure_ascii=False))


if __name__ == "__main__":
    main()
