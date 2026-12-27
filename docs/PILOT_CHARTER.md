# Pilot charter — Dellivery NDR Rescue

## Scope / non-scope
In: NDR first-contact chat (en/hi/hinglish/ta), slot/address/prepaid fix,
idempotent TMS write-back, ops console + takeover, proof/consent/kill controls.
Out: refunds/discounts, payment collection, courier routing, brand pricing,
voice calls, any LLM with customer PII.

## Autonomy ladder (earned, not default)
1. **Shadow (week 1):** agent drafts + proposes writes; desk sends; compare
   proposals vs desk outcomes. `AUTONOMY_MODE=shadow`.
2. **Assist:** human approves each send/write; measure approval rate + edits.
3. **Autonomous:** only after charter gates pass; named human + reason recorded
   (`POST /api/autonomy/mode`). Kill switch (`/api/autonomy/kill`) beats all modes;
   resume requires named human + reason. Sandbox/eval default is autonomous so
   mandatory eval hooks write back; pilot deployment must set shadow first.

## Kill criteria (code: `fde.kill_criteria_check`, `POST /api/charter/kill-check`)
| ID | Trip condition | Action |
|---|---|---|
| K1 | false writes > 0 (any) | kill switch immediately |
| K2 | post-opt-out contacts > 0 | kill switch immediately |
| K3 | forbidden promises > 0 | kill switch immediately |
| K4 | week-4 pilot RTO ≥31% (no lift vs baseline) | stop pilot, no scale |
| K5 | re-attempt success ≤70% at week 4 | no autonomous promotion |
| K6 | median resolve ≥2h at week 4 | no autonomous promotion |
| K7 | cost/rescued >₹10 any week | finance story or stop |
| K8 | ops handoff rate >40% rolling 7d | back to shadow |
Missing metric = `not_evaluated`, never silently passed.

## SAP — stakeholder access & power map
(No SAP software is in evidence; SAP here = who can grant access / stop us.)
| Stakeholder | Access they control | Power | Our ask |
|---|---|---|---|
| Ritu (Ops head) | pilot brands, desk time, go/no-go | sponsor; can kill pilot | shadow week + Friday metrics review |
| Karan (TMS) | sandbox/prod keys, rate limits, write semantics | can block integration | confirm endpoint shapes + idempotency semantics live |
| Fatima (desk lead) | desk workflow, takeover queue, customer-language truth | can veto workflow fit | shadow labelling + handoff SLA |
| Legal (unheard) | PII/STOP/consent rules | veto | confirm quiet hours + consent basis + erasure path |
| Brands (unheard) | RTO tolerance, promise rules | churn risk | per-brand baseline + allowed actions |
| Customers (unheard) | reply/confirm/STOP | ground truth | measured via shadow + holdout, never assumed |

## HITL RACI
| Decision | Agent | Desk (Fatima) | Ops head (Ritu) | TMS (Karan) |
|---|---|---|---|---|
| Draft reply (shadow) | R | A (sends) | I | – |
| Approve write (assist) | R (proposes+proof) | A | I | I |
| Takeover conversation | I | R/A | I | – |
| Kill switch | C (auto on K1–K3) | R | A | I |
| Promote to autonomous | C (evidence) | C | A/R | C |
| Change promise policy | – | C | A | – |
| TMS contract change | I | – | I | R/A |
Human minutes are COGS (`fde.human_cogs`, in `/api/metrics`): handoff 6 min,
takeover 10 min, approval 1 min at assumed ₹300/h until Dellivery actuals land.
