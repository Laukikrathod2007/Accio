# Dellivery NDR Rescue

Chat-first NDR rescue for Dellivery: reach every failed COD delivery in the customer's language (English / Hindi / Hinglish / Tamil), fix slot, address or payment, write the outcome back to the TMS exactly once, and give the Gurugram desk a live console with takeover.

**Design choice that matters:** deterministic agent, no LLM in the loop. Legal said no phone numbers/addresses in third-party AI logs, brands said no refund/discount promises, couriers get penalised for double-booking. A rule-based state machine cannot hallucinate a discount, cannot leak PII to a model vendor, costs ~₹0.15/message in infra, and is fully testable against the 300 gold conversations. An LLM can be added later behind the same confirmation gate for free-text it cannot parse — today unparsed text asks a clarifying question or hands to ops, never guesses a write-back.

## Setup

```bash
git clone https://github.com/Laukikrathod2007/Accio
cd Accio
python3 app.py                      # starts on PORT (default 8000), stdlib only — no pip install
```

Copy `.env.example` to `.env` and fill in the values you need:

```bash
cp .env.example .env
# minimum for the eval hooks:  EVAL_HOOKS=1  (already the default)
# live TMS write-back:         TMS_API_KEY=<your sandbox key>
# ops desk login:              OPS_TOKEN=<any secret>
# state persistence:           STATE_FILE=/var/data/state.json
```

Get a TMS sandbox key: `POST https://d2fx6o52qv8n2b.cloudfront.net/v1/sandbox/tenants {"name":"..."}` — the endpoint is flaky, retry with backoff.

**No test logins required.** The eval hooks (`POST /api/eval/conversations`, `POST /api/eval/conversations/{id}/messages`) work without any authentication. The ops console at `/` is also open by default — set `OPS_TOKEN` in env to require a token for desk endpoints.

## Feature status

| Feature | Status | How to verify |
|---|---|---|
| Eval hooks (exact spec shape) | ✅ live | `POST /api/eval/conversations {"awb","tms_api_key"}` |
| Agent: 4 languages, 5 failure reasons | ✅ 300/300 templated eval | `python3 eval_harness.py` |
| TMS client: backoff, rate-limit, pagination, idempotency | ✅ tested | `GET /api/outbox`, unit tests |
| Idempotent write-back + lost-response reconcile | ✅ tested | `POST /api/outbox/reconcile`, `test_features.py` |
| Pincode serviceability pre-check | ✅ live (calls `/v1/pincodes/{pin}`) | Try pincode 999999 → rejected before confirm |
| Per-shipment timeline | ✅ live | `GET /api/conversations` → `timeline` field |
| Ops console: filters, takeover, metrics | ✅ live | `/` |
| Human reply + release to bot | ✅ live | `POST /api/conversations/{id}/agent-message`, `.../release` |
| Exception queue (P0–P3, SLA-sorted) | ✅ live | `GET /api/exceptions` |
| WhatsApp reply buttons | ✅ live | `{"button_id":"tm_morning"}` in eval messages |
| Fake-attempt disputes | ✅ live | `GET /api/disputes` |
| Per-brand policy (G2) | ✅ live | `GET /api/brands`, `POST /api/brands/{name}` |
| A/B experiment + holdout | ✅ live (off by default) | `EXPERIMENT=1`, `GET /api/experiment` |
| Voice callback queue + DTMF | ✅ queue only (no provider) | `GET /api/voice/queue`, `POST /api/voice/{id}/keypress` |
| WhatsApp Cloud API adapter | ✅ implemented, not wired to Meta | Set `WA_TOKEN`, `WA_PHONE_ID` |
| Persistence across restarts | ✅ implemented | `STATE_FILE=` env |
| Optional masked LLM fallback | ✅ implemented, off by default | `LLM_API_KEY=` env |
| PII masking (phone/email/card/OTP) | ✅ tested | `test_redteam.py` |
| STOP opt-out (all variants, all states) | ✅ tested | `test_features.py::StopPrecedence` |
| Proof ledger + hash chain | ✅ live | `GET /api/ledger/verify` |
| Pre-delivery check (bonus) | ✅ live | `reason_code: PRE_DELIVERY` |
| Discount/refund refusal | ✅ no-promise rule enforced in code | `test_redteam.py` |
| Discovery note (M1) | ✅ | `docs/discovery.md`, `docs/FDE_DISCOVERY_DOSSIER.md` |

## AI usage log

**How AI was used to build this project:**

- Claude (Kiro IDE) wrote and iterated on all code, tests, and documentation across 5 days of building.
- The agent runtime is **fully deterministic** — no AI/LLM runs at request time. No customer message, phone number, address, or AWB is ever sent to any AI vendor.
- AI was used only during development (code generation, debugging, red-teaming) — not in production.
- An optional `LLM_API_KEY` env var enables an intent-extraction fallback for unparsed free text; it strips all digits and address words before the call, never receives PII, and only proposes a slot/intent that the customer must still confirm. It is **off by default**.


```
python3 app.py            # PORT env, default 8000; stdlib only
TMS_API_KEY=<key> python3 app.py   # enables TMS poll + write-back
python3 -m unittest       # 110 tests
python3 eval_harness.py   # 300 gold conversations
```
Get a sandbox key: `POST https://d2fx6o52qv8n2b.cloudfront.net/v1/sandbox/tenants {"name":"..."}` (flaky — retry with backoff; verified live 26 Dec, see below). Deploy: `render.yaml` / `Dockerfile` / `Procfile`, env in `.env.example` (`EVAL_HOOKS=1`).

## API
- `GET /` ops console · `GET /health` · `GET /api/metrics` · `GET /api/conversations`
- **Mandatory eval hooks** (`EVAL_HOOKS=1`, default on): `POST /api/eval/conversations` `{"awb","tms_api_key"}` reads the NDR from the TMS sandbox with that key → `{"conversation_id","messages":[{"text"}]}`; `POST /api/eval/conversations/{id}/messages` `{"text"}` → `{"messages":[{"text"}]}` after acting, including TMS write-back with that key. Richer fields (reply/action/state/writeback/proof) are included alongside. `{reason_code,language,city,brand}` create and `POST /api/eval/messages` also work for demos.
- `POST /api/conversations/{id}/takeover` · `POST /api/conversations/{id}/reminder` (one reminder, then ops handoff)
- `GET /api/outbox` · `POST /api/outbox/reconcile` (unknown writes: read TMS truth, else resend same Idempotency-Key)
- `POST /api/ndr/poll` — poll TMS (source of truth; webhook at `/webhooks/tms` is HMAC-signed when `WEBHOOK_SECRET` set, deduped + stale-guarded, reconciled by polling)
- Proof overlay: `GET /api/proofs` · `POST /api/proofs/verify` · `GET /api/ledger` · `GET /api/ledger/verify`
- `GET /api/holdout` — whole-template holdout, Wilson CI, maturity gates
- `POST /api/router/decision` · `GET /api/router/budget` — EV channel routing under spend caps (`EV_PER_SHIPMENT_CAP_INR`, `EV_DAILY_CAP_INR`)
- `POST /api/offers/compile` — brand-policy rescue offers; forbidden promises cannot compile
- `POST /api/chaos/run` · `GET /api/chaos/scenarios` — fault injection vs invariants
- `GET /api/fake-dossiers` · `GET /api/conversations/{id}/fake-dossier`

## Product layer (`features.py`)
- **Buttons first, free text second.** Every reply carries up to 3 WhatsApp reply buttons for the current state (e.g. *Kal subah / Kal shaam / Koi nahi aaya*, then *Haan sahi hai / Nahi, badlo*). A tap sends `{"button_id"}`; buttons map to phrases the deterministic parser already handles, so taps and typed text take the same path. Free text in 4 languages covers what buttons can't: "parso subah", full addresses, Hinglish STOP.
- **Fake-attempt disputes.** "Nobody came" opens a dispute (`GET /api/disputes`, `POST /api/disputes/{id}/resolve` with `attempt_valid|fake_confirmed`) that asks for courier GPS, call log and doorstep photo instead of blindly rescheduling.
- **Pre-delivery check.** `reason_code: PRE_DELIVERY` messages COD customers before the first attempt: available / pay online now / pick a slot.
- **Per-brand policy (G2).** `GET /api/brands`, `POST /api/brands/{name}` `{allowed_actions, languages, sign_off}`. Disallowed actions are hidden from buttons and routed to ops, never written.
- **A/B with holdout.** `EXPERIMENT=1` splits shipments deterministically: agent / buttons-only baseline / no-contact holdout. `GET /api/experiment` reports kept-rate with Wilson CIs, and shows lift only when both arms have at least 30 conversations. The outcome is a proxy (confirmed action) until TMS delivered/RTO scans are joined.
- **Voice for non-responders.** After one reminder with no reply, the shipment is queued for an IVR call in the customer's language (`GET /api/voice/queue`). Keypresses (`POST /api/voice/{id}/keypress {"digit"}`) go through the same confirmation gate. No telephony provider is connected (`VOICE_PROVIDER`), so calls stay queued.
- **Exception queue.** `GET /api/exceptions` is one SLA-sorted list: P0 write-unknown, P1 failed write / fake attempt, P2 handoff / human-owned, P3 voice callback.
- **Human takeover that works.** `POST /api/conversations/{id}/agent-message {"text"}` lets the desk reply (the bot is muted, and customer messages still reach the desk). `POST .../release` hands the conversation back to the bot.
- **STOP precedence.** STOP, "message mat karo", "मैसेज मत भेजो" and similar beat pending confirmations, drafts and resolved states.
- **Optional LLM fallback.** With `LLM_API_KEY` set (any OpenAI-compatible endpoint), it runs only on text the rules could not parse. Digits and address words are stripped before the call. It returns intent + day/slot only, never writes, and the customer must still confirm. It is off by default and the eval runs rules-only.
- `GET /api/proof` gives a requirement → evidence matrix (M1–M6, G1–G2, bonus). `GET /api/channels` shows what is actually connected.

## Going live (what is real vs. what you must connect)
| Piece | Status | Env |
|---|---|---|
| WhatsApp Cloud API adapter (send text/buttons/template, webhook verify, `X-Hub-Signature-256`, message-id dedup, unknown senders ignored, voice/photo → ops) | Implemented + unit-tested with a mocked sender; **not yet tested against Meta** | `WA_TOKEN`, `WA_PHONE_ID`, `WA_VERIFY_TOKEN`, `WA_APP_SECRET`, `WA_TEMPLATE`, `WA_TEMPLATE_LANG` |
| Start a WhatsApp rescue | `POST /api/whatsapp/start {phone, awb, brand, reason_code, language}`. The raw phone stays server-side and is never in `/api/conversations` | — |
| Ops login | Token on all desk endpoints; eval hooks stay open | `OPS_TOKEN` |
| Persistence | Atomic JSON snapshot of conversations, outbox, ledger, proofs, disputes, voice queue. Restored on boot. Needs a persistent disk | `STATE_FILE=/var/data/state.json` |
| TMS | Client is real; connected only to the hackathon mock. A real carrier TMS needs its own connector | `TMS_BASE`, `TMS_API_KEY` |
| Voice | Queue + DTMF flow only | `VOICE_PROVIDER` |
| Compliance | Not done: Meta template approval, DPDP review, real opt-in records | — |

## Verified
- Eval harness: **300/300** gold actions incl. slot/day, landmark/pincode, bad-pincode rejection. Honest label: sample conversations are templated, so this proves the state machine covers the known shapes — not real-world accuracy. Held-out phrasing will fall to clarify/ops, by design.
- 110/110 unit tests (77 core + 33 product-layer in `test_features.py`; state machine, outbox dedupe/reconcile, OTP policy, fake-attempt, contact caps, digit-PIN variants, proof tamper, ledger chain, holdout gates, EV caps, chaos invariants, offer compiler, fake dossier); HTTP hooks + overlay endpoints smoke-tested end to end.
- Holdout: whole-template split, 57/57 held out, 95% Wilson CI 0.937–1.0, false writes 0, maturity **L1 capped** (sandbox write-back verified live; no real-desk shadow evidence).
- Proof-carrying writes: every confirmed action gets a proof bundle (claims + evidence hash, no PII) before any TMS write; every write attempt/dedupe appends a hash-chained ledger receipt.
- Docs: `discovery.md` (M1), `ARCHITECTURE.md`, `WALKTHROUGH.md`, `DEMO_SCRIPT.md`, plus FDE pack in `docs/`: discovery dossier (source-labelled, no invented interviews), pilot charter (kill criteria, SAP stakeholder access/power, HITL RACI), connector matrix/quirk log, iteration postmortem, commercial sheet, failure-first blog draft, seeded eval report (`make_eval_seed_report.py`).
- FDE controls (`fde.py`): consent governor (quiet hours 21–08 IST assumption, opt-out/erasure hash tombstones, checked before poll first-contact), autonomy ladder shadow→assist→autonomous + kill switch (`AUTONOMY_MODE`, pilot starts shadow; sandbox default autonomous for eval write-back), shadow replay + seeded eval report, charter kill-check, human COGS in metrics. Endpoints: `/api/autonomy[/kill|/resume|/mode]`, `/api/consent[/check|/optout|/erasure]`, `/api/shadow/replay`, `/api/eval/seed-report`, `/api/charter/kill-check`, `/api/commercial`, `/api/connectors`.
- Commercial honesty: at default assumptions human COGS puts cost/rescued at ₹18.75, **over** the ₹10 finance line (net value still positive vs avoided RTO) — see `docs/COMMERCIAL_SHEET.md` break-evens.
- **TMS live write-back verified 26 Dec 2026**: tenant created after retries (2,000 seeded NDRs); direct reattempt write-back twice with same Idempotency-Key → one timeline entry; through the eval hooks, 4/4 live scenarios confirmed in TMS timeline (Hinglish reattempt, address update, STOP opt-out, prepaid payment link). Client: pagination, 30/min throttle, 429 Retry-After, 5xx backoff, deterministic Idempotency-Key, pincode serviceability pre-check. Details in `docs/SUBMISSION.md`.

## Red-team layer (`redteam.py`, CI-enforced)
- `docs/CLAIMS_MANIFEST.md` — every number labelled proven / templated / assumption / unproven, with verify command and what is NOT claimed. CI (`.github/workflows/ci.yml`) regenerates it and fails on drift.
- `docs/ABLATION.md` — vs dumb baselines on same 300 gold: majority 32.3%, dumb buttons 4.3% exact slot, keyword-no-confirm 41.0% with 4 false writes; agent 300/300 templated, 0 false writes (+59.0pp vs best baseline). Not production lift.
- `docs/WORST_SLICE_GATES.md` — worst language×reason/action slice gates, small slices named not hidden.
- `test_redteam.py` — 20 adversarial tests: injection, discount bait, OTP/PII masking, STOP-beats-confirm, terminal no-double-write, ledger/proof tamper (edit/delete/reorder/truncation-head).
- `verify_ledger.py <ledger.json> [--expect-head H]` — standalone offline ledger verifier, no server trust.
- `docs/QA_DRILL.md` hostile walkthrough Q&A; `demo_backup.py` offline deterministic demo if live/TMS dies (`docs/DEMO_BACKUP.md`).
