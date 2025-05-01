"""TwiML response builders for synchronous replies.

We reply synchronously (inside the webhook response) only when the turn is short
enough to land in a segment or two and we have the answer immediately — STOP/
START/HELP confirmations, acknowledgements, simple routing. Anything longer or
slower (a templated multi-segment answer, an agent hand-off, an LLM turn) is sent
asynchronously via REST after we return an empty 204-style TwiML, so we never
hold the webhook open past Twilio's window.
"""
from __future__ import annotations

from twilio.twiml.messaging_response import MessagingResponse


def reply(body: str) -> str:
    resp = MessagingResponse()
    resp.message(body)
    return str(resp)


def empty() -> str:
    """No synchronous reply — we'll either stay silent or send async via REST."""
    return str(MessagingResponse())
