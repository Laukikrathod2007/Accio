import json, unittest
from datetime import datetime
from app import Conv
from fde import (ConsentGovernor, AutonomyController, shadow_replay,
                 eval_seed_report, kill_criteria_check, commercial_sheet,
                 human_cogs, connector_report, IST)

ROWS = [json.loads(l) for l in open("data/sample_conversations.jsonl",encoding="utf-8")]


class TestConsent(unittest.TestCase):
    def test_quiet_hours_wrap_midnight(self):
        g = ConsentGovernor(quiet_start=21, quiet_end=8)
        self.assertFalse(g.can_contact("AWB1", datetime(2026, 12, 26, 23, 0, tzinfo=IST))["allow"])
        self.assertFalse(g.can_contact("AWB1", datetime(2026, 12, 26, 3, 0, tzinfo=IST))["allow"])
        self.assertTrue(g.can_contact("AWB1", datetime(2026, 12, 26, 10, 0, tzinfo=IST))["allow"])

    def test_optout_and_erasure_beat_urgent_and_quiet(self):
        g = ConsentGovernor()
        noon = datetime(2026, 12, 26, 12, 0, tzinfo=IST)
        g.record_opt_out("AWB2")
        self.assertEqual(g.can_contact("AWB2", noon, urgent=True)["reason"], "opted_out")
        g.record_erasure("AWB3")
        self.assertEqual(g.can_contact("AWB3", noon, urgent=True)["reason"], "erased")
        # identifiers retained only as hashes
        self.assertNotIn("AWB2", json.dumps(g.public()) + json.dumps(g.ledger))


class TestAutonomy(unittest.TestCase):
    def test_shadow_proposes_never_writes(self):
        a = AutonomyController()  # default shadow
        self.assertFalse(a.can_write())
        self.assertEqual(a.gate_write("A", {"action": "reattempt"})["disposition"],
                         "shadow_proposal_only")

    def test_kill_switch_and_named_resume(self):
        a = AutonomyController(mode="autonomous")
        a.kill("ritu", "false write seen")
        self.assertEqual(a.gate_write("A", {"action": "rto"})["disposition"], "route_to_ops")
        self.assertFalse(a.resume("", "")["ok"])          # anonymous resume refused
        self.assertTrue(a.resume("ritu", "root cause fixed", "shadow")["ok"])
        self.assertEqual(a.mode, "shadow")

    def test_autonomous_promotion_needs_human_and_reason(self):
        a = AutonomyController()
        self.assertFalse(a.set_mode("autonomous", "", "")["ok"])
        self.assertTrue(a.set_mode("autonomous", "ritu", "charter gate met")["ok"])


class TestShadowAndSeed(unittest.TestCase):
    def test_shadow_replay_sends_and_writes_nothing(self):
        r = shadow_replay(ROWS, Conv)
        self.assertEqual((r["sent"], r["written"], r["false_writes"]), (0, 0, 0))
        self.assertEqual(r["exact_match"], 300)

    def test_seed_report_deterministic(self):
        a, b = eval_seed_report(ROWS, Conv), eval_seed_report(ROWS, Conv)
        self.assertEqual(a["seed_set_ids"], b["seed_set_ids"])
        self.assertEqual(a["seed_set"]["exact_match"], a["seed_set"]["n"])


class TestCharterCommercial(unittest.TestCase):
    def test_kill_criteria_missing_metric_not_passed(self):
        r = kill_criteria_check({"false_writes": 1})
        self.assertTrue(r["any_tripped"])
        self.assertIn("K4_rto_no_lift", r["unevaluated"])

    def test_commercial_and_human_cogs_expose_assumptions(self):
        s = commercial_sheet()
        self.assertIn("assumption", s["human_cogs"]["assumptions"]["source"])
        self.assertEqual(s["finance_line_inr"], 10)
        self.assertGreater(human_cogs(handoffs=10)["desk_cost_inr"], 0)

    def test_connector_matrix_labels_verified_live(self):
        r = connector_report()
        statuses = {c["status"] for c in r["capability_matrix"]}
        self.assertIn("verified_live", statuses)
        self.assertIn("not_connected", statuses)  # WhatsApp honestly unconnected
        self.assertTrue(all(q["mitigation"] for q in r["quirk_log"]))


if __name__ == "__main__":
    unittest.main()
