# Discovery dossier — Dellivery NDR Rescue (FDE, 5-day placement)

**Source discipline.** No customer interviews were conducted and none are
claimed. Every fact below is tagged: `[BRIEF]` client_brief.md ·
`[TRANSCRIPT]` kickoff_transcript.md · `[PACK]` pilot-pack data inspected
directly · `[ASSUMPTION]` our inference, to validate · `[UNKNOWN]` open.
People named are only those in the transcript.

## Problem as given
- ~18% of COD shipments fail first attempt (NDR). `[BRIEF]`
- 40-person Gurugram NDR desk calls from a spreadsheet, reaches ~35%,
  usually after courier already marked RTO. `[BRIEF]`
- RTO costs brand ₹150–200 two-way freight; brands leaving over RTO. `[BRIEF]`
- Pilot ask: reach every NDR customer ≤30 min on chat, in their language;
  fix slot/address/payment; write outcome to TMS; desk sees all + takeover. `[BRIEF]`
- Success in 4 weeks: pilot-brand RTO 31%→<24%, re-attempt success >70%,
  median resolve <2h. `[BRIEF]` Cost/rescued >₹10 needs finance story. `[TRANSCRIPT]`

## Stakeholders heard (transcript only)
| Person | Role | What they actually said they need |
|---|---|---|
| Ritu Malhotra | Head, Last-Mile Ops | rescued count + cost/rescued on one screen; no discounts ever (brand billed Dellivery last year); "never ordered" insistence → RTO, don't fight; one reminder then desk |
| Karan | TMS engineer | poll 50/page, webhook drops events, 30/min/key, 500s happen; Idempotency-Key or no dedupe (vendor double-booked a courier run last quarter); pincode endpoint before address write |
| Fatima | NDR desk lead | Hinglish Roman (north), Tamil script (TN), Hindi script (older UP/Bihar); some customers abusive → end politely; address fix = house no. + landmark + pincode, pincode often wrong; no customer numbers to third-party AI |

Not heard from: customers, couriers, brands, legal (legal constraints relayed
second-hand), finance. `[UNKNOWN]` — do not present desk/ops views as customer truth.

## Data inspected `[PACK]`
- 2,000 NDR events: NOT_REACHABLE 757, ADDRESS_ISSUE 462,
  FUTURE_DELIVERY 270, REFUSED 266, COD_NOT_READY 245.
- 300 gold conversations: en 94, hinglish 88, hi 69, ta 49; every write
  preceded by a confirmation turn; 11 cases plant a 5-digit pincode then
  correct it. Turns are templated (top turn repeats ~70×) → 300/300 is
  coverage of known shapes, not production accuracy.

## Constraints that are non-negotiable
1. Never double-book a re-attempt (couriers penalised). `[BRIEF][TRANSCRIPT]`
2. No phone/address in third-party AI logs; STOP = never message again. `[BRIEF]`
3. No refund/discount/free-delivery promises. `[BRIEF][TRANSCRIPT]`
4. Re-attempt today→+3d, no Sundays, morning/afternoon/evening. `[BRIEF]`
5. TMS slow/flaky, 30/min, paginated; webhook unreliable → poll truth. `[TRANSCRIPT]`
6. Prepaid via TMS payment link; agent never collects payment. `[TRANSCRIPT]`
7. Exactly one reminder, then desk. No spam. `[TRANSCRIPT]`

## Assumptions we made (validate in week 1)
- `[ASSUMPTION]` Quiet hours 21:00–08:00 IST for first contact (not in pack).
- `[ASSUMPTION]` Desk cost ₹300/h, 6 min/handoff, 10 min/takeover (COGS model).
- `[ASSUMPTION]` Chat infra ₹0.15/message; avoided RTO ₹175 (midpoint of brief range).
- `[ASSUMPTION]` TMS endpoint shapes beyond the transcript (`/v1/pincodes/{pin}` etc.).
- `[ASSUMPTION]` "Rescued" = confirmed reattempt/address/prepaid; final proof is
  delivered-and-kept, which the pilot must measure, not assume.

## Open questions for Dellivery `[UNKNOWN]`
WhatsApp/SMS provider + template approval for ≤30-min first contact? Sunday
rule when +3d window is mostly Sunday? Prepaid link expiry/failure path?
Desk takeover SLA + handoff queue owner? Which brands are pilot brands and
what is their current per-brand RTO baseline? Consent basis for chat contact?
