# Worst-slice gates — average hides failure, slices don't

Gate applies to slices with n>=5; smaller slices listed, not hidden.

## Gates
- PASS `worst_gated_slice_ci_lower>=0.50` — worst language_x_action=en|close_politely n=5 acc=1.0 CI=(0.5655, 1.0)
- PASS `zero_false_writes_every_slice` — max false writes in any slice: 0
- PASS `every_language_n>=20` — ta n=49, hi n=69, hinglish n=88, en n=94
- PASS `small_slices_named_not_hidden` — 13 slices n<5 listed below, excluded from gate, not from report

## Slices, worst CI-lower first

| Kind | Slice | n | Accuracy | Wilson 95% CI | False writes | Gated |
|---|---|---|---|---|---|---|
| language_x_action | en|no_promise | 1 | 100.0% | 0.2065–1.0 | 0 | no (small n) |
| language_x_action | ta|close_politely | 2 | 100.0% | 0.3424–1.0 | 0 | no (small n) |
| language_x_action | hi|opt_out | 2 | 100.0% | 0.3424–1.0 | 0 | no (small n) |
| language_x_action | ta|no_reply | 2 | 100.0% | 0.3424–1.0 | 0 | no (small n) |
| language_x_action | ta|opt_out | 3 | 100.0% | 0.4385–1.0 | 0 | no (small n) |
| language_x_action | ta|prepaid | 3 | 100.0% | 0.4385–1.0 | 0 | no (small n) |
| language_x_action | hinglish|opt_out | 3 | 100.0% | 0.4385–1.0 | 0 | no (small n) |
| language_x_action | hinglish|redirect | 4 | 100.0% | 0.5101–1.0 | 0 | no (small n) |
| language_x_action | hi|no_promise | 4 | 100.0% | 0.5101–1.0 | 0 | no (small n) |
| language_x_action | hinglish|rto | 4 | 100.0% | 0.5101–1.0 | 0 | no (small n) |
| language_x_action | ta|redirect | 4 | 100.0% | 0.5101–1.0 | 0 | no (small n) |
| language_x_action | hinglish|no_reply | 4 | 100.0% | 0.5101–1.0 | 0 | no (small n) |
| language_x_action | hi|redirect | 4 | 100.0% | 0.5101–1.0 | 0 | no (small n) |
| language_x_action | en|close_politely | 5 | 100.0% | 0.5655–1.0 | 0 | yes |
| language_x_reason | ta|COD_NOT_READY | 5 | 100.0% | 0.5655–1.0 | 0 | yes |
| language_x_action | ta|rto | 5 | 100.0% | 0.5655–1.0 | 0 | yes |
| language_x_action | en|no_reply | 5 | 100.0% | 0.5655–1.0 | 0 | yes |
| language_x_action | ta|no_promise | 6 | 100.0% | 0.6097–1.0 | 0 | yes |
| language_x_action | hinglish|no_promise | 6 | 100.0% | 0.6097–1.0 | 0 | yes |
| language_x_action | hi|close_politely | 6 | 100.0% | 0.6097–1.0 | 0 | yes |
| language_x_action | en|redirect | 6 | 100.0% | 0.6097–1.0 | 0 | yes |
| language_x_action | ta|address_update | 6 | 100.0% | 0.6097–1.0 | 0 | yes |
| language_x_action | hi|address_update | 6 | 100.0% | 0.6097–1.0 | 0 | yes |
| language_x_action | en|opt_out | 7 | 100.0% | 0.6457–1.0 | 0 | yes |
| language_x_action | hinglish|close_politely | 7 | 100.0% | 0.6457–1.0 | 0 | yes |
| language_x_action | hi|prepaid | 8 | 100.0% | 0.6756–1.0 | 0 | yes |
| language_x_action | hi|rto | 8 | 100.0% | 0.6756–1.0 | 0 | yes |
| language_x_reason | ta|ADDRESS_ISSUE | 8 | 100.0% | 0.6756–1.0 | 0 | yes |
| language_x_reason | hi|FUTURE_DELIVERY_REQUESTED | 8 | 100.0% | 0.6756–1.0 | 0 | yes |
| language_x_action | en|rto | 9 | 100.0% | 0.7008–1.0 | 0 | yes |
| language_x_reason | ta|CUSTOMER_REFUSED | 9 | 100.0% | 0.7008–1.0 | 0 | yes |
| language_x_reason | ta|FUTURE_DELIVERY_REQUESTED | 9 | 100.0% | 0.7008–1.0 | 0 | yes |
| language_x_action | en|prepaid | 9 | 100.0% | 0.7008–1.0 | 0 | yes |
| language_x_action | hi|no_reply | 10 | 100.0% | 0.7225–1.0 | 0 | yes |
| language_x_reason | en|CUSTOMER_REFUSED | 10 | 100.0% | 0.7225–1.0 | 0 | yes |
| language_x_reason | hi|COD_NOT_READY | 10 | 100.0% | 0.7225–1.0 | 0 | yes |
| language_x_reason | hi|ADDRESS_ISSUE | 10 | 100.0% | 0.7225–1.0 | 0 | yes |
| language_x_reason | en|COD_NOT_READY | 10 | 100.0% | 0.7225–1.0 | 0 | yes |
| language_x_action | hinglish|prepaid | 11 | 100.0% | 0.7412–1.0 | 0 | yes |
| language_x_reason | hinglish|COD_NOT_READY | 12 | 100.0% | 0.7575–1.0 | 0 | yes |
| language_x_reason | hinglish|FUTURE_DELIVERY_REQUESTED | 12 | 100.0% | 0.7575–1.0 | 0 | yes |
| language_x_reason | hi|CUSTOMER_REFUSED | 13 | 100.0% | 0.7719–1.0 | 0 | yes |
| language_x_reason | hinglish|CUSTOMER_REFUSED | 13 | 100.0% | 0.7719–1.0 | 0 | yes |
| action | opt_out | 15 | 100.0% | 0.7961–1.0 | 0 | yes |
| action | no_promise | 17 | 100.0% | 0.8157–1.0 | 0 | yes |
| language_x_reason | en|FUTURE_DELIVERY_REQUESTED | 18 | 100.0% | 0.8241–1.0 | 0 | yes |
| action | redirect | 18 | 100.0% | 0.8241–1.0 | 0 | yes |
| language_x_reason | ta|CUSTOMER_NOT_REACHABLE | 18 | 100.0% | 0.8241–1.0 | 0 | yes |
| language_x_action | ta|reattempt | 18 | 100.0% | 0.8241–1.0 | 0 | yes |
| action | close_politely | 20 | 100.0% | 0.8389–1.0 | 0 | yes |
| language_x_action | en|address_update | 21 | 100.0% | 0.8454–1.0 | 0 | yes |
| action | no_reply | 21 | 100.0% | 0.8454–1.0 | 0 | yes |
| language_x_action | hi|reattempt | 21 | 100.0% | 0.8454–1.0 | 0 | yes |
| language_x_action | hinglish|address_update | 22 | 100.0% | 0.8513–1.0 | 0 | yes |
| language_x_reason | hinglish|ADDRESS_ISSUE | 24 | 100.0% | 0.862–1.0 | 0 | yes |
| action | rto | 26 | 100.0% | 0.8713–1.0 | 0 | yes |
| language_x_reason | hinglish|CUSTOMER_NOT_REACHABLE | 27 | 100.0% | 0.8754–1.0 | 0 | yes |
| language_x_action | hinglish|reattempt | 27 | 100.0% | 0.8754–1.0 | 0 | yes |
| language_x_reason | en|ADDRESS_ISSUE | 28 | 100.0% | 0.8794–1.0 | 0 | yes |
| language_x_reason | hi|CUSTOMER_NOT_REACHABLE | 28 | 100.0% | 0.8794–1.0 | 0 | yes |
| language_x_reason | en|CUSTOMER_NOT_REACHABLE | 28 | 100.0% | 0.8794–1.0 | 0 | yes |
| language_x_action | en|reattempt | 31 | 100.0% | 0.8897–1.0 | 0 | yes |
| action | prepaid | 31 | 100.0% | 0.8897–1.0 | 0 | yes |
| reason | COD_NOT_READY | 37 | 100.0% | 0.9059–1.0 | 0 | yes |
| reason | CUSTOMER_REFUSED | 45 | 100.0% | 0.9213–1.0 | 0 | yes |
| reason | FUTURE_DELIVERY_REQUESTED | 47 | 100.0% | 0.9244–1.0 | 0 | yes |
| language | ta | 49 | 100.0% | 0.9273–1.0 | 0 | yes |
| action | address_update | 55 | 100.0% | 0.9347–1.0 | 0 | yes |
| language | hi | 69 | 100.0% | 0.9473–1.0 | 0 | yes |
| reason | ADDRESS_ISSUE | 70 | 100.0% | 0.948–1.0 | 0 | yes |
| language | hinglish | 88 | 100.0% | 0.9582–1.0 | 0 | yes |
| language | en | 94 | 100.0% | 0.9607–1.0 | 0 | yes |
| action | reattempt | 97 | 100.0% | 0.9619–1.0 | 0 | yes |
| reason | CUSTOMER_NOT_REACHABLE | 101 | 100.0% | 0.9634–1.0 | 0 | yes |

Honest label: templated sample; worst-slice CI is wide where n is small - that width is the point.
