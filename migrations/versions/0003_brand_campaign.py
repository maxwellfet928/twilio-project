"""10DLC brand + campaign registration mirror

Revision ID: 0003_brand
Revises: 0002_consent
Create Date: 2025-04-10
"""
from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0003_brand"
down_revision: str | None = "0002_consent"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

registration_status = postgresql.ENUM(
    "draft", "pending", "approved", "rejected", "suspended",
    name="registration_status", create_type=False,
)


def upgrade() -> None:
    bind = op.get_bind()
    registration_status.create(bind, checkfirst=True)

    op.create_table(
        "brand",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("org_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("org.id", ondelete="CASCADE"), nullable=False),
        sa.Column("legal_name", sa.String(200), nullable=False),
        sa.Column("ein", sa.String(20)),
        sa.Column("tcr_brand_id", sa.String(34), unique=True),
        sa.Column("status", registration_status, server_default="draft"),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )
    op.create_index("ix_brand_org_id", "brand", ["org_id"])

    op.create_table(
        "campaign",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("brand_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("brand.id", ondelete="CASCADE"), nullable=False),
        sa.Column("use_case", sa.String(64), server_default="CUSTOMER_CARE"),
        sa.Column("tcr_campaign_id", sa.String(34), unique=True),
        sa.Column("messaging_service_sid", sa.String(34)),
        sa.Column("status", registration_status, server_default="draft"),
        sa.Column("sample_messages", sa.String(2000)),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )
    op.create_index("ix_campaign_brand_id", "campaign", ["brand_id"])


def downgrade() -> None:
    op.drop_table("campaign")
    op.drop_table("brand")
    bind = op.get_bind()
    registration_status.drop(bind, checkfirst=True)
