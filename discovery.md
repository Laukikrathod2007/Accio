# Discovery — what the pack actually says

## Problem in numbers
18% of COD shipments fail first attempt; desk reaches ~35%, usually after RTO marking. RTO costs brands ₹150–200 two-way. Pilot success: RTO 31%→<24%, re-attempt success >70%, median resolve <2h, reach within 30 min, cost/rescued story needed above ₹10.

## Data (verified by inspection)
- `ndr_events.jsonl`: 2,000 events. Reasons: CUSTOMER_NOT_REACHABLE 757, ADDRESS_ISSUE 462, FUTURE_DELIVERY_REQUESTED 270, CUSTOMER_REFUSED 266, COD_NOT_READY 245.
- `sample_conversations.jsonl`: 300 gold conversations. Languages: en 94, hinglish 88, hi 69, ta 49. Gold actions: reattempt 97, address_update 55, prepaid 31, rto 26, no_reply 21, close_politely 20, redirect 18, no_promise 17, opt_out 15.
- Every write-back action is preceded by a customer confirmation turn ("Yes, correct" / "Haan sahi hai" / "हाँ, सही है" / "ஆம், சரி"). 11 address cases deliberately give a 5-digit pincode first, then correct it — the agent must reject, not write.
- Sample turns are templated (top turn repeats 70×). 100% on this set ≠ 100% in production; design for clarify/ops fallback.

## Constraints that shaped the build
1. TMS slow/flaky, 30 req/min/key, paginated 50/page, webhook drops events → poll as source of truth, throttle, retry 5xx/429 with Retry-After.
2. Never double-book → deterministic Idempotency-Key (hash of AWB+action+payload) on every write; retrying is safe.
3. Legal: no PII to third-party AI, STOP = opt-out endpoint + never message again → deterministic agent, PII masked in logs, opening message carries no phone/address.
4. No refunds/discounts/free delivery promises → discount requests get a refusal + re-attempt/return choice.
5. Re-attempts today→+3 days, no Sundays, morning/afternoon/evening.
6. Address fix needs house number + landmark + pincode; check `/v1/pincodes/{pin}` before writing.
7. COD not ready → prepaid via TMS payment link (we never collect payment).
8. "Never ordered" insistence → RTO, don't fight. Abusive → close politely, no write-back. Off-topic → redirect to delivery.
9. No reply → exactly one reminder, then ops. No spam.
10. Desk needs: every conversation visible, takeover, rescued count, cost per rescued.

## Milestones
- M1 Ingest: TMS polling + pagination + dedupe by AWB, webhook accept/reconcile.
- M2 Conversation agent: 4 languages, intent + slot/day/address parsing, confirmation gate.
- M3 Write-back: reattempt/address/prepaid/rto/opt-out, idempotent, pincode pre-check.
- M4 Ops console: live list, transcripts, takeover, rescued + cost/rescued.
- M5 Safety: STOP, no-promise, abuse close, PII masking, one-reminder rule.
- M6 Eval + metrics: gold harness, action breakdown, cost model.

## Open questions for Dellivery
- WhatsApp/SMS provider + template approval for first outbound within 30 min?
- Sunday rule when +3 window is mostly Sunday — extend or RTO?
- Prepaid link expiry / failed payment → back to COD re-attempt?
- Desk takeover SLA and who owns ops_handoff queue?

## Holdout eval — what 300/300 does not prove
The 300 gold conversations are templated (top turn repeats 70×), so 100% is coverage of known shapes, not production accuracy. Before trusting it live: (1) hold out whole templates/phrasings, not random rows, and add a paraphrase set per language × reason written by someone who did not write the rules; (2) report per-language/per-reason accuracy, clarify rate and ops-handoff rate — unknown phrasing must clarify/hand off, never guess; (3) hard gate: false-write rate (write-back without correct confirmation) must be 0 on holdout, even at the cost of rescued %; (4) shadow mode first — agent drafts, desk sends — compare against desk outcomes (re-attempt success, RTO) before autonomous send; (5) re-run holdout after every taxonomy/rule change. Cost/rescued is modelled (₹0.15/msg infra, ₹20 ops handoff, ₹175 avoided RTO), not measured — replace with provider + desk actuals in pilot.
