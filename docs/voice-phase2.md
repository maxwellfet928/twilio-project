# Phase 2 — Programmable Voice + Media Streams (scaffold)

Not wired into the app yet; this captures the plan and the scaffold in
`app/api/voice.py` so the SMS work doesn't paint us into a corner.

## Goal

Let a resident call the same number they text, and let an agent (human or
assisted) handle the call with the same org/resident/consent context we already
have for SMS.

## Shape

- **Inbound voice webhook** (`POST /v1/webhooks/voice`) returns TwiML. Same
  security posture as SMS: `X-Twilio-Signature` validated, fail-closed; org
  resolved from the dialed number.
- **Sender/resident resolution reused.** A call from a known resident threads into
  the same `conversation` history, so an agent sees the recent texts.
- **Media Streams** (`<Connect><Stream>`) fork the call audio over a WebSocket to a
  transcription/assist service for real-time agent support. The WebSocket endpoint
  authenticates the stream and ties frames back to the CallSid.
- **Consent still applies.** Call recording requires its own disclosure; opt-out
  state is shared with SMS.

## Reuse from Phase 1

- subaccount-per-org + per-tenant cost attribution (voice minutes alongside SMS
  segments)
- signature validation, idempotency on CallSid (`webhook_event.kind="voice"`)
- conversation threading and resident lookup

## Open questions

- Recording storage + retention vs. the TCPA/state two-party-consent rules.
- Whether assist runs synchronously in the media stream or as a sidecar.
