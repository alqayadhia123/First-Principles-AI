"""Collect explicit article-license evidence from landing pages and local PDFs.

Discovery only: evidence found here is never a legal determination or automatic
permission grant. Ambiguous evidence is routed to human review.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import re
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from html.parser import HTMLParser
from pathlib import Path
from typing import Any

CC_URL = re.compile(
    r"https?://(?:www\.)?creativecommons\.org/(?:licenses/[a-z0-9-]+/[0-9.]+/?|publicdomain/zero/[0-9.]+/?)",
    re.I,
)
CC_NAME = re.compile(r"\b(CC\s*BY(?:\s*[-+]\s*(?:SA|NC|ND))?(?:\s*[-+]\s*NC)?|CC0)\b", re.I)
ARABIC_CC = re.compile(r"(?:رخصة|ترخيص)\s+(?:المشاع\s+الإبداعي|كرييتف\s+كومنز)", re.I)
POLICY_SCOPE = re.compile(
    r"(?:all|every)\s+(?:articles|papers|content)\s+(?:are|is)\s+(?:published\s+)?under",
    re.I,
)
AR_POLICY_SCOPE = re.compile(r"(?:جميع|كل)\s+(?:المقالات|الأبحاث|المواد)\s+.*(?:مرخصة|تُنشر)\s+", re.I)
MAX_PAGE_BYTES = 2 * 1024 * 1024
USER_AGENT = "First-Principles-AI-LicenseEvidence/0.1"


class _PageParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.text_parts: list[str] = []
        self.links: list[dict[str, str]] = []
        self._capture = False

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attrs_dict = {k.lower(): (v or "") for k, v in attrs}
        if tag.lower() == "a":
            href = attrs_dict.get("href", "")
            rel = attrs_dict.get("rel", "")
            title = attrs_dict.get("title", "")
            if href:
                self.links.append({"href": href, "rel": rel, "title": title})
        if tag.lower() in {"script", "style", "noscript"}:
            self._capture = True

    def handle_endtag(self, tag: str) -> None:
        if tag.lower() in {"script", "style", "noscript"}:
            self._capture = False

    def handle_data(self, data: str) -> None:
        if not self._capture and data.strip():
            self.text_parts.append(data.strip())


def _license_from_text(text: str) -> list[dict[str, str]]:
    found: list[dict[str, str]] = []
    seen: set[tuple[str, str]] = set()
    for match in CC_URL.finditer(text):
        url = match.group(0).rstrip(".,);]")
        slug = re.search(r"/licenses/([a-z0-9-]+)/([0-9.]+)", url, re.I)
        if slug:
            name = "cc-" + slug.group(1).lower()
        else:
            name = "cc0"
        key = (name, url)
        if key not in seen:
            seen.add(key)
            found.append({"license": name, "license_url": url, "evidence_type": "explicit_license_url"})
    for match in CC_NAME.finditer(text):
        label = re.sub(r"\s+", "", match.group(1).lower()).replace("+", "-")
        label = label.replace("ccby", "cc-by").replace("cc0", "cc0")
        if label == "cc-by-sa":
            name = "cc-by-sa"
        elif label == "cc-by-nc":
            name = "cc-by-nc"
        elif label == "cc-by-nd":
            name = "cc-by-nd"
        elif label in {"ccby", "cc-by"}:
            name = "cc-by"
        elif label == "cc0":
            name = "cc0"
        else:
            name = label
        key = (name, "text")
        if key not in seen:
            seen.add(key)
            found.append({"license": name, "license_url": "", "evidence_type": "license_name_mention"})
    if ARABIC_CC.search(text) and not found:
        found.append({"license": "unclear", "license_url": "", "evidence_type": "arabic_cc_mention"})
    return found


def inspect_article_page(url: str, *, timeout: int = 20) -> dict[str, Any]:
    parsed = urllib.parse.urlparse(url)
    if parsed.scheme not in {"http", "https"} or not parsed.netloc:
        raise ValueError("article_url must be an absolute HTTP(S) URL")
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, "Accept": "text/html"})
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            final_url = response.geturl()
            final = urllib.parse.urlparse(final_url)
            if final.scheme not in {"http", "https"}:
                raise ValueError("page redirected to a non-HTTP(S) URL")
            content_type = response.headers.get_content_type()
            if content_type not in {"text/html", "application/xhtml+xml"}:
                return {"source": "article_page", "url": final_url, "status": "not_html",
                        "evidence": [], "warning": f"Unexpected content type: {content_type}"}
            raw = response.read(MAX_PAGE_BYTES + 1)
            if len(raw) > MAX_PAGE_BYTES:
                return {"source": "article_page", "url": final_url, "status": "too_large",
                        "evidence": [], "warning": "HTML exceeded the 2 MiB inspection limit."}
            charset = response.headers.get_content_charset() or "utf-8"
    except (urllib.error.URLError, TimeoutError) as exc:
        return {"source": "article_page", "url": url, "status": "fetch_error",
                "evidence": [], "warning": str(exc)}
    html = raw.decode(charset, errors="replace")
    parser = _PageParser()
    parser.feed(html)
    text = "\n".join(parser.text_parts)
    evidence = _license_from_text(text + "\n" + html)
    resolved_links = []
    for link in parser.links:
        href = urllib.parse.urljoin(final_url, link["href"])
        if CC_URL.search(href):
            slug = re.search(r"/licenses/([a-z0-9-]+)/", href, re.I)
            license_name = "cc-" + slug.group(1).lower() if slug else "cc0"
            resolved_links.append({"license": license_name, "license_url": href,
                                   "rel": link["rel"], "title": link["title"],
                                   "evidence_type": "license_anchor"})
    evidence.extend(resolved_links)
    policy = bool(POLICY_SCOPE.search(text) or AR_POLICY_SCOPE.search(text))
    return {
        "source": "article_page", "url": final_url,
        "checked_at_utc": datetime.now(timezone.utc).isoformat(),
        "status": "evidence_found" if evidence else "no_explicit_license_found",
        "evidence": evidence, "page_text_sha256": hashlib.sha256(text.encode("utf-8")).hexdigest(),
        "explicit_all_articles_policy_phrase": policy,
        "policy_scope_warning": None if policy else
            "No explicit statement that the license applies to all journal articles was detected.",
    }


def inspect_pdf_license(path: str | Path, *, first_pages: int = 3) -> dict[str, Any]:
    file_path = Path(path)
    if not file_path.is_file():
        return {"source": "pdf", "path": str(file_path), "status": "file_missing", "evidence": []}
    digest = hashlib.sha256()
    with file_path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    try:
        import fitz
    except ImportError:
        return {"source": "pdf", "path": str(file_path), "sha256": digest.hexdigest(),
                "status": "dependency_missing", "evidence": [],
                "warning": "Install first-principles-ai[pdf] to inspect PDF text."}
    evidence = []
    with fitz.open(file_path) as document:
        page_count = len(document)
        page_indices = list(range(min(first_pages, page_count)))
        if page_count > first_pages:
            page_indices.append(page_count - 1)
        seen_pages = set()
        for index in page_indices:
            if index in seen_pages:
                continue
            seen_pages.add(index)
            page_text = document[index].get_text()
            for item in _license_from_text(page_text):
                evidence.append({**item, "page": index + 1})
    return {
        "source": "pdf", "path": str(file_path), "sha256": digest.hexdigest(),
        "page_count": page_count, "pages_inspected": sorted(i + 1 for i in seen_pages),
        "checked_at_utc": datetime.now(timezone.utc).isoformat(),
        "status": "evidence_found" if evidence else "no_explicit_license_found",
        "evidence": evidence,
        "warning": "PDF text inspection cannot detect all image-only notices or establish rights in third-party material.",
    }


def inspect_missing_license(*, article_url: str | None = None,
                            pdf_path: str | None = None) -> dict[str, Any]:
    result: dict[str, Any] = {
        "checked_at_utc": datetime.now(timezone.utc).isoformat(),
        "status": "manual_review", "decision": "not_automatically_accepted",
        "article_page": None, "pdf": None,
        "rule": "Discovery of license evidence is not legal confirmation. Human review is mandatory.",
    }
    if article_url:
        result["article_page"] = inspect_article_page(article_url)
    if pdf_path:
        result["pdf"] = inspect_pdf_license(pdf_path)
    page_ev = (result["article_page"] or {}).get("evidence", [])
    pdf_ev = (result["pdf"] or {}).get("evidence", [])
    result["candidate_evidence_count"] = len(page_ev) + len(pdf_ev)
    if result["candidate_evidence_count"]:
        result["reason"] = "Potential article-level license evidence found; verify scope, version, and third-party exclusions manually."
    else:
        result["reason"] = "No explicit license evidence detected; contact publisher or exclude from redistributable corpus."
    return result


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--article-url")
    parser.add_argument("--pdf")
    parser.add_argument("--out", type=Path, default=Path("license-evidence.json"))
    args = parser.parse_args(argv)
    if not args.article_url and not args.pdf:
        parser.error("provide --article-url and/or --pdf")
    result = inspect_missing_license(article_url=args.article_url, pdf_path=args.pdf)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({"status": result["status"], "candidate_evidence_count": result["candidate_evidence_count"],
                      "output": str(args.out)}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
