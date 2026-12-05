"""Conservative recovery proposals for a known Arabic mojibake pattern.

This module handles one observed failure mode: UTF-8 Arabic bytes decoded as
CP1256. It does not reverse lines or automatically replace source text.
"""
from __future__ import annotations

from dataclasses import dataclass

FRAGMENTS = ("ظ…", "ظ‚", "ط¯", "ط©", "ظٹ", "ظ‡", "ط§", "ظ„", "طھ", "ط¹", "ظپ")


@dataclass(frozen=True)
class RecoveryProposal:
    candidate: str | None
    changed: bool
    encoding: str
    signals: int
    candidate_signals: int
    automatic_approval: bool
    reason: str


def _hits(text: str) -> int:
    return sum(text.count(fragment) for fragment in FRAGMENTS)


def propose_cp1256_to_utf8(text: str) -> RecoveryProposal:
    """Propose a candidate only with multiple signatures and strict round-trip decode."""
    if not isinstance(text, str):
        raise TypeError("text must be str")
    signals = _hits(text)
    try:
        candidate = text.encode("cp1256", errors="strict").decode("utf-8", errors="strict")
    except (UnicodeEncodeError, UnicodeDecodeError):
        return RecoveryProposal(None, False, "cp1256->utf-8", signals, 0, False,
                                "no_strict_decode_candidate")
    candidate_signals = _hits(candidate)
    # Require multiple independent fingerprints and a reduction after recovery.
    original_arabic = sum("\u0600" <= char <= "\u06ff" for char in text)
    candidate_arabic = sum("\u0600" <= char <= "\u06ff" for char in candidate)
    supported = signals >= 3 and candidate_signals < signals and candidate_arabic >= original_arabic
    return RecoveryProposal(
        candidate if supported else None,
        bool(supported and candidate != text),
        "cp1256->utf-8",
        signals,
        candidate_signals,
        False,
        "candidate_requires_human_review" if supported else "insufficient_evidence",
    )
