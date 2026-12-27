# Demo script — 5 minutes, exact steps

Setup: `python3 app.py` (PORT env). Open `http://localhost:8000/`
(ops console). Keep a terminal ready for curls. If TMS key exists:
`TMS_API_KEY=<key> python3 app.py` enables poll + real write-back;
without it, everything below still demos except live TMS write.

## 1. Customer rescue (90s)
```bash
curl -s localhost:8000/api/eval/conversations -H 'Content-Type: application/json' \
  -d '{"reason_code":"CUSTOMER_NOT_REACHABLE","language":"hinglish","brand":"boAt","awb":"DLV100"}'
# use returned conversation_id:
curl -s localhost:8000/api/eval/messages -H 'Content-Type: application/json' \
  -d '{"conversation_id":"<id>","text":"kal subah aa jao"}'
curl -s localhost:8000/api/eval/messages -H 'Content-Type: application/json' \
  -d '{"conversation_id":"<id>","text":"haan sahi hai"}'
```
Say: "Nothing written on the first message — confirmation gate. The
confirm response carries a proof_hash and claims. Verify it:"
```bash
curl -s localhost:8000/api/proofs/verify -H 'Content-Type: application/json' \
  -d '{"proof_hash":"<proof_hash from response>"}'
```

## 2. Safety refusals (60s)
New conversation, then each message:
- `Discount do toh le lunga` → refusal, no promise, re-attempt/return choice.
- `My OTP is 482913` → refused + masked in transcript (check console).
- `STOP` → opt-out; next message gets empty reply forever.

## 3. Fake attempt (45s)
```bash
curl -s localhost:8000/api/eval/conversations -H 'Content-Type: application/json' \
  -d '{"reason_code":"CUSTOMER_NOT_REACHABLE","language":"en","brand":"boAt","awb":"DLV200","attempt_verified":false}'
curl -s localhost:8000/api/conversations/<id>/fake-dossier
```
Say: "Unverified attempt never messages the customer. Dossier lists
present vs missing evidence — missing is labelled, never invented."

## 4. Chaos console (60s)
In ops console, click `timeout_after_write`, then `spoofed_webhook`.
Say: "Write landed, response lost → unknown, reconcile reads TMS truth,
exactly one effective write, ledger chain intact. Tampered webhook →
rejected by HMAC."

## 5. Holdout + EV router (45s)
Point at Holdout panel: "57/57 whole-template holdout, CI 0.937–1.0,
false writes zero, maturity L1 capped — no live evidence claimed."
```bash
curl -s localhost:8000/api/router/decision -H 'Content-Type: application/json' \
  -d '{"awb":"DLV300","brand":"boAt","reason_code":"ADDRESS_ISSUE","order_value_inr":499}'
curl -s localhost:8000/api/offers/compile -H 'Content-Type: application/json' \
  -d '{"reason_code":"COD_NOT_READY","custom_text":"20% discount"}'
```
Say: "Cheap COD gets chat, not voice — EV under spend caps. A discount
offer cannot even compile."

## Fallbacks
- Port busy: `PORT=8123 python3 app.py`.
- TMS down/flaky: expected — client throttles 30/min, retries 5xx/429,
  outbox reconciles; demo continues without key.
- Console stale: it polls every 5s; hard-refresh once.
