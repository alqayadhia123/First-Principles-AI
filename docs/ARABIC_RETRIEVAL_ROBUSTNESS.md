# Arabic retrieval robustness benchmark (BM25)

## Scope

- C0: clean source text.
- C1/C2/C3: reverse characters in seeded 10%/30%/60% samples of lines.
- C4: shuffle word order in a seeded 30% sample.
- C5: substitute available Unicode Arabic presentation forms in a seeded 30% sample.
- C6 is not implemented. Existing Arabic preprocessing performs conservative
  Unicode normalization; it does not reverse text and is not a reversal repair.

## Reproducibility

The seed and exact affected source-line indices are recorded. Outputs:
- per_query.csv: per-question metrics averaged over seeds.
- aggregate_metrics.csv: condition-level means.
- statistical_tests.csv: paired mean differences, bootstrap 95% intervals,
  paired sign-flip permutation p-values, and Holm-adjusted p-values.
- provenance.json: parameters, seeds, affected lines, and limitations.

The BM25 implementation uses Python's standard library only. Gold evidence is
matched against original source lines, and chunk spans retain source-line indices.
Invalid or missing evidence causes a clear error; questions are never silently
discarded.

## Metrics

HitRate@K measures whether at least one relevant chunk appears in the top K.
Recall@K divides relevant chunks retrieved by all relevant chunks for that query.
MRR is the reciprocal rank of the first relevant chunk. nDCG@K uses ideal DCG
derived from the total number of relevant chunks, not only retrieved results.

Statistical comparisons are paired by question. Bootstrap intervals resample
questions; permutation tests use sign flips of per-question differences. Holm
correction covers all reported comparison/metric tests. Interpret inferential
results in light of benchmark size and query sampling.

## Input

questions.json is a UTF-8 JSON array with q, doc, and evidence string fields.
Each doc must identify a .txt file in the documents directory. Evidence must
match at least one source line.

## Run

    python -m first_principles_ai.arabic_retrieval_experiment --demo
    python -m first_principles_ai.arabic_retrieval_experiment --docs data/documents --questions data/questions.json --k 5 --seeds 10 --max-chars 500 --out results/arabic_retrieval_robustness
    pytest

## Limitations

Character reversal is synthetic and does not model every PDF/OCR/encoding failure.
C5 tests compatibility presentation forms, not arbitrary mojibake or wrong byte
decoding; NFKC may normalize these forms by design. BM25 is a lexical baseline:
Dense Retrieval, generation, answer correctness, and RAG faithfulness are out
of scope. The synthetic demo must not be presented as real-world evidence.


## Dataset validity audit (important)

The built-in demo is a **synthetic pipeline smoke test**, not an Arabic retrieval
benchmark. Each generated question contains the exact synthetic evidence marker
(e.g. a document/line identifier) that appears in its target source line. This
creates direct lexical overlap and makes the task substantially easier and
less representative than natural user queries. Results from --demo must not be
used to claim real-world BM25 robustness, Arabic language understanding, or
RAG quality.

C1-C3 measure character reversal of selected lines; C4 measures word-order
shuffling; C5 applies Unicode compatibility presentation forms. Because the
retrieval tokenizer applies NFKC, C5 may be normalized back to ordinary Arabic
characters before indexing. Therefore C5 is a normalization-control condition,
not a general mojibake/encoding-corruption test.

Before research claims, build a manually reviewed corpus with:
- independently authored natural-language questions that do not quote evidence;
- source-level qrels reviewed by at least two annotators or adjudicated;
- multiple relevant passages where appropriate and explicit unanswerable cases;
- provenance (source URL/license/version, collection date, document hash);
- train/dev/test separation by source document to prevent leakage;
- reported corpus size, topic coverage, dialect/register, and annotation agreement.

The CI demo run validates execution and output generation only. It is not
evidence for a performance conclusion.
