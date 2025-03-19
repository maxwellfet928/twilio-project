"""A Resident is the end consumer texting in.

Sender resolution keys on (org_id, phone_e164): a single phone number can belong
to different residents across different orgs, so the lookup is always scoped to
the org that owns the receiving number.
"""
from __future__ import annotations

from sqlalchemy import ForeignKey, String, UniqueConstraint
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin, UUIDMixin


class Resident(UUIDMixin, TimestampMixin, Base):
    __tablename__ = "resident"
    __table_args__ = (
        UniqueConstraint("org_id", "phone_e164", name="uq_resident_org_phone"),
    )

    org_id: Mapped[UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("org.id", ondelete="CASCADE"), nullable=False, index=True
    )
    phone_e164: Mapped[str] = mapped_column(String(16), nullable=False, index=True)

    full_name: Mapped[str | None] = mapped_column(String(200))
    unit: Mapped[str | None] = mapped_column(String(64))
    # Free-form external id from the PM's system of record (Yardi/AppFolio/etc.).
    external_ref: Mapped[str | None] = mapped_column(String(128))

    org: Mapped["Org"] = relationship(back_populates="residents")  # noqa: F821

    def __repr__(self) -> str:  # pragma: no cover
        return f"<Resident {self.phone_e164} org={self.org_id}>"
