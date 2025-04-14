"""Idempotency + replay protection for inbound webhooks.

Two distinct concerns, handled here:

1. **Replay window** — reject events whose Twilio timestamp is older than the
   configured skew. A captured-and-replayed webhook (even with a valid signature,
   since the signature is over a fixed URL+body) will fall outside the window.

2. **At-least-once delivery** — Twilio retries on timeout/5xx, so the *same*
   MessageSid can legitimately arrive more than once. We claim the SID under a
   unique constraint; the first caller wins and processes, later callers are told
   it's a duplicate and must return the original response without side effects.
"""
from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.config import get_settings
from app.models.webhook_event import WebhookEvent


class ReplayError(Exception):
    """Event timestamp is outside the accepted skew window."""


def check_replay_window(event_timestamp: datetime) -> None:
    max_skew = get_settings().webhook_max_skew_seconds
    now = datetime.now(timezone.utc)
    if event_timestamp.tzinfo is None:
        event_timestamp = event_timestamp.replace(tzinfo=timezone.utc)
    age = (now - event_timestamp).total_seconds()
    if abs(age) > max_skew:
        raise ReplayError(f"event timestamp skew {age:.0f}s exceeds {max_skew}s")


def claim_event(session: Session, *, provider_event_id: str, kind: str = "sms_inbound") -> bool:
    """Try to record this event as newly seen.

    Returns True if we claimed it (first time → caller should process), False if
    it was already recorded (duplicate → caller should short-circuit).
    """
    event = WebhookEvent(
        provider_event_id=provider_event_id,
        kind=kind,
        received_at=datetime.now(timezone.utc),
    )
    session.add(event)
    try:
        session.flush()
    except IntegrityError:
        session.rollback()
        return False
    return True
