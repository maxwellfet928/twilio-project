"""consent state + ledger

Revision ID: 0002_consent
Revises: 0001_core
Create Date: 2025-03-20
"""
from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0002_consent"
down_revision: str | None = "0001_core"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

consent_status = postgresql.ENUM(
    "unknown", "opted_in", "opted_out", name="consent_status", create_type=False
)
consent_source = postgresql.ENUM(
    "inbound_keyword", "web_form", "import_csv", "agent",
    name="consent_source", create_type=False,
)


def upgrade() -> None:
    bind = op.get_bind()
    consent_status.create(bind, checkfirst=True)
    consent_source.create(bind, checkfirst=True)

    op.create_table(
        "consent_state",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("org_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("org.id", ondelete="CASCADE"), nullable=False),
        sa.Column("phone_e164", sa.String(16), nullable=False),
        sa.Column("status", consent_status, nullable=False, server_default="unknown"),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.UniqueConstraint("org_id", "phone_e164", name="uq_consent_org_phone"),
    )
    op.create_index("ix_consent_state_org_id", "consent_state", ["org_id"])
    op.create_index("ix_consent_state_phone_e164", "consent_state", ["phone_e164"])

    op.create_table(
        "consent_event",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("org_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("org.id", ondelete="CASCADE"), nullable=False),
        sa.Column("phone_e164", sa.String(16), nullable=False),
        sa.Column("new_status", consent_status, nullable=False),
        sa.Column("source", consent_source, nullable=False),
        sa.Column("keyword", sa.String(32)),
        sa.Column("note", sa.Text),
        sa.Column("message_sid", sa.String(34)),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )
    op.create_index("ix_consent_event_org_id", "consent_event", ["org_id"])
    op.create_index("ix_consent_event_phone_e164", "consent_event", ["phone_e164"])


def downgrade() -> None:
    op.drop_table("consent_event")
    op.drop_table("consent_state")
    bind = op.get_bind()
    consent_source.drop(bind, checkfirst=True)
    consent_status.drop(bind, checkfirst=True)
