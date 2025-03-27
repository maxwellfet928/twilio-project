"""Minimal E.164 normalization.

We deliberately keep this dependency-light. Twilio delivers `From`/`To` already in
E.164, so the main job here is defensive: strip formatting a human or an import
file might introduce before we use the number as a lookup key.
"""
from __future__ import annotations

import re

_DIGITS = re.compile(r"\D")


class InvalidPhoneNumber(ValueError):
    pass


def to_e164(raw: str, *, default_country_code: str = "1") -> str:
    if raw is None:
        raise InvalidPhoneNumber("empty number")
    raw = raw.strip()
    if raw.startswith("+"):
        digits = _DIGITS.sub("", raw)
        if not 8 <= len(digits) <= 15:
            raise InvalidPhoneNumber(f"bad length: {raw!r}")
        return "+" + digits

    digits = _DIGITS.sub("", raw)
    if len(digits) == 10:  # bare US number
        digits = default_country_code + digits
    if not 8 <= len(digits) <= 15:
        raise InvalidPhoneNumber(f"bad length: {raw!r}")
    return "+" + digits
