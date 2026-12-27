# Dellivery NDR Rescue

Chat-first NDR rescue for Dellivery: reach every failed COD delivery in the customer's language (English / Hindi / Hinglish / Tamil), fix slot, address or payment, write the outcome back to the TMS exactly once, and give the Gurugram desk a live console with takeover.

**Design choice that matters:** deterministic agent, no LLM in the loop. Legal said no phone numbers/addresses in third-party AI logs, brands said no refund/discount promises, couriers get penalised for double-booking. A rule-based state machine cannot hallucinate a discount, cannot leak PII to a model vendor, costs ~₹0.15/message in infra, and is fully testable against the 300 gold conversations. An LLM can be added later behind the same confirmation gate for free-text it cannot parse — today unparsed text asks a clarifying question or hands to ops, never guesses a write-back.

## Run
```
python3 app.py            # PORT env, default 8000; stdlib only
TMS_API_KEY=<key> python3 app.py   # enables TMS poll + write-back
python3 -m unittest       # 77 tests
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

## Verified
- Eval harness: **300/300** gold actions incl. slot/day, landmark/pincode, bad-pincode rejection. Honest label: sample conversations are templated, so this proves the state machine covers the known shapes — not real-world accuracy. Held-out phrasing will fall to clarify/ops, by design.
- 77/77 unit tests (state machine, outbox dedupe/reconcile, OTP policy, fake-attempt, contact caps, digit-PIN variants, proof tamper, ledger chain, holdout gates, EV caps, chaos invariants, offer compiler, fake dossier); HTTP hooks + overlay endpoints smoke-tested end to end.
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
