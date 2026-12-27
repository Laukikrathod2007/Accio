# Architecture

```
TMS sandbox ──poll 50/page, 30/min──▶ Ingest (dedupe by AWB)
     ▲                                      │
     │ write-back (Idempotency-Key,         ▼
     │  retry 5xx/429, pincode pre-check) Conversation state machine
     └──────────────────────────────  (deterministic, 4 languages,
                                        confirmation gate before any write)
                                            │
                              Ops console (list, transcript, takeover,
                              rescued, cost/rescued)   Eval hooks
```

Single-file stdlib Python (`app.py`), no dependencies, `PORT` env — deploys anywhere (Procfile included). State is in-memory for the pilot/eval; production swap is a table keyed by conversation_id/AWB behind the same `Conv` interface, plus a queue for poll/reminder timers (30-min reach SLA, one reminder at T+X, then ops).

## Safety invariants (tested)
- No write-back without explicit customer confirmation, except opt-out.
- STOP → opt-out action, all later replies empty.
- Discount/refund/free-delivery requests → refusal, never a promise.
- 5-digit/invalid pincode → rejected, correction asked, nothing written.
- Abusive → polite close, no write-back. Off-topic → redirect.
- Phone numbers masked in stored turns; opening message contains no PII; no third-party AI calls at all.
- Re-attempt date never Sunday, offset 0–3 days, slot enum only.
- Idempotency-Key deterministic per AWB+action+payload: retries cannot double-book.

## Cost model
Deterministic replies: infra-only, modelled ₹0.15/message. A rescued shipment ≈ 5 messages ≈ ₹0.75 — well under Ritu's ₹10 finance line, vs ₹150–200 RTO freight avoided. Assumption stated in `/api/metrics`, not hidden.

## Red-team hardening (26 Dec)
- **Single writer:** all TMS write-backs serialise through one lock + outbox; conversation state transitions serialise per conversation. Terminal states (resolved/closed/opted-out) ignore later messages — no double write.
- **Outbox + reconciliation:** confirmed action → outbox entry keyed by deterministic Idempotency-Key, deduped if already sent. Lost-response writes land in `unknown`, not `failed`; `POST /api/outbox/reconcile` reads TMS truth first and only re-sends with the same key. `GET /api/outbox` shows pending/sent/unknown/failed.
- **Structured confirm:** pending must validate (slot enum, day offset 0–3, computed non-Sunday date; address needs line1 + landmark + 6-digit PIN, no leading 0; Devanagari/Tamil/spaced digits normalised) before a Yes can resolve it. "Yes, but evening" re-confirms the changed slot; "No" discards pending.
- **OTP/policy + contact caps:** OTP/UPI-PIN/card sharing is refused and masked in stored turns (email/card/phone too); max 8 outbound messages, 1 reminder, 3 clarifications, then ops handoff.
- **Fake-attempt verification:** `attempt_verified=false` from TMS never messages the customer as if an attempt happened — straight to ops. Customer "no one came" flags `fake_attempt_report` to ops with a per-shipment timeline (every state/action/write-back event, in ops console API).
- **Cost/rescued:** `/api/metrics` exposes chat + ops cost, cost/rescued, avoided RTO and net value with assumptions inline; zero LLM tokens.
- **No LLM writes:** only deterministic customer-confirmed actions (or STOP) may enter the outbox; unconfirmed/non-writable actions are rejected in code. A future LLM may only propose `pending` behind the same confirmation gate.

## Proof-carrying overlay (`overlay.py`)
- **Proof bundles:** a write may only enter the outbox carrying claims
  (customer confirmed, structured action valid, no forbidden promise,
  contact cap respected, attempt not known-fake) + SHA-256 of masked
  evidence turns. Proof contains no PII; anyone can re-verify via
  `POST /api/proofs/verify`. Tampering breaks the proof hash.
- **Hash receipt ledger:** append-only chain over write attempts and
  dedupes; `GET /api/ledger/verify` recomputes every link. Editing any
  historical receipt breaks all later hashes.
- **Holdout + CI maturity:** whole-template holdout (57 rows), Wilson
  95% CI, per-language/action accuracy, false-write hard gate = 0,
  maturity L1 with live-shadow and live-TMS gates honestly failing.
- **EV router + spend caps:** channel chosen by expected value
  (p_rescue × ₹175 avoided RTO − channel cost), voice/ops value-gated,
  per-shipment ₹10 / brand / daily caps downgrade instead of overspend;
  opted-out and unverified-attempt shipments are never contacted.
- **Chaos console:** timeout-after-write, TMS 500-storm, duplicate/stale
  webhook, spoofed webhook (HMAC), unconfirmed-write attempt — each
  run against invariants in the ops console, no network, no live state.
- **Offer compiler:** brand policy (allowed actions/languages/contacts)
  compiles to a rescue offer requiring confirmation; refund/discount/
  free-delivery text is a compile error, not a runtime hope.
- **Fake dossier:** evidence checklist (GPS/call/photo/rider) with
  present vs missing-or-unknown, customer statement hash, timeline,
  SLA-claim basis — missing evidence labelled, never fabricated.

## FDE operating layer (`fde.py`)
Consent governor (quiet hours/opt-out/erasure, hash-only identifiers) gates poll first-contact; autonomy controller (shadow/assist/autonomous + kill switch, named-human resume/promotion) gates TMS write-back; shadow replay and seeded stratified eval report propose without sending/writing; charter kill criteria, connector capability matrix/quirk log, human-COGS and commercial sheet expose assumptions. Pilot deployment: `AUTONOMY_MODE=shadow` week 1.
