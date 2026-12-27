# Architecture

## System diagram

```
Customer (WhatsApp / eval hook)
        │  text / button_id
        ▼
┌─────────────────────────────────────────────────────────┐
│  app.py  –  ThreadingHTTPServer (stdlib only)           │
│                                                         │
│  Inbound                                                │
│  ┌──────────────┐    ┌────────────────────────────────┐ │
│  │ eval hooks   │    │ /webhooks/whatsapp              │ │
│  │ POST /api/   │    │ HMAC-verify → parse buttons /  │ │
│  │ eval/conv… │    │ text → same agent path         │ │
│  └──────┬───────┘    └───────────────┬────────────────┘ │
│         │                            │                   │
│         ▼                            ▼                   │
│  ┌──────────────────────────────────────────────────┐   │
│  │  Conv (per-shipment state machine)               │   │
│  │  detect_lang → parse_day_slot / parse_address    │   │
│  │  → pending → validate_action → confirmed         │   │
│  │  STOP / abuse / discount / fake-attempt guards   │   │
│  │  brand policy → buttons_for (up to 3 buttons)   │   │
│  └──────────────────────┬───────────────────────────┘   │
│                         │ confirmed action               │
│                         ▼                                │
│  ┌──────────────────────────────────────────────────┐   │
│  │  Outbox (single writer, WRITE_LOCK)              │   │
│  │  make_proof → verify_proof → TMSClient.writeback │   │
│  │  Idempotency-Key (SHA-256 awb+action+payload)    │   │
│  │  status: pending → sent / unknown / failed       │   │
│  │  reconcile: GET /v1/shipments/{awb} → settle()   │   │
│  └──────────────────────┬───────────────────────────┘   │
│                         │                                │
│                         ▼                                │
│  Ledger (hash-chain receipts)   PROOFS dict             │
└─────────────────────────────────────────────────────────┘
        │  Bearer + Idempotency-Key
        ▼
TMS sandbox  (30 req/min, random 500s, paginated)
POST /v1/shipments/{awb}/reattempt|address|payment-mode|rto|opt-out
GET  /v1/pincodes/{pin}   (serviceability pre-check)
GET  /v1/ndr?status=open  (poll, paginated)
```

Single-file stdlib Python (`app.py`), no dependencies, `PORT` env — deploys anywhere (Procfile included). State is in-memory for the pilot/eval; production swap is a table keyed by conversation_id/AWB behind the same `Conv` interface, plus a queue for poll/reminder timers (30-min reach SLA, one reminder at T+X, then ops).

## Data model

| Object | Lives in | Key fields |
|---|---|---|
| `Conv` | `CONVS` dict (memory / `STATE_FILE` JSON) | `id`, `meta` (awb/brand/reason/language), `state`, `pending`, `action`, `turns[]`, `timeline[]`, `buttons[]`, `arm` |
| `OutboxEntry` | `outbox.entries` dict | `key` (Idempotency-Key), `awb`, `action`, `status` (pending/sent/unknown/failed), `proof_hash`, `result` |
| `LedgerReceipt` | `LEDGER.receipts` list | `seq`, `ts`, `kind`, `awb`, `action`, `idempotency_key`, `proof_hash`, `prev_hash`, `receipt_hash` |
| `ProofBundle` | `PROOFS` dict | `proof_hash`, `claims[]`, `evidence_hash`, `masked_turns_hash` |
| `Dispute` | `DISPUTES.items` dict | `id`, `conversation_id`, `awb`, `customer_statement`, `evidence_requested`, `status`, `outcome` |
| `VoiceCall` | `VOICE.items` dict | `id`, `conversation_id`, `language`, `script`, `status`, `keypresses[]` |
| `BrandConfig` | `BRANDS.brands` dict | `allowed_actions[]`, `languages[]`, `tone`, `sign_off` |

State snapshot (`STATE_FILE`): atomic `open → write → os.replace`, excludes live function references (`pin_check`, `tms_client`), restored on boot.

## Trade-offs

| Decision | What we chose | What we gave up | Why |
|---|---|---|---|
| No LLM at runtime | Deterministic rules + parser | Coverage on messy free text | No PII leaves server; no discount can be hallucinated; fully testable |
| Stdlib only | Zero dependencies | Richer frameworks | Deploys anywhere, no pip install, no supply-chain risk |
| In-memory state | Simple; eval-friendly | Survives restarts only with `STATE_FILE` | Pilot scale; production swap is one line |
| Buttons + free text | Lower friction than text-only; covers what buttons can't | More complex than buttons-only | Addresses need landmarks and pincodes; slots need "parso subah" |
| State machine single writer | No double-books | Throughput capped at one write at a time | Courier penalties for duplicate reschedules outweigh throughput concerns |
| Lost-response → reconcile | Never blind-retry | Extra GET to TMS before re-send | A 503 after a successful write must not create two timeline entries |
| Confirm before every write | Zero false writes | Longer conversation | Courier SLA, brand trust, legal requirement |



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
