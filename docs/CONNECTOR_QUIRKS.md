# Connector capability matrix + quirk log
Machine-readable source: `fde.CONNECTOR_MATRIX` / `fde.QUIRK_LOG`
(`GET /api/connectors`). Statuses distinguish implemented vs verified-live:
**TMS verified live 26 Dec 2026** — tenant creation timed out repeatedly
(quirk Q1), then succeeded on retry; NDR poll/awb lookup, pincode check, and
reattempt/address/opt-out/prepaid write-backs confirmed in the TMS timeline,
including same-Idempotency-Key dedupe. WhatsApp provider still not connected.

Key quirks: Q1 TMS random 500s/slow → retry + unknown-state outbox +
reconcile-by-read. Q2 30/min/key → throttle + Retry-After. Q3 webhook drops
events → poll is truth. Q4 idempotency only with header (vendor double-booked
last quarter) → deterministic key every write. Q5 pincode often wrong/TMS
rejects unserved → format + serviceability pre-check. Q6 language/script
split by region/age → 4 deterministic flows, abuse closes politely.
Q7 "never ordered" sometimes family order → confirm once, insistence → RTO.
WhatsApp/SMS provider: not named in pack, not connected — open question.
LLM vendor: deliberately absent (legal PII constraint).
