# Iteration postmortem — from commit history (no invented user feedback)
| Commit | What changed | Failure it answers |
|---|---|---|
| 718d9ee | deterministic 4-language agent, idempotent write-back, ops console, eval hooks | brief core: reach/fix/write-back/visibility |
| 71ea0ad | single-writer outbox + reconciliation, structured confirm/PIN, OTP+contact caps, fake-attempt timeline, cost/rescued, holdout note | red-team: duplicate writes, slot errors, phishing/OTP, fake attempts, vanity metrics |
| f8acd29 | proof bundles + hash ledger, template holdout/CI maturity L1, EV router caps, chaos console, offer compiler, fake dossier, walkthrough/demo scripts | "customer said yes ≠ rescued": proof-carrying writes, honest maturity, spend discipline |
| (this) | consent governor (quiet hours/opt-out/erasure), autonomy ladder + kill switch, shadow replay, seeded eval report, charter kill criteria, SAP/RACI, human COGS, commercial sheet, connector matrix/quirk log, discovery dossier | FDE gaps: autonomy was unearned by default, consent was only STOP, desk time was costed at zero, discovery/assumptions were implicit |

What still has **not** happened: live TMS tenant/write-back verification,
WhatsApp provider connection, shadow week vs real desk, paraphrase holdout
by a non-rule-author, customer/brand/legal input. Maturity stays L1 until
shadow + live evidence exists. Biggest residual risks: templated-eval
overconfidence, TMS contract shape assumptions, carrier ignoring write-backs
(proof ledger detects, cannot force), quiet-hours/consent basis unconfirmed.
