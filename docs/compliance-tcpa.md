# TCPA / CTIA Compliance Notes

This is the "where the traps are" document. It records the rules we encode in
code, not legal advice — but the code in `app/core/keywords.py`,
`app/services/consent_service.py`, and `app/services/conversation.py` exists
specifically to satisfy what's written here.

## The non-negotiables

1. **Opt-out is immediate and absolute.** The moment a resident texts a STOP
   keyword we flip `consent_state` to `opted_out` and send exactly one
   carrier-required confirmation — nothing else, ever, until they opt back in.
   Encoded in `_handle_keyword()` + the `can_send()` gate that every outbound path
   (sync *and* async) checks.

2. **STOP/START/HELP must always work**, on every campaign, regardless of
   conversation state. They're matched first, before any routing or topic logic.

3. **Consent must be provable.** Sending requires prior express consent. We keep
   an append-only `consent_event` ledger recording *when*, *how* (source), and the
   *verbatim keyword* for every transition. The ledger is never updated in place.

4. **Honor opt-out across the org, keyed on the phone number** — not just within
   one conversation. `(org_id, phone_e164)` is the consent key.

## Keyword matching: deliberately strict

A resident texting "please STOP the leak in unit 4" is reporting a maintenance
emergency, not opting out. We only treat a message as a keyword when the keyword
is the **entire trimmed message** (case-insensitive). Getting this wrong in either
direction is a trap:

- Too loose → we silence a resident who needed help (and lose the audit story).
- Too strict → we miss a real opt-out and rack up TCPA exposure.

Aliases we honor (per CTIA): STOP/STOPALL/UNSUBSCRIBE/CANCEL/END/QUIT,
START/YES/UNSTOP, HELP/INFO.

## Carrier-required copy

- **STOP** → one confirmation that they're unsubscribed + how to resume. Sent with
  `bypass_consent=True` because it must go out *as* they opt out.
- **HELP** → identify the program, what it's for, "Msg & data rates may apply",
  and how to opt out. No state change.
- **START** → confirm resubscribe, restate rates + opt-out.

## Quiet hours / time-of-day

TCPA restricts marketing messages to 8am–9pm in the **recipient's** local time.
Our use case is conversational and resident-initiated, which is treated
differently, but we still avoid initiating outbound outside that window. Resident
*replies* to an inbound (within the conversation session) are not constrained the
same way. When we add proactive outbound (e.g., scheduled maintenance reminders),
that path must consult the resident's timezone before sending.

## Data retention

- The consent ledger is retained for the life of the relationship plus the
  statutory window — it's the evidence we opted-in/honored opt-out correctly.
- Message bodies may contain PII (unit numbers, names); access to `message` and
  `admin` endpoints is restricted and audited.

## What this product is NOT

Not marketing. No promotional blasts, no purchased lists, no "re-engagement"
campaigns. Every outbound is either a direct reply within an active resident
conversation or carrier-required keyword copy. Keeping that line bright is what
keeps deliverability high and TCPA risk low.
