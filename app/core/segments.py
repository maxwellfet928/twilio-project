"""Segment economics — GSM-7 vs UCS-2 detection and segment counting.

SMS billing is per *segment*, not per message. A body that fits GSM-7 gets 160
chars in a single segment (153 per segment once concatenated). A single non-GSM
character (a smart quote, an emoji, an é that didn't get normalized) forces the
whole message to UCS-2: 70 chars per single segment, 67 per concatenated segment.

For a conversational product where we pay per segment per resident per turn, the
difference between "153 GSM chars" and "67 UCS chars" is the difference between a
one-segment reply and a three-segment reply. So we detect encoding, count
segments, and give the reply builder a budget to write to.
"""
from __future__ import annotations

from dataclasses import dataclass

# The GSM 03.38 basic character set...
GSM7_BASIC = (
    "@£$¥èéùìòÇ\nØø\rÅåΔ_ΦΓΛΩΠΨΣΘΞ\x1bÆæßÉ !\"#¤%&'()*+,-./0123456789:;<=>?"
    "¡ABCDEFGHIJKLMNOPQRSTUVWXYZÄÖÑÜ§¿abcdefghijklmnopqrstuvwxyzäöñüà"
)
# ...plus the characters reachable via the escape table, each of which costs 2
# GSM-7 "characters" (an ESC byte + the symbol).
GSM7_EXTENDED = "^{}\\[~]|€"

GSM_SINGLE = 160
GSM_CONCAT = 153
UCS2_SINGLE = 70
UCS2_CONCAT = 67


@dataclass(frozen=True)
class SegmentInfo:
    encoding: str        # "GSM-7" or "UCS-2"
    char_count: int      # weighted length (extended GSM chars count as 2)
    segments: int

    @property
    def is_gsm7(self) -> bool:
        return self.encoding == "GSM-7"


def _is_gsm7(text: str) -> bool:
    return all(ch in GSM7_BASIC or ch in GSM7_EXTENDED for ch in text)


def _gsm7_length(text: str) -> int:
    # Extended-table characters occupy two code units on the wire.
    return sum(2 if ch in GSM7_EXTENDED else 1 for ch in text)


def analyze(text: str) -> SegmentInfo:
    if _is_gsm7(text):
        length = _gsm7_length(text)
        if length <= GSM_SINGLE:
            segments = 1
        else:
            segments = -(-length // GSM_CONCAT)  # ceil division
        return SegmentInfo("GSM-7", length, max(segments, 1))

    length = len(text)
    if length <= UCS2_SINGLE:
        segments = 1
    else:
        segments = -(-length // UCS2_CONCAT)
    return SegmentInfo("UCS-2", length, max(segments, 1))


def count_segments(text: str) -> int:
    return analyze(text).segments


# A handful of characters that silently force UCS-2; normalizing them back to
# their GSM-safe equivalents keeps replies in one segment.
_NORMALIZE = {
    "‘": "'", "’": "'",      # ‘ ’ smart single quotes
    "“": '"', "”": '"',      # “ ” smart double quotes
    "–": "-", "—": "-",      # – — dashes
    "…": "...",                   # … ellipsis
    " ": " ",                     # non-breaking space
}


def normalize_for_gsm7(text: str) -> str:
    """Replace common 'looks like ASCII' characters that would force UCS-2."""
    return text.translate({ord(k): v for k, v in _NORMALIZE.items()})
