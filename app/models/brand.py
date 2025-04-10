"""10DLC brand + campaign registration state, mirrored locally.

The Campaign Registry (TCR) is the source of truth, but we keep a local mirror so
the app can refuse to send on a campaign that isn't approved, and so onboarding
can show registration status without a round-trip. Use case is *conversational*
(low-volume, account-notification / customer-care style), never marketing.
"""
from __future__ import annotations

import enum

from sqlalchemy import Enum, ForeignKey, String
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin, UUIDMixin


class RegistrationStatus(str, enum.Enum):
    draft = "draft"
    pending = "pending"
    approved = "approved"
    rejected = "rejected"
    suspended = "suspended"


class Brand(UUIDMixin, TimestampMixin, Base):
    __tablename__ = "brand"

    org_id: Mapped[UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("org.id", ondelete="CASCADE"), nullable=False, index=True
    )
    legal_name: Mapped[str] = mapped_column(String(200), nullable=False)
    ein: Mapped[str | None] = mapped_column(String(20))
    # Twilio/TCR brand identifier (BNxxxx).
    tcr_brand_id: Mapped[str | None] = mapped_column(String(34), unique=True)
    status: Mapped[RegistrationStatus] = mapped_column(
        Enum(RegistrationStatus, name="registration_status"), default=RegistrationStatus.draft
    )

    campaigns: Mapped[list["Campaign"]] = relationship(
        back_populates="brand", cascade="all, delete-orphan"
    )


class Campaign(UUIDMixin, TimestampMixin, Base):
    __tablename__ = "campaign"

    brand_id: Mapped[UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("brand.id", ondelete="CASCADE"), nullable=False, index=True
    )
    # Conversational / customer-care use case for 10DLC.
    use_case: Mapped[str] = mapped_column(String(64), default="CUSTOMER_CARE")
    tcr_campaign_id: Mapped[str | None] = mapped_column(String(34), unique=True)
    messaging_service_sid: Mapped[str | None] = mapped_column(String(34))
    status: Mapped[RegistrationStatus] = mapped_column(
        Enum(RegistrationStatus, name="registration_status"), default=RegistrationStatus.draft
    )
    # Sample messages submitted to TCR; kept so we can prove what was registered.
    sample_messages: Mapped[str | None] = mapped_column(String(2000))

    brand: Mapped["Brand"] = relationship(back_populates="campaigns")
