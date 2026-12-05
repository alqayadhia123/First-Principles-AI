"""Conservative, auditable open-license checks for article-level metadata.

This module is a screening aid, not a legal determination. It uses only the
Python standard library and never downloads article PDFs automatically.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import re
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ALLOWED = {"cc-by", "cc-by-sa", "cc0"}
USER_AGENT = "First-Principles-AI-LicenseAudit/0.1 (+https://github.com/alqayadhia123/First-Principles-AI)"


def normalize_license(value: str | None) -> str | None:
    if not value:
        return None
    text = value.strip().lower()
    if "creativecommons.org/publicdomain/zero" in text or text in {"cc0", "cc-zero", "cc-0"}:
        return "cc0"
    match = re.search(r"creativecommons\.org/licenses/([a-z0-9-]+)/", text)
    if match:
        return "cc-" + match.group(1)
    aliases = {
        "cc by": "cc-by", "cc-by": "cc-by",
        "cc by-sa": "cc-by-sa", "cc-by-sa": "cc-by-sa",
        "cc by-nc": "cc-by-nc", "cc-by-nc": "cc-by-nc",
    }
    return aliases.get(text, text.replace(" ", "-"))


def _get_json(url: str, *, mailto: str | None, timeout: int = 20) -> dict[str, Any]:
    headers = {"Accept": "application/json", "User-Agent": USER_AGENT}
    request = urllib.request.Request(url, headers=headers)
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            payload = json.loads(response.read().decode("utf-8"))
            if not isinstance(payload, dict):
                raise ValueError("API returned a non-object JSON response")
            return payload
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as exc:
        raise RuntimeError(f"metadata request failed for {url}: {exc}") from exc


def crossref_metadata(doi: str, mailto: str | None = None) -> list[dict[str, Any]]:
    encoded = urllib.parse.quote(doi.strip(), safe="/")
    query = urllib.parse.urlencode({"mailto": mailto}) if mailto else ""
    url = f"https://api.crossref.org/works/{encoded}" + (f"?{query}" if query else "")
    message = _get_json(url, mailto=mailto).get("message", {})
    return message.get("license", []) or []


def openalex_metadata(doi: str, mailto: str | None = None) -> dict[str, Any] | None:
    encoded = urllib.parse.quote("https://doi.org/" + doi.strip(), safe=":/")
    query = urllib.parse.urlencode({"mailto": mailto}) if mailto else ""
    url = f"https://api.openalex.org/works/{encoded}" + (f"?{query}" if query else "")
    payload = _get_json(url, mailto=mailto)
    return payload.get("best_oa_location")


def _crossref_candidates(records: list[dict[str, Any]]) -> list[dict[str, Any]]:
    candidates = []
    for item in records:
        candidates.append({
            "license": normalize_license(item.get("URL")),
            "content_version": item.get("content-version"),
            "delay_days": item.get("delay-in-days"),
            "start": item.get("start"),
            "url": item.get("URL"),
        })
    return candidates


def verify_article(doi: str, *, mailto: str | None = None,
                   article_url: str | None = None, pdf_path: str | None = None,
                   journal_license: str | None = None) -> dict[str, Any]:
    checked_at = datetime.now(timezone.utc).isoformat()
    result: dict[str, Any] = {
        "doi": doi.strip(), "article_url": article_url, "checked_at_utc": checked_at,
        "crossref": [], "openalex": None, "journal_license": normalize_license(journal_license),
        "pdf_path": pdf_path, "pdf_sha256": None, "status": "manual_review",
        "reason": "Metadata has not yet established permission for the exact article version.",
    }
    if pdf_path:
        path = Path(pdf_path)
        if path.is_file():
            digest = hashlib.sha256()
            with path.open("rb") as stream:
                for block in iter(lambda: stream.read(1024 * 1024), b""):
                    digest.update(block)
            result["pdf_sha256"] = digest.hexdigest()
        else:
            result["pdf_hash_warning"] = "PDF path does not exist; no hash was recorded."

    errors = []
    try:
        result["crossref"] = _crossref_candidates(crossref_metadata(doi, mailto))
    except Exception as exc:  # Preserve a reviewable record when a provider is unavailable.
        errors.append("Crossref: " + str(exc))
    try:
        location = openalex_metadata(doi, mailto)
        if location:
            result["openalex"] = {
                "license": normalize_license(location.get("license")),
                "landing_page_url": location.get("landing_page_url"),
                "pdf_url": location.get("pdf_url"),
                "version": location.get("version"),
                "is_oa": location.get("is_oa"),
            }
    except Exception as exc:
        errors.append("OpenAlex: " + str(exc))
    if errors:
        result["provider_errors"] = errors

    eligible = [entry for entry in result["crossref"]
                if entry["license"] in ALLOWED
                and entry["content_version"] == "vor"
                and entry["delay_days"] == 0]
    oa_license = (result["openalex"] or {}).get("license")
    if eligible and oa_license in ALLOWED:
        crossref_licenses = {entry["license"] for entry in eligible}
        if len(crossref_licenses) == 1 and oa_license in crossref_licenses:
            result["status"] = "accept"
            result["reason"] = (
                "Crossref and OpenAlex agree on an allowed license; Crossref identifies "
                "the version of record with zero-day delay. Confirm the downloaded file "
                "is this version and inspect third-party material before redistribution."
            )
        else:
            result["reason"] = "Crossref and OpenAlex license metadata do not agree."
    elif eligible or oa_license in ALLOWED:
        result["reason"] = (
            "Only one metadata source reports an allowed license, or the exact version/"
            "embargo conditions are not confirmed; inspect the article landing page and PDF."
        )
    elif not result["crossref"] and not oa_license:
        result["reason"] = "No article-level license metadata was found; manual review required."
    else:
        result["status"] = "reject"
        result["reason"] = (
            "No qualifying CC BY, CC BY-SA, or CC0 license was confirmed for the "
            "version of record with zero-day delay. Do not include in the redistributable corpus."
        )
    if result["journal_license"] and result["journal_license"] not in ALLOWED:
        result["journal_license_warning"] = (
            "Journal-level license is not in the allowlist; article-level evidence must "
            "be reviewed directly. Journal metadata never overrides article-level terms."
        )
        if result["status"] == "accept":
            result["status"] = "manual_review"
            result["reason"] = "Journal-level and article-level license signals conflict; manual review required."

    # Metadata gaps trigger evidence discovery, never an automatic legal acceptance.
    if result["status"] == "manual_review" and (article_url or pdf_path):
        try:
            from .license_evidence import inspect_missing_license
            result["fallback_evidence"] = inspect_missing_license(
                article_url=article_url, pdf_path=pdf_path
            )
        except Exception as exc:
            result["fallback_evidence_error"] = str(exc)
    return result


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, required=True,
                        help="CSV with a required doi column; optional article_url, pdf_path, journal_license")
    parser.add_argument("--out", type=Path, default=Path("license_audit"))
    parser.add_argument("--mailto", help="Contact email for polite API access")
    parser.add_argument("--delay", type=float, default=1.0, help="Seconds between DOI requests")
    args = parser.parse_args(argv)
    if args.delay < 0:
        parser.error("--delay must be non-negative")
    with args.input.open(newline="", encoding="utf-8-sig") as handle:
        rows = list(csv.DictReader(handle))
    if not rows or "doi" not in (rows[0].keys() if rows else []):
        parser.error("input CSV must contain at least one row and a doi column")
    results = []
    for index, row in enumerate(rows):
        doi = (row.get("doi") or "").strip()
        if not doi:
            results.append({"doi": "", "status": "manual_review", "reason": f"Missing DOI at input row {index + 2}"})
        else:
            results.append(verify_article(
                doi, mailto=args.mailto, article_url=row.get("article_url") or None,
                pdf_path=row.get("pdf_path") or None,
                journal_license=row.get("journal_license") or None))
        if index < len(rows) - 1 and args.delay:
            time.sleep(args.delay)
    args.out.mkdir(parents=True, exist_ok=True)
    (args.out / "license_audit.json").write_text(
        json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")
    fields = sorted({key for item in results for key in item if not isinstance(item[key], (dict, list))})
    with (args.out / "license_audit.csv").open("w", newline="", encoding="utf-8-sig") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        for item in results:
            writer.writerow({key: item.get(key) for key in fields})
    counts = {status: sum(item.get("status") == status for item in results)
              for status in ("accept", "manual_review", "reject")}
    print(f"Audited {len(results)} DOI records: {counts}")
    print(f"Outputs: {args.out / 'license_audit.csv'} and {args.out / 'license_audit.json'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
