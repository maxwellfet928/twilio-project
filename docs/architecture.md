# Architecture

Doorline is a single FastAPI service in front of Postgres, talking to Twilio
Programmable Messaging. The design centers on one thing: an inbound resident text
is the important event, and it must be handled securely, attributed correctly,
logged durably, and answered inside Twilio's webhook window.

## Request lifecycle (inbound SMS)

```
Resident ──SMS──▶ Carrier ──▶ Twilio Messaging Service
                                   │  POST /v1/webhooks/sms  (signed)
                                   ▼
                         ┌──────────────────────┐
                         │  app/api/webhooks.py │
                         └──────────────────────┘
   1. read raw form body (exact bytes Twilio signed)
   2. resolve_org(to, messaging_service_sid)   → which tenant? which token?
   3. validate_signature(org.subaccount_token) → FAIL CLOSED (403)
   4. claim_event(MessageSid)                  → duplicate? short-circuit
   5. get_or_create_resident / conversation    → sender resolution + threading
   6. log inbound Message row                  → durable before any reply
   7. handle_inbound()                         → consent keywords FIRST, then route
   8. reply:
        - STOP/START/HELP  → synchronous TwiML (carrier copy, consent-bypassing)
        - short ack        → synchronous TwiML
        - longer turn      → empty TwiML + async REST send (messaging.send_reply)
```

Steps 1–3 contain **no side effects**. An unsigned or wrongly-signed request is
rejected before any database write or outbound call.

## Why org resolution comes before signature validation

The signature is computed with the **subaccount** auth token, and we don't know
which subaccount until we know which org owns the destination number. So we look
up the org by `To` / `MessagingServiceSid` (both untrusted at that point) purely
to *select a key*. The lookup is read-only and side-effect-free; the request is
still rejected if the signature doesn't verify against that key. We never trust
the body — we only use it to pick which token to verify against.

## Synchronous vs asynchronous replies

| Reply type                        | Path        | Why                                        |
|-----------------------------------|-------------|--------------------------------------------|
| STOP / START / HELP confirmations | TwiML (sync)| Tiny, instant, carrier-required            |
| Short acknowledgement             | TwiML (sync)| One segment, no external call needed       |
| Templated / multi-segment / slow  | REST (async)| Don't hold the webhook open; full logging  |

The webhook window is generous but finite, and a synchronous reply that depends
on a slow downstream (an LLM turn, an external lookup) risks a Twilio timeout —
which triggers a retry, which we then have to dedupe. Pushing those onto the REST
path keeps the webhook fast and the accounting clean.

## Multi-tenancy

- **Org = SaaS tenant = Twilio subaccount.** Numbers, usage, and price roll up per
  subaccount, which is the unit of cost attribution.
- **Messaging Service per org** provides the sender pool, sticky sender, and the
  attachment point for the org's approved 10DLC campaign.
- Inbound attribution keys on the receiving number / MessagingServiceSid; resident
  lookup is always scoped `(org_id, phone)` so the same phone can exist under
  multiple orgs without collision.

## Data model

See `app/models/`. Highlights:

- `message` is the append-mostly log of every inbound/outbound SMS, including
  segment count, encoding, price, and error code (reconciled from status callbacks).
- `consent_state` (fast read) + `consent_event` (append-only ledger) separate
  "what is the current status" from "prove how we got here" — the TCPA audit trail.
- `webhook_event` is the idempotency ledger: claim a MessageSid before processing.

## Failure posture

- Signature failure → 403, nothing persisted.
- Unknown destination → 404, nothing persisted.
- Duplicate MessageSid → empty TwiML, no second reply.
- Downstream send failure / opt-out → inbound is still logged; reply is suppressed
  and the event recorded.
