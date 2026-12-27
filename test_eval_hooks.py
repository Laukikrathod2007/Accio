import json, threading, unittest, urllib.request
from http.server import ThreadingHTTPServer
import app

class FakeTMS:
    """Stand-in for TMSClient.call/writeback: no network."""
    calls = []
    @classmethod
    def install(cls):
        cls.calls = []
        def call(self, method, path, body=None, idem=None, retries=4):
            cls.calls.append((method, path, idem))
            if path.startswith("/v1/ndr?awb="):
                return 200, {"data": [{"awb": "DLVTEST1", "ndr_id": "N1",
                    "reason_code": "CUSTOMER_NOT_REACHABLE", "brand": "boAt",
                    "address": {"city": "Mumbai", "pincode": "400013"},
                    "customer": {"preferred_language": "hinglish"}}]}
            return 200, {}
        app.TMSClient.call = call

class T(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._orig = app.TMSClient.call
        FakeTMS.install()
        cls.srv = ThreadingHTTPServer(("127.0.0.1", 0), app.H)
        cls.port = cls.srv.server_address[1]
        threading.Thread(target=cls.srv.serve_forever, daemon=True).start()
    @classmethod
    def tearDownClass(cls):
        cls.srv.shutdown(); app.TMSClient.call = cls._orig
    def post(self, path, body):
        req = urllib.request.Request(f"http://127.0.0.1:{self.port}{path}",
            method="POST", data=json.dumps(body).encode(),
            headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=10) as r:
            return r.status, json.loads(r.read())
    def test_mandatory_hook_shape_and_writeback(self):
        code, d = self.post("/api/eval/conversations",
                            {"awb": "DLVTEST1", "tms_api_key": "test-key"})
        self.assertEqual(code, 200)
        self.assertIn("conversation_id", d)
        self.assertEqual(len(d["messages"]), 1)
        self.assertTrue(d["messages"][0]["text"])
        cid = d["conversation_id"]
        code, d = self.post(f"/api/eval/conversations/{cid}/messages",
                            {"text": "Kal subah theek hai"})
        self.assertTrue(d["messages"][0]["text"])
        code, d = self.post(f"/api/eval/conversations/{cid}/messages",
                            {"text": "Haan sahi hai"})
        self.assertEqual(d["action"]["action"], "reattempt")
        self.assertTrue(d["writeback"]["ok"], d.get("writeback"))
        writes = [c for c in FakeTMS.calls if "/reattempt" in c[1]]
        self.assertEqual(len(writes), 1)
        self.assertTrue(writes[0][2])  # Idempotency-Key sent
    def test_partial_slot_asks_missing_half(self):
        c = app.Conv({"language": "en", "brand": "boAt", "awb": "DLV2"})
        r = c.reply("Tomorrow please")
        self.assertEqual(r["state"], "awaiting_slot")
        r = c.reply("Morning")
        self.assertEqual(r["state"], "awaiting_confirmation")
        self.assertEqual(c.reply("Yes, correct")["action"]["slot"], "morning")
    def test_backward_compat_create(self):
        code, d = self.post("/api/eval/conversations",
                            {"reason_code": "CUSTOMER_REFUSED", "language": "en",
                             "city": "Pune", "brand": "boAt"})
        self.assertEqual(code, 200); self.assertTrue(d["messages"][0]["text"])

if __name__ == "__main__":
    unittest.main()
