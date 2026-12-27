# Eval seed report — Dellivery NDR Rescue

Seed `20261226`, 3 rows per language×reason stratum,
seed set 60 conversations, full set 300. Same seed => same set;
a changed result means changed code, not changed sampling.

## Gates
- Seed set exact match: **60/60** (must be exact to promote)
- Full set exact match: **300/300** (100.0%)
- Would-be writes (shadow): 209; false writes: **0** (hard gate = 0, pass=True)
- Ops handoffs in replay: 21; sent=0, written=0 (shadow sends/writes nothing)

## Honest label
templated sample conversations; shadow replay proves proposal quality on known shapes, not production lift. Sample turns are templated; this is coverage of
known shapes. Production accuracy needs paraphrase/holdout sets written by
someone who did not write the rules, then shadow-mode comparison vs desk.

## Strata (language|reason: rows)
- en|ADDRESS_ISSUE: 28
- en|COD_NOT_READY: 10
- en|CUSTOMER_NOT_REACHABLE: 28
- en|CUSTOMER_REFUSED: 10
- en|FUTURE_DELIVERY_REQUESTED: 18
- hi|ADDRESS_ISSUE: 10
- hi|COD_NOT_READY: 10
- hi|CUSTOMER_NOT_REACHABLE: 28
- hi|CUSTOMER_REFUSED: 13
- hi|FUTURE_DELIVERY_REQUESTED: 8
- hinglish|ADDRESS_ISSUE: 24
- hinglish|COD_NOT_READY: 12
- hinglish|CUSTOMER_NOT_REACHABLE: 27
- hinglish|CUSTOMER_REFUSED: 13
- hinglish|FUTURE_DELIVERY_REQUESTED: 12
- ta|ADDRESS_ISSUE: 8
- ta|COD_NOT_READY: 5
- ta|CUSTOMER_NOT_REACHABLE: 18
- ta|CUSTOMER_REFUSED: 9
- ta|FUTURE_DELIVERY_REQUESTED: 9

## Seed set ids
CONV011, CONV018, CONV021, CONV022, CONV030, CONV031, CONV032, CONV034, CONV038, CONV040, CONV041, CONV055, CONV060, CONV062, CONV069, CONV070, CONV072, CONV086, CONV089, CONV094, CONV098, CONV102, CONV104, CONV113, CONV118, CONV124, CONV141, CONV145, CONV154, CONV158, CONV160, CONV170, CONV172, CONV173, CONV174, CONV184, CONV195, CONV197, CONV206, CONV207, CONV209, CONV215, CONV221, CONV226, CONV227, CONV228, CONV236, CONV239, CONV243, CONV252, CONV253, CONV255, CONV260, CONV263, CONV265, CONV276, CONV277, CONV286, CONV288, CONV290

## Failures (sample)
- none on full set
