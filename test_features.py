import hashlib, hmac, json, os, tempfile, threading, unittest, urllib.request, urllib.error
from http.server import ThreadingHTTPServer
import app, features
from features import (buttons_for, button_text, BUTTONS, Experiment, mask_for_llm, LLMFallback,
                      WhatsApp, Store, exception_queue, BrandBook)

def conv(live=False, **kw):
    meta = {"reason_code": "CUSTOMER_NOT_REACHABLE", "language": "hinglish", "city": "Delhi", "brand": "TestBrand"}
    meta.update(kw); c = app.Conv(meta)
    if live: app.CONVS[c.id] = c
    return c

class Buttons(unittest.TestCase):
    def test_every_button_text_drives_the_parser(self):
        # Each slot button must produce the slot it says, in every language.
        for lang in features.LANGS:
            for bid, want in (("tm_morning", (1, "morning")), ("tm_evening", (1, "evening")), ("da_morning", (2, "morning"))):
                c = conv(language=lang); r = c.reply(button_text(bid, lang))
                self.assertEqual(r["state"], "awaiting_confirmation", (lang, bid))
                self.assertEqual((c.pending["day_offset"], c.pending["slot"]), want, (lang, bid))
                r = c.reply(button_text("yes", lang))
                self.assertEqual(r["state"], "resolved"); self.assertTrue(r["action"]["confirmed"])
    def test_action_buttons_each_language(self):
        for lang in features.LANGS:
            c = conv(language=lang, reason_code="COD_NOT_READY"); c.reply(button_text("pay_online", lang))
            self.assertEqual(c.pending["action"], "prepaid", lang)
            c = conv(language=lang, reason_code="CUSTOMER_REFUSED"); c.reply(button_text("return", lang))
            self.assertEqual(c.pending["action"], "rto", lang)
            c = conv(language=lang); r = c.reply(button_text("nobody_came", lang))
            self.assertEqual(r["action"]["action"], "fake_attempt_report", lang)
            c = conv(language=lang); r = c.reply(button_text("change_addr", lang))
            self.assertEqual(r["state"], "awaiting_address", lang)
    def test_buttons_follow_state_and_cap_at_three(self):
        c = conv(); self.assertEqual([b["id"] for b in c.buttons], ["tm_morning", "tm_evening", "nobody_came"])
        r = c.reply("kal subah"); self.assertEqual([b["id"] for b in r["buttons"]], ["yes", "no"])
        r = c.reply("haan sahi hai"); self.assertEqual(r["buttons"], [])
        for reason in features.OPEN_BUTTONS:
            self.assertLessEqual(len(buttons_for("open", reason, "en")), 3)
        for b in BUTTONS.values():
            for title, _ in b.values(): self.assertLessEqual(len(title), 20, title)
    def test_partial_slot_buttons(self):
        c = conv(language="en"); r = c.reply("tomorrow")
        self.assertEqual([b["id"] for b in r["buttons"]], ["morning", "afternoon", "evening"])
        r = c.reply(button_text("evening", "en")); self.assertEqual(c.pending["slot"], "evening")

class AddressAndPreDelivery(unittest.TestCase):
    def test_change_address_then_typed_address(self):
        c = conv(language="en", reason_code="ADDRESS_ISSUE"); c.reply("change address")
        r = c.reply("B-17 Green Park Extension near SBI ATM 400021")
        self.assertEqual(r["state"], "awaiting_confirmation"); self.assertEqual(c.pending["pincode"], "400021")
    def test_hindi_tamil_landmarks(self):
        c = conv(language="hi", reason_code="ADDRESS_ISSUE")
        c.reply("पता गलत है। Plot 9, Lane 4, Shivaji Colony, मंदिर के पास, पिनकोड 110016")
        self.assertEqual(c.pending["landmark"], "मंदिर")
        c = conv(language="ta", reason_code="ADDRESS_ISSUE")
        c.reply("முகவரி தவறு. B-17, Green Park Extension, கோவில் அருகில், பின்கோடு 600020")
        self.assertEqual(c.pending["landmark"], "கோவில்")
    def test_pre_delivery_availability(self):
        c = conv(reason_code="PRE_DELIVERY", language="en")
        self.assertIn("arrives tomorrow", c.opening); self.assertEqual(c.buttons[0]["id"], "available")
        r = c.reply(button_text("available", "en"))
        self.assertEqual(r["state"], "resolved"); self.assertEqual(r["action"]["action"], "availability_confirmed")

class StopPrecedence(unittest.TestCase):
    def test_stop_after_resolved_still_opts_out(self):
        c = conv(); c.reply("kal subah"); c.reply("haan"); self.assertEqual(c.state, "resolved")
        r = c.reply("STOP"); self.assertEqual(r["action"]["action"], "opt_out"); self.assertTrue(c.opted_out)
    def test_hinglish_stop_beats_pending(self):
        c = conv(); c.reply("kal subah"); self.assertIsNotNone(c.pending)
        r = c.reply("please message mat karo"); self.assertEqual(r["state"], "opted_out"); self.assertIsNone(c.pending)
    def test_devanagari_stop(self):
        c = conv(language="hi"); r = c.reply("मुझे मैसेज मत भेजो"); self.assertTrue(c.opted_out)

class BrandPolicy(unittest.TestCase):
    def setUp(self): self.saved = dict(app.BRANDS.brands)
    def tearDown(self): app.BRANDS.brands.clear(); app.BRANDS.brands.update(self.saved)
    def test_disallowed_action_goes_to_ops_and_button_hidden(self):
        app.BRANDS.set("NoRTO", {"allowed_actions": ["reattempt", "address_update", "prepaid"], "sign_off": "Team NoRTO"})
        c = conv(brand="NoRTO", reason_code="CUSTOMER_REFUSED")
        self.assertNotIn("return", [b["id"] for b in c.buttons])
        r = c.reply("I never ordered this. Cancel it.")
        self.assertEqual(r["state"], "ops_handoff"); self.assertEqual(r["action"]["reason"], "brand_policy"); self.assertIsNone(c.pending)
        c = conv(brand="NoRTO"); c.reply("kal subah"); r = c.reply("haan")
        self.assertTrue(r["reply"].endswith("Team NoRTO"))
    def test_language_restriction_and_validation(self):
        b = BrandBook(); cfg = b.set("X", {"languages": ["en", "klingon"], "allowed_actions": ["rto", "free_money"], "tone": "rude"})
        self.assertEqual(cfg["languages"], ["en"]); self.assertEqual(cfg["allowed_actions"], ["rto"]); self.assertEqual(cfg["tone"], "friendly")

class ExperimentArms(unittest.TestCase):
    def test_assignment_deterministic_and_split(self):
        e = Experiment(enabled=True); arms = [e.assign(f"AWB{i}") for i in range(2000)]
        self.assertEqual(arms[:50], [e.assign(f"AWB{i}") for i in range(50)])
        self.assertTrue(0.05 < arms.count("holdout") / 2000 < 0.15)
        self.assertEqual(Experiment(enabled=False).assign("x"), "agent")
    def test_holdout_never_contacted_and_buttons_only_baseline(self):
        c = conv(arm="holdout"); self.assertEqual(c.state, "holdout_no_contact"); self.assertEqual(c.turns, [])
        self.assertEqual(c.reply("kal subah")["reply"], "")
        c = conv(arm="buttons_only"); r = c.reply("Main ghar pe nahi tha, parso subah theek hai")
        self.assertIsNone(c.pending); self.assertEqual(r["reply"], app.MSG["hinglish"]["tap"])
        c.reply("kal subah"); self.assertEqual(c.pending["slot"], "morning")
    def test_report_has_ci(self):
        a = conv(arm="agent"); a.reply("kal subah"); a.reply("haan")
        rep = Experiment(enabled=True).report([a, conv(arm="buttons_only")])
        self.assertEqual(rep["arms"]["agent"]["kept"], 1); self.assertEqual(len(rep["arms"]["agent"]["ci95"]), 2)

class LLMFallbackSafety(unittest.TestCase):
    def test_mask_strips_digits_and_address(self):
        m = mask_for_llm("Flat 302 Shanti Apartments, call 9876543210, pin 110016")
        self.assertNotIn("302", m); self.assertNotIn("9876543210", m); self.assertNotIn("110016", m); self.assertNotIn("Shanti", m)
    def test_llm_only_proposes_and_needs_confirmation(self):
        seen = []
        def fake(masked, lang): seen.append(masked); return {"intent": "reattempt", "day_offset": 1, "slot": "evening"}
        old = app.LLM; app.LLM = LLMFallback(caller=fake)
        try:
            c = conv(language="en"); r = c.reply("whenever after work works for me, 9876543210")
            self.assertEqual(r["state"], "awaiting_confirmation"); self.assertIsNone(r["action"])
            self.assertNotIn("9876543210", seen[0]); self.assertEqual(c.pending["via"], "llm")
        finally: app.LLM = old
    def test_llm_garbage_is_ignored(self):
        old = app.LLM; app.LLM = LLMFallback(caller=lambda m, l: {"intent": "give_refund", "day_offset": 9})
        try:
            c = conv(language="en"); r = c.reply("blah blah"); self.assertIsNone(c.pending); self.assertEqual(r["state"], "open")
        finally: app.LLM = old
    def test_llm_error_falls_back(self):
        def boom(m, l): raise TimeoutError()
        old = app.LLM; app.LLM = LLMFallback(caller=boom)
        try:
            c = conv(language="en"); r = c.reply("blah"); self.assertEqual(r["state"], "open"); self.assertEqual(app.LLM.failures, 1)
        finally: app.LLM = old

class Queues(unittest.TestCase):
    def test_replays_have_no_side_effects(self):
        nv, nd = len(app.VOICE.items), len(app.DISPUTES.items)
        rows = [json.loads(l) for l in open("data/sample_conversations.jsonl", encoding="utf-8")]
        app.holdout_report(rows, app.Conv); app.shadow_replay(rows, app.Conv)
        c = conv(); c.reply("nobody came"); c2 = conv(); c2.reminder(); c2.reminder()
        self.assertEqual((len(app.VOICE.items), len(app.DISPUTES.items)), (nv, nd))
    def test_reminder_no_reply_queues_voice_and_dtmf_mapping(self):
        c = conv(live=True); c.reminder(); r = c.reminder()
        self.assertEqual(c.state, "ops_handoff"); self.assertIn("voice_id", r["action"])
        v = app.VOICE.items[r["action"]["voice_id"]]; self.assertIn("1", v["script"])
    def test_exception_priorities(self):
        c = conv(live=True); c.reply("koi nahi aaya")
        q = exception_queue([c], [{"status": "unknown", "awb": "A1", "created": "2026-12-27T00:00:00+00:00"}],
                            app.DISPUTES.public(), [])
        self.assertEqual(q["items"][0]["priority"], "P0"); self.assertIn("fake_attempt", [i["kind"] for i in q["items"]])
    def test_dispute_resolution(self):
        c = conv(live=True); r = c.reply("nobody came"); did = r["action"]["dispute_id"]
        self.assertEqual(app.DISPUTES.resolve(did, "bogus")["error"][:7], "outcome")
        self.assertEqual(app.DISPUTES.resolve(did, "fake_confirmed")["status"], "resolved")

class WhatsAppAdapter(unittest.TestCase):
    def test_payload_shapes(self):
        p = WhatsApp.payload("919800000000", "hi", [{"id": "yes", "title": "Yes, correct"}])
        self.assertEqual(p["type"], "interactive"); self.assertEqual(p["interactive"]["action"]["buttons"][0]["reply"]["id"], "yes")
        p = WhatsApp.payload("91", "x", template="ndr_open", template_params=["boAt"])
        self.assertEqual(p["template"]["name"], "ndr_open")
    def test_signature_and_dedupe(self):
        w = WhatsApp(app_secret="s3cret"); raw = b'{"a":1}'
        good = "sha256=" + hmac.new(b"s3cret", raw, hashlib.sha256).hexdigest()
        self.assertTrue(w.verify_signature(raw, good)); self.assertFalse(w.verify_signature(raw, "sha256=bad"))
        body = {"entry": [{"changes": [{"value": {"messages": [{"id": "m1", "from": "91", "type": "interactive",
                 "interactive": {"button_reply": {"id": "yes", "title": "Yes"}}}]}}]}]}
        self.assertEqual(w.parse_inbound(body)[0]["button_id"], "yes"); self.assertEqual(w.parse_inbound(body), [])

class Persistence(unittest.TestCase):
    def test_conv_roundtrip(self):
        c = conv(); c.reply("kal subah"); s = json.loads(json.dumps(c.to_state(), default=str))
        c2 = app.Conv.from_state(s); r = c2.reply("haan sahi hai")
        self.assertEqual(r["state"], "resolved"); self.assertEqual(c2.id, c.id)
    def test_store_atomic(self):
        d = tempfile.mkdtemp(); st = Store(os.path.join(d, "s.json")); st.save({"x": 1}); self.assertEqual(st.load(), {"x": 1})

class FakeClient:
    """TMS double: scripted write results + a shipment record we control."""
    def __init__(self, results, shipment=None, serviceable=True):
        self.results = list(results); self.shipment = shipment or {}; self.serviceable = serviceable; self.writes = []
    def writeback(self, awb, action):
        self.writes.append(app.TMSClient.idem_key(awb, action)); return self.results.pop(0)
    def call(self, method, path, body=None, idem=None, retries=4):
        if path.startswith("/v1/pincodes/"): return 200, {"valid": True, "serviceable": self.serviceable}
        if path.startswith("/v1/shipments/"): return 200, self.shipment
        return 404, {}

class LostResponseAndRejections(unittest.TestCase):
    def run_conv(self, client, msgs, **kw):
        c = conv(live=True, awb=f"AWB{id(client)}", **kw); c.tms_client = client
        r = None
        for t in msgs: r = app.H.eval_message(None, c, t)
        return c, r
    def test_lost_response_but_applied_is_not_resent(self):
        d = app.reattempt_date(1)
        cl = FakeClient([{"ok": False, "status": 0}], shipment={"next_attempt": {"date": d, "slot": "morning"}})
        c, r = self.run_conv(cl, ["kal subah", "haan"])
        self.assertEqual(r["writeback"]["outbox_status"], "sent"); self.assertEqual(len(cl.writes), 1)
        self.assertEqual(r["writeback"]["settle"]["via"], "tms_read"); self.assertEqual(r["state"], "resolved")
    def test_lost_response_not_applied_resends_same_key(self):
        cl = FakeClient([{"ok": False, "status": 503}, {"ok": True, "status": 200}], shipment={"next_attempt": None})
        c, r = self.run_conv(cl, ["kal subah", "haan"])
        self.assertEqual(r["writeback"]["outbox_status"], "sent"); self.assertEqual(len(cl.writes), 2)
        self.assertEqual(cl.writes[0], cl.writes[1])  # same Idempotency-Key
    def test_rejected_write_is_not_reported_as_done(self):
        cl = FakeClient([{"ok": False, "status": 422, "response": {"error": {"code": "BAD_DATE"}}}])
        c, r = self.run_conv(cl, ["kal subah", "haan"])
        self.assertEqual(r["state"], "ops_handoff"); self.assertEqual(r["messages"][0]["text"], app.MSG["hinglish"]["write_fail"])
        self.assertNotIn("Ho gaya", c.turns[-1]["text"]); self.assertTrue(c.action["write_failed"])
    def test_unserviceable_pincode_rejected_before_confirm(self):
        cl = FakeClient([], serviceable=False)
        c = conv(live=True, awb="AWBPIN", language="en", reason_code="ADDRESS_ISSUE"); c.tms_client = cl; c.pin_check = app.make_pin_check(cl)
        r = app.H.eval_message(None, c, "The address is wrong. It is B-17, Green Park Extension, near SBI ATM, pincode 999999")
        self.assertEqual(r["state"], "awaiting_pincode"); self.assertIn("999999", r["messages"][0]["text"]); self.assertIsNone(c.pending)
        cl.serviceable = True; r = app.H.eval_message(None, c, "400021")
        self.assertEqual(r["state"], "awaiting_confirmation"); self.assertEqual(c.pending["pincode"], "400021")
    def test_ist_dates_and_window(self):
        import datetime as dt
        for start in range(7):
            base = dt.date(2026, 12, 21) + dt.timedelta(days=start)
            for off in range(4):
                d = dt.date.fromisoformat(app.reattempt_date(off, base))
                self.assertNotEqual(d.weekday(), 6); self.assertTrue(0 <= (d - base).days <= 3, (base, off, d))

class HTTPLayer(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.srv = ThreadingHTTPServer(("127.0.0.1", 0), app.H); cls.port = cls.srv.server_address[1]
        threading.Thread(target=cls.srv.serve_forever, daemon=True).start()
        cls.sent = []; app.WA.sender = lambda p: cls.sent.append(p) or {"messages": [{"id": "wamid.x"}]}
    @classmethod
    def tearDownClass(cls): cls.srv.shutdown(); app.WA.sender = None; app.OPS_TOKEN = ""
    def call(self, method, path, body=None, headers=None):
        req = urllib.request.Request(f"http://127.0.0.1:{self.port}{path}", method=method,
              data=json.dumps(body).encode() if body is not None else None,
              headers={"Content-Type": "application/json", **(headers or {})})
        try:
            with urllib.request.urlopen(req, timeout=10) as r: return r.status, json.loads(r.read())
        except urllib.error.HTTPError as e: return e.code, json.loads(e.read())
    def test_button_id_via_eval_hook(self):
        _, c = self.call("POST", "/api/eval/conversations", {"reason_code": "COD_NOT_READY", "language": "en"})
        self.assertEqual(c["buttons"][0]["id"], "pay_online")
        _, r = self.call("POST", f"/api/eval/conversations/{c['conversation_id']}/messages", {"button_id": "pay_online"})
        self.assertEqual(r["state"], "awaiting_confirmation")
        _, r = self.call("POST", f"/api/eval/conversations/{c['conversation_id']}/messages", {"button_id": "yes"})
        self.assertEqual(r["action"]["action"], "prepaid"); self.assertTrue(r["messages"])
    def test_whatsapp_roundtrip_and_unknown_sender(self):
        _, s = self.call("POST", "/api/whatsapp/start", {"phone": "+91 98000 00001", "reason_code": "CUSTOMER_NOT_REACHABLE", "language": "en", "brand": "boAt"})
        self.assertTrue(s["sent"]["ok"]); self.assertEqual(self.sent[-1]["type"], "interactive")
        msg = lambda mid, frm, bid: {"entry": [{"changes": [{"value": {"messages": [{"id": mid, "from": frm, "type": "interactive",
                                       "interactive": {"button_reply": {"id": bid, "title": bid}}}]}}]}]}
        _, r = self.call("POST", "/webhooks/whatsapp", msg("w1", "919800000001", "tm_evening"))
        self.assertEqual(r["handled"][0]["state"], "awaiting_confirmation")
        _, r = self.call("POST", "/webhooks/whatsapp", msg("w2", "919800000001", "yes"))
        self.assertEqual(r["handled"][0]["state"], "resolved")
        _, r = self.call("POST", "/webhooks/whatsapp", msg("w3", "919999999999", "yes"))
        self.assertEqual(r["handled"][0]["result"], "unknown_sender_ignored")
        _, convs = self.call("GET", "/api/conversations")
        self.assertNotIn("9800000001", json.dumps(convs))  # raw phone never exposed
    def test_takeover_human_reply_release(self):
        _, c = self.call("POST", "/api/eval/conversations", {"reason_code": "CUSTOMER_REFUSED", "language": "en"}); cid = c["conversation_id"]
        _, r = self.call("POST", f"/api/conversations/{cid}/agent-message", {"text": "Hi, this is Priya from the desk"})
        self.assertTrue(r["taken_over"]); self.assertEqual(r["turns"][-1]["role"], "human")
        _, r = self.call("POST", f"/api/eval/conversations/{cid}/messages", {"text": "ok thanks"})
        self.assertEqual(r["messages"], [])
        _, r = self.call("POST", f"/api/conversations/{cid}/release", {}); self.assertFalse(r["taken_over"])
    def test_ops_token_guards_ops_not_eval(self):
        app.OPS_TOKEN = "t0ken"
        try:
            self.assertEqual(self.call("GET", "/api/conversations")[0], 401)
            self.assertEqual(self.call("GET", "/api/conversations", headers={"X-Ops-Token": "t0ken"})[0], 200)
            self.assertEqual(self.call("POST", "/api/autonomy/kill", {})[0], 401)
            self.assertEqual(self.call("POST", "/api/eval/conversations", {"language": "en"})[0], 200)
        finally: app.OPS_TOKEN = ""
    def test_voice_keypress_flow(self):
        _, c = self.call("POST", "/api/eval/conversations", {"reason_code": "CUSTOMER_NOT_REACHABLE", "language": "hinglish"}); cid = c["conversation_id"]
        self.call("POST", f"/api/conversations/{cid}/reminder", {}); _, r = self.call("POST", f"/api/conversations/{cid}/reminder", {})
        vid = r["action"]["voice_id"]
        _, r = self.call("POST", f"/api/voice/{vid}/keypress", {"digit": "2"}); self.assertEqual(r["state"], "awaiting_confirmation")
        _, r = self.call("POST", f"/api/voice/{vid}/keypress", {"digit": "1"}); self.assertEqual(r["state"], "resolved")
        self.assertEqual(r["voice"]["status"], "completed")
    def test_new_read_endpoints(self):
        for p in ("/api/exceptions", "/api/disputes", "/api/voice/queue", "/api/brands", "/api/experiment", "/api/channels", "/api/proof"):
            self.assertEqual(self.call("GET", p)[0], 200, p)
        self.assertEqual(self.call("GET", "/webhooks/whatsapp?hub.mode=subscribe&hub.verify_token=x&hub.challenge=1")[0], 403)

if __name__ == "__main__": unittest.main()
