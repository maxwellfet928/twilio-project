"""A Conversation threads the back-and-forth between one resident and the org.

We keep an explicit conversation row (rather than deriving threads on read) so we
can carry lightweight context across turns — the current topic, whether a human
agent has taken over, and the last inbound timestamp used for the 24h
session/window accounting.
"""
from __future__ import annotations

import enum
from datetime import datetime

from sqlalchemy import DateTime, Enum, ForeignKey, String
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin, UUIDMixin


class ConversationStatus(str, enum.Enum):
    open = "open"
    awaiting_resident = "awaiting_resident"
    awaiting_agent = "awaiting_agent"
    closed = "closed"


class Conversation(UUIDMixin, TimestampMixin, Base):
    __tablename__ = "conversation"

    org_id: Mapped[UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("org.id", ondelete="CASCADE"), nullable=False, index=True
    )
    resident_id: Mapped[UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("resident.id", ondelete="CASCADE"), nullable=False, index=True
    )

    status: Mapped[ConversationStatus] = mapped_column(
        Enum(ConversationStatus, name="conversation_status"),
        default=ConversationStatus.open,
        nullable=False,
    )
    # Coarse topic label set by the router; useful context for the next turn.
    topic: Mapped[str | None] = mapped_column(String(64))
    last_inbound_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    last_outbound_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    messages: Mapped[list["Message"]] = relationship(  # noqa: F821
        back_populates="conversation",
        order_by="Message.created_at",
        cascade="all, delete-orphan",
    )
