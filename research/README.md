# Research registry (SQLite)

This registry adds a durable, auditable metadata layer to the existing
First-Principles-AI extraction, Arabic-text, chunking, and retrieval modules.
It is deliberately not a second, monolithic PDF/RAG pipeline.

## Initialize

From the repository root:

```bash
python -m first_principles_ai.research_db init --db research.db
```

The schema and seed catalog are in `research/schema.sql` and
`research/seed.sql`. Initialization is idempotent for this schema version.
Back up the database before applying future schema migrations.

## License gate

Registering a PDF creates a `candidate` record and an evidence row. A
`data/provenance/*.json` file is treated as an unverified assertion, not proof.
It never sets `human_verified=1`. A reviewer must inspect the exact article,
version, license scope, third-party exclusions, and source snapshot, then call
`verify_license_evidence(..., reviewer=...)`. Only high/medium evidence for a
policy permitting local use can pass the database acceptance trigger.

The registry records evidence; it is not legal advice and does not make an
automated legal determination. UNKNOWN and all-rights-reserved records cannot
be accepted. Non-commercial and no-derivatives terms are not treated as
redistribution permission.

## Experiment metadata and statistics

The registry stores experiment configurations, immutable Git commit IDs,
environment JSON, query-level metrics, and paired statistical comparisons.
The comparison helper uses paired bootstrap confidence intervals and a paired
sign-flip permutation test. Holm adjustment is applied only within the
explicitly selected `(experiment, metric)` family. Re-running the same
comparison key updates its row instead of silently duplicating it.

The schema constrains hit, recall, MRR, and nDCG to [0,1]. It also requires
registered repair/chunker/retriever configurations and rejects the placeholder
commit value `local`.

## Relationship to the existing experiment engine

The existing `arabic_retrieval_experiment` module remains the executable
synthetic BM25 benchmark and owns its deterministic corruption generators,
per-query output, and provenance artifacts. The registry is a separate
persistence/approval layer; it does not claim to ingest PDFs, create ground
truth, or run dense/hybrid retrieval automatically.

Important distinctions:

- C1-C3 in the existing benchmark currently reverse the characters in selected
  lines. That is not the same transformation as reversing word order. The
  condition description and experiment report must retain that exact meaning.
- C4 is word-order shuffle; C5 applies compatibility presentation forms that
  NFKC may normalize away. Do not call C5 a retrieval defect unless a measured
  downstream effect is demonstrated.
- R2 is a placeholder for human-reviewed repair candidates, not an automatic
  repair algorithm. No dictionary-based R3 is seeded.
- Low page text volume is a review flag, not proof that a page is scanned.
- Qrel-to-chunk mapping by lexical overlap is not implemented by this registry;
  the benchmark's existing evidence-span logic remains separate.

## Tests

```bash
python -m pip install -e ".[dev]"
pytest -q
```

No real PDF corpus, license grant, human qrels, or research finding is supplied
by these seed records. Synthetic CI data must not be presented as empirical
evidence.


## PDF extraction → registry integration

Install the optional extractor and initialize the registry:

```bash
python -m pip install -e ".[dev,pdf]"
fpai-research-db init --db research.db
```

Ingest one PDF as an unapproved candidate:

```bash
fpai-research-db ingest-pdf ./data/pdfs/example.pdf \
  --db research.db \
  --split unassigned \
  --extractor pymupdf \
  --raw-text-dir research-output/raw-text
```

Optional provenance metadata can be supplied with `--provenance path/to/evidence.json`.
It is recorded as an assertion only; it does not verify the license or change
the document's `candidate` status. A human must inspect the source, snapshot,
scope, and exclusions, then explicitly verify the evidence.

The command persists the extractor name/version and parameters, source SHA-256,
page count, per-page character count and Arabic-letter ratio, heuristic page
status, and mapped diagnostic flags. Extracted text is saved as a separate
UTF-8 artifact whose filename includes the document ID and source hash prefix.
Repeated runs with the same document, extractor version, and parameters reuse
the extraction-run row. Different extractor versions or thresholds create a
separate run.

The current mappings are intentionally conservative: low-text pages are
flagged as `SCANNED_PAGE` candidates, not confirmed scans; long tokens are
`GLUED_WORDS` candidates; and lam-alef/mojibake/presentation-form indicators
remain heuristic. The database's `page_flag.score` stays NULL because these
signals have not been calibrated as probabilities.

For an end-to-end smoke test, CI installs `.[dev,pdf]` and creates a tiny
synthetic PDF with a text layer. This verifies extraction and persistence only;
it is not a real Arabic corpus evaluation and does not establish OCR quality.
