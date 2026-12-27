"""Product layer on top of the deterministic agent.

Quick-reply buttons, per-brand policy, experiment arms (A/B with holdout),
fake-attempt disputes, voice escalation queue, exception queue, optional LLM
fallback (intent/slot only, masked, never writes), WhatsApp Cloud API adapter,
ops auth and state persistence. Standard library only.
"""
import hashlib, hmac, json, math, os, re, threading, urllib.request, urllib.error
from datetime import datetime, timezone, timedelta

LANGS = ("en", "hinglish", "hi", "ta")
def now_iso(): return datetime.now(timezone.utc).isoformat()
def sha(s): return hashlib.sha256(str(s).encode()).hexdigest()

# ---------------------------------------------------------------- buttons
# id -> lang -> (title shown on the button, canonical text the deterministic
# parser already understands). Titles are <= 20 chars (WhatsApp reply limit).
BUTTONS = {
 "tm_morning": {"en": ("Tomorrow morning", "tomorrow morning"), "hinglish": ("Kal subah", "kal subah"),
                "hi": ("कल सुबह", "कल सुबह"), "ta": ("நாளை காலை", "நாளை காலை")},
 "tm_evening": {"en": ("Tomorrow evening", "tomorrow evening"), "hinglish": ("Kal shaam", "kal shaam"),
                "hi": ("कल शाम", "कल शाम"), "ta": ("நாளை மாலை", "நாளை மாலை")},
 "da_morning": {"en": ("Day after, morning", "day after tomorrow morning"), "hinglish": ("Parso subah", "parso subah"),
                "hi": ("परसों सुबह", "परसों सुबह"), "ta": ("நாளை மறுநாள் காலை", "நாளை மறுநாள் காலை")},
 "change_addr": {"en": ("Change address", "change address"), "hinglish": ("Address badlo", "address badlo"),
                 "hi": ("पता बदलें", "पता बदलें"), "ta": ("முகவரி மாற்று", "முகவரி மாற்று")},
 "pay_online": {"en": ("Pay online", "pay online"), "hinglish": ("Online pay", "online pay"),
                "hi": ("ऑनलाइन भुगतान", "ऑनलाइन भुगतान"), "ta": ("Online pay", "ஆன்லைனில் செலுத்த")},
 "return": {"en": ("Return it", "cancel, return it"), "hinglish": ("Wapas le jao", "nahi chahiye, wapas le jao"),
            "hi": ("वापस ले जाएँ", "नहीं चाहिए, वापस ले जाइए"), "ta": ("ரத்து செய்", "வேண்டாம், ரத்து செய்யுங்கள்")},
 "nobody_came": {"en": ("Nobody came", "nobody came"), "hinglish": ("Koi nahi aaya", "koi nahi aaya"),
                 "hi": ("कोई नहीं आया", "कोई नहीं आया"), "ta": ("யாரும் வரவில்லை", "யாரும் வரவில்லை")},
 "available": {"en": ("I'll be available", "i will be available"), "hinglish": ("Main ghar pe rahunga", "main ghar pe rahunga"),
               "hi": ("मैं उपलब्ध रहूँगा", "मैं उपलब्ध रहूँगा"), "ta": ("நான் இருப்பேன்", "நான் இருப்பேன்")},
 "yes": {"en": ("Yes, correct", "yes, correct"), "hinglish": ("Haan sahi hai", "haan sahi hai"),
         "hi": ("हाँ, सही है", "हाँ, सही है"), "ta": ("ஆம், சரி", "ஆம், சரி")},
 "no": {"en": ("No, change it", "no"), "hinglish": ("Nahi, badlo", "nahi"), "hi": ("नहीं, बदलें", "नहीं"), "ta": ("இல்லை", "இல்லை")},
 "morning": {"en": ("Morning", "morning"), "hinglish": ("Subah", "subah"), "hi": ("सुबह", "सुबह"), "ta": ("காலை", "காலை")},
 "afternoon": {"en": ("Afternoon", "afternoon"), "hinglish": ("Dopahar", "dopahar"), "hi": ("दोपहर", "दोपहर"), "ta": ("மதியம்", "மதியம்")},
 "evening": {"en": ("Evening", "evening"), "hinglish": ("Shaam", "shaam"), "hi": ("शाम", "शाम"), "ta": ("மாலை", "மாலை")},
 "today": {"en": ("Today", "today"), "hinglish": ("Aaj", "aaj"), "hi": ("आज", "आज"), "ta": ("இன்று", "இன்று")},
 "tomorrow": {"en": ("Tomorrow", "tomorrow"), "hinglish": ("Kal", "kal"), "hi": ("कल", "कल"), "ta": ("நாளை", "நாளை")},
 "day_after": {"en": ("Day after tomorrow", "day after tomorrow"), "hinglish": ("Parso", "parso"),
               "hi": ("परसों", "परसों"), "ta": ("நாளை மறுநாள்", "நாளை மறுநாள்")},
}
# Which write action a button leads to (used to hide buttons a brand disallows).
BUTTON_ACTION = {"tm_morning": "reattempt", "tm_evening": "reattempt", "da_morning": "reattempt",
                 "change_addr": "address_update", "pay_online": "prepaid", "return": "rto"}
OPEN_BUTTONS = {
 "CUSTOMER_NOT_REACHABLE": ["tm_morning", "tm_evening", "nobody_came"],
 "FUTURE_DELIVERY_REQUESTED": ["tm_evening", "da_morning", "change_addr"],
 "ADDRESS_ISSUE": ["change_addr", "tm_morning", "return"],
 "COD_NOT_READY": ["pay_online", "tm_evening", "return"],
 "CUSTOMER_REFUSED": ["return", "tm_morning", "nobody_came"],
 "PRE_DELIVERY": ["available", "pay_online", "tm_evening"],
}
NO_BUTTON_STATES = {"resolved", "closed", "opted_out", "ops_handoff", "taken_over", "erased",
                    "awaiting_pincode", "awaiting_landmark", "awaiting_address", "holdout_no_contact"}

def _lang(lang): return lang if lang in LANGS else "en"

def button(bid, lang):
    t, txt = BUTTONS[bid][_lang(lang)]
    return {"id": bid, "title": t, "text": txt}

def buttons_for(state, reason, lang, allowed_actions=None, slot_draft=None):
    """Up to 3 reply buttons for the current state (WhatsApp reply-button limit)."""
    if state in NO_BUTTON_STATES: return []
    if state == "awaiting_confirmation": ids = ["yes", "no"]
    elif state == "awaiting_slot":
        ids = ["morning", "afternoon", "evening"] if (slot_draft or {}).get("day_offset") is not None \
              else ["today", "tomorrow", "day_after"]
    else:
        ids = list(OPEN_BUTTONS.get(reason or "", ["tm_morning", "change_addr", "return"]))
    if allowed_actions is not None:
        ids = [i for i in ids if BUTTON_ACTION.get(i) is None or BUTTON_ACTION[i] in allowed_actions]
    return [button(i, lang) for i in ids[:3]]

def button_text(bid, lang):
    """Canonical parser text for a tapped button id, or None for unknown ids."""
    if bid not in BUTTONS: return None
    return BUTTONS[bid][_lang(lang)][1]

def is_button_text(text, lang):
    t = (text or "").strip().lower()
    return any(v[1].lower() == t or v[0].lower() == t for b in BUTTONS.values() for v in b.values())

# ---------------------------------------------------------------- brand policy
DEFAULT_BRAND = {"allowed_actions": ["reattempt", "address_update", "prepaid", "rto"],
                 "languages": list(LANGS), "tone": "friendly", "sign_off": ""}
class BrandBook:
    """Per-brand config (G2): allowed actions, languages, tone/sign-off."""
    def __init__(self, path=None):
        self.lock = threading.Lock(); self.brands = {}
        if path and os.path.exists(path):
            with open(path, encoding="utf-8") as f: self.brands = json.load(f)
    def get(self, name):
        b = dict(DEFAULT_BRAND); b.update(self.brands.get(name or "", {}))
        return b
    def set(self, name, cfg):
        clean = {}
        if "allowed_actions" in cfg:
            clean["allowed_actions"] = [a for a in cfg["allowed_actions"] if a in DEFAULT_BRAND["allowed_actions"]]
        if "languages" in cfg:
            clean["languages"] = [l for l in cfg["languages"] if l in LANGS] or ["en"]
        if cfg.get("tone") in ("friendly", "formal"): clean["tone"] = cfg["tone"]
        if "sign_off" in cfg: clean["sign_off"] = str(cfg["sign_off"])[:60]
        with self.lock: self.brands[name] = {**self.brands.get(name, {}), **clean}
        return self.get(name)
    def public(self): return {"default": DEFAULT_BRAND, "brands": {k: self.get(k) for k in self.brands}}

# ---------------------------------------------------------------- experiment arms
def wilson(k, n, z=1.96):
    if n == 0: return [0.0, 0.0]
    p = k / n; d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d; h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return [round(max(0, c - h), 3), round(min(1, c + h), 3)]

class Experiment:
    """Deterministic arm assignment by shipment key. Off unless EXPERIMENT=1.
    agent = full agent; buttons_only = baseline (taps only, free text -> ops);
    holdout = no contact (measures what happens without us)."""
    def __init__(self, enabled=False, split=None):
        self.enabled = enabled
        self.split = split or [("agent", 0.45), ("buttons_only", 0.45), ("holdout", 0.10)]
    def assign(self, key):
        if not self.enabled: return "agent"
        x = int(sha(key)[:8], 16) / 0xFFFFFFFF; acc = 0
        for arm, w in self.split:
            acc += w
            if x <= acc: return arm
        return self.split[-1][0]
    def report(self, convs):
        rows = {}
        for c in convs:
            arm = getattr(c, "arm", "agent"); r = rows.setdefault(arm, {"n": 0, "kept": 0, "ops": 0, "opt_out": 0})
            r["n"] += 1
            if c.state == "resolved" and c.action and c.action.get("action") in ("reattempt", "address_update", "prepaid", "availability_confirmed"):
                r["kept"] += 1
            if c.state == "ops_handoff": r["ops"] += 1
            if c.opted_out: r["opt_out"] += 1
        for r in rows.values():
            r["rate"] = round(r["kept"] / r["n"], 3) if r["n"] else 0.0; r["ci95"] = wilson(r["kept"], r["n"])
        base = rows.get("buttons_only", {}).get("rate")
        # Never show a lift number on tiny samples.
        if base is not None and "agent" in rows and rows["agent"]["n"] >= 30 and rows["buttons_only"]["n"] >= 30:
            rows["agent"]["lift_vs_buttons_pp"] = round((rows["agent"]["rate"] - base) * 100, 1)
        return {"enabled": self.enabled, "split": self.split, "arms": rows,
                "label": "Proxy outcome = confirmed rescue action. True lift needs TMS delivered/RTO scans on real traffic.",
                "min_n_per_arm_for_10pp": 385}

# ---------------------------------------------------------------- disputes, voice, exceptions
DISPUTE_EVIDENCE = ["courier GPS ping at attempt time", "call log to customer", "doorstep photo"]
class Disputes:
    """Fake-attempt disputes raised when the customer says nobody came."""
    def __init__(self): self.items = {}; self.lock = threading.Lock()
    def open(self, conv, statement):
        with self.lock:
            did = f"DSP{len(self.items)+1:04d}"
            d = {"id": did, "conversation_id": conv.id, "awb": conv.meta.get("awb"), "brand": conv.meta.get("brand"),
                 "ndr_reason": conv.meta.get("reason_code"), "courier_attempt_verified": conv.attempt_verified,
                 "customer_statement": statement, "opened": now_iso(), "status": "open",
                 "evidence_requested": DISPUTE_EVIDENCE, "outcome": None}
            self.items[did] = d; return d
    def resolve(self, did, outcome, note="", actor="ops"):
        d = self.items.get(did)
        if not d: return None
        if outcome not in ("attempt_valid", "fake_confirmed"): return {"error": "outcome must be attempt_valid or fake_confirmed"}
        d.update(status="resolved", outcome=outcome, note=str(note)[:200], resolved=now_iso(), actor=actor,
                 next_step="re-attempt at courier cost + courier scorecard hit" if outcome == "fake_confirmed" else "normal rescue flow")
        return d
    def public(self): return list(self.items.values())

VOICE_SCRIPT = {
 "en": "Hello, this is Dellivery about your {brand} delivery. Press 1 for tomorrow morning, 2 for tomorrow evening, 3 to return the order, 9 to talk to our team.",
 "hinglish": "Namaste, Dellivery se aapki {brand} delivery ke baare mein. Kal subah ke liye 1 dabaiye, kal shaam ke liye 2, order wapas karne ke liye 3, team se baat ke liye 9.",
 "hi": "नमस्ते, Dellivery से आपकी {brand} डिलीवरी के बारे में। कल सुबह के लिए 1, कल शाम के लिए 2, ऑर्डर वापस करने के लिए 3, टीम से बात के लिए 9 दबाएँ।",
 "ta": "வணக்கம், Dellivery — உங்கள் {brand} டெலிவரி பற்றி. நாளை காலைக்கு 1, நாளை மாலைக்கு 2, ஆர்டரை ரத்து செய்ய 3, குழுவிடம் பேச 9 அழுத்தவும்.",
}
VOICE_DTMF = {"1": "tm_morning", "2": "tm_evening", "3": "return"}
class VoiceQueue:
    """Outbound IVR for non-responders. No telephony provider is wired in:
    calls stay 'queued' until VOICE_PROVIDER is connected. DTMF results can be
    posted back (tested with simulated keypresses) and go through the same
    confirmation gate as chat."""
    def __init__(self, provider=None): self.items = {}; self.provider = provider; self.lock = threading.Lock()
    def enqueue(self, conv):
        with self.lock:
            for v in self.items.values():
                if v["conversation_id"] == conv.id and v["status"] in ("queued", "in_progress"): return v
            vid = f"VC{len(self.items)+1:04d}"
            v = {"id": vid, "conversation_id": conv.id, "awb": conv.meta.get("awb"), "language": conv.lang,
                 "script": VOICE_SCRIPT.get(conv.lang, VOICE_SCRIPT["en"]).format(brand=conv.meta.get("brand") or "order"),
                 "status": "queued", "provider": self.provider or "not_connected", "queued": now_iso(), "keypresses": []}
            self.items[vid] = v; return v
    def public(self): return list(self.items.values())

SLA_MIN = {"P0": 15, "P1": 120, "P2": 240, "P3": 480}
def exception_queue(convs, outbox_entries, disputes, voice):
    """One deadline-sorted queue for everything a human must own."""
    out = []
    def add(prio, kind, ref, created, reason, next_action):
        try: t = datetime.fromisoformat(created)
        except Exception: t = datetime.now(timezone.utc)
        out.append({"priority": prio, "kind": kind, "ref": ref, "created": created, "reason": reason,
                    "next_action": next_action, "due": (t + timedelta(minutes=SLA_MIN[prio])).isoformat(),
                    "sla_minutes": SLA_MIN[prio]})
    for e in outbox_entries:
        if e.get("status") == "unknown":
            add("P0", "write_unknown", e.get("awb"), e.get("created", now_iso()), "TMS response lost after write",
                "Reconcile: read TMS timeline; resend with the same Idempotency-Key only if absent")
        elif e.get("status") == "failed":
            add("P1", "write_failed", e.get("awb"), e.get("created", now_iso()), "TMS rejected the write", "Check payload / pincode, fix and resubmit")
    for d in disputes:
        if d["status"] == "open":
            add("P1", "fake_attempt", d["id"], d["opened"], "Customer says nobody came", "Pull courier GPS/call log; mark valid or fake")
    for c in convs:
        if c.state == "ops_handoff" and (c.action or {}).get("action") == "fake_attempt_report" and (c.action or {}).get("dispute_id"):
            continue  # already in the queue as an open dispute (P1)
        if c.state == "ops_handoff":
            why = (c.action or {}).get("reason") or (c.action or {}).get("action") or "handoff"
            add("P2", "handoff", c.id, c.created, why, "Read chat, take over, resolve with the customer")
        elif c.taken_over and c.state == "taken_over":
            add("P2", "human_owned", c.id, c.created, "Human owns conversation; bot muted", "Finish and release or close")
    for v in voice:
        if v["status"] == "queued":
            add("P3", "voice_callback", v["id"], v["queued"], "No reply after reminder", "Place IVR call (provider not connected)")
    order = {"P0": 0, "P1": 1, "P2": 2, "P3": 3}
    out.sort(key=lambda x: (order[x["priority"]], x["due"]))
    return {"items": out, "counts": {p: sum(1 for x in out if x["priority"] == p) for p in order}}

# ---------------------------------------------------------------- LLM fallback
def mask_for_llm(text):
    """Legal: no phone numbers or addresses to third-party AI. Strip every digit
    run and anything that looks like an address before the model sees it."""
    t = re.sub(r"[\w.+-]+@[\w-]+\.[\w.]+", "[email]", str(text))
    t = re.sub(r"\d+", "#", t)
    t = re.sub(r"(?i)(flat|house|plot|sector|lane|road|nagar|colony|apartment|building|street|cross)\b[^,.]*", "[addr]", t)
    return t[:300]

LLM_INTENTS = ("reattempt", "address_update", "prepaid", "rto", "stop", "unknown")
class LLMFallback:
    """Only for text the rules could not parse. Returns intent + day/slot; never
    an address and never a write. The state machine still asks the customer to
    confirm. Off unless LLM_API_KEY is set (OpenAI-compatible endpoint)."""
    def __init__(self, key="", base="https://api.openai.com/v1", model="gpt-4o-mini", caller=None):
        self.key, self.base, self.model, self.caller = key, base.rstrip("/"), model, caller
        self.calls = 0; self.failures = 0
    @property
    def enabled(self): return bool(self.key or self.caller)
    def _http(self, masked, lang):
        body = {"model": self.model, "temperature": 0, "response_format": {"type": "json_object"},
                "messages": [{"role": "system", "content":
                    "You classify a customer's reply about a failed parcel delivery in India (English, Hindi, Hinglish or Tamil). "
                    "Return JSON only: {\"intent\": one of reattempt|address_update|prepaid|rto|stop|unknown, "
                    "\"day_offset\": 0|1|2|3|null, \"slot\": morning|afternoon|evening|null}. "
                    "day_offset is days from today. Never guess: if unsure use unknown and null."},
                    {"role": "user", "content": masked}]}
        req = urllib.request.Request(self.base + "/chat/completions", data=json.dumps(body).encode(),
              headers={"Content-Type": "application/json", "Authorization": f"Bearer {self.key}"})
        with urllib.request.urlopen(req, timeout=8) as r:
            return json.loads(json.loads(r.read())["choices"][0]["message"]["content"])
    def extract(self, text, lang):
        if not self.enabled: return None
        masked = mask_for_llm(text); self.calls += 1
        try: d = (self.caller or self._http)(masked, lang)
        except Exception: self.failures += 1; return None
        if not isinstance(d, dict) or d.get("intent") not in LLM_INTENTS: return None
        out = {"intent": d["intent"]}
        if d.get("day_offset") in (0, 1, 2, 3): out["day_offset"] = d["day_offset"]
        if d.get("slot") in ("morning", "afternoon", "evening"): out["slot"] = d["slot"]
        return out
    def public(self): return {"enabled": self.enabled, "model": self.model if self.enabled else None,
                              "calls": self.calls, "failures": self.failures,
                              "scope": "intent + day/slot only; digits and address words stripped; confirmation still required"}

# ---------------------------------------------------------------- WhatsApp Cloud API
class WhatsApp:
    """Meta WhatsApp Cloud API adapter. Inactive until WA_TOKEN + WA_PHONE_ID are
    set. First contact outside the 24h window must use an approved template
    (WA_TEMPLATE); replies inside the window use interactive reply buttons."""
    def __init__(self, token="", phone_id="", verify_token="", app_secret="", template="", template_lang="en",
                 api="https://graph.facebook.com/v21.0", sender=None):
        self.token, self.phone_id, self.verify_token, self.app_secret = token, phone_id, verify_token, app_secret
        self.template, self.template_lang, self.api, self.sender = template, template_lang, api, sender
        self.sent = []; self.seen_ids = set()
    @property
    def enabled(self): return bool((self.token and self.phone_id) or self.sender)
    def verify_signature(self, raw, header):
        if not self.app_secret: return True
        exp = "sha256=" + hmac.new(self.app_secret.encode(), raw, hashlib.sha256).hexdigest()
        return hmac.compare_digest(exp, header or "")
    @staticmethod
    def payload(to, text, buttons=None, template=None, template_lang="en", template_params=None):
        if template:
            comp = [{"type": "body", "parameters": [{"type": "text", "text": str(p)} for p in (template_params or [])]}]
            return {"messaging_product": "whatsapp", "to": to, "type": "template",
                    "template": {"name": template, "language": {"code": template_lang}, "components": comp}}
        if buttons:
            return {"messaging_product": "whatsapp", "to": to, "type": "interactive",
                    "interactive": {"type": "button", "body": {"text": text[:1024]},
                                    "action": {"buttons": [{"type": "reply", "reply": {"id": b["id"], "title": b["title"][:20]}}
                                                           for b in buttons[:3]]}}}
        return {"messaging_product": "whatsapp", "to": to, "type": "text", "text": {"body": text[:4096]}}
    def send(self, to, text, buttons=None, **kw):
        if not self.enabled or not to: return {"ok": False, "reason": "whatsapp_not_configured"}
        p = self.payload(to, text, buttons, **kw)
        try:
            if self.sender: res = self.sender(p)
            else:
                req = urllib.request.Request(f"{self.api}/{self.phone_id}/messages", data=json.dumps(p).encode(),
                      headers={"Content-Type": "application/json", "Authorization": f"Bearer {self.token}"})
                with urllib.request.urlopen(req, timeout=10) as r: res = json.loads(r.read())
            self.sent.append({"ts": now_iso(), "to_hash": sha(to)[:12], "type": p["type"]})
            return {"ok": True, "response": res}
        except urllib.error.HTTPError as e:
            return {"ok": False, "status": e.code, "reason": e.read().decode(errors="replace")[:300]}
        except Exception as e:
            return {"ok": False, "reason": str(e)[:200]}
    def parse_inbound(self, payload):
        """-> list of {from, id, type, text, button_id}; drops duplicate message ids."""
        msgs = []
        for entry in (payload or {}).get("entry", []):
            for ch in entry.get("changes", []):
                for m in (ch.get("value") or {}).get("messages", []) or []:
                    mid = m.get("id")
                    if mid in self.seen_ids: continue
                    if mid: self.seen_ids.add(mid)
                    t = m.get("type"); text = None; bid = None
                    if t == "text": text = (m.get("text") or {}).get("body")
                    elif t == "interactive":
                        it = m.get("interactive") or {}; r = it.get("button_reply") or it.get("list_reply") or {}
                        bid, text = r.get("id"), r.get("title")
                    elif t == "button": bid, text = (m.get("button") or {}).get("payload"), (m.get("button") or {}).get("text")
                    msgs.append({"from": m.get("from"), "id": mid, "type": t, "text": text, "button_id": bid})
        return msgs
    def public(self): return {"enabled": self.enabled, "template": self.template or None,
                              "signature_check": bool(self.app_secret), "sent": len(self.sent)}

# ---------------------------------------------------------------- persistence
class Store:
    """JSON snapshot of runtime state (conversations, outbox, ledger, proofs,
    disputes, voice). Set STATE_FILE to a persistent disk path. Atomic write."""
    def __init__(self, path=""): self.path = path; self.lock = threading.Lock(); self.saves = 0
    @property
    def enabled(self): return bool(self.path)
    def save(self, snapshot):
        if not self.path: return False
        with self.lock:
            tmp = self.path + ".tmp"
            with open(tmp, "w", encoding="utf-8") as f: json.dump(snapshot, f, ensure_ascii=False, default=str)
            os.replace(tmp, self.path); self.saves += 1
        return True
    def load(self):
        if not self.path or not os.path.exists(self.path): return None
        with open(self.path, encoding="utf-8") as f: return json.load(f)
