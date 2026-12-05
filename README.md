# First-Principles-AI

An auditable research platform for Arabic document extraction quality, interpretable chunking, and retrieval evaluation.

## Research scope

- Page-level Arabic PDF extraction diagnostics with explicit heuristic flags.
- Structure-aware Arabic/English chunking with heading, paragraph, list, table, and code-fence preservation.
- Reproducible lexical retrieval baselines and evaluation utilities.
- SQLite research registry for provenance, license evidence, extraction runs, quality diagnostics, ground truth, and qrels.
- Bilingual Arabic/English web research workspace for PDF diagnostics, structure-aware chunking, BM25 retrieval evaluation, and browser-local experiment summaries (preview).

## Web research workspace

The Next.js + Vercel Python-function interface currently exposes:
- PDF upload and page-level quality diagnostics (text-layer PDFs; 4 MiB and 30-page limits).
- Structure-aware text chunking with inspectable chunk metadata.\n- BM25 Okapi retrieval evaluation using user-supplied documents, queries, and binary qrels; reports macro Recall@k, MRR, and nDCG@k.\n- Browser-local experiment summaries with JSON export; raw corpus and query text are not included in saved summaries.

PDF and retrieval APIs are stateless: uploaded files, corpus text, and queries are not retained server-side. Experiment summaries live in the current browser's localStorage only. BM25 is the only retrieval backend in this release; dense/hybrid retrieval, OCR, automatic repair, and a validated benchmark are not provided. Diagnostic flags are heuristics, not adjudicated defect labels. See [Web Platform Architecture and Deployment](docs/WEB_PLATFORM.md).

## Python quick start

```bash
python -m pip install -e ".[dev,pdf]"
pytest
python -m first_principles_ai.cli chunk examples/sample_ar.md --max-chars 900
```

## Web quick start

Prerequisites: Node.js 20+, Python 3.11+.

```bash
python -m pip install -e ".[dev,pdf]"
npm install
npm run dev
```

For the combined Next.js and Python-function local runtime, use `vercel dev` after linking a Vercel project. Deployment instructions and operational limits are documented in [docs/WEB_PLATFORM.md](docs/WEB_PLATFORM.md).

## Status and research integrity

The web workspace is a research preview, not a validated production research service. No performance claims are made until benchmark runs with reviewed corpora, ground truth, qrels, and reproducible configurations are recorded. PDF diagnostics do not establish licensing permission. Uploaded documents are not automatically accepted into the research registry.
