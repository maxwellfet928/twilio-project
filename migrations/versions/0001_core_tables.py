"""core tables: org, resident, conversation, message

Revision ID: 0001_core
Revises:
Create Date: 2025-03-06
"""
from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0001_core"
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

conversation_status = postgresql.ENUM(
    "open", "awaiting_resident", "awaiting_agent", "closed",
    name="conversation_status", create_type=False,
)
message_direction = postgresql.ENUM(
    "inbound", "outbound", name="message_direction", create_type=False
)
message_status = postgresql.ENUM(
    "received", "queued", "sent", "delivered", "undelivered", "failed",
    name="message_status", create_type=False,
)


def upgrade() -> None:
    bind = op.get_bind()
    conversation_status.create(bind, checkfirst=True)
    message_direction.create(bind, checkfirst=True)
    message_status.create(bind, checkfirst=True)

    op.create_table(
        "org",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("name", sa.String(200), nullable=False),
        sa.Column("slug", sa.String(64), nullable=False, unique=True),
        sa.Column("twilio_subaccount_sid", sa.String(34), unique=True),
        sa.Column("twilio_subaccount_auth_token", sa.String(64)),
        sa.Column("messaging_service_sid", sa.String(34)),
        sa.Column("is_active", sa.Boolean, nullable=False, server_default=sa.true()),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )

    op.create_table(
        "resident",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("org_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("org.id", ondelete="CASCADE"), nullable=False),
        sa.Column("phone_e164", sa.String(16), nullable=False),
        sa.Column("full_name", sa.String(200)),
        sa.Column("unit", sa.String(64)),
        sa.Column("external_ref", sa.String(128)),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.UniqueConstraint("org_id", "phone_e164", name="uq_resident_org_phone"),
    )
    op.create_index("ix_resident_org_id", "resident", ["org_id"])
    op.create_index("ix_resident_phone_e164", "resident", ["phone_e164"])

    op.create_table(
        "conversation",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("org_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("org.id", ondelete="CASCADE"), nullable=False),
        sa.Column("resident_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("resident.id", ondelete="CASCADE"), nullable=False),
        sa.Column("status", conversation_status, nullable=False, server_default="open"),
        sa.Column("topic", sa.String(64)),
        sa.Column("last_inbound_at", sa.DateTime(timezone=True)),
        sa.Column("last_outbound_at", sa.DateTime(timezone=True)),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )
    op.create_index("ix_conversation_org_id", "conversation", ["org_id"])
    op.create_index("ix_conversation_resident_id", "conversation", ["resident_id"])

    op.create_table(
        "message",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("org_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("org.id", ondelete="CASCADE"), nullable=False),
        sa.Column("conversation_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("conversation.id", ondelete="CASCADE"), nullable=False),
        sa.Column("direction", message_direction, nullable=False),
        sa.Column("status", message_status, server_default="received"),
        sa.Column("from_e164", sa.String(16), nullable=False),
        sa.Column("to_e164", sa.String(16), nullable=False),
        sa.Column("body", sa.Text, nullable=False, server_default=""),
        sa.Column("message_sid", sa.String(34), unique=True),
        sa.Column("num_segments", sa.Integer, server_default="1"),
        sa.Column("encoding", sa.String(8)),
        sa.Column("price", sa.Numeric(10, 5)),
        sa.Column("price_unit", sa.String(8)),
        sa.Column("error_code", sa.Integer),
        sa.Column("delivered_at", sa.DateTime(timezone=True)),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )
    op.create_index("ix_message_org_id", "message", ["org_id"])
    op.create_index("ix_message_conversation_id", "message", ["conversation_id"])
    op.create_index("ix_message_message_sid", "message", ["message_sid"])


def downgrade() -> None:
    op.drop_table("message")
    op.drop_table("conversation")
    op.drop_table("resident")
    op.drop_table("org")
    bind = op.get_bind()
    message_status.drop(bind, checkfirst=True)
    message_direction.drop(bind, checkfirst=True)
    conversation_status.drop(bind, checkfirst=True)
