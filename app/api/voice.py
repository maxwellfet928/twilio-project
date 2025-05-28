"""Phase 2 scaffold — Programmable Voice + Media Streams.

Intentionally NOT included in app.main yet. This sketches the inbound voice
webhook with the same security posture as SMS (signature-validated, fail-closed,
org resolved from the dialed number) and a Media Streams hand-off, so the SMS
work stays compatible with the voice plan. See docs/voice-phase2.md.
"""
from __future__ import annotations

from fastapi import APIRouter, Depends, Request, Response
from fastapi.responses import PlainTextResponse
from sqlalchemy.orm import Session
from twilio.twiml.voice_response import Connect, VoiceResponse

from app.config import get_settings
from app.core import signature
from app.db import get_session
from app.services import sender_resolution
from app.services.sender_resolution import OrgNotFound

router = APIRouter(prefix="/v1/webhooks", tags=["voice"])


@router.post("/voice")
async def inbound_voice(request: Request, session: Session = Depends(get_session)) -> Response:
    form = await request.form()
    params = {k: str(v) for k, v in form.items()}
    to_e164 = params.get("To", "")

    try:
        org = sender_resolution.resolve_org(session, to_e164=to_e164, messaging_service_sid=None)
    except OrgNotFound:
        return PlainTextResponse("unknown destination", status_code=404)

    url = signature.public_url_for(request.url.path, request.url.query)
    try:
        signature.validate_signature(
            auth_token=org.twilio_subaccount_auth_token or "",
            signature=request.headers.get("X-Twilio-Signature"),
            url=url,
            params=params,
        )
    except signature.SignatureError:
        return PlainTextResponse("invalid signature", status_code=403)

    # Greeting + fork audio to the assist WebSocket via Media Streams.
    vr = VoiceResponse()
    vr.say(f"Thanks for calling {org.name}. Connecting you now.")
    connect = Connect()
    ws_url = get_settings().public_base_url.replace("https://", "wss://")
    connect.stream(url=f"{ws_url}/v1/voice/stream")
    vr.append(connect)
    return Response(content=str(vr), media_type="application/xml")
