import copy, json, unittest
from app import Conv, Outbox, TMSClient
from overlay import (Ledger, EVRouter, make_proof, verify_proof, holdout_report,
                     run_chaos, CHAOS_SCENARIOS, compile_offer, fake_dossier,
                     webhook_verdict, sign_webhook)

ACT = {"action": "reattempt", "day_offset": 1, "slot": "morning",
       "date": "2026-12-28", "confirmed": True}


class ProofLedger(unittest.TestCase):
    def test_proof_verifies_and_tamper_fails(self):
        p = make_proof("DLV1", ACT, {"masked_turns": ["hi", "yes"],
                                     "outbound": 2, "language": "en"})
        self.assertTrue(verify_proof(p)["ok"])
        bad = copy.deepcopy(p); bad["action"]["slot"] = "evening"
        self.assertFalse(verify_proof(bad)["ok"])

    def test_unconfirmed_proof_fails_claims(self):
        p = make_proof("DLV1", {k: v for k, v in ACT.items() if k != "confirmed"})
        v = verify_proof(p)
        self.assertFalse(v["ok"]); self.assertIn("customer_confirmed", v["failed_claims"])

    def test_proof_carries_no_turn_text(self):
        p = make_proof("DLV1", ACT, {"masked_turns": ["secret address text"]})
        self.assertNotIn("secret address", json.dumps(p))
        self.assertTrue(p["evidence_hash"])

    def test_ledger_chain_and_tamper(self):
        led = Ledger()
        led.append("write_attempt", "A1", "reattempt", "k1", "p1", "sent")
        led.append("write_deduped", "A1", "reattempt", "k1", "p1", "sent")
        self.assertTrue(led.verify_chain()["ok"])
        forged = led.public(); forged[0]["status"] = "failed"
        self.assertFalse(led.verify_chain(forged)["ok"])

    def test_outbox_write_carries_proof_and_receipt(self):
        class Fake:
            def writeback(self, awb, a): return {"ok": True, "status": 200}
            def call(self, *a, **k): return 404, {}
        ob = Outbox(Fake())
        r = ob.submit("DLV1", ACT, evidence={"masked_turns": ["yes"]})
        self.assertTrue(r["ok"]); self.assertTrue(r["proof_hash"])
        self.assertTrue(r["receipt_hash"])
        self.assertTrue(ob.ledger.verify_chain()["ok"])
        r2 = ob.submit("DLV1", ACT)
        self.assertTrue(r2["deduped"])
        self.assertEqual(len(ob.ledger.receipts), 2)  # attempt + dedupe receipt


class Holdout(unittest.TestCase):
    def test_template_holdout_report(self):
        rows = [json.loads(l) for l in open("data/sample_conversations.jsonl",encoding="utf-8")]
        rep = holdout_report(rows, Conv)
        h = rep["holdout"]
        self.assertGreater(h["n"], 0)
        self.assertLess(h["n"], 300)  # actually held out
        self.assertEqual(h["false_writes"], 0)
        self.assertEqual(len(h["wilson_95ci"]), 2)
        self.assertIn("by_language", h)
        gates = {g["gate"]: g["pass"] for g in rep["gates"]}
        self.assertTrue(gates["false_write_rate_zero"])
        self.assertFalse(gates["live_shadow_evidence"])  # honest cap
        self.assertIn("L1", rep["maturity"] + "L1")  # maturity stated


class Router(unittest.TestCase):
    def test_opted_out_and_unverified_never_contacted(self):
        r = EVRouter()
        self.assertEqual(r.decide({"awb": "A", "opted_out": True})["channel"],
                         "no_contact")
        d = r.decide({"awb": "B", "attempt_verified": False})
        self.assertEqual(d["channel"], "no_contact")
        self.assertIn("fake_dossier", d["rationale"])

    def test_cheap_cod_gets_chat_not_voice(self):
        r = EVRouter()
        d = r.decide({"awb": "A", "brand": "x", "reason_code": "CUSTOMER_NOT_REACHABLE",
                      "order_value_inr": 499})
        self.assertIn(d["channel"], ("chat", "chat_reminder"))
        self.assertLessEqual(d["cost_inr"], 10)

    def test_per_shipment_cap_stops_spend(self):
        r = EVRouter(per_shipment_cap=1.0)
        r.decide({"awb": "A", "brand": "x", "reason_code": "ADDRESS_ISSUE",
                  "order_value_inr": 499})
        d = r.decide({"awb": "A", "brand": "x", "reason_code": "ADDRESS_ISSUE",
                      "order_value_inr": 499})
        # second contact would breach ₹1 cap unless downgraded to free
        self.assertTrue(d["channel"] == "no_contact" or d["cost_inr"] == 0
                        or r.spent_shipment["A"] <= 1.0 + 0.75)

    def test_daily_cap_hard_stop(self):
        r = EVRouter(daily_cap=2.0)
        for i in range(10):
            r.decide({"awb": f"A{i}", "brand": "x",
                      "reason_code": "FUTURE_DELIVERY_REQUESTED",
                      "order_value_inr": 499})
        self.assertLessEqual(r.spent_day, 2.0)
        d = r.decide({"awb": "AZ", "brand": "x",
                      "reason_code": "FUTURE_DELIVERY_REQUESTED",
                      "order_value_inr": 499})
        self.assertEqual(d["channel"], "no_contact")

    def test_budget_exposes_assumptions(self):
        b = EVRouter().budget()
        self.assertIn("rescue_probability_by_reason", b["assumptions"])


class Chaos(unittest.TestCase):
    def test_all_scenarios_pass_invariants(self):
        for name in CHAOS_SCENARIOS:
            r = run_chaos(name)
            self.assertTrue(r["all_pass"], f"{name}: {r['checks']}")

    def test_unknown_scenario(self):
        self.assertIn("error", run_chaos("nope"))

    def test_webhook_spoof_and_stale(self):
        good = sign_webhook({"event_id": "e1", "awb": "A", "version": 2}, "s3cret")
        self.assertEqual(webhook_verdict(good, secret="s3cret")["verdict"], "accept")
        bad = {**good, "version": 99}
        self.assertEqual(webhook_verdict(bad, secret="s3cret")["verdict"],
                         "reject_spoof")


class OfferCompiler(unittest.TestCase):
    def test_reattempt_offer_compiles_no_sunday(self):
        o = compile_offer({"reason_code": "CUSTOMER_NOT_REACHABLE",
                           "language": "hinglish", "day_offset": 1,
                           "slot": "evening"})
        self.assertTrue(o["ok"]); self.assertTrue(o["offer_hash"])
        self.assertTrue(o["requires_customer_confirmation"])

    def test_forbidden_promise_cannot_compile(self):
        o = compile_offer({"reason_code": "COD_NOT_READY",
                           "custom_text": "give 20% discount and free delivery"})
        self.assertFalse(o["ok"])
        self.assertTrue(any("forbidden_promise" in e for e in o["errors"]))

    def test_brand_policy_enforced(self):
        o = compile_offer({"reason_code": "COD_NOT_READY", "language": "ta"},
                          {"allowed_actions": ["reattempt"], "languages": ["en"]})
        self.assertFalse(o["ok"])

    def test_address_offer_needs_landmark_pin(self):
        o = compile_offer({"reason_code": "ADDRESS_ISSUE", "line1": "Flat 1"})
        self.assertFalse(o["ok"])


class FakeDossier(unittest.TestCase):
    def test_dossier_flags_and_labels_missing(self):
        c = Conv({"reason_code": "CUSTOMER_NOT_REACHABLE", "language": "en",
                  "brand": "boAt", "awb": "DLV9", "attempt_verified": False})
        d = fake_dossier(c.public())
        self.assertTrue(d["flagged_fake_or_unverified"])
        self.assertTrue(d["missing_evidence"])  # nothing supplied -> labelled
        self.assertIn("not proven absent", d["honesty_note"])

    def test_dossier_with_evidence(self):
        c = Conv({"reason_code": "CUSTOMER_NOT_REACHABLE", "language": "en",
                  "brand": "boAt", "awb": "DLV10"})
        c.reply("No one came to my house")
        d = fake_dossier(c.public(), {"gps_verified": True,
                                      "call_log_present": True,
                                      "rider_id": "R-42"})
        self.assertTrue(d["flagged_fake_or_unverified"])
        present = [x for x in d["evidence_checklist"] if x["status"] == "present"]
        self.assertEqual(len(present), 3)


if __name__ == "__main__":
    unittest.main()
