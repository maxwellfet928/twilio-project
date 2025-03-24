"""Every inbound and outbound SMS is logged here.

Inbound rows are written before we attempt a reply, so a crash mid-handler still
leaves an auditable record of what the resident sent. Outbound rows capture
segment accounting and the Twilio SID/price once the status callback lands.
"""
from __future__ import annotations

import enum
from datetime import datetime

from sqlalchemy import DateTime, Enum, ForeignKey, Integer, Numeric, String, Text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin, UUIDMixin


class Direction(str, enum.Enum):
    inbound = "inbound"
    outbound = "outbound"


class MessageStatus(str, enum.Enum):
    received = "received"          # inbound, accepted
    queued = "queued"
    sent = "sent"
    delivered = "delivered"
    undelivered = "undelivered"
    failed = "failed"


class Message(UUIDMixin, TimestampMixin, Base):
    __tablename__ = "message"

    org_id: Mapped[UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("org.id", ondelete="CASCADE"), nullable=False, index=True
    )
    conversation_id: Mapped[UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("conversation.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    direction: Mapped[Direction] = mapped_column(Enum(Direction, name="message_direction"))
    status: Mapped[MessageStatus] = mapped_column(
        Enum(MessageStatus, name="message_status"), default=MessageStatus.received
    )

    from_e164: Mapped[str] = mapped_column(String(16), nullable=False)
    to_e164: Mapped[str] = mapped_column(String(16), nullable=False)
    body: Mapped[str] = mapped_column(Text, nullable=False, default="")

    # Twilio identifiers / accounting.
    message_sid: Mapped[str | None] = mapped_column(String(34), unique=True, index=True)
    num_segments: Mapped[int] = mapped_column(Integer, default=1)
    encoding: Mapped[str | None] = mapped_column(String(8))  # GSM-7 / UCS-2
    price: Mapped[float | None] = mapped_column(Numeric(10, 5))
    price_unit: Mapped[str | None] = mapped_column(String(8))
    error_code: Mapped[int | None] = mapped_column(Integer)

    delivered_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    conversation: Mapped["Conversation"] = relationship(back_populates="messages")  # noqa: F821
