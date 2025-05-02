"""Outbound messaging — the async REST path.

Used for replies that are too long, too slow, or too multi-segment to return
synchronously in the webhook. Every send:

- is blocked if the resident is opted out (consent is checked again here, not just
  in the webhook, so no code path can bypass it),
- is normalized toward GSM-7 and segment-counted before it goes out,
- is logged to `message` with the returned SID and segment accounting,
- is sent from the org's Messaging Service so the sender pool / sticky sender and
  per-tenant billing apply.

Status (price, delivered/undelivered, error_code) is reconciled later from the
status callback — see app/api/status.py.
"""
from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy.orm import Session

from app.config import get_settings
from app.core import segments
from app.logging import get_logger
from app.models.conversation import Conversation
from app.models.message import Direction, Message, MessageStatus
from app.models.org import Org
from app.services import consent_service
from app.services.twilio_client import client_for_org

log = get_logger(__name__)


class ConsentBlocked(Exception):
    """Attempted to send to an opted-out resident."""


def send_reply(
    session: Session,
    *,
    org: Org,
    conversation: Conversation,
    to_e164: str,
    body: str,
    bypass_consent: bool = False,
) -> Message:
    """Send a conversational reply via REST and log it.

    `bypass_consent` exists for exactly one caller: the carrier-required STOP
    confirmation, which CTIA requires us to send even as the user opts out.
    """
    if not bypass_consent and not consent_service.can_send(
        session, org_id=org.id, phone_e164=to_e164
    ):
        raise ConsentBlocked(f"{to_e164} is opted out for org {org.id}")

    body = segments.normalize_for_gsm7(body)
    info = segments.analyze(body)

    settings = get_settings()
    mss = org.messaging_service_sid or settings.twilio_default_messaging_service_sid

    msg = Message(
        org_id=org.id,
        conversation_id=conversation.id,
        direction=Direction.outbound,
        status=MessageStatus.queued,
        from_e164=mss,  # messaging service handles actual sender selection
        to_e164=to_e164,
        body=body,
        num_segments=info.segments,
        encoding=info.encoding,
    )
    session.add(msg)
    session.flush()

    client = client_for_org(org)
    sent = client.messages.create(
        to=to_e164,
        messaging_service_sid=mss,
        body=body,
        status_callback=f"{settings.public_base_url}/v1/webhooks/status",
    )
    msg.message_sid = sent.sid
    conversation.last_outbound_at = datetime.now(timezone.utc)
    session.flush()

    log.info(
        "outbound_sent",
        org_id=str(org.id),
        message_sid=sent.sid,
        segments=info.segments,
        encoding=info.encoding,
    )
    return msg
