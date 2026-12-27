# Blog draft — failure-first: "Our NDR agent scored 300/300. We didn't trust it."
Status: draft, unpublished. No customer data, no invented interviews.

The first version did the obvious thing: read the failed-delivery reason,
chat in the customer's language, confirm a new slot, write it back. It
scored 300/300 on the sample conversations. That number was the first
failure: the samples are templated, so 100% meant "covers shapes we already
knew", not "works on real customers". We labelled it that way everywhere
and built a seeded, stratified eval report so regressions are attributable
to code, not sampling.

Second failure: retries. The TMS drops webhooks, returns 500s, and only
dedupes if you send an Idempotency-Key — a previous vendor double-booked a
courier's run. A lost response after a successful write looks exactly like
failure. So writes go through a single-writer outbox: unknown is a state,
reconciliation reads TMS truth before any re-send, and the same key is
reused. Chaos tests inject timeout-after-write, 500-storms, stale and
spoofed webhooks, and unconfirmed-write attempts against invariants.

Third: "resolved" was a vanity metric. Customer-said-yes is not
delivered-and-kept. Every write now carries a proof bundle (confirmed?
validated? policy-clean? evidence hash, no PII) and appends to a
hash-chained receipt ledger anyone can verify. Maturity is capped at L1
until shadow-mode and live evidence exist — the dashboard says so.

Fourth: autonomy was a default, not an achievement. Now it's a ladder —
shadow (draft/propose only), assist (human approves), autonomous (named
human + reason) — with a kill switch that beats every mode and charter
kill criteria in code: one false write, one post-STOP contact, or one
forbidden promise and we stop. Consent got the same treatment: quiet
hours, opt-out suppression and erasure tombstones checked before first
contact, identifiers stored only as hashes.

Fifth: desk time was costed at zero. Human handoffs are COGS; at plausible
rates they dominate chat cost and decide whether cost-per-rescued beats the
₹10 finance line. The commercial sheet exposes every assumption.

What we still haven't done, honestly: connected a WhatsApp provider, or run a
shadow week against a real desk. The agent is deterministic on purpose —
legal said no customer PII in third-party AI logs, brands said no discount
promises, and a state machine cannot hallucinate either. If an LLM joins
later, it proposes; the confirmation gate and proof bundle still decide.
