# Ablation — agent vs dumb baselines (same 300 gold)

Agent: **300/300 (100.0%)**, Wilson 95% CI (0.9874, 1.0), false writes **0**.

| Baseline | Accuracy | False writes | Note |
|---|---|---|---|
| Majority class (reattempt) | 32.3% | — | always predict most frequent gold action |
| Dumb buttons (tomorrow morning) | 4.3% exact slot / 32.3% action-only | 203 | fixed offer; every non-reattempt gold is a wrong write if tapped through, slot wrong unless tomorrow-morning |
| Keyword, no confirmation gate | 41.0% | 4 | first keyword wins, writes without confirm gate; detail (slot/pincode) not even attempted |
| Ops-only (do nothing) | 0.0% | 0 | zero chat rescue; desk reach ~35% per client brief, usually after RTO marking [BRIEF] |

Delta vs best baseline: **+59.0pp**.

Honest label: templated sample; ablation proves the confirm gate + structured parsing beat dumb flows on known shapes, not production lift vs incumbent.
