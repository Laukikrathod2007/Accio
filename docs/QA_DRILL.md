# Walkthrough Q&A drill — hostile questions, honest answers

Rule: every number below is in `docs/CLAIMS_MANIFEST.md` with its label.
If a question asks for a number not in the manifest, say "unproven,
here is how the pilot measures it" — never invent.

## "300/300 — so it's perfect?"
No. Templated sample, known shapes (C1). It proves the state machine
covers the shapes in the pack and the confirm gate holds. Unseen
phrasing falls to clarify/ops by design, never a guessed write.
Worst-slice CIs are in `WORST_SLICE_GATES.md` — small slices are wide,
and we show them instead of averaging them away.

## "Why no LLM? Everyone else used one."
Legal: no phone/address in third-party AI logs. Brands: no refund/
discount promises. Couriers penalised for double-booking. A
deterministic machine cannot hallucinate a discount, leaks no PII to
a vendor, costs ~₹0.15/message, and is exactly testable. An LLM can
later propose `pending` behind the same confirmation gate — it never
writes directly (C5). Ablation: keyword-no-confirm bot gets
`docs/ABLATION.md` accuracy with false writes > 0; we get 0 (C2/C3).

## "What if TMS write succeeds but response is lost?"
Outbox marks it `unknown`, not failed. Reconcile reads TMS truth
first, else resends with the same deterministic Idempotency-Key.
Verified in sandbox: same key twice = one timeline entry (C4).
Chaos console demos timeout-after-write live.

## "Customer says yes, then changes slot / says no / STOPs?"
Confirm-with-change re-confirms the new slot. "No" discards pending.
STOP beats everything, including a pending confirm — tested
(`test_redteam.py`). Terminal states ignore later messages: no
double write.

## "Prompt injection / abusive / OTP sharing?"
Injection cannot write or promise — there is no instruction-following
surface, only structured parsing (tested). Abuse closes politely.
OTP/UPI PIN/card are refused and masked in stored turns (tested).

## "Fake attempts — rider never came?"
`attempt_verified=false` never messages the customer as if it
happened; straight to ops. Customer "no one came" flags a
fake-attempt report + dossier with present/missing evidence labelled,
never invented. We don't claim a fake-rate number — no ground truth.

## "ClickPost/Shiprocket already do NDR. Why you?"
They bundle conversation into freight/OMS. This is the proof layer
above any of them: confirmed structured action, idempotent write,
reconciled read-back, hash-chained receipt anyone can verify offline
(`verify_ledger.py`, C6), holdout-scored lift. Honest limit: feature
list is not a moat; wedge is multi-carrier neutrality + seller-owned
proof, untested until a paid pilot.

## "Where's the lift / RTO reduction?"
Unproven (C8). Brief target is RTO 31%→<24% in 4 weeks; that's the
pilot question, not a result. Plan: shadow replay → assist →
autonomous with kill criteria (`PILOT_CHARTER.md`), randomized
holdout vs incumbent flow, delivered-and-kept, not "customer said yes".

## "Unit economics?"
At default human-COGS assumptions cost/rescued is ₹18.75, over the
₹10 finance line (C7) — we show that instead of hiding it.
Break-evens in `COMMERCIAL_SHEET.md`. EV router value-gates expensive
channels; cheap COD never gets voice/ops-call spend.

## "What breaks first in production?"
Unseen phrasing (→ clarify/ops, safe), carrier ignoring writes
(receipt proves we wrote, not that hub acted — adherence tracking is
pilot work), WhatsApp quality/consent limits (consent governor +
quiet hours + caps in `fde.py`). Kill switch beats all autonomy modes.

## Live-demo failure drill
1. Live link down → `python3 demo_backup.py` (offline, deterministic).
2. TMS down → chaos console + outbox `unknown` → reconcile story.
3. Judge types adversarial text → invite it; invariants are tested.
4. Asked for a number not in manifest → "unproven" + pilot plan.
