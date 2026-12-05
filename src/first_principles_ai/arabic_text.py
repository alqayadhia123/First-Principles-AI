"""Arabic text diagnostics and conservative Unicode preprocessing.

This module deliberately does not guess a source encoding or reverse text.
"""
from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass
from pathlib import Path

ARABIC = re.compile(r"[\\u0600-\\u06FF]")
PRESENTATION = re.compile(r"[\\uFB50-\\uFDFF\\uFE70-\\uFEFF]")
TASHKEEL = re.compile(r"[\\u064B-\\u065F\\u0670\\u06D6-\\u06ED]")
BIDI = re.compile(r"[\\u200E\\u200F\\u202A-\\u202E\\u2066-\\u2069]")
TOKEN = re.compile(r"[\\u0621-\\u064A]+")
COMMON_MOJIBAKE = {
    "ظپظٹ", "ظ…ظ†", "ط¹ظ„ظ‰", "ط¥ظ„ظ‰", "ط§ظ„ظ‰", "ط£ظ†",
    "ط§ظ†", "ط¹ظ†", "ظ…ط¹", "ظ‡ط°ط§", "ظ‡ط°ظ‡", "ط§ظ„طھظٹ",
    "ط§ظ„ط°ظٹ", "ط°ظ„ظƒ", "ظƒظ…ط§", "ط¨ظٹظ†", "ظ‚ط¯", "ظ„ط§",
    "ظ…ط§", "ظ‡ظˆ", "ظ‡ظٹ", "ط£ظˆ", "ط§ظˆ", "ظƒط§ظ†",
    "ظٹظ…ظƒظ†", "طھظ…", "ط­ظٹط«", "ط¹ظ†ط¯", "ط¨ط¹ط¯", "ظƒظ„",
}
REVERSED_MOJIBAKE = {word[::-1] for word in COMMON_MOJIBAKE} - COMMON_MOJIBAKE


def clean_text(text: str, *, remove_tashkeel: bool = True,
               remove_tatweel: bool = True, remove_bidi: bool = True) -> str:
    """Apply conservative Unicode normalization; never reverse or re-decode text."""
    if not isinstance(text, str):
        raise TypeError("text must be str")
    value = unicodedata.normalize("NFKC", text)
    if remove_bidi:
        value = BIDI.sub("", value)
    if remove_tatweel:
        value = value.replace("\\u0640", "")
    if remove_tashkeel:
        value = TASHKEEL.sub("", value)
    return value


def tokens(text: str) -> list[str]:
    return TOKEN.findall(clean_text(text))


@dataclass(frozen=True)
class ArabicTextReport:
    arabic_chars: int
    presentation_chars: int
    presentation_ratio: float
    forward_mojibake_hits: int
    reversed_mojibake_hits: int
    verdict: str
    score: float


def analyze(text: str) -> ArabicTextReport:
    if not isinstance(text, str):
        raise TypeError("text must be str")
    # Count before NFKC: normalization can convert presentation forms.
    arabic_chars = len(ARABIC.findall(text))
    presentation_chars = len(PRESENTATION.findall(text))
    normalized_tokens = tokens(text)
    forward = sum(token in COMMON_MOJIBAKE for token in normalized_tokens)
    reversed_hits = sum(token in REVERSED_MOJIBAKE for token in normalized_tokens)
    ratio = presentation_chars / max(arabic_chars + presentation_chars, 1)
    score = float(reversed_hits - forward)
    if arabic_chars + presentation_chars < 20:
        verdict = "insufficient"
    elif reversed_hits > forward:
        verdict = "possible_mojibake_or_reversal"
    elif forward:
        verdict = "possible_mojibake"
    elif ratio > 0.2:
        verdict = "presentation_forms"
    else:
        verdict = "ok"
    return ArabicTextReport(
        arabic_chars, presentation_chars, round(ratio, 3),
        forward, reversed_hits, verdict, score,
    )


def fix_line(line: str) -> str:
    """Conservatively normalize a line; ambiguous mojibake is not auto-repaired."""
    return clean_text(line)


def fix_text(text: str) -> str:
    """Conservatively normalize text while preserving all line boundaries."""
    return "\\n".join(fix_line(line) for line in text.split("\\n"))


def scan_pdf(path: str | Path) -> list[tuple[int, str, ArabicTextReport]]:
    """Analyze extracted PDF text. Requires the optional 'pdf' dependency."""
    try:
        import fitz
    except ImportError as exc:
        raise RuntimeError(
            "PDF scanning requires PyMuPDF; install with "
            "'pip install first-principles-ai[pdf]'."
        ) from exc

    results = []
    with fitz.open(path) as document:
        for page_number, page in enumerate(document, 1):
            report = analyze(page.get_text())
            results.append((page_number, report.verdict, report))
    return results
