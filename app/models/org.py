"""An Org is a property-management company — one SaaS tenant.

Each org maps to a Twilio subaccount and a Messaging Service (its sender pool).
Inbound webhooks are attributed to an org by the receiving number / messaging
service SID; outbound replies are sent from that org's subaccount so usage and
cost roll up per tenant.
"""
from __future__ import annotations

from sqlalchemy import Boolean, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin, UUIDMixin


class Org(UUIDMixin, TimestampMixin, Base):
    __tablename__ = "org"

    name: Mapped[str] = mapped_column(String(200), nullable=False)
    slug: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)

    # Twilio subaccount that owns this org's numbers + usage.
    twilio_subaccount_sid: Mapped[str | None] = mapped_column(String(34), unique=True)
    # Subaccount auth token, used to validate inbound signatures for this org's
    # numbers. Stored encrypted at rest in real deployments; plaintext column
    # here for clarity of the reference implementation.
    twilio_subaccount_auth_token: Mapped[str | None] = mapped_column(String(64))
    messaging_service_sid: Mapped[str | None] = mapped_column(String(34))

    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    residents: Mapped[list["Resident"]] = relationship(  # noqa: F821
        back_populates="org", cascade="all, delete-orphan"
    )

    def __repr__(self) -> str:  # pragma: no cover
        return f"<Org {self.slug}>"
