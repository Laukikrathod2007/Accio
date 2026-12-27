# Walkthrough script — 20 minutes, one attempt, camera/mic

Rule: explain it like you built it (you own every decision below). Say
"AI tools helped build this; the design choices and trade-offs are mine"
once, early, plainly. Never claim live TMS verification or real-world
accuracy — both are explicitly unverified and saying so scores trust.

## Minute map
- **0–2 Problem.** 18% of COD fails first attempt; desk reaches ~35%,
  usually after RTO marking; RTO ₹150–200. Success = RTO 31%→<24%,
  re-attempt success >70%, median resolve <2h, reach <30 min,
  cost/rescued under finance's ₹10 line.
- **2–5 Live demo** (DEMO_SCRIPT.md): Hinglish re-attempt → confirmation
  gate → proof bundle → ops console. Then chaos button
  `timeout_after_write` live.
- **5–9 Architecture.** Poll TMS (webhook drops events, so polling is
  truth; webhook is HMAC-signed, deduped, stale-guarded). Deterministic
  4-language state machine. Single-writer outbox. Ops console.
- **9–13 Why deterministic, no LLM.** Legal: no PII to third-party AI.
  Brands: no refund/discount promises — a rule engine *cannot* promise
  one; offer compiler rejects forbidden promises at compile time.
  Cost ₹0.15/msg vs voice ₹12 / ops call ₹20. Unknown phrasing →
  clarify/ops, never guess a write. LLM later only proposes `pending`
  behind the same confirmation gate.
- **13–16 Safety + proof overlay.** No write without customer
  confirmation (except STOP). Every write carries a proof bundle:
  claims (confirmed, validated, policy-clean, contact cap, attempt not
  known-fake) + evidence hash, no PII in proof. Hash receipt ledger:
  tamper with one receipt, chain verification breaks. OTP sharing
  refused + masked. Fake attempt → dossier to ops, customer never
  messaged as if attempt happened.
- **16–18 Eval honesty.** 300/300 gold is templated coverage, not
  production accuracy. Whole-template holdout: 57/57, 95% CI
  0.937–1.0, false writes 0, per-language floor 100% on this sample.
  Maturity L1, capped: TMS sandbox write-back verified live 26 Dec
  (4/4 hook scenarios in timeline); no real-desk shadow yet. Next: shadow.
- **18–20 Week-1 rollout + metrics.** Shadow → 10% autonomous on
  CUSTOMER_NOT_REACHABLE only → expand by reason. Metrics: reach <30m,
  resolved %, rescued %, re-attempt success, RTO rate, false-write = 0
  hard gate, cost/rescued, fake-attempt rate, opt-out rate. Kill switch:
  false-write >0 or opt-out spike → back to shadow.

## Role-play: "Your agent rescheduled wrongly. Explain to ops head."
"I won't defend it blindly. Every write carries a proof bundle and a
ledger receipt — let's open this shipment's timeline: what the customer
said (masked), what we confirmed back, the exact structured action, and
the idempotency key. If confirmation was ambiguous, that's a false-write
bug: we freeze autonomous sends for that reason code, replay the holdout
plus this case as a regression test, and the customer gets ops handling.
The system is built so this is auditable in minutes, not debatable."

## Likely questions, one-line answers
- **Double reschedule?** Deterministic Idempotency-Key per AWB+action+
  payload, single-writer outbox, dedupe receipt in ledger.
- **TMS write succeeds, response lost?** Marked `unknown`, reconcile
  reads TMS truth first, else resends *same key* — exactly one
  effective write. Chaos console proves it live.
- **Customer says "kal" meaning yesterday?** Day/slot parsed, then
  echoed back as a computed date for explicit confirmation; "yes, but
  evening" re-confirms the changed slot; "no" discards pending.
- **Address from voice/free text?** Never free-edited into a write:
  line1 + landmark + 6-digit PIN required, PIN serviceability checked,
  Devanagari/Tamil/spaced digits normalised, bad PIN rejected.
- **Why not WhatsApp buttons only?** Buttons capture slot choice;
  address correction, landmark, prepaid switch and fake-attempt reports
  need structured free text with confirmation — that's the delta, and
  EV router keeps expensive channels value-gated.
- **Unit economics?** Chat rescue ≈ ₹0.75 modelled vs ₹175 avoided RTO;
  EV router: per-shipment cap ₹10, daily cap, brand cap — downgrades
  channel instead of overspending. Assumptions exposed in /api/metrics.
- **Competitors (ClickPost/Shiprocket bundle this)?** They bundle the
  chat; our wedge is proof-carrying writes, fake-attempt dossiers and
  false-write=0 gating an aggregator's own agent can't audit itself on.
- **What breaks first at scale?** In-memory state → table keyed by
  conversation/AWB + queue for poll/reminder timers; TMS 30/min/key →
  key pool + per-brand fairness. Interfaces already shaped for both.
- **Tamil quality?** 49/300 gold, holdout 8/8 — small sample, labelled;
  paraphrase set by native speakers is the pre-live gate.
