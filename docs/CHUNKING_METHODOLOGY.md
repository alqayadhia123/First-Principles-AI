# Chunking methodology — v0.1.0

## Implemented
- Markdown heading hierarchy and section metadata.
- Arabic and Latin sentence boundaries.
- Sentence-aware packing with configurable overlap.
- Atomic preservation of fenced code, tables, and lists.
- Short-tail merge when the merged chunk remains within budget.
- Document ID, chunk index, block kind, and approximate offsets.

## Limitations
Character count is a proxy, not tokenizer token count. The Markdown parser is intentionally lightweight. Rule-based sentence splitting can fail on abbreviations, decimals, citations, and OCR noise. Offsets are approximate after overlap and heading attachment. Atomic blocks can exceed max_chars. Semantic embeddings are not part of this stage.

## Evaluation protocol
Compare fixed windows, recursive splitting, and this custom splitter on identical documents and questions. Hold retriever, embedding model, top-k, and generator constant. Report Precision@K, Recall@K, MRR, answer correctness, faithfulness, chunk count, length distribution, runtime, and peak memory. Publish per-query results and configuration. Never claim superiority from a single run.

## Ablations
Heading attachment; overlap 0/1/2; table atomicity; character vs tokenizer budget; Arabic punctuation rules; tail merge.