# 10DLC Registration — Conversational Use Case

This is the end-to-end playbook we follow to get a property-management org sending
on a US 10DLC number. Doorline is a **conversational / customer-care** use case,
**not marketing**, and registering it as such is what keeps throughput limits and
carrier trust where they need to be.

## The shape of the problem

Every A2P 10DLC message in the US ties back to:

1. a **Brand** (the legal entity — the property-management company), registered
   with The Campaign Registry (TCR) via Twilio, and
2. a **Campaign** (the use case), attached to a **Messaging Service**, which holds
   the **number(s)** the residents text.

We mirror Brand/Campaign state locally (`app/models/brand.py`) so the app can
refuse to send on an unapproved campaign and so onboarding can show status.

## Step 1 — Brand registration

Submitted per org (one legal entity = one brand):

- Legal business name **exactly** as on the EIN/IRS record (mismatches are the #1
  rejection cause).
- EIN, business address, website, vertical (`REAL_ESTATE`).
- Authorized contact.

Outcome: a Brand ID (`BNxxxx`) and a brand "trust score". Sole-proprietor and
unverified brands get throttled hard; for a real PM company we expect a Standard
brand with a usable daily cap.

## Step 2 — Campaign registration (the important part)

Use case: **CUSTOMER_CARE** (conversational). We do **not** register marketing.

What TCR/carriers actually scrutinize:

- **Use-case description** — plain language: "Two-way conversational messaging
  between residents and their property-management office: maintenance requests,
  rent and balance questions, package and access notices, move-in/move-out
  coordination. Resident-initiated and reply-based."
- **Sample messages** — must reflect *real* traffic, both directions, and must
  include opt-out language at least once. We store the submitted samples on the
  campaign row. Example set:
  - "Thanks — we've logged your maintenance request and the office will follow up."
  - "For rent and balance questions we'll have the office reach out shortly."
  - "{Org} resident line. Text us about maintenance, rent, or your unit. Msg &
    data rates may apply. Reply STOP to opt out, HELP for help."
- **Opt-in description + proof** — how the resident consented (lease addendum,
  onboarding web form, or a documented import). This must match what we can show
  from the consent ledger.
- **Help/keywords** — STOP/START/HELP behavior described and actually implemented
  (see `docs/compliance-tcpa.md`).
- **Subscriber opt-in/opt-out/help** flags set to true.
- **Embedded links / phone numbers** — declared honestly; unexpected link
  shorteners are a filtering magnet.

Outcome: a Campaign ID (`CMxxxx`), which gets attached to the org's Messaging
Service.

## Step 3 — Messaging Service + number

1. Create a Messaging Service per org (sender pool, sticky sender, opt-out
   handling config).
2. Attach the approved campaign.
3. Add the long code(s) to the sender pool.
4. Point the inbound webhook at `POST /v1/webhooks/sms` and the delivery status
   callback at `POST /v1/webhooks/status`.

## Step 4 — Verify before going live

- Send a round-trip test from a real handset on a major carrier (AT&T, Verizon,
  T-Mobile each filter differently).
- Confirm STOP returns the carrier opt-out copy and flips `consent_state`.
- Confirm status callbacks populate `price` and `error_code`.

## Common rejections / how we avoid them

| Symptom                          | Cause                                   | Fix                                          |
|----------------------------------|-----------------------------------------|----------------------------------------------|
| Brand rejected                   | Legal name ≠ EIN record                 | Pull exact name from IRS letter              |
| Campaign rejected                | Samples don't match described use case  | Use real traffic, include opt-out copy       |
| Approved but heavy filtering     | Registered as marketing / vague use case| Register CUSTOMER_CARE, describe two-way flow |
| 30034 on send                    | Number not on a registered campaign     | Confirm number is in the campaign's pool     |

See `docs/carrier-filtering-runbook.md` for post-launch error-code triage.
