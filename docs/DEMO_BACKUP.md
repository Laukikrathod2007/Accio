# Demo backup — when live fails

Order of fallbacks, no improvisation:
1. **Live link** (primary): ops console + eval hooks + chaos console.
2. **Local server**: `python3 app.py` then same clicks on localhost.
3. **Offline transcript**: `python3 demo_backup.py` — six scenes
   (Hinglish confirm, discount bait, STOP-beats-confirm, injection,
   OTP masking, fake attempt), proof verification, ledger chain,
   labelled numbers. No network, no TMS, deterministic.
4. **Static docs**: `CLAIMS_MANIFEST.md` → `ABLATION.md` →
   `WORST_SLICE_GATES.md` → `QA_DRILL.md`.

Before walkthrough: run `python3 demo_backup.py` once on the demo
machine and keep that terminal open. If TMS is flaky, say so and show
outbox `unknown` → reconcile; that failure mode is part of the design,
not an embarrassment.
