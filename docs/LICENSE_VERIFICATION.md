# Article license verification

## Purpose and boundaries

This utility screens article-level metadata from Crossref and OpenAlex and writes
an auditable CSV/JSON record. It is a **triage tool, not a legal determination**.
It does not crawl DOAJ, download PDFs, or prove that every figure/table is
redistributable. A journal-level license is retained as context only and never
substitutes for article-level permission.

## Automatic acceptance policy

The status `accept` is intentionally strict and requires all of the following:

1. Crossref reports an allowlisted license: CC BY, CC BY-SA, or CC0.
2. Crossref identifies `content-version=vor` (version of record).
3. Crossref reports `delay-in-days=0`; missing or non-zero values do not pass.
4. OpenAlex's `best_oa_location.license` independently reports the same allowlisted license.
5. If a supplied journal-level license conflicts with the allowlist, status is
   downgraded to `manual_review`.

A single-source match, missing metadata, provider error, accepted-manuscript
version, unknown embargo, or disagreement yields `manual_review`. A confirmed
non-allowlisted license yields `reject`. Never interpret `accept` as proof
that third-party images, tables, or excerpts are covered.

## Input

Create a UTF-8 CSV with a `doi` column. Optional columns:

- `article_url`: canonical article landing page.
- `pdf_path`: local PDF path; if present, SHA-256 is calculated.
- `journal_license`: journal-level license label/URL, recorded as a warning signal.

Example:

```csv
doi,article_url,pdf_path,journal_license
10.xxxx/example,https://publisher.example/article,corpus/paper.pdf,https://creativecommons.org/licenses/by/4.0/
```

## Run

```bash
python -m first_principles_ai.license_verification --input data/articles.csv --mailto contact@example.org --out results/license-audit
```

The command writes `license_audit.csv` and `license_audit.json`. It uses
Python's standard library only and waits one second between DOI records by
default. Supply a real contact email only if desired; do not commit private
contact details to the repository.

## Manual review checklist

For every `manual_review` record, inspect the publisher's article landing page
and the exact downloaded PDF version. Record the visible license URL and
version, publication/version date, and any third-party credit lines. Do not
redistribute files where rights remain unclear. Retain the source URL, access
date, PDF SHA-256, and reviewer decision in the dataset manifest.

## Important API caveats

Crossref and OpenAlex metadata are deposited/aggregated metadata and may be
missing, stale, or refer to different OA locations. The utility therefore
does not treat absent OpenAlex data as evidence of a restrictive license.
DOAJ describes journal policies; it is not a replacement for article-level
terms. No API result overrides the publisher's applicable license statement
or the terms attached to the actual file.

## Scope of allowlist

The default allowlist is CC BY, CC BY-SA, and CC0. CC BY-NC is not auto-accepted
because noncommercial restrictions may conflict with redistribution or later
commercial use. CC BY-SA's share-alike obligations must be preserved when
redistributing adaptations. This project is not providing legal advice.
