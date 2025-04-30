"""Resolve an inbound webhook to (org, resident, conversation).

Order of resolution:

1. **Org** — from the receiving number / MessagingServiceSid that Twilio reports.
   In production each org owns a distinct sender pool, so the `To`/
   `MessagingServiceSid` uniquely identifies the tenant. We look up the org so we
   can fetch *its* subaccount token for signature validation.
2. **Resident** — (org_id, from_e164). Unknown senders are auto-provisioned as a
   lightweight resident row so we never drop an inbound message; the PM can merge
   it into their system of record later.
3. **Conversation** — the most recent open conversation for the resident, or a
   new one. This is where cross-turn context lives.
"""
from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.conversation import Conversation, ConversationStatus
from app.models.org import Org
from app.models.resident import Resident


class OrgNotFound(Exception):
    pass


def resolve_org(session: Session, *, to_e164: str, messaging_service_sid: str | None) -> Org:
    stmt = select(Org).where(Org.is_active.is_(True))
    if messaging_service_sid:
        org = session.scalar(stmt.where(Org.messaging_service_sid == messaging_service_sid))
        if org:
            return org
    # Fall back to matching the org that has this number provisioned. In this
    # reference impl the number→org mapping is carried on the messaging service;
    # a real deployment would also keep a phone_number table.
    org = session.scalar(stmt.where(Org.messaging_service_sid == to_e164))
    if not org:
        raise OrgNotFound(f"no org for to={to_e164} mss={messaging_service_sid}")
    return org


def get_or_create_resident(session: Session, *, org: Org, from_e164: str) -> Resident:
    resident = session.scalar(
        select(Resident).where(Resident.org_id == org.id, Resident.phone_e164 == from_e164)
    )
    if resident is None:
        resident = Resident(org_id=org.id, phone_e164=from_e164)
        session.add(resident)
        session.flush()
    return resident


def get_or_open_conversation(session: Session, *, org: Org, resident: Resident) -> Conversation:
    convo = session.scalar(
        select(Conversation)
        .where(
            Conversation.resident_id == resident.id,
            Conversation.status != ConversationStatus.closed,
        )
        .order_by(Conversation.created_at.desc())
    )
    if convo is None:
        convo = Conversation(org_id=org.id, resident_id=resident.id)
        session.add(convo)
        session.flush()
    return convo
