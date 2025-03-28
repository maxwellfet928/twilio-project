"""CTIA-mandated keyword handling: STOP / START / HELP and their aliases.

Carriers expect these keywords to work regardless of campaign, and Twilio's
Advanced Opt-Out can handle them at the Messaging Service level. We still parse
and record them ourselves so the consent ledger is authoritative and so the same
logic runs in environments where Advanced Opt-Out is off.

Matching rules (kept deliberately strict to avoid false positives):
- case-insensitive
- the keyword must be the entire trimmed message (a resident writing
  "please STOP the leak in unit 4" is a maintenance request, not an opt-out)
"""
from __future__ import annotations

import enum

# Aliases recognized by US carriers / CTIA guidance.
STOP_KEYWORDS = {"stop", "stopall", "unsubscribe", "cancel", "end", "quit"}
START_KEYWORDS = {"start", "yes", "unstop"}
HELP_KEYWORDS = {"help", "info"}


class Keyword(str, enum.Enum):
    stop = "stop"
    start = "start"
    help = "help"
    none = "none"


def classify(body: str) -> Keyword:
    token = body.strip().lower()
    if token in STOP_KEYWORDS:
        return Keyword.stop
    if token in START_KEYWORDS:
        return Keyword.start
    if token in HELP_KEYWORDS:
        return Keyword.help
    return Keyword.none
