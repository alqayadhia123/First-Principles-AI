# Arabic retrieval robustness — CI demo execution report

**Execution date:** 2026-12-05  
**Branch:** `research/chunking-engine-v0.1.0`  
**Executed commit:** `e81641bdb5aa78bea0aab39439c10886ac2569d1`  
**GitHub Actions run:** [47552219965](https://github.com/alqayadhia123/First-Principles-AI/actions/runs/47552219965)  
**Artifact:** `arabic-retrieval-demo-results` (artifact ID `15946475562`; expires 2027-03-05)

## Execution evidence

- Editable package installation: passed.
- Unit tests: **26 passed in 3.08 seconds**.
- Demo: completed successfully.
- Questions evaluated: **24**.
- Seeds: **0, 1, 2**.
- Conditions: C0–C5.
- Output artifact uploaded successfully; contains `aggregate_metrics.csv`,
  `per_query.csv`, `statistical_tests.csv`, and `provenance.json`.

## Observed demo metrics

| Condition | HitRate@5 | Recall@5 | MRR | nDCG@5 |
|---|---:|---:|---:|---:|
| C0 clean | 1.0000 | 0.9861 | 1.0000 | 0.9855 |
| C1 10% character reversal | 0.9028 | 0.8796 | 0.9052 | 0.8835 |
| C2 30% character reversal | 0.6806 | 0.6620 | 0.6859 | 0.6607 |
| C3 60% character reversal | 0.4861 | 0.4769 | 0.4905 | 0.4675 |
| C4 30% word shuffle | 1.0000 | 0.9861 | 1.0000 | 0.9855 |
| C5 presentation forms | 1.0000 | 0.9861 | 1.0000 | 0.9855 |

## Statistical output (exploratory only)

The paired comparisons show a difference for C0 versus C2/C3 after Holm
adjustment in this synthetic run. C0 versus C1 does not remain significant
after Holm adjustment. C0 versus C4/C5 is unchanged in this demo.

These p-values and confidence intervals describe only the generated 24-query
demo and must not be generalized to real Arabic corpora.

## Dataset validity findings

1. The demo creates eight synthetic documents with 24 lines each and 24
   questions.
2. Each question contains the exact generated evidence marker used in its
   target line. This is direct lexical query/evidence overlap and makes the
   retrieval task artificially easy.
3. Reversing characters destroys the exact marker token, explaining much of
   the observed degradation. The experiment therefore primarily tests marker
   survival under synthetic character reversal.
4. C4 shuffles word order but preserves the marker token. Since the question
   includes that marker, unchanged retrieval does not establish general
   robustness to word-order changes.
5. C5 is normalized using NFKC at tokenization time. Compatibility forms can
   normalize back to the same base characters; unchanged results are expected
   and do not test arbitrary mojibake or wrong-byte decoding.
6. The current generated corpus has no external source provenance, license
   review, human relevance judgments, independent annotators, or source-level
   train/dev/test split.

## Research conclusion

**The software execution path is verified; real-world Arabic BM25 robustness is not.**

The observed monotonic decline from C0 to C1/C2/C3 is a valid smoke-test result
for this particular synthetic marker-based setup. It is not a publishable
robustness estimate and does not establish a general causal performance curve.

Before making research claims, replace or supplement the demo with a documented
Arabic corpus, natural questions that do not quote evidence, adjudicated qrels,
document-level leakage controls, and separate corruption operators for
character reversal, word-order permutation, Unicode normalization, and actual
encoding/mojibake failures.

