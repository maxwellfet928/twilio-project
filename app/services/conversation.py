"""The inbound turn handler — the heart of the conversational pipeline.

Given an already-validated, already-deduplicated inbound message, this decides
what happens next and returns a `TurnResult` telling the webhook layer whether to
reply synchronously (TwiML), stay silent, or hand off. Consent keywords are
handled here first and unconditionally, because they outrank everything.

Kept intentionally rule-based: a real deployment can swap `_route_topic` for an
LLM turn, but the consent/segment/threading scaffolding around it stays the same.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone

from sqlalchemy.orm import Session

from app.core import keywords
from app.core.keywords import Keyword
from app.models.conversation import Conversation, ConversationStatus
from app.models.message import Message
from app.models.org import Org
from app.models.resident import Resident
from app.models.consent import ConsentSource, ConsentStatus
from app.services import consent_service

# Carrier-required keyword copy. STOP/HELP confirmations must be sent even to
# opted-out numbers, so the webhook layer sends these with bypass_consent=True.
STOP_CONFIRMATION = (
    "You've been unsubscribed and won't get more texts from your property team. "
    "Reply START to resume. Reply HELP for help."
)
START_CONFIRMATION = (
    "You're resubscribed and will get texts from your property team again. "
    "Msg & data rates may apply. Reply STOP to opt out, HELP for help."
)
HELP_RESPONSE = (
    "{org} resident line. Text us about maintenance, rent, or your unit. "
    "Msg & data rates may apply. Reply STOP to opt out."
)


@dataclass
class TurnResult:
    reply_text: str | None        # synchronous TwiML reply, if any
    bypass_consent: bool = False  # true only for STOP/HELP carrier copy
    topic: str | None = None


def handle_inbound(
    session: Session,
    *,
    org: Org,
    resident: Resident,
    conversation: Conversation,
    message: Message,
) -> TurnResult:
    conversation.last_inbound_at = datetime.now(timezone.utc)

    kw = keywords.classify(message.body)
    if kw is not Keyword.none:
        return _handle_keyword(session, org=org, message=message, keyword=kw)

    # Opted-out residents who send anything other than START/HELP get silence —
    # we must not initiate further messaging.
    if not consent_service.can_send(session, org_id=org.id, phone_e164=resident.phone_e164):
        return TurnResult(reply_text=None)

    return _route_topic(conversation, message)


def _handle_keyword(
    session: Session, *, org: Org, message: Message, keyword: Keyword
) -> TurnResult:
    phone = message.from_e164
    if keyword is Keyword.stop:
        consent_service.record_transition(
            session,
            org_id=org.id,
            phone_e164=phone,
            new_status=ConsentStatus.opted_out,
            source=ConsentSource.inbound_keyword,
            keyword=message.body.strip().lower(),
            message_sid=message.message_sid,
        )
        return TurnResult(reply_text=STOP_CONFIRMATION, bypass_consent=True, topic="opt_out")

    if keyword is Keyword.start:
        consent_service.record_transition(
            session,
            org_id=org.id,
            phone_e164=phone,
            new_status=ConsentStatus.opted_in,
            source=ConsentSource.inbound_keyword,
            keyword=message.body.strip().lower(),
            message_sid=message.message_sid,
        )
        return TurnResult(reply_text=START_CONFIRMATION, bypass_consent=True, topic="opt_in")

    # HELP — no state change, carrier-required response.
    return TurnResult(
        reply_text=HELP_RESPONSE.format(org=org.name),
        bypass_consent=True,
        topic="help",
    )


# Very small keyword router standing in for the conversational brain.
_MAINTENANCE = {"leak", "broken", "heat", "ac", "water", "repair", "fix", "clog", "outage"}
_RENT = {"rent", "pay", "payment", "balance", "ledger", "late fee"}


def _route_topic(conversation: Conversation, message: Message) -> TurnResult:
    text = message.body.lower()
    if any(word in text for word in _MAINTENANCE):
        conversation.topic = "maintenance"
        conversation.status = ConversationStatus.awaiting_agent
        return TurnResult(
            reply_text=(
                "Thanks — we've logged your maintenance request and the office will "
                "follow up. If this is an emergency (gas, flooding, no heat), call us."
            ),
            topic="maintenance",
        )
    if any(word in text for word in _RENT):
        conversation.topic = "rent"
        return TurnResult(
            reply_text="For rent and balance questions we'll have the office reach out shortly.",
            topic="rent",
        )

    conversation.topic = conversation.topic or "general"
    conversation.status = ConversationStatus.awaiting_agent
    return TurnResult(
        reply_text="Got it — we've passed this to your property team and they'll reply soon.",
        topic=conversation.topic,
    )
