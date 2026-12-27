# Submission pack (audit before submitting — nothing submitted yet)

## 3-line description (paste exactly, under 600 chars)
Dellivery NDR Rescue: deterministic English/Hindi/Hinglish/Tamil chat agent fixing failed COD deliveries — new slot, corrected address (landmark+pincode check), prepaid switch or RTO — confirming with the customer before any write.
Outcomes write back to the TMS exactly once (idempotency outbox, lost-response reconciliation, proof bundle + hash receipt); STOP opts out, no refund/discount promises, PII masked.
Ops console: live conversations, takeover, rescued/cost metrics, holdout CI, EV caps, chaos console; mandatory eval hooks verified live against the TMS sandbox.

## Live verification (26 Dec 2026, TMS sandbox)
- Tenant creation: succeeded after retries (flaky, as briefed); 2,000 seeded NDR events.
- Direct write-back: reattempt POST 200 twice with same Idempotency-Key → exactly one
  REATTEMPT_SCHEDULED timeline entry (no double-book).
- Through this app's mandatory eval hooks (`{awb,tms_api_key}` → messages, then
  `/api/eval/conversations/{id}/messages`), 4/4 live scenarios verified in TMS timeline:
  Hinglish reattempt (parso subah → 2026-12-28 morning), English address update
  (ADDRESS_UPDATED), STOP (CUSTOMER_OPTED_OUT, opted_out=true), prepaid
  (PAYMENT_LINK_SENT, PREPAID_PENDING).
- Tests: 57/57 unit tests; eval harness 300/300 gold (templated sample — coverage
  proof, not real-world accuracy; held-out phrasing clarifies/hands to ops).

## Deploy (pick one, keep live until 31 Jan)
Stdlib-only Python, no build step. `PORT` is read from env.
- Render: New Web Service → connect repo → `render.yaml` is picked up
  (or start command `python3 app.py`, health check `/health`).
  Free tier sleeps when idle — first request after sleep is slow; keep that in mind
  for automated tests, or use a paid/always-on instance.
- Railway/Fly/any Docker host: `Dockerfile` included, expose `$PORT`.
- Env: `EVAL_HOOKS=1` (mandatory hooks; default on, `0` disables).
  `TMS_API_KEY` optional — tests pass their own `tms_api_key` per conversation.
- After deploy, verify incognito: `GET /`, `GET /health`, then one eval-hook
  conversation against a fresh sandbox NDR before submitting the link.

## Repo publish checklist
- [ ] Public GitHub repo created after brief unlock (21 Dec), name/account approved by owner.
- [ ] Publish from the clean export (no `data/ndr_events.jsonl` — pilot-pack phone
      numbers stay out of the public repo; it is gitignored in HEAD but present in
      local history, so a fresh export is the safe publish path).
- [ ] No secrets in repo/history: audited 26 Dec (only test dummy strings).
- [ ] README.md + ARCHITECTURE.md + docs/discovery.md present.
- [ ] Live link works incognito, stays up until 31 Jan.
- [ ] Owner audits exact repo + live link + 3 lines, then submits (links lock).
