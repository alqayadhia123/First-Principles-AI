# First Principles AI — Web Research Workspace

## Product scope

The web workspace is an interactive bilingual (Arabic/English) research preview for the Python research package. It exposes four implemented workflows:

1. **Arabic PDF diagnostics** — upload a text-layer PDF and inspect page-level heuristic signals from `first_principles_ai.pdf_quality.analyze_page`.
2. **Structure-aware chunking** — submit text to the existing `first_principles_ai.chunking.chunk_document` engine and inspect chunk metadata.\n3. **BM25 retrieval evaluation** — submit a document corpus, natural-language queries, and user-authored binary qrels; run the stateless BM25 Okapi baseline and calculate macro Recall@k, MRR, and binary nDCG@k.\n4. **Experiment log** — save metric/configuration summaries in browser `localStorage`, inspect prior runs, delete entries, or export the log as JSON. Raw document/query text is not saved in experiment summaries.

The interface supports Arabic RTL and English LTR. The retrieval tab currently implements BM25 Okapi only; it does not provide dense embeddings, hybrid fusion, OCR, automated repair, or research-grade ground truth.

## Architecture

- Next.js App Router provides the browser UI.
- `api/analyze.py` is a Vercel Python function that imports the existing package from `src/`.\n- `api/retrieval.py` is a stateless Python function implementing BM25 Okapi and qrels-based evaluation with the Python standard library.
- PDF parsing uses PyMuPDF; diagnostics reuse the same Python implementation as the CLI.
- Chunking calls the repository's structure-aware chunker directly.
- The API is stateless. Uploaded files and extracted text are processed in memory and are not written to SQLite or object storage.
- The retrieval API is stateless. Document text and query payloads are processed in memory and are not retained.\n- Experiment summaries are stored only in the current browser profile via `localStorage`; they do not sync across browsers/devices and can be cleared by the user. The summary stores run name, timestamp, engine, corpus/query counts, metrics, cutoff, and whether the input was a synthetic demo or user corpus; it does not store document or query text.\n- No authentication, user accounts, server-side experiment database, or background jobs are included in this preview.

## Upload and processing limits

- PDF size: 4 MiB maximum.
- Page count: 30 maximum per request.
- Text chunk input: 100,000 characters maximum.\n- Retrieval request body: 3 MiB maximum.\n- Retrieval corpus: 2–500 documents and 1–100 queries per request.\n- Total document text: 1,000,000 characters maximum.\n- Retrieval cutoff: k = 1–20.
- The Vercel function is configured for a 10-second maximum duration. Large or image-heavy PDFs may exceed the execution window.
- Scanned pages are not OCR-processed. An empty text layer is reported as low text volume; it is not evidence that the page is blank.

## Research integrity

- Every diagnostic flag is a heuristic candidate, not a confirmed defect label.
- The UI displays thresholds and limitations; users must inspect source pages and adjudicate labels.
- A clean report does not prove that a PDF is error-free.
- A PDF upload does not establish reuse permission. License evidence and human verification remain in the research registry workflow.
- BM25 metrics are computed from user-provided documents, queries, and binary qrels. The platform does not independently verify relevance judgments.\n- Recall@k, MRR, and binary nDCG@k are macro-averaged over submitted queries. The current UI does not calculate confidence intervals, statistical significance, or paired bootstrap estimates.\n- The illustrative demo corpus is synthetic and is labelled as such; it must not be cited as a scientific benchmark.\n- Dense retrieval, hybrid RRF, chunking ablations, corruption sweeps, and benchmark dashboards remain future work.

## Local development

Prerequisites: Python 3.11+, Node.js 20+, npm.

```bash
python -m pip install -e ".[dev,pdf]"
npm install
npm run dev
```

The Next.js UI runs at `http://localhost:3000`. The Python function is hosted by Vercel's local development runtime; use `vercel dev` after linking a Vercel project to test the combined frontend and Python function. Do not run database migrations or add environment variables for this stateless preview.

Quality checks:

```bash
python -m compileall -q src api
pytest -q
npm run typecheck
npm run build
```

## Vercel deployment

1. Create a dedicated Vercel project named `first-principles-ai-research` in the intended team.
2. Import `alqayadhia123/First-Principles-AI` and set the production branch to `main`.
3. Keep the project root at the repository root. Vercel should detect Next.js; `requirements.txt` supplies the Python function dependency.
4. Deploy a preview from `web/research-platform-v0.1.0` first.
5. Verify the UI, `GET /api/analyze`, a small text-layer PDF, and a chunking request before promoting any build to production.

Production deployment is managed through the linked Vercel project. Verify the UI, `GET /api/analyze`, `GET /api/retrieval`, a PDF upload, chunking, and a BM25 request against a preview deployment before promoting changes to production.

## Operational hardening before public research use

- Add authentication and abuse/rate controls if uploads are exposed publicly.
- Consider private object storage only after a retention policy and consent model are defined.
- Add malware scanning and stricter PDF resource limits for untrusted files.
- Add OCR as an explicitly versioned optional pipeline, not an implicit fallback.
- Add a durable job queue for larger documents and record extractor versions/configuration.
- Add reviewer workflows for license verification, defect adjudication, and qrel creation.
- Add integration tests against deployed Vercel preview functions and performance checks on representative Arabic PDFs.
