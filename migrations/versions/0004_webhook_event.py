"""idempotency / replay ledger for inbound webhooks

Revision ID: 0004_webhook
Revises: 0003_brand
Create Date: 2025-04-24
"""
from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0004_webhook"
down_revision: str | None = "0003_brand"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "webhook_event",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("provider_event_id", sa.String(64), nullable=False, unique=True),
        sa.Column("kind", sa.String(32), server_default="sms_inbound"),
        sa.Column("received_at", sa.DateTime(timezone=True)),
        sa.Column("response_status", sa.Integer),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )
    op.create_index("ix_webhook_event_provider_event_id", "webhook_event", ["provider_event_id"])


def downgrade() -> None:
    op.drop_table("webhook_event")
