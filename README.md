# Doorline

Conversational SMS for residential property management.

Doorline gives property-management companies a two-way text line their residents
actually use: maintenance requests, rent questions, package notices, move-out
coordination. SMS is the **primary** interface for the resident — not a
notification afterthought — so the whole system is built around *inbound* being
the important signal: every inbound message is signature-validated, attributed to
the right resident, logged, and answered inside the webhook window.

This is a **conversational** 10DLC use case, not marketing blast. We optimize for
deliverability, carrier trust, segment economics, and TCPA/CTIA correctness rather
than peak throughput.

## What's in here

- **Inbound webhook pipeline** — `X-Twilio-Signature` validation (fail-closed),
  idempotency + replay protection, sender → resident → org resolution.
- **Outbound replies** — synchronous TwiML for short turns, async REST send for
  longer/multi-segment turns that exceed the webhook budget.
- **Consent & opt-out** — STOP / START / HELP handled per CTIA, with TCPA-aware
  capture and an auditable consent ledger in Postgres.
- **Conversation threading** — durable conversation/message model with context
  carried across turns.
- **Segment economics** — GSM-7 vs UCS-2 detection, segment counting, character
  budgeting, per-org cost attribution.
- **Multi-tenant** — each property-management org maps to a Twilio subaccount and
  a Messaging Service / sender pool.
- **Carrier filtering diagnosis** — status-callback ingestion + an error-code
  runbook for triaging 30007 / 30034 / 30038 and friends.

Phase 2 (scaffolded, not wired): Programmable Voice + Media Streams for
agent-assisted resident calls.

## Stack

- Python 3.12 / FastAPI
- PostgreSQL 15 (SQLAlchemy 2.0 + Alembic)
- Twilio Programmable Messaging (Messaging Services, 10DLC)
- pytest

## Layout

```
app/
  api/          FastAPI routers (webhooks, status callbacks, admin, health)
  core/         signature validation, idempotency, consent keywords, segments
  models/       SQLAlchemy models (org, resident, conversation, message, consent…)
  services/     messaging, conversation, consent, cost attribution
  twiml/        TwiML response builders
docs/           10DLC registration, TCPA/CTIA, carrier-filtering runbook, arch
migrations/     Alembic
tests/
```

## Running locally

```bash
cp .env.example .env          # fill in Twilio creds + Postgres DSN
docker compose up -d db
make migrate
make run                      # uvicorn on :8000
```

Point a Twilio Messaging Service inbound webhook at
`POST https://<host>/v1/webhooks/sms` and the status callback at
`POST https://<host>/v1/webhooks/status`.

See [`docs/architecture.md`](docs/architecture.md) for the request lifecycle.
