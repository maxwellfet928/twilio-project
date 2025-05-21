# Carrier Filtering Runbook

When an org reports "my residents aren't getting replies," this is the triage
path. The raw signal lives in the `message` table: `status` in
(`undelivered`, `failed`) plus `error_code`, populated from the status callback
(`app/api/status.py`). The admin endpoint
`GET /v1/admin/orgs/{org_id}/filtering` buckets these by error code.

## Triage order

1. **Is it actually filtering, or did we suppress it?** Check `consent_state`
   first. A message we never sent because the resident is `opted_out` is not a
   carrier problem — it's the system working. (`error_code` will be empty; there's
   no outbound row, or it never left `queued`.)
2. **Pull the error-code breakdown** for the affected org + window.
3. **Map the code** using the table below and act.

## Error codes we actually see

| Code  | Meaning                                  | Likely cause                                   | Action |
|-------|------------------------------------------|------------------------------------------------|--------|
| 30007 | Message filtered (carrier)               | Content looks promotional; URL shortener; volume spike | Review copy, drop shorteners, confirm CUSTOMER_CARE registration, check for sudden volume |
| 30008 | Unknown error                            | Carrier-side, often transient                  | Retry once; if persistent, open Twilio ticket with sample SIDs |
| 30034 | Message from unregistered 10DLC number   | Number not attached to an approved campaign    | Confirm number is in the campaign's sender pool and campaign is `approved` |
| 30038 | Non-conversational / use-case mismatch   | Traffic doesn't match registered use case      | Re-check registered samples vs real traffic |
| 21610 | Attempt to send to opted-out number      | We tried to message an opted-out resident      | **Bug in our gate** — investigate; `can_send()` should have blocked it |
| 30003 | Unreachable destination                  | Handset off / number ported / landline         | Mark resident number suspect; ask office to confirm |
| 30005 | Unknown destination handset              | Bad/disconnected number                         | Flag for cleanup in PM system of record        |
| 30006 | Landline or unreachable carrier          | Texting a landline                              | Capture mobile number during onboarding        |

## 30007 deep-dive (the common one)

Carrier content filtering is opaque by design. Things that move the needle for a
conversational property line:

- **No public URL shorteners.** bit.ly / tinyurl in a 10DLC message is a strong
  filter signal. Use a branded domain or no link.
- **Segment discipline.** A reply that balloons to 4 UCS-2 segments because of a
  stray emoji both costs more and looks spammier. See `docs/segment-economics.md`;
  we normalize toward GSM-7 before sending.
- **Volume shape.** Conversational traffic is bursty-but-low. A sudden fan-out of
  identical messages looks like marketing — exactly what we don't do.
- **Opt-out language present** on the program's HELP/identifying messages.

## 21610 is our bug, not theirs

If we ever see 21610, the consent gate failed: something sent to an `opted_out`
number. Both the sync and async send paths call `can_send()`; the only sanctioned
bypass is carrier STOP/HELP copy. A 21610 means a code path skipped the gate —
treat it as a P1.

## Evidence to attach to a Twilio support ticket

- 3–5 affected MessageSids
- the org's MessagingService SID + campaign (`CMxxxx`) status
- the error-code breakdown from the admin endpoint
- representative message bodies (to argue content isn't promotional)
