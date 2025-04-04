"""Consent ledger + current consent state.

TCPA requires us to prove *when* and *how* consent was captured, and to honor
opt-out immediately. We model both:

- ConsentState: the current, fast-to-read status per (org, phone).
- ConsentEvent: the append-only ledger of every transition (opt-in, STOP, START,
  HELP) with the source and the verbatim keyword that triggered it.

The ledger is never updated in place — it is the audit trail.
"""
from __future__ import annotations

import enum

from sqlalchemy import Enum, ForeignKey, String, Text, UniqueConstraint
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, TimestampMixin, UUIDMixin


class ConsentStatus(str, enum.Enum):
    unknown = "unknown"
    opted_in = "opted_in"
    opted_out = "opted_out"


class ConsentSource(str, enum.Enum):
    inbound_keyword = "inbound_keyword"   # resident texted START/STOP
    web_form = "web_form"                 # captured during onboarding
    import_csv = "import_csv"             # bulk import w/ documented consent
    agent = "agent"                       # set by a human agent w/ note


class ConsentState(UUIDMixin, TimestampMixin, Base):
    __tablename__ = "consent_state"
    __table_args__ = (
        UniqueConstraint("org_id", "phone_e164", name="uq_consent_org_phone"),
    )

    org_id: Mapped[UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("org.id", ondelete="CASCADE"), nullable=False, index=True
    )
    phone_e164: Mapped[str] = mapped_column(String(16), nullable=False, index=True)
    status: Mapped[ConsentStatus] = mapped_column(
        Enum(ConsentStatus, name="consent_status"), default=ConsentStatus.unknown, nullable=False
    )


class ConsentEvent(UUIDMixin, TimestampMixin, Base):
    __tablename__ = "consent_event"

    org_id: Mapped[UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("org.id", ondelete="CASCADE"), nullable=False, index=True
    )
    phone_e164: Mapped[str] = mapped_column(String(16), nullable=False, index=True)
    new_status: Mapped[ConsentStatus] = mapped_column(Enum(ConsentStatus, name="consent_status"))
    source: Mapped[ConsentSource] = mapped_column(Enum(ConsentSource, name="consent_source"))
    keyword: Mapped[str | None] = mapped_column(String(32))
    note: Mapped[str | None] = mapped_column(Text)
    # The message that triggered this transition, when applicable.
    message_sid: Mapped[str | None] = mapped_column(String(34))
