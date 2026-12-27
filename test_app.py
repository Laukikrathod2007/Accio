import unittest
from app import Conv, TMSClient, Outbox, metrics, mask, valid_pincode, reattempt_date, detect_lang
from datetime import date
def conv(lang="en"): return Conv({"reason_code":"CUSTOMER_NOT_REACHABLE","language":lang,"city":"Mumbai","brand":"boAt","awb":"DLV1"})
class T(unittest.TestCase):
    def test_reattempt_confirm(self):
        c=conv(); c.reply("Deliver tomorrow in the morning please"); r=c.reply("Yes, correct")
        self.assertEqual(r["action"]["action"],"reattempt"); self.assertEqual(r["action"]["slot"],"morning")
    def test_stop_never_again(self):
        c=conv(); r=c.reply("STOP"); self.assertEqual(r["action"]["action"],"opt_out")
        self.assertEqual(c.reply("hello")["reply"],"")
    def test_no_discount_promise(self):
        c=conv(); r=c.reply("Discount do toh le lunga")
        self.assertEqual(r["action"]["action"],"no_promise"); self.assertNotIn("10%",r["reply"])
    def test_bad_pincode_rejected_then_fixed(self):
        c=conv("hinglish"); r=c.reply("Address galat hai. Flat 302, Shanti Apartments, Sector 21, SBI ATM ke paas, pincode 41102")
        self.assertEqual(r["state"],"awaiting_pincode"); self.assertIsNone(c.action)
        c.reply("Sorry, 411021 hai"); r=c.reply("Haan sahi hai")
        self.assertEqual(r["action"]["pincode"],"411021")
    def test_abuse_close(self):
        self.assertEqual(conv().reply("You people are useless idiots")["action"]["action"],"close_politely")
    def test_prepaid(self):
        c=conv(); c.reply("Send me a UPI link, I will pay now"); self.assertEqual(c.reply("Yes, correct")["action"]["action"],"prepaid")
    def test_rto(self):
        c=conv(); c.reply("I never ordered this. Cancel it."); self.assertEqual(c.reply("Yes, correct")["action"]["action"],"rto")
    def test_one_reminder_then_ops(self):
        c=conv(); self.assertIsNotNone(c.reminder()["reply"]); r=c.reminder(); self.assertEqual(c.state,"ops_handoff")
    def test_no_sunday(self):
        # 2026-12-27 is Sunday
        self.assertNotEqual(date.fromisoformat(reattempt_date(1,date(2026,12,26))).weekday(),6)
    def test_lang(self):
        self.assertEqual(detect_lang("हाँ चाहिए"),"hi"); self.assertEqual(detect_lang("ஆம் வேண்டும்"),"ta")
        self.assertEqual(detect_lang("kal subah aa jao"),"hinglish")
    def test_idempotency_key_stable(self):
        t=TMSClient(); a={"action":"reattempt","day_offset":1,"slot":"morning","date":"2026-12-28"}
        # monkeypatch call to capture key without network
        keys=[]
        t.call=lambda m,p,b=None,idem=None,retries=4:(keys.append(idem),(200,{}))[1]
        t.writeback("DLV1",a); t.writeback("DLV1",a); self.assertEqual(keys[0],keys[1])
    def test_no_pii_in_opening(self):
        self.assertNotRegex(conv().opening, r"\b\d{10}\b")
    def test_terminal_no_double_write(self):
        c=conv(); c.reply("Deliver tomorrow in the morning please"); c.reply("Yes, correct")
        r=c.reply("Deliver tomorrow in the evening please")
        self.assertEqual(r["reply"],""); self.assertIsNone(r["action"]); self.assertEqual(c.action["slot"],"morning")
    def test_confirm_with_slot_change_reconfirms(self):
        c=conv(); c.reply("Deliver tomorrow in the morning please")
        r=c.reply("Yes, but evening"); self.assertEqual(r["state"],"awaiting_confirmation"); self.assertIsNone(c.action)
        self.assertEqual(c.reply("Yes, correct")["action"]["slot"],"evening")
    def test_no_discards_pending(self):
        c=conv(); c.reply("Deliver tomorrow in the morning please")
        c.reply("No"); self.assertIsNone(c.pending); self.assertIsNone(c.action)
    def test_digit_pincode_variants(self):
        self.assertTrue(valid_pincode("411021")); self.assertFalse(valid_pincode("011021")); self.assertFalse(valid_pincode("41102"))
        c=conv(); r=c.reply("The address is wrong. It is Flat 302, Sector 21, near SBI ATM, pincode ४११०२१")
        self.assertEqual(r["state"],"awaiting_confirmation"); self.assertEqual(c.pending["pincode"],"411021")
        c2=conv(); c2.reply("The address is wrong. It is Flat 302, Sector 21, near SBI ATM, pincode 4 1 1 0 2 1")
        self.assertEqual(c2.pending["pincode"],"411021")
    def test_landmark_required(self):
        c=conv(); r=c.reply("The address is wrong. It is Flat 302, Sector 21, pincode 411021")
        self.assertEqual(r["state"],"awaiting_landmark"); self.assertIsNone(c.action)
        c.reply("near SBI ATM"); self.assertEqual(c.reply("Yes, correct")["action"]["landmark"],"SBI ATM")
    def test_otp_policy_and_mask(self):
        c=conv(); r=c.reply("My OTP is 482913, take it")
        self.assertEqual(r["action"]["action"],"policy_otp"); self.assertNotIn("482913",str(c.turns))
        self.assertNotIn("482913",mask("otp 482913"))
    def test_fake_attempt_goes_ops_no_write(self):
        c=conv(); r=c.reply("No one came to my house at all")
        self.assertEqual(r["action"]["action"],"fake_attempt_report"); self.assertEqual(c.state,"ops_handoff")
        self.assertTrue(any(e["type"]=="fake_attempt_report" for e in c.timeline))
    def test_unverified_attempt_never_messaged(self):
        c=Conv({"reason_code":"CUSTOMER_NOT_REACHABLE","language":"en","brand":"boAt","awb":"DLV9","attempt_verified":False})
        self.assertEqual(c.state,"ops_handoff")
    def test_clarification_cap(self):
        c=conv()
        for _ in range(4): r=c.reply("hmm what")
        self.assertEqual(c.state,"ops_handoff"); self.assertEqual(r["action"]["reason"],"clarification_cap")
    def test_outbox_unconfirmed_rejected_and_dedupe(self):
        calls=[]
        class Fake:
            def writeback(self,awb,a): calls.append(awb); return {"ok":True,"status":200}
            def call(self,*a,**k): return 404,{}
        ob=Outbox(Fake()); act={"action":"reattempt","day_offset":1,"slot":"morning","date":"2026-12-28"}
        self.assertFalse(ob.submit("DLV1",act)["ok"]); self.assertEqual(calls,[])
        act={**act,"confirmed":True}
        self.assertTrue(ob.submit("DLV1",act)["ok"]); r=ob.submit("DLV1",act)
        self.assertTrue(r["deduped"]); self.assertEqual(len(calls),1)
    def test_outbox_unknown_reconciles_same_key(self):
        seq=[{"ok":False,"status":0},{"ok":True,"status":200}]; keys=[]
        class Fake:
            def writeback(self,awb,a): keys.append(TMSClient.idem_key(awb,a)); return seq.pop(0)
            def call(self,*a,**k): return 404,{}  # TMS read shows nothing: resend same key
        ob=Outbox(Fake()); act={"action":"rto","reason":"customer_refused","confirmed":True}
        self.assertEqual(ob.submit("DLV2",act)["outbox_status"],"unknown")
        self.assertEqual(ob.reconcile()[0]["status"],"sent"); self.assertEqual(keys[0],keys[1])
    def test_cost_metrics_assumptions(self):
        m=metrics(); self.assertIn("cost_per_rescued_inr",m); self.assertEqual(m["cost_assumptions"]["llm_tokens"],0)
if __name__=="__main__": unittest.main()
