"""Status-callback webhook — reconciles delivery state, price, and error codes.

Twilio posts here as an outbound message moves queued → sent → delivered (or
undelivered/failed). This is where per-segment price and the carrier error code
land, so it feeds both cost attribution and filtering diagnosis. Same security
posture as the inbound webhook: signature-validated and fail-closed.
"""
from __future__ import annotations

from datetime import datetime, timezone

from fastapi import APIRouter, Depends, Request, Response
from fastapi.responses import PlainTextResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core import signature
from app.db import get_session
from app.logging import get_logger
from app.models.message import Message, MessageStatus
from app.models.org import Org

router = APIRouter(prefix="/v1/webhooks", tags=["webhooks"])
log = get_logger(__name__)

_STATUS_MAP = {
    "queued": MessageStatus.queued,
    "sending": MessageStatus.queued,
    "sent": MessageStatus.sent,
    "delivered": MessageStatus.delivered,
    "undelivered": MessageStatus.undelivered,
    "failed": MessageStatus.failed,
}


@router.post("/status")
async def status_callback(request: Request, session: Session = Depends(get_session)) -> Response:
    form = await request.form()
    params = {k: str(v) for k, v in form.items()}

    message_sid = params.get("MessageSid", "")
    msg = session.scalar(select(Message).where(Message.message_sid == message_sid))
    if msg is None:
        # A callback for a message we don't know about — accept (2xx) so Twilio
        # stops retrying, but record nothing.
        log.warning("status_unknown_message", message_sid=message_sid)
        return PlainTextResponse("ok")

    org = session.get(Org, msg.org_id)
    url = signature.public_url_for(request.url.path, request.url.query)
    try:
        signature.validate_signature(
            auth_token=(org.twilio_subaccount_auth_token or "") if org else "",
            signature=request.headers.get("X-Twilio-Signature"),
            url=url,
            params=params,
        )
    except signature.SignatureError as exc:
        log.warning("status_bad_signature", reason=str(exc), message_sid=message_sid)
        return PlainTextResponse("invalid signature", status_code=403)

    raw_status = params.get("MessageStatus", "")
    if raw_status in _STATUS_MAP:
        msg.status = _STATUS_MAP[raw_status]
    if raw_status == "delivered":
        msg.delivered_at = datetime.now(timezone.utc)

    if params.get("ErrorCode"):
        msg.error_code = int(params["ErrorCode"])
    if params.get("Price"):
        msg.price = float(params["Price"])
        msg.price_unit = params.get("PriceUnit")
    if params.get("NumSegments"):
        msg.num_segments = int(params["NumSegments"])

    session.commit()
    log.info("status_updated", message_sid=message_sid, status=raw_status, error=msg.error_code)
    return PlainTextResponse("ok")
