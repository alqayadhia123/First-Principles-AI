"""Arabic text diagnostics and conservative Unicode preprocessing."""
from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass
from pathlib import Path

ARABIC = re.compile(r"[\u0600-\u06FF]")
PRESENTATION = re.compile(r"[\uFB50-\uFDFF\uFE70-\uFEFF]")
TASHKEEL = re.compile(r"[\u064B-\u065F\u0670\u06D6-\u06ED]")
BIDI = re.compile(r"[\u200E\u200F\u202A-\u202E\u2066-\u2069]")
TOKEN = re.compile(r"[\u0621-\u064A\u066E-\u06D3\u06FA-\u06FC\u0750-\u077F]+")

# Known fragments from common UTF-8 decoded as Latin-1/Windows-1252 cases.
COMMON_MOJIBAKE = {
    "ظپظٹ", "ظ…ظ†", "ط¹ظ„ظ‰", "ط¥ظ„ظ‰", "ط§ظ„ظ‰", "ط£ظ†",
    "ط§ظ†", "ط¹ظ†", "ظ…ط¹", "ظ‡ط°ط§", "ظ‡ط°ظ‡", "ط§ظ„طھظٹ",
    "ط§ظ„ط°ظٹ", "ط°ظ„ظƒ", "ظƒظ…ط§", "ط¨ظٹظ†", "ظ‚ط¯", "ظ„ط§",
    "ظ…ط§", "ظ‡ظˆ", "ظ‡ظٹ", "ط£ظˆ", "ط§ظˆ", "ظƒط§ظ†",
    "ظٹظ…ظƒظ†", "طھظ…", "ط­ظٹط«", "ط¹ظ†ط¯", "ط¨ط¹ط¯", "ظƒظ„",
}
REVERSED_MOJIBAKE = {word[::-1] for word in COMMON_MOJIBAKE} - COMMON_MOJIBAKE

LAM_ALEF_BAD = (
    "ط§ط§ظ„", "ط§ط£ظ„", "ط§ط¥ظ„", "ط§ط¢ظ„", "ظ‡ظ„ظ„ط§",
)
LAM_ALEF_GOOD = (
    "ط§ظ„ط§", "ط§ظ„ط£", "ط§ظ„ط¥", "ط§ظ„ط¢", "ط§ظ„ظ„ظ‡",
)
LAM_ALEF_REPLACEMENTS = (
    ("ظ‡ظ„ظ„ط§", "ط§ظ„ظ„ظ‡"),
    ("ط§ط§ظ„", "ط§ظ„ط§"),
    ("ط§ط£ظ„", "ط§ظ„ط£"),
    ("ط§ط¥ظ„", "ط§ظ„ط¥"),
    ("ط§ط¢ظ„", "ط§ظ„ط¢"),
)


def clean_text(text: str, *, remove_tashkeel: bool = True,
               remove_tatweel: bool = True, remove_bidi: bool = True) -> str:
    """Apply conservative Unicode normalization; never reverse or re-decode text."""
    if not isinstance(text, str):
        raise TypeError("text must be str")
    value = unicodedata.normalize("NFKC", text)
    if remove_bidi:
        value = BIDI.sub("", value)
    if remove_tatweel:
        value = value.replace("\u0640", "")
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
    al_prefix: int = 0
    al_suffix: int = 0
    lam_alef_bad_hits: int = 0
    lam_alef_good_hits: int = 0
    lam_alef_suspicious: int = 0


def analyze(text: str) -> ArabicTextReport:
    if not isinstance(text, str):
        raise TypeError("text must be str")
    arabic_chars = len(ARABIC.findall(text))
    presentation_chars = len(PRESENTATION.findall(text))
    found = tokens(text)
    forward = sum(token in COMMON_MOJIBAKE for token in found)
    reversed_hits = sum(token in REVERSED_MOJIBAKE for token in found)
    ratio = presentation_chars / max(arabic_chars + presentation_chars, 1)

    long_tokens = [token for token in found if len(token) > 3]
    prefix = sum(token.startswith("ط§ظ„") for token in long_tokens)
    suffix = sum(token.endswith("ظ„ط§") for token in long_tokens)
    bad_hits = sum(text.count(pattern) for pattern in LAM_ALEF_BAD)
    good_hits = sum(text.count(pattern) for pattern in LAM_ALEF_GOOD)
    lam_suspicious = (
        bad_hits - good_hits if bad_hits > 2 * good_hits else 0
    )

    # This is a corpus-specific heuristic, not a general RTL/reversal detector.
    score = float((reversed_hits - forward) + 0.5 * (suffix - prefix))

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
        forward, reversed_hits, verdict, round(score, 4),
        prefix, suffix, bad_hits, good_hits, lam_suspicious,
    )


def fix_line(line: str) -> str:
    """Conservatively normalize a line; ambiguous mojibake is not auto-repaired."""
    return clean_text(line)


def fix_text(text: str) -> str:
    """Conservatively normalize text while preserving line boundaries."""
    return "\n".join(fix_line(line) for line in text.split("\n"))


def fix_lam_alef_candidate(text: str) -> dict:
    """Return a review-only candidate; never overwrite original extracted text."""
    if not isinstance(text, str):
        raise TypeError("text must be str")
    candidate = text
    changes = []
    for old, new in LAM_ALEF_REPLACEMENTS:
        count = candidate.count(old)
        if count:
            candidate = candidate.replace(old, new)
            changes.append({"source": old, "replacement": new, "count": count})
    return {
        "original": text,
        "candidate": candidate,
        "changes": changes,
        "changed": candidate != text,
        "automatic_approval": False,
    }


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
