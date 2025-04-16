"""Idempotency + replay-protection ledger for inbound Twilio webhooks.

Twilio retries webhooks on non-2xx and on timeouts, so the same MessageSid can
arrive several times. We insert the SID here under a unique constraint *before*
doing any side-effecting work; a duplicate insert tells the handler to short
-circuit and return the already-computed response instead of replying twice.

The signature timestamp is also recorded so we can reason about replay windows.
"""
from __future__ import annotations

from datetime import datetime

from sqlalchemy import DateTime, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, TimestampMixin, UUIDMixin


class WebhookEvent(UUIDMixin, TimestampMixin, Base):
    __tablename__ = "webhook_event"

    # Twilio MessageSid for SMS, CallSid for voice — globally unique per event.
    provider_event_id: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, index=True)
    kind: Mapped[str] = mapped_column(String(32), default="sms_inbound")
    received_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    # HTTP status we returned the first time, so a replay gets the same answer.
    response_status: Mapped[int | None] = mapped_column(Integer)
