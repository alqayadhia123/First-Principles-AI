import sqlite3

import pytest

from first_principles_ai import pdf_quality
from first_principles_ai.research_db import (
    connect_database,
    initialize_database,
    ingest_pdf,
)


def test_ingest_pdf_persists_extraction_pages_and_heuristic_flags(tmp_path, monkeypatch):
    db_path = initialize_database(tmp_path / "research.sqlite")
    pdf_path = tmp_path / "arabic.pdf"
    pdf_path.write_bytes(b"%PDF-1.4 synthetic fixture")
    monkeypatch.setattr(
        pdf_quality,
        "_extract_pages",
        lambda path, extractor: [
            "هذا نص عربي يحتوي على معلومات علمية كافية لفحص جودة الاستخراج.",
            "",
        ],
    )

    with connect_database(db_path) as con:
        doc_id, ex_run_id, report = ingest_pdf(
            con, pdf_path, extractor="pymupdf", split="unassigned",
            raw_text_dir=tmp_path / "raw",
        )
        assert report["page_count"] == 2
        assert con.execute(
            "SELECT n_pages FROM document WHERE doc_id=?", (doc_id,)
        ).fetchone()["n_pages"] == 2
        run = con.execute(
            "SELECT raw_text_path FROM extraction_run WHERE ex_run_id=?",
            (ex_run_id,),
        ).fetchone()
        assert (tmp_path / "raw" / f"{doc_id}-{report['sha256'][:12]}.txt").is_file()
        assert run["raw_text_path"].endswith(f"{doc_id}-{report['sha256'][:12]}.txt")
        pages = con.execute(
            "SELECT page_no,status FROM page_quality WHERE ex_run_id=? ORDER BY page_no",
            (ex_run_id,),
        ).fetchall()
        assert [(row["page_no"], row["status"]) for row in pages] == [
            (1, "warn"), (2, "warn")
        ]
        detail = con.execute(
            """SELECT alphabetic_chars,replacement_control_chars,presentation_chars,
                      presentation_ratio,mojibake_signals,spaced_letter_runs,
                      glued_long_tokens,tashkeel_line_starts,duplicate_line_ratio,
                      lam_alef_suspicious,flags_json
               FROM page_quality WHERE ex_run_id=? AND page_no=1""",
            (ex_run_id,),
        ).fetchone()
        assert detail["alphabetic_chars"] > 0
        assert detail["presentation_chars"] == 0
        assert detail["presentation_ratio"] == 0
        assert isinstance(detail["flags_json"], str)
        assert "low_text_volume_possible_scan_or_sparse_page" in detail["flags_json"]
        flags = con.execute(
            """SELECT d.code FROM page_quality p
               JOIN page_flag f ON f.pq_id=p.pq_id
               JOIN defect_type d ON d.code=f.defect_code
               WHERE p.ex_run_id=? AND p.page_no=2""",
            (ex_run_id,),
        ).fetchall()
        assert any(row["code"] == "SCANNED_PAGE" for row in flags)
        assert con.execute(
            "SELECT COUNT(*) FROM license_evidence WHERE doc_id=? AND human_verified=0",
            (doc_id,),
        ).fetchone()[0] == 1
        assert con.execute(
            "SELECT status FROM document WHERE doc_id=?", (doc_id,)
        ).fetchone()["status"] == "candidate"


def test_ingest_pdf_is_idempotent_for_same_extraction_configuration(tmp_path, monkeypatch):
    db_path = initialize_database(tmp_path / "research.sqlite")
    pdf_path = tmp_path / "repeat.pdf"
    pdf_path.write_bytes(b"%PDF-1.4 repeat fixture")
    monkeypatch.setattr(pdf_quality, "_extract_pages", lambda path, extractor: ["نص عربي للاختبار"])
    with connect_database(db_path) as con:
        first = ingest_pdf(con, pdf_path, raw_text_dir=tmp_path / "raw")
        second = ingest_pdf(con, pdf_path, raw_text_dir=tmp_path / "raw")
        assert first[:2] == second[:2]
        assert con.execute("SELECT COUNT(*) FROM extraction_run").fetchone()[0] == 1
        assert con.execute("SELECT COUNT(*) FROM page_quality").fetchone()[0] == 1


def test_ingest_pdf_rejects_unknown_extractor(tmp_path):
    db_path = initialize_database(tmp_path / "research.sqlite")
    pdf_path = tmp_path / "invalid.pdf"
    pdf_path.write_bytes(b"%PDF-1.4 invalid")
    with connect_database(db_path) as con:
        with pytest.raises(ValueError, match="extractor"):
            ingest_pdf(con, pdf_path, extractor="unknown")


def test_real_pymupdf_text_layer_round_trip(tmp_path):
    fitz = pytest.importorskip("fitz")
    pdf_path = tmp_path / "real-text-layer.pdf"
    document = fitz.open()
    page = document.new_page()
    page.insert_text((72, 72), "PDF extraction integration smoke test")
    document.save(pdf_path)
    document.close()

    db_path = initialize_database(tmp_path / "real.sqlite")
    with connect_database(db_path) as con:
        doc_id, ex_run_id, report = ingest_pdf(
            con, pdf_path, min_chars=1, raw_text_dir=tmp_path / "raw"
        )
        assert report["page_count"] == 1
        assert report["extractor"] == "pymupdf"
        raw_path = con.execute(
            "SELECT raw_text_path FROM extraction_run WHERE ex_run_id=?",
            (ex_run_id,),
        ).fetchone()["raw_text_path"]
        assert "PDF extraction integration smoke test" in open(raw_path, encoding="utf-8").read()
        assert con.execute(
            "SELECT n_pages FROM document WHERE doc_id=?", (doc_id,)
        ).fetchone()["n_pages"] == 1
