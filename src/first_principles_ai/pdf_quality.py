"""Auditable page-level quality diagnostics for Arabic PDF text extraction.

Flags are diagnostic signals, not ground truth. The report never repairs text
and never grants or revokes a document's reuse license.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import re
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

from .arabic_text import analyze as analyze_arabic_text
from .encoding_recovery import propose_cp1256_to_utf8

ARABIC_BLOCK = re.compile(r"[\u0600-\u06FF]")
ARABIC_BASE_LETTER = re.compile(r"[\u0621-\u064A\u066E-\u06D3\u06FA-\u06FC\u0750-\u077F\u08A0-\u08C9]")
PRESENTATION = re.compile(r"[\uFB50-\uFDFF\uFE70-\uFEFF]")
REPLACEMENT = re.compile(r"\uFFFD")
CONTROL = re.compile(r"[\x00-\x08\x0B\x0C\x0E-\x1F\x7F]")
BIDI_CONTROL = re.compile(r"[\u200E\u200F\u202A-\u202E\u2066-\u2069]")


def _letter_count(pattern: re.Pattern[str], text: str) -> int:
    return sum(char.isalpha() for char in pattern.findall(text))


TASHKEEL_AT_LINE_START = re.compile(r"(?m)^\s*[\u064B-\u065F\u0670]")
LONG_ARABIC_TOKEN = re.compile(r"[\u0621-\u064A\u066E-\u06D3]{25,}")
SPACED_LETTERS = re.compile(r"(?<!\S)(?:[\u0621-\u064A]\s+){4,}[\u0621-\u064A](?!\S)")
COMMON_MOJIBAKE = (
    "Ø§", "Ø¨", "Øª", "Ø§Ù", "Ù…", "Ù„", "Ø¹", "Ø­", "ØªØ", "Ã˜", "Ã™", "â€",
)
DEFAULT_MIN_CHARS = 80


@dataclass
class PageQuality:
    page: int
    chars: int
    alphabetic_chars: int
    arabic_letters: int
    arabic_base_letters: int
    arabic_presentation_letters: int
    arabic_letter_ratio: float
    replacement_chars: int
    control_chars: int
    bidi_control_chars: int
    replacement_control_chars: int
    presentation_chars: int
    presentation_ratio: float
    mojibake_signals: int
    spaced_letter_runs: int
    glued_long_tokens: int
    tashkeel_line_starts: int
    duplicate_line_ratio: float
    arabic_integrity_verdict: str
    reversal_heuristic_score: float
    lam_alef_bad_hits: int
    lam_alef_good_hits: int
    lam_alef_suspicious: int
    encoding_recovery_available: bool
    encoding_recovery_encoding: str
    status: str = "ok"
    flags: list[str] = field(default_factory=list)


def _arabic_mojibake_signals(text: str) -> int:
    # Heuristic only: common UTF-8/Windows-1252/Latin-1 display fragments.
    return sum(text.count(fragment) for fragment in COMMON_MOJIBAKE)


def analyze_page(text: str, page: int = 1, *, min_chars: int = DEFAULT_MIN_CHARS,
                 expected_arabic_ratio: float = 0.15) -> PageQuality:
    if not isinstance(text, str):
        raise TypeError("page text must be str")
    if min_chars < 0 or not 0 <= expected_arabic_ratio <= 1:
        raise ValueError("invalid page-quality thresholds")

    alphabetic = sum(char.isalpha() for char in text)
    arabic_base_letters = _letter_count(ARABIC_BASE_LETTER, text)
    presentation_count = _letter_count(PRESENTATION, text)
    # Presentation-form letters are Arabic letters too. Using only U+0600–U+06FF
    # as the denominator previously yielded impossible ratios above 100%.
    arabic_letters = arabic_base_letters + presentation_count
    ratio = arabic_letters / max(alphabetic, 1)
    presentation_ratio = presentation_count / max(arabic_letters, 1)
    replacement_count = len(REPLACEMENT.findall(text))
    control_count = len(CONTROL.findall(text))
    bidi_control_count = len(BIDI_CONTROL.findall(text))
    lines = [line.strip() for line in text.splitlines() if len(line.strip()) >= 12]
    duplicate_ratio = (1 - len(set(lines)) / len(lines)) if lines else 0.0

    integrity = analyze_arabic_text(text)
    recovery = propose_cp1256_to_utf8(text)
    result = PageQuality(
        page=page, chars=len(text), alphabetic_chars=alphabetic,
        arabic_letters=arabic_letters,
        arabic_base_letters=arabic_base_letters,
        arabic_presentation_letters=presentation_count,
        arabic_letter_ratio=round(min(max(ratio, 0.0), 1.0), 4),
        replacement_chars=replacement_count,
        control_chars=control_count,
        bidi_control_chars=bidi_control_count,
        replacement_control_chars=replacement_count + control_count,
        presentation_chars=presentation_count,
        presentation_ratio=round(presentation_ratio, 4),
        mojibake_signals=_arabic_mojibake_signals(text) + integrity.forward_mojibake_hits + (recovery.signals if recovery.changed else 0),
        spaced_letter_runs=len(SPACED_LETTERS.findall(text)),
        glued_long_tokens=len(LONG_ARABIC_TOKEN.findall(text)),
        tashkeel_line_starts=len(TASHKEEL_AT_LINE_START.findall(text)),
        duplicate_line_ratio=round(duplicate_ratio, 4),
        arabic_integrity_verdict=("possible_mojibake" if recovery.changed else integrity.verdict),
        reversal_heuristic_score=integrity.score,
        lam_alef_bad_hits=integrity.lam_alef_bad_hits,
        lam_alef_good_hits=integrity.lam_alef_good_hits,
        lam_alef_suspicious=integrity.lam_alef_suspicious,
        encoding_recovery_available=recovery.changed,
        encoding_recovery_encoding=recovery.encoding if recovery.changed else "",
    )

    flags = result.flags
    if len(text.strip()) < min_chars:
        flags.append("low_text_volume_possible_scan_or_sparse_page")
    if alphabetic >= min_chars and ratio < expected_arabic_ratio:
        flags.append("low_arabic_letter_ratio")
    if result.replacement_control_chars:
        flags.append("replacement_or_control_characters")
    if result.replacement_chars:
        flags.append("unicode_replacement_character")
    if result.control_chars:
        flags.append("disallowed_control_characters")
    if result.bidi_control_chars:
        flags.append("bidi_format_controls_review")
    if result.mojibake_signals or recovery.changed:
        flags.append("possible_mojibake_fragments")
    if recovery.changed:
        flags.append("encoding_recovery_candidate_available")
    if result.arabic_integrity_verdict in (
        "possible_mojibake", "possible_mojibake_or_reversal"
    ):
        flags.append("arabic_integrity_heuristic_alert")
    if result.presentation_ratio > 0.05:
        flags.append("arabic_presentation_forms")
    if result.spaced_letter_runs:
        flags.append("possible_disconnected_arabic_letters")
    if result.glued_long_tokens:
        flags.append("unusually_long_arabic_tokens")
    if result.tashkeel_line_starts:
        flags.append("diacritics_at_line_start")
    if result.duplicate_line_ratio > 0.30:
        flags.append("high_duplicate_line_ratio")
    if result.lam_alef_suspicious:
        flags.append("possible_lam_alef_order_issue")

    # These are diagnostic warnings, not proof of corruption.
    result.status = "warn" if flags else "ok"
    return result


def _extract_pages(path: Path, extractor: str) -> list[str]:
    if extractor == "pymupdf":
        try:
            import fitz
        except ImportError as exc:
            raise RuntimeError("Install optional PDF dependency: pip install first-principles-ai[pdf]") from exc
        with fitz.open(path) as document:
            return [page.get_text("text") for page in document]
    if extractor == "pdfplumber":
        try:
            import pdfplumber
        except ImportError as exc:
            raise RuntimeError("Install pdfplumber separately to use --extractor pdfplumber") from exc
        with pdfplumber.open(path) as pdf:
            return [page.extract_text() or "" for page in pdf.pages]
    raise ValueError("extractor must be pymupdf or pdfplumber")


def compare_extractors(path: str | Path) -> list[dict[str, Any]]:
    file_path = Path(path)
    a = _extract_pages(file_path, "pymupdf")
    b = _extract_pages(file_path, "pdfplumber")
    rows = []
    for index in range(max(len(a), len(b))):
        left = a[index] if index < len(a) else ""
        right = b[index] if index < len(b) else ""
        left_tokens, right_tokens = set(left.split()), set(right.split())
        union = left_tokens | right_tokens
        jaccard = len(left_tokens & right_tokens) / max(len(union), 1)
        rows.append({
            "page": index + 1,
            "pymupdf_chars": len(left),
            "pdfplumber_chars": len(right),
            "token_jaccard": round(jaccard, 4),
            "page_missing_from_pymupdf": index >= len(a),
            "page_missing_from_pdfplumber": index >= len(b),
        })
    return rows


def inspect_pdf(path: str | Path, *, extractor: str = "pymupdf",
                min_chars: int = DEFAULT_MIN_CHARS,
                expected_arabic_ratio: float = 0.15,
                compare: bool = False) -> dict[str, Any]:
    file_path = Path(path)
    if not file_path.is_file():
        raise FileNotFoundError(file_path)
    digest = hashlib.sha256()
    with file_path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    pages = _extract_pages(file_path, extractor)
    reports = [
        analyze_page(text, index + 1, min_chars=min_chars,
                     expected_arabic_ratio=expected_arabic_ratio)
        for index, text in enumerate(pages)
    ]
    counts = {
        status: sum(report.status == status for report in reports)
        for status in ("ok", "warn")
    }
    total = max(len(reports), 1)
    result: dict[str, Any] = {
        "file": str(file_path),
        "sha256": digest.hexdigest(),
        "extractor": extractor,
        "page_count": len(pages),
        "status_counts": counts,
        "ok_page_ratio": round(counts["ok"] / total, 4),
        "warn_page_ratio": round(counts["warn"] / total, 4),
        "document_status": (
            "no_text" if not pages or not any(p.strip() for p in pages)
            else ("review_required" if counts["warn"] else "no_flags_detected")
        ),
        "pages": [asdict(report) for report in reports],
        "limitations": [
            "Heuristics can produce false positives and false negatives.",
            "A short page may be a cover, reference list, or figure page rather than a failed scan.",
            "No OCR is performed; image-only pages require a separately documented OCR workflow.",
            "Encoding recovery is a review-only CP1256-to-UTF-8 proposal for one observed corruption pattern; source text is never modified.",
            "No automatic repair or reversal is attempted.",
            "The reversal score is a corpus-specific mojibake heuristic, not a general RTL detector.",
            "Lam-alef patterns are candidate indicators and require manual validation.",
            "No extraction-quality score establishes scientific validity or reuse permission.",
        ],
    }
    if compare:
        result["extractor_comparison"] = compare_extractors(file_path)
    return result


def write_reports(report: dict[str, Any], out_dir: str | Path) -> tuple[Path, Path]:
    target = Path(out_dir)
    target.mkdir(parents=True, exist_ok=True)
    json_path = target / "pdf_quality_report.json"
    csv_path = target / "pdf_page_quality.csv"
    json_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    fields = list(PageQuality.__dataclass_fields__.keys())
    with csv_path.open("w", newline="", encoding="utf-8-sig") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        for row in report["pages"]:
            writer.writerow({**row, "flags": "|".join(row["flags"])})
    return json_path, csv_path


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pdf", type=Path)
    parser.add_argument("--extractor", choices=("pymupdf", "pdfplumber"), default="pymupdf")
    parser.add_argument("--min-chars", type=int, default=DEFAULT_MIN_CHARS)
    parser.add_argument("--expected-arabic-ratio", type=float, default=0.15)
    parser.add_argument("--compare-extractors", action="store_true")
    parser.add_argument("--out", type=Path, default=Path("pdf-quality"))
    args = parser.parse_args(argv)
    report = inspect_pdf(
        args.pdf, extractor=args.extractor, min_chars=args.min_chars,
        expected_arabic_ratio=args.expected_arabic_ratio,
        compare=args.compare_extractors,
    )
    json_path, csv_path = write_reports(report, args.out)
    print(json.dumps({
        "document_status": report["document_status"],
        "page_count": report["page_count"],
        "warn_page_ratio": report["warn_page_ratio"],
        "json": str(json_path),
        "csv": str(csv_path),
    }, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
