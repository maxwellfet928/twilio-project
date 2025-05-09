"""Inbound SMS webhook.

The contract with Twilio: respond 2xx fast, with either TwiML (a synchronous
reply) or empty TwiML (we'll follow up async, or stay silent). The ordering below
is deliberate and security-first:

    1. read the raw form body exactly as Twilio sent it
    2. resolve the org from the destination → get the subaccount auth token
    3. VALIDATE THE SIGNATURE against that token — fail closed
    4. claim the MessageSid (idempotency / replay) — duplicates short-circuit
    5. log the inbound message
    6. run the conversational turn (consent keywords first)
    7. reply: TwiML now, or empty + async REST for long turns

Nothing with a side effect happens before step 3. An unsigned or wrongly-signed
request never reaches resident lookup, logging, or a reply.
"""
from __future__ import annotations

from fastapi import APIRouter, Depends, Request, Response
from fastapi.responses import PlainTextResponse
from sqlalchemy.orm import Session

from app.core import signature
from app.core.idempotency import claim_event
from app.db import get_session
from app.logging import get_logger
from app.models.message import Direction, Message, MessageStatus
from app.services import conversation as convo_service
from app.services import messaging, sender_resolution
from app.services.sender_resolution import OrgNotFound
from app.twiml import responses

router = APIRouter(prefix="/v1/webhooks", tags=["webhooks"])
log = get_logger(__name__)

_TWIML = "application/xml"


@router.post("/sms")
async def inbound_sms(request: Request, session: Session = Depends(get_session)) -> Response:
    form = await request.form()
    params = {k: str(v) for k, v in form.items()}

    message_sid = params.get("MessageSid", "")
    from_e164 = params.get("From", "")
    to_e164 = params.get("To", "")
    body = params.get("Body", "")
    mss = params.get("MessagingServiceSid")

    # contextvars so every log line for this turn carries the SID.
    log.bind(message_sid=message_sid)

    # (2) Resolve org first — we need its subaccount token to verify the signature.
    try:
        org = sender_resolution.resolve_org(session, to_e164=to_e164, messaging_service_sid=mss)
    except OrgNotFound:
        # Unknown destination: refuse, don't 500. Nothing has been persisted.
        log.warning("inbound_unknown_org", to=to_e164, mss=mss)
        return PlainTextResponse("unknown destination", status_code=404)

    # (3) Signature validation — fail closed.
    url = signature.public_url_for(request.url.path, request.url.query)
    try:
        signature.validate_signature(
            auth_token=org.twilio_subaccount_auth_token or "",
            signature=request.headers.get("X-Twilio-Signature"),
            url=url,
            params=params,
        )
    except signature.SignatureError as exc:
        log.warning("inbound_bad_signature", reason=str(exc), org_id=str(org.id))
        return PlainTextResponse("invalid signature", status_code=403)

    # (4) Idempotency / replay: claim the SID. Duplicate retries short-circuit.
    if not claim_event(session, provider_event_id=message_sid, kind="sms_inbound"):
        session.commit()
        log.info("inbound_duplicate", org_id=str(org.id))
        return Response(content=responses.empty(), media_type=_TWIML)

    resident = sender_resolution.get_or_create_resident(session, org=org, from_e164=from_e164)
    conversation = sender_resolution.get_or_open_conversation(
        session, org=org, resident=resident
    )

    # (5) Log inbound before doing anything that could fail.
    inbound = Message(
        org_id=org.id,
        conversation_id=conversation.id,
        direction=Direction.inbound,
        status=MessageStatus.received,
        from_e164=from_e164,
        to_e164=to_e164,
        body=body,
        message_sid=message_sid,
        num_segments=int(params.get("NumSegments", "1") or 1),
    )
    session.add(inbound)
    session.flush()

    # (6) Run the turn.
    result = convo_service.handle_inbound(
        session, org=org, resident=resident, conversation=conversation, message=inbound
    )

    # (7) Reply.
    if result.reply_text is None:
        session.commit()
        return Response(content=responses.empty(), media_type=_TWIML)

    # Short turns reply synchronously via TwiML. STOP/HELP carrier copy always
    # goes out synchronously and bypasses the consent gate.
    if result.bypass_consent:
        session.commit()
        return Response(content=responses.reply(result.reply_text), media_type=_TWIML)

    # Conversational replies go out via REST so we never risk the webhook window,
    # and so they're logged with full segment + cost accounting.
    try:
        messaging.send_reply(
            session,
            org=org,
            conversation=conversation,
            to_e164=from_e164,
            body=result.reply_text,
        )
    except messaging.ConsentBlocked:
        log.info("reply_suppressed_opt_out", org_id=str(org.id))
    session.commit()
    return Response(content=responses.empty(), media_type=_TWIML)
