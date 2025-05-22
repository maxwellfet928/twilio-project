# Segment Economics

We pay Twilio per **segment**, per recipient, per turn — not per "message." For a
conversational product with thousands of residents each having multi-turn
exchanges, sloppy segment handling is a real line item and a deliverability risk.
The logic lives in `app/core/segments.py`.

## The rules

| Encoding | Single message | Concatenated (per segment) |
|----------|----------------|----------------------------|
| GSM-7    | 160 chars      | 153 chars                  |
| UCS-2    | 70 chars       | 67 chars                   |

- A body that uses only GSM 03.38 characters is sent as **GSM-7**.
- A **single** non-GSM character (emoji, smart quote, many accented letters)
  forces the **entire** message to **UCS-2**, more than halving the per-segment
  budget.
- Nine characters (`^ { } \ [ ~ ] | €`) live in the GSM **extended** table and
  cost **two** units each even in GSM-7.

## Why it matters here

A 150-character reply:

- In GSM-7: **1 segment**.
- Paste it from a doc with a smart apostrophe (`’`) and an em dash (`—`): now
  UCS-2, **3 segments** — 3× the cost for the identical-looking text, and a worse
  filtering profile.

Multiply by every reply to every resident and the smart-quote tax is real.

## What we do about it

1. **Normalize before sending.** `normalize_for_gsm7()` swaps the common
   "looks like ASCII" characters (smart quotes, en/em dashes, ellipsis,
   non-breaking space) back to GSM-safe equivalents. This alone keeps most
   templated replies in one segment.
2. **Count and record.** Every outbound `message` row stores `num_segments` and
   `encoding`, so cost reporting (`app/services/cost.py`) sums *segments*, not
   message counts, and we can spot a template that quietly went UCS-2.
3. **Budget the templates.** Reply copy is written to fit one GSM-7 segment (≤160,
   minus a margin) wherever possible. Where it can't, we accept the second segment
   deliberately rather than by accident.

## Gotchas baked into the analyzer

- The `€` sign is GSM-7 (extended table), so it counts as 2 — `analyze("€"*80)`
  reports 160 weighted chars / 1 segment, not 80.
- Counting must use the **weighted** length for segmentation math, which is why
  `SegmentInfo.char_count` is the weighted value, not `len(text)`.
- Emoji are multi-codepoint; we count Python string length for UCS-2, which is the
  right unit for the 70/67 boundary in practice for the BMP characters residents
  actually send.
