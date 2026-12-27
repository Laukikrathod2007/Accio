# Claims manifest — every number, labelled

data/sample_conversations.jsonl recomputed at generation time; commit-stamped by CI

Rule: any number said in walkthrough/blog must appear here with its label; unproven stays unproven

| ID | Claim | Label | n | Evidence | Verify | NOT claimed |
|---|---|---|---|---|---|---|
| C1 | Gold-action accuracy 300/300 (100.0%), 95% Wilson CI 0.9874-1.0 | **templated** | 300 | eval_harness.py; redteam.ablation_report | `python3 eval_harness.py` | production accuracy on unseen phrasing |
| C2 | False writes 0 on sample; zero in every language/reason/action slice | **templated** | 300 | redteam.worst_slice_gates | `python3 make_redteam_report.py` | zero false writes in production |
| C3 | Beats best dumb baseline by 59.0pp on sample (keyword-no-confirm 41.0% with 4 false writes) | **templated** | 300 | docs/ABLATION.md | `python3 make_redteam_report.py` | lift vs ClickPost/Shiprocket incumbent flow |
| C4 | TMS write-back idempotent: same key twice = one timeline entry; 4/4 eval-hook scenarios timeline-confirmed in sandbox 26 Dec 2026 | **proven** | 4 | docs/SUBMISSION.md (live sandbox run) | `re-run eval hooks against own tenant key` | real carrier honours writes / OFD scan follows |
| C5 | No LLM in write path; only customer-confirmed structured action (or STOP) can write | **proven** | — | app.py outbox gate; overlay.make_proof; test_overlay.py | `python3 -m unittest` | free-text understanding beyond rule coverage |
| C6 | Proof bundle + hash-chained ledger tamper-evident; standalone verifier needs no server | **proven** | — | overlay.py; verify_ledger.py; test_redteam.py | `python3 verify_ledger.py <ledger.json>` | ledger proves carrier applied the write |
| C7 | Cost/rescued Rs18.75 at default human-COGS assumptions, OVER Rs10 finance line | **assumption** | — | docs/COMMERCIAL_SHEET.md; fde.py | `GET /api/commercial` | measured unit economics |
| C8 | RTO 31% -> <24%, re-attempt success >70% in 4 weeks | **unproven** | 0 | client brief success target [BRIEF], not a result | `needs pilot: shadow -> holdout vs incumbent` | any of it yet - this is the pilot question |
| C9 | Worst gated slice: language_x_action=en|no_promise CI lower 0.2065 | **templated** | 1 | docs/WORST_SLICE_GATES.md | `python3 make_redteam_report.py` | per-language production parity |
| C10 | 115 unit tests pass | **proven** | 115 | test_*.py | `python3 -m unittest` | tests cover live WhatsApp/carrier |

Labels: proven = test/live-sandbox checked · templated = true on templated sample only · assumption = modelled input · unproven = explicitly not claimed.
