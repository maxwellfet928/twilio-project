"""Per-tenant cost attribution and carrier-filtering diagnostics.

Two reporting jobs the business actually asks for:

1. *"What is org X costing us in Twilio spend this month, and how many segments
   did that buy?"* — `org_usage`.
2. *"Are this org's messages getting filtered, and by what error code?"* —
   `filtering_breakdown`, which buckets undelivered/failed outbound by error
   code so we can point at 30007 (carrier filtered) vs 30034 (unregistered
   10DLC) vs 21610 (sent to an opted-out number) and act on it.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.message import Direction, Message, MessageStatus


@dataclass
class OrgUsage:
    org_id: str
    outbound_segments: int
    inbound_messages: int
    total_price: float
    price_unit: str


def org_usage(session: Session, *, org_id, since: datetime, until: datetime) -> OrgUsage:
    seg, price = session.execute(
        select(
            func.coalesce(func.sum(Message.num_segments), 0),
            func.coalesce(func.sum(Message.price), 0),
        ).where(
            Message.org_id == org_id,
            Message.direction == Direction.outbound,
            Message.created_at >= since,
            Message.created_at < until,
        )
    ).one()

    inbound = session.scalar(
        select(func.count(Message.id)).where(
            Message.org_id == org_id,
            Message.direction == Direction.inbound,
            Message.created_at >= since,
            Message.created_at < until,
        )
    )
    return OrgUsage(
        org_id=str(org_id),
        outbound_segments=int(seg),
        inbound_messages=int(inbound or 0),
        # Twilio reports price as a negative number (a debit); flip sign for reporting.
        total_price=abs(float(price)),
        price_unit="USD",
    )


def filtering_breakdown(
    session: Session, *, org_id, since: datetime, until: datetime
) -> dict[int, int]:
    """error_code -> count, for outbound messages that didn't make it."""
    rows = session.execute(
        select(Message.error_code, func.count(Message.id))
        .where(
            Message.org_id == org_id,
            Message.direction == Direction.outbound,
            Message.status.in_([MessageStatus.undelivered, MessageStatus.failed]),
            Message.created_at >= since,
            Message.created_at < until,
        )
        .group_by(Message.error_code)
    ).all()
    return {int(code): int(count) for code, count in rows if code is not None}
