# Missing article-license evidence and Arabic PDF quality control

## 1. Governing principle

A missing Crossref/OpenAlex license field is **unknown**, not permission and not proof
that no license exists. The pipeline distinguishes metadata discovery, evidence
collection, and a human reuse decision. No page/PDF string match is a legal conclusion.

## 2. Evidence discovery

\`first_principles_ai.license_evidence\` inspects:

- Article landing page HTML (bounded to 2 MiB, HTTP(S) only).
- Explicit Creative Commons license URLs and anchor links.
- Textual CC labels, including restrictive variants (NC/ND).
- A small Arabic phrase detector that deliberately returns \`unclear\` rather than
  guessing a specific license.
- A local PDF's first three pages and final page, with SHA-256 and page locations.

It does not crawl journal websites, follow arbitrary PDF links, download PDFs,
inspect JavaScript-rendered content, or prove that a journal policy applies to
the specific article. Network failures and unsupported content types are retained
as warnings, not silently interpreted as absence of a license.

### Decision policy

| Evidence | Required action |
|---|---|
| Explicit article-level CC BY/CC BY-SA/CC0 URL in page/PDF | \`manual_review\`: confirm exact article, version, scope, date, and third-party exclusions |
| CC BY-NC / CC BY-ND or other restrictive term | Do not place in the redistributable allowlist; review intended use separately |
| Generic “Creative Commons” mention without exact license | \`manual_review\`; insufficient to identify permissions |
| Journal-wide policy explicitly covering all articles | Keep as journal-policy evidence tier; verify policy date and article applicability manually |
| Open access badge only, or no evidence | Not accepted; contact publisher or exclude |

Do not accept a journal-level statement based only on a footer logo. Preserve a
snapshot or archived copy, exact policy wording, URL, and retrieval timestamp.
If a license is absent, request written confirmation for the specific article
and ask the publisher to correct Crossref metadata.

## 3. License evidence CLI

\`\`\`bash
python -m first_principles_ai.license_evidence \\
  --article-url https://publisher.example/article \\
  --pdf corpus/article.pdf \\
  --out results/article-license-evidence.json
\`\`\`

Install optional PDF support with \`pip install -e ".[pdf]"\`. The module never
downloads the PDF automatically; supply a local file obtained from a source you
are authorized to access.

## 4. Arabic PDF extraction quality and integrity

\`first_principles_ai.pdf_quality\` produces page-level diagnostic flags for:

- Very low extracted text volume (possible scan, sparse cover, or figure page).
- Low Arabic-letter ratio.
- Unicode replacement/control characters.
- Arabic Presentation Forms.
- Heuristic mojibake fragments and known corrupted Arabic-token patterns.
- Arabic letters separated by spaces.
- Unusually long Arabic tokens (possible word-joining/extraction defect).
- Diacritics at line starts and duplicate-line ratio.
- Corpus-specific possible reversal/mojibake indicators and a heuristic score.
- Candidate lam-alef ordering patterns, recorded as a warning for human review.

### Important interpretation rules

All signals are heuristics, not ground truth. The reversal score is based on a
finite list of known corrupted tokens and is **not** a general Arabic RTL or
reversed-line detector. A high score does not justify reversing a line or page.
Lam-alef patterns are candidate indicators and can match unrelated corrupted
strings; they do not establish the correct original text.

The optional \`fix_lam_alef_candidate()\` function returns the original text,
a separate proposed candidate, and a change log. It never overwrites the source
and explicitly marks the candidate as not automatically approved. Do not feed
candidate repairs into the research corpus until they have been independently
reviewed against the PDF image or a trusted source.

Latin fragments may be legitimate references, URLs, identifiers, and
bibliographies; presentation forms may be normalized later for retrieval but
should be recorded before normalization. Short pages are warnings, not
automatic failures. No OCR or automatic text repair is performed.

### CLI

\`\`\`bash
python -m first_principles_ai.pdf_quality corpus/article.pdf \\
  --extractor pymupdf --compare-extractors --out results/pdf-quality
\`\`\`

The output contains \`pdf_quality_report.json\` and \`pdf_page_quality.csv\`.
PyMuPDF is installed by \`pip install -e ".[pdf]"\`. For extractor comparison,
install pdfplumber separately. The comparison reports token-set Jaccard
agreement and page-count differences; it is not a gold-standard accuracy score.


## 4.1 Known Arabic CP1256 mojibake recovery proposal

A user-provided text sample exposed a specific failure mode: Arabic UTF-8 bytes
were decoded as CP1256, producing fragments such as `ظ…ظ‚ط¯ظ…ط©`. The
`first_principles_ai.encoding_recovery.propose_cp1256_to_utf8()` function tests
the strict inverse path (`text.encode("cp1256").decode("utf-8")`) and returns a
candidate only when several independent fingerprints are present and their
count falls after recovery.

Example:

```python
from first_principles_ai.encoding_recovery import propose_cp1256_to_utf8

proposal = propose_cp1256_to_utf8("ظ…ظ‚ط¯ظ…ط©: ظٹظ‡ط¯ظپ")
print(proposal.candidate)  # "مقدمة: يهدف"
print(proposal.automatic_approval)  # False
```

This is deliberately a narrow, review-only recovery path. It is not a general
encoding detector, does not repair arbitrary mixed or partially corrupted text,
and must not replace the original extraction. Compare the candidate against the
PDF page image or a trusted source before accepting it. PDF quality reports
include `encoding_recovery_available` and
`encoding_recovery_candidate_available` when the candidate passes these
heuristics; the report does not store or apply the repaired text.

The regression tests cover the supplied corruption pattern, valid Arabic,
Latin text, type validation, and PDF-page warning integration. A successful
unit test demonstrates behavior on this known synthetic string, not accuracy
across all Arabic PDFs.

## 5. Provenance fields to retain

For each corpus item, retain:

- DOI, title, authors, journal, publisher, publication date.
- Article landing-page URL and exact PDF URL/path.
- License identifier, canonical license URL, evidence source and exact page/section.
- Exact quoted policy text or a captured page/PDF snapshot where permitted.
- Evidence retrieval timestamp, reviewer, review decision, and rationale.
- PDF SHA-256, file size, version, and download date.
- Extraction tool/version, page-level quality report, OCR status, and warnings.
- Third-party figure/table exclusions and any publisher correspondence.
- Original extracted text hash, any proposed repair, repair diff, reviewer, and approval.

Keep license decision and extraction-quality decision as separate fields. A
well-extracted PDF may still lack reuse permission; a correctly licensed PDF may
still be unsuitable for the retrieval benchmark due to extraction defects.

## 6. Safety and limitations

The HTML fetcher only requests the supplied article URL, permits HTTP(S), limits
the response size, and does not follow extracted links. It is a discovery aid,
not a complete crawler or legal service. A human reviewer must inspect the
publisher's applicable terms and the actual version used before redistribution.

The extraction checker does not establish semantic completeness: a table,
column, footnote, or figure caption may be omitted while the extracted text
still appears clean. Visually inspect representative pages from every source
PDF, including complex layouts and pages with warnings.
