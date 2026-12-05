import json
import sqlite3

import pytest

from first_principles_ai.research_db import (
    accept_document,
    apply_holm,
    connect_database,
    add_experiment_run,
    initialize_database,
    register_pdf,
    store_paired_comparison,
    verify_license_evidence,
)


def _database(tmp_path):
    path = initialize_database(tmp_path / "research.sqlite")
    return path, connect_database(path)


def test_initialize_is_idempotent_and_seeds_known_registries(tmp_path):
    path = initialize_database(tmp_path / "research.sqlite")
    initialize_database(path)
    with connect_database(path) as con:
        assert con.execute("SELECT COUNT(*) FROM license_policy").fetchone()[0] >= 9
        assert con.execute("SELECT COUNT(*) FROM corruption_condition").fetchone()[0] == 6
        assert con.execute("SELECT COUNT(*) FROM repair_config").fetchone()[0] == 3
        assert con.execute("SELECT defect_code FROM corruption_condition WHERE cond_id='C1'").fetchone()[0] == "CHARACTER_REVERSAL"
        assert con.execute("SELECT defect_code FROM corruption_condition WHERE cond_id='C4'").fetchone()[0] == "WORD_ORDER_SHUFFLE"
        assert con.execute("SELECT COUNT(*) FROM hypothesis").fetchone()[0] == 3
        assert con.execute("SELECT COUNT(*) FROM annotator").fetchone()[0] == 4
        assert con.execute("SELECT hyp_id FROM experiment WHERE name='E1_reversal_gradient'").fetchone()[0] == "H1"


def test_provenance_json_never_auto_approves_a_document(tmp_path):
    _, con = _database(tmp_path)
    pdf = tmp_path / "sample.pdf"
    pdf.write_bytes(b"%PDF-1.4\n% synthetic test fixture\n")
    provenance = tmp_path / "provenance.json"
    provenance.write_text(json.dumps({
        "source": "doaj",
        "license_spdx": "CC-BY-4.0",
        "confidence": "high",
        "evidence_text": "Test metadata only; requires human verification",
    }), encoding="utf-8")

    doc_id = register_pdf(con, pdf, provenance_path=provenance)
    row = con.execute(
        "SELECT evidence_id,human_verified FROM license_evidence WHERE doc_id=?",
        (doc_id,),
    ).fetchone()
    assert row["human_verified"] == 0
    with pytest.raises(sqlite3.IntegrityError, match="human-verified"):
        accept_document(con, doc_id)

    verify_license_evidence(con, row["evidence_id"], reviewer="reviewer-01")
    accept_document(con, doc_id)
    assert con.execute(
        "SELECT status FROM document WHERE doc_id=?", (doc_id,)
    ).fetchone()["status"] == "accepted"


def test_unknown_license_cannot_be_accepted_even_after_review(tmp_path):
    _, con = _database(tmp_path)
    pdf = tmp_path / "unknown.pdf"
    pdf.write_bytes(b"%PDF-1.4\n")
    doc_id = register_pdf(con, pdf)
    evidence_id = con.execute(
        "SELECT evidence_id FROM license_evidence WHERE doc_id=?", (doc_id,)
    ).fetchone()["evidence_id"]
    verify_license_evidence(con, evidence_id, reviewer="reviewer-01")
    with pytest.raises(sqlite3.IntegrityError, match="human-verified"):
        accept_document(con, doc_id)


def test_ndcg_constraint_rejects_values_above_one(tmp_path):
    _, con = _database(tmp_path)
    pdf = tmp_path / "metrics.pdf"
    pdf.write_bytes(b"%PDF-1.4\\n")
    doc_id = register_pdf(con, pdf)
    query = con.execute(
        "INSERT INTO query_item(doc_id,text,split,status,max_shared_ngram) VALUES (?,?,?,?,?)",
        (doc_id, "سؤال تجريبي", "dev", "approved", 1),
    )
    exp_id = con.execute(
        "SELECT exp_id FROM experiment WHERE name='E1_reversal_gradient'"
    ).fetchone()["exp_id"]
    run_id = add_experiment_run(
        con, exp_id=exp_id, condition_id="C0", repair_id="R0",
        chunker_id="K1", retriever_id="BM25_OWN", seed=42, k=5,
        split="dev", git_commit="a" * 40, environment={"python":"3.11"},
    )
    with pytest.raises(sqlite3.IntegrityError, match="CHECK constraint"):
        con.execute(
            "INSERT INTO run_query_result(run_id,query_id,hit,recall,mrr,ndcg) VALUES (?,?,?,?,?,?)",
            (run_id, query.lastrowid, 1.0, 1.0, 1.0, 1.01),
        )
def test_paired_statistics_upsert_and_holm_family(tmp_path):
    _, con = _database(tmp_path)
    exp_id = con.execute(
        "SELECT exp_id FROM experiment WHERE name='E1_reversal_gradient'"
    ).fetchone()["exp_id"]
    a = [0.9, 0.8, 0.7, 0.9, 0.8, 0.7]
    b = [0.8, 0.7, 0.6, 0.8, 0.7, 0.6]
    first = store_paired_comparison(
        con, exp_id=exp_id, comparison_key="C0_vs_C1",
        group_a="C0", group_b="C1", metric="mrr",
        values_a=a, values_b=b, bootstrap_iterations=200,
        permutation_iterations=200, seed=7,
    )
    second = store_paired_comparison(
        con, exp_id=exp_id, comparison_key="C0_vs_C1",
        group_a="C0", group_b="C1", metric="mrr",
        values_a=a, values_b=b, bootstrap_iterations=200,
        permutation_iterations=200, seed=7,
    )
    assert first == second
    assert con.execute(
        "SELECT COUNT(*) FROM stat_test WHERE exp_id=? AND metric='mrr'",
        (exp_id,),
    ).fetchone()[0] == 1
    apply_holm(con, exp_id=exp_id, metric="mrr")
    row = con.execute(
        "SELECT mean_diff,ci_low,ci_high,p_raw,p_adj FROM stat_test WHERE test_id=?",
        (first,),
    ).fetchone()
    assert row["mean_diff"] == pytest.approx(0.1)
    assert row["ci_low"] <= row["ci_high"]
    assert 0 <= row["p_raw"] <= 1
    assert 0 <= row["p_adj"] <= 1
