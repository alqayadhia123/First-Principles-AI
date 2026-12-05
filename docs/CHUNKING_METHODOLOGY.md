# Chunking methodology — v0.2.0

## Implemented
- Markdown heading hierarchy and section metadata.
- Arabic and Latin sentence boundaries.
- Sentence-aware packing with configurable overlap.
- Atomic preservation of fenced code, tables, and lists.
- Short-tail merge when the merged chunk remains within budget.
- Document ID, chunk index, block kind, and approximate offsets.
- Optional Arabic Unicode preprocessing through `arabic_text.clean_text`.
- Diagnostic reporting for Arabic presentation forms and selected mojibake patterns.
- Optional PDF text scanning via the `pdf` extra.

## Arabic preprocessing contract
Preprocessing is opt-in: use `chunk_document(..., normalize_arabic=True)` or the CLI flag `--normalize-arabic`. The default preserves the source text. The cleaner applies NFKC normalization and optionally removes bidi controls, tatweel, and tashkeel. Diagnostics are heuristic indicators, not proof of encoding corruption.

The implementation intentionally does not reverse lines or guess/re-decode source encodings. Mojibake repair requires knowing the original byte sequence and decoding path; a heuristic reversal can silently corrupt valid text. PDF scanning extracts the PDF text layer only and does not perform OCR.

## Limitations
Character count is a proxy, not tokenizer token count. The Markdown parser is intentionally lightweight. Rule-based sentence splitting can fail on abbreviations, decimals, citations, and OCR noise. Offsets are approximate after overlap and heading attachment; normalization also changes character positions. Atomic blocks can exceed max_chars. Presentation-form detection is based on the original code points. Semantic embeddings are not part of this stage.

## Evaluation protocol
Compare fixed windows, recursive splitting, and this custom splitter on identical documents and questions. Hold retriever, embedding model, top-k, and generator constant. Report Precision@K, Recall@K, MRR, answer correctness, faithfulness, chunk count, length distribution, runtime, and peak memory. Publish per-query results and configuration. Never claim superiority from a single run.

## Ablations
Heading attachment; overlap 0/1/2; table atomicity; character vs tokenizer budget; Arabic punctuation rules; tail merge; Arabic normalization on/off.
