# Operational definitions: Arabic PDF-to-RAG evaluation

This document distinguishes the research protocol's intended constructs from
what the current synthetic benchmark actually implements.

## Retrieval metrics

For a query (q), let (R_q) be the set of relevant chunks, (L_q^k) the
ranked top-(k) chunks, and (rel_i) the binary relevance of rank (i).

- **Hit@k**: 1 when at least one item in (L_q^k) is relevant; otherwise 0.
- **Recall@k**: (|L_q^k \cap R_q| / |R_q|). If there are no relevant items,
  report 0 and separately flag the query as invalid for evaluation.
- **Precision@k**: relevant retrieved items divided by (k), including
  unfilled ranks in the denominator.
- **Reciprocal Rank (RR)**: (1/r), where (r) is the first relevant rank;
  0 if none is retrieved. **MRR** is the arithmetic mean of RR across queries.
- **Binary nDCG@k**: DCG@k / IDCG@k with binary gains. For graded qrels (0, 1, 2),
  use gain (2^{grade}-1); do not mix binary and graded nDCG in one result table.
- **Recovery ratio**: ((M_{corrupt,repaired}-M_{corrupt,raw}) /
  (M_{clean,identity}-M_{corrupt,raw})). Report N/A when the denominator is
  zero or negative; do not hide negative values or values above 1.

Report query-level values and the number of valid queries. Keep the same query
set across paired comparisons. A missing qrel is not equivalent to a negative
qrel.

## Defect and condition definitions

| Code | Operational meaning | Current implementation status |
|---|---|---|
| C0 | Untouched source text; baseline | Implemented |
| C1 | Reverse every character in the selected 10% of lines | Implemented; not word-order reversal |
| C2 | Same character reversal on 30% of selected lines | Implemented |
| C3 | Same character reversal on 60% of selected lines | Implemented |
| C4 | Shuffle word order within selected 30% of lines while retaining tokens | Implemented |
| C5 | Convert selected 30% of lines to Arabic compatibility presentation forms | Implemented; NFKC should normally neutralize this |
| C6 | Detached diacritics | Not implemented |
| C7 | Intra-/inter-word spacing corruption | Not implemented |
| C8 | UTF-8 decoded as an incompatible single-byte encoding (mojibake) | Not implemented in the benchmark |

C1-C3 currently reverse the entire Unicode string of each selected line
(`line[::-1]`). This is a deliberately severe synthetic transformation and
must not be described as reversing word order. If a future experiment intends
word-order reversal, it needs a separate condition code and generator.

The current benchmark's C5 transformation uses Unicode decomposition metadata
to select presentation forms. Since retrieval normalization applies NFKC,
C5 is a normalization sanity check, not evidence of a robust defect impact.
Preserve pre-normalization detector flags separately from normalized retrieval
text.

## Detection and page quality

- A detector hit is a **flag**, not a confirmed defect. Validation requires
  page-level human labels and TP/FP/FN/TN counts.
- A page with fewer than a threshold number of extracted characters is
  **low-text**. It may be a cover, blank page, figure, or scan; visual review
  is required before labeling it scanned.
- Presentation-form code points are a Unicode property, not proof of retrieval
  failure. Measure their effect before and after normalization.
- Mojibake detection is heuristic. Do not guess an encoding or overwrite source
  text automatically.
- A lam-alef pattern is a repair candidate only. Keep original, candidate,
  diff, source page, reviewer, and approval separately.

## Statistical comparisons

For paired query scores (a_q) and (b_q), define differences (d_q=a_q-b_q).
Report the mean paired difference and a percentile paired-bootstrap 95% CI.
Use a paired sign-flip permutation test for the two-sided p-value, with a fixed
seed and stated iteration count. Apply Holm adjustment within a predeclared
family, such as all C0-vs-corruption comparisons for MRR in E1. Do not apply
Holm across an arbitrary mixture of hypotheses and metrics.

The current benchmark computes binary relevance from evidence spans. Its
results are not graded-Qrel results, even though the registry schema supports
grades 0/1/2. The graded evaluation path remains to be implemented and tested.

## Evidence required before scientific claims

A benchmark run is not a corpus result. Before interpreting effects, retain
PDF SHA-256, license evidence and human decision, extraction version, original
and transformed text hashes, transformation positions, qrel provenance,
query split, code commit, environment, and statistical configuration. Synthetic
CI output must be labeled synthetic and cannot support claims about real Arabic
PDF collections.
