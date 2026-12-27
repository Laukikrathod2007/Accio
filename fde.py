#!/usr/bin/env python3
"""FDE operating layer for Dellivery NDR Rescue.

Honesty contract: nothing here invents customer interviews, live TMS
behaviour, or production lift. Discovery inputs are the supplied brief /
kickoff transcript / pilot pack only (see docs/FDE_DISCOVERY_DOSSIER.md).
This module adds the controls an FDE needs before autonomy is earned:

1. ConsentGovernor   - quiet hours, STOP/opt-out suppression, erasure
                       tombstones. Identifiers are stored only as hashes.
2. AutonomyController- shadow -> assist -> autonomous ladder + kill switch.
                       Default is shadow: drafts/proposals, no TMS writes.
3. shadow_replay     - replay gold conversations, compare proposed action
                       vs gold, count would-be writes; sends/writes nothing.
4. eval_seed_report  - deterministic seeded, stratified eval-seed report
                       (language x reason x gold action), false-write gate.
5. kill_criteria     - pilot charter kill/continue gates as code.
6. commercial_sheet  - unit economics with every assumption exposed.
7. human_cogs        - HITL cost model (desk minutes are COGS, not free).
8. connector matrix  - capability matrix + quirk log (observed vs assumed).
"""
import collections, hashlib, json, random, threading
from datetime import datetime, timezone, timedelta

IST = timezone(timedelta(hours=5, minutes=30))
WRITE_ACTIONS = {"reattempt", "address_update", "prepaid", "rto", "opt_out"}


def _hash_id(identifier):
    return hashlib.sha256(str(identifier).strip().lower().encode()).hexdigest()[:24]


def _now():
    return datetime.now(timezone.utc).isoformat()


# ---------------------------------------------------------------- consent
class ConsentGovernor:
    """Quiet hours + opt-out + erasure, checked before any outbound contact.

    Quiet hours default 21:00-08:00 IST (configurable; Dellivery has not
    confirmed a window - labelled assumption in the dossier). Opt-out and
    erasure are permanent until a human records fresh consent; the governor
    never auto-expires them. Only hashed identifiers are retained.
    """

    def __init__(self, quiet_start=21, quiet_end=8, tz=IST):
        self.quiet_start, self.quiet_end, self.tz = quiet_start, quiet_end, tz
        self.opted_out, self.erased, self.ledger = {}, {}, []
        self.lock = threading.Lock()

    def _record(self, kind, identifier, source):
        entry = {"ts": _now(), "kind": kind, "id_hash": _hash_id(identifier),
                 "source": source}
        self.ledger.append(entry)
        return entry

    def record_opt_out(self, identifier, source="customer_stop"):
        with self.lock:
            self.opted_out[_hash_id(identifier)] = self._record("opt_out", identifier, source)
        return {"ok": True, "suppressed": True, "id_hash": _hash_id(identifier)}

    def record_erasure(self, identifier, source="customer_request"):
        """Tombstone: suppress contact and flag stored turns for purge.

        Erasure also implies opt-out. The caller purges conversation turns;
        the tombstone hash remains so the person is never re-contacted or
        re-imported from a later TMS poll.
        """
        with self.lock:
            self.erased[_hash_id(identifier)] = self._record("erasure", identifier, source)
            self.opted_out[_hash_id(identifier)] = self.erased[_hash_id(identifier)]
        return {"ok": True, "erased": True, "suppressed": True,
                "id_hash": _hash_id(identifier),
                "purge": "conversation turns + address fields; keep hash tombstone only"}

    def in_quiet_hours(self, when=None):
        when = when or datetime.now(self.tz)
        if when.tzinfo is None:
            when = when.replace(tzinfo=self.tz)
        h = when.astimezone(self.tz).hour
        if self.quiet_start <= self.quiet_end:      # same-day window
            return self.quiet_start <= h < self.quiet_end
        return h >= self.quiet_start or h < self.quiet_end  # wraps midnight

    def can_contact(self, identifier, when=None, urgent=False):
        """urgent=True never overrides opt-out/erasure, only quiet hours,
        and only for a human-approved exception (logged by caller)."""
        h = _hash_id(identifier) if identifier else None
        if h and h in self.erased:
            return {"allow": False, "reason": "erased", "id_hash": h}
        if h and h in self.opted_out:
            return {"allow": False, "reason": "opted_out", "id_hash": h}
        if self.in_quiet_hours(when) and not urgent:
            return {"allow": False, "reason": "quiet_hours",
                    "window_ist": f"{self.quiet_start:02d}:00-{self.quiet_end:02d}:00",
                    "action": "queue_until_window_ends"}
        return {"allow": True, "reason": "ok", "id_hash": h}

    def public(self):
        return {"quiet_hours_ist": f"{self.quiet_start:02d}:00-{self.quiet_end:02d}:00",
                "opted_out_count": len(self.opted_out),
                "erasure_count": len(self.erased),
                "ledger_entries": len(self.ledger),
                "note": "identifiers stored as hashes only"}


# --------------------------------------------------------------- autonomy
class AutonomyController:
    """Shadow-first ladder. Kill switch beats every mode.

    shadow:     draft replies + propose writes; send nothing, write nothing.
    assist:     human approves each send/write (desk takeover path).
    autonomous: send/write within consent + proof + caps.
    killed:     no sends, no writes, conversations route to ops. Resume
                requires a named human + reason (no silent re-enable).
    """

    MODES = ("shadow", "assist", "autonomous")

    def __init__(self, mode="shadow"):
        if mode not in self.MODES:
            raise ValueError(f"mode must be one of {self.MODES}")
        self.mode, self.killed, self.history = mode, False, []
        self.lock = threading.Lock()
        self._log("init", "system", f"mode={mode}")

    def _log(self, kind, actor, detail):
        self.history.append({"ts": _now(), "kind": kind, "actor": actor, "detail": detail})

    def kill(self, actor, reason):
        with self.lock:
            self.killed = True
            self._log("kill", actor or "unknown", reason or "no reason given")
        return self.public()

    def resume(self, actor, reason, mode=None):
        if not actor or not reason:
            return {"ok": False, "reason": "resume_requires_named_human_and_reason"}
        with self.lock:
            if mode:
                if mode not in self.MODES:
                    return {"ok": False, "reason": f"mode must be one of {self.MODES}"}
                self.mode = mode
            self.killed = False
            self._log("resume", actor, f"{reason} mode={self.mode}")
        return {"ok": True, **self.public()}

    def set_mode(self, mode, actor, reason=""):
        if mode not in self.MODES:
            return {"ok": False, "reason": f"mode must be one of {self.MODES}"}
        if self.killed:
            return {"ok": False, "reason": "killed_resume_first"}
        # Promotion to autonomous is a charter decision, never a default.
        if mode == "autonomous" and not (actor and reason):
            return {"ok": False, "reason": "autonomous_requires_named_human_and_reason"}
        with self.lock:
            self.mode = mode
            self._log("set_mode", actor or "unknown", f"{mode} {reason}".strip())
        return {"ok": True, **self.public()}

    def can_send(self):
        return (not self.killed) and self.mode == "autonomous"

    def can_write(self):
        return (not self.killed) and self.mode == "autonomous"

    def gate_write(self, awb, action):
        """Decision the outbox path must honour before any TMS write."""
        if self.killed:
            return {"allow": False, "disposition": "route_to_ops",
                    "reason": "kill_switch_active"}
        if self.mode == "shadow":
            return {"allow": False, "disposition": "shadow_proposal_only",
                    "reason": "shadow_mode_no_write"}
        if self.mode == "assist":
            return {"allow": False, "disposition": "await_human_approval",
                    "reason": "assist_mode"}
        return {"allow": True, "disposition": "write", "reason": "autonomous"}

    def public(self):
        return {"mode": self.mode, "killed": self.killed,
                "can_send": self.can_send(), "can_write": self.can_write(),
                "history": self.history[-10:]}


# ------------------------------------------------------------ shadow replay
def _run_row(row, conv_factory):
    c = conv_factory({"conversation_id": row["conversation_id"],
                      "reason_code": row["reason_code"], "language": row["language"],
                      "city": row.get("city"), "brand": row.get("brand")})
    act = None
    if not row["customer_turns"]:
        c.reminder(); c.reminder()
        act = "no_reply" if c.state == "ops_handoff" else None
    else:
        for t in row["customer_turns"]:
            r = c.reply(t)
            if r.get("action"):
                act = r["action"]["action"]
            if c.action:
                act = c.action["action"]
    return c, act


def shadow_replay(rows, conv_factory):
    """Replay conversations in shadow: propose, never send/write.

    A 'would-be write' is a confirmed write action the agent proposed.
    False write = proposed write whose action != gold (the hard gate).
    """
    by_lang, by_action, fails = collections.Counter(), collections.Counter(), []
    ok = would_write = false_write = ops = 0
    for row in rows:
        c, act = _run_row(row, conv_factory)
        gold = row["gold"]["action"]
        good = act == gold
        if good and gold == "reattempt" and c.action:
            good = (c.action.get("day_offset") == row["gold"].get("day_offset")
                    and c.action.get("slot") == row["gold"].get("slot"))
        if good and gold == "address_update" and c.action:
            good = (c.action.get("pincode") == row["gold"].get("pincode")
                    and c.action.get("landmark") == row["gold"].get("landmark"))
        ok += good
        by_lang[(row["language"], good)] += 1
        by_action[(gold, good)] += 1
        if act in WRITE_ACTIONS and c.action and c.action.get("confirmed"):
            would_write += 1
            if act != gold:
                false_write += 1
        if c.state == "ops_handoff":
            ops += 1
        if not good and len(fails) < 20:
            fails.append({"id": row["conversation_id"], "gold": gold, "proposed": act,
                          "language": row["language"], "reason_code": row["reason_code"]})
    n = len(rows)
    return {"mode": "shadow_replay", "sent": 0, "written": 0, "n": n,
            "exact_match": ok, "accuracy": round(ok / n, 4) if n else None,
            "would_be_writes": would_write, "false_writes": false_write,
            "false_write_gate_pass": false_write == 0,
            "ops_handoff": ops,
            "by_language": {f"{k[0]}:{'ok' if k[1] else 'fail'}": v
                            for k, v in sorted(by_lang.items())},
            "by_gold_action": {f"{k[0]}:{'ok' if k[1] else 'fail'}": v
                               for k, v in sorted(by_action.items())},
            "failures_sample": fails,
            "honest_label": "templated sample conversations; shadow replay proves "
                            "proposal quality on known shapes, not production lift"}


# ------------------------------------------------------------- eval seed
def eval_seed_report(rows, conv_factory, seed=20261226, per_stratum=3):
    """Deterministic seeded stratified seed-set + full-set shadow scores.

    Strata = language x reason_code. Same seed => same seed set, so a
    regression is attributable to code, not sampling. The seed set is the
    small set a human eyeballs every iteration; the full set is the gate.
    """
    rng = random.Random(seed)
    strata = collections.defaultdict(list)
    for r in rows:
        strata[(r["language"], r["reason_code"])].append(r)
    seed_rows = []
    for key in sorted(strata):
        pool = sorted(strata[key], key=lambda r: r["conversation_id"])
        seed_rows += rng.sample(pool, min(per_stratum, len(pool)))
    seed_rows.sort(key=lambda r: r["conversation_id"])
    return {"seed": seed, "per_stratum": per_stratum,
            "strata": {f"{k[0]}|{k[1]}": len(v) for k, v in sorted(strata.items())},
            "seed_set_ids": [r["conversation_id"] for r in seed_rows],
            "seed_set": shadow_replay(seed_rows, conv_factory),
            "full_set": shadow_replay(rows, conv_factory),
            "gates": {"false_writes_must_be": 0,
                      "seed_set_must_be_exact": True,
                      "note": "any seed-set failure blocks promotion; "
                              "full-set accuracy is coverage, not production accuracy"}}


# ------------------------------------------------------------ kill criteria
KILL_CRITERIA = [
    {"id": "K1_false_write", "metric": "false_writes", "op": ">", "threshold": 0,
     "action": "kill_switch_immediately", "window": "any"},
    {"id": "K2_optout_breach", "metric": "post_optout_contacts", "op": ">", "threshold": 0,
     "action": "kill_switch_immediately", "window": "any"},
    {"id": "K3_promise_breach", "metric": "forbidden_promises", "op": ">", "threshold": 0,
     "action": "kill_switch_immediately", "window": "any"},
    {"id": "K4_rto_no_lift", "metric": "rto_rate_pilot_pct", "op": ">=", "threshold": 31,
     "action": "stop_pilot_no_scale", "window": "week_4_vs_31pct_baseline"},
    {"id": "K5_reattempt_weak", "metric": "reattempt_success_pct", "op": "<=", "threshold": 70,
     "action": "no_autonomous_promotion", "window": "week_4_target_above_70"},
    {"id": "K6_slow_resolve", "metric": "median_resolve_hours", "op": ">=", "threshold": 2,
     "action": "no_autonomous_promotion", "window": "week_4_target_under_2h"},
    {"id": "K7_cost_over_line", "metric": "cost_per_rescued_inr", "op": ">", "threshold": 10,
     "action": "finance_story_required_or_stop", "window": "any_week"},
    {"id": "K8_ops_flood", "metric": "ops_handoff_rate_pct", "op": ">", "threshold": 40,
     "action": "back_to_shadow", "window": "rolling_7d"},
]
_OPS = {">": lambda a, b: a > b, ">=": lambda a, b: a >= b,
        "<": lambda a, b: a < b, "<=": lambda a, b: a <= b}


def kill_criteria_check(metrics):
    """metrics: dict of observed values; missing metric = not_evaluated,
    never silently passed."""
    out = []
    for k in KILL_CRITERIA:
        v = metrics.get(k["metric"])
        if v is None:
            out.append({**k, "value": None, "verdict": "not_evaluated"})
        else:
            tripped = _OPS[k["op"]](v, k["threshold"])
            out.append({**k, "value": v, "verdict": "TRIPPED" if tripped else "pass"})
    return {"criteria": out,
            "any_tripped": any(c["verdict"] == "TRIPPED" for c in out),
            "unevaluated": [c["id"] for c in out if c["verdict"] == "not_evaluated"]}


# ------------------------------------------------------- commercial + COGS
def human_cogs(handoffs=0, takeovers=0, approvals=0,
               minutes_per_handoff=6, minutes_per_takeover=10,
               minutes_per_approval=1, desk_cost_per_hour_inr=300):
    """Desk time is COGS. Rates are labelled assumptions to replace with
    Dellivery actuals (40-person Gurugram desk, per brief)."""
    minutes = (handoffs * minutes_per_handoff + takeovers * minutes_per_takeover
               + approvals * minutes_per_approval)
    return {"handoffs": handoffs, "takeovers": takeovers, "approvals": approvals,
            "desk_minutes": minutes,
            "desk_cost_inr": round(minutes / 60 * desk_cost_per_hour_inr, 2),
            "assumptions": {"minutes_per_handoff": minutes_per_handoff,
                            "minutes_per_takeover": minutes_per_takeover,
                            "minutes_per_approval": minutes_per_approval,
                            "desk_cost_per_hour_inr": desk_cost_per_hour_inr,
                            "source": "assumption_not_dellivery_actual"}}


def commercial_sheet(ndr_per_day=1000, rescue_rate_pct=25, messages_per_rescue=5,
                     inr_per_message=0.15, avoided_rto_inr=175,
                     handoff_rate_pct=15, desk_cost_per_hour_inr=300,
                     minutes_per_handoff=6, platform_fee_per_day_inr=0):
    """One-day unit economics. Every input is an assumption unless it comes
    from the brief (RTO ₹150-200; finance line ₹10/rescued)."""
    rescued = ndr_per_day * rescue_rate_pct / 100
    handoffs = ndr_per_day * handoff_rate_pct / 100
    chat = rescued * messages_per_rescue * inr_per_message
    cogs = human_cogs(handoffs=handoffs, minutes_per_handoff=minutes_per_handoff,
                      desk_cost_per_hour_inr=desk_cost_per_hour_inr)
    total = chat + cogs["desk_cost_inr"] + platform_fee_per_day_inr
    avoided = rescued * avoided_rto_inr
    return {"inputs": {"ndr_per_day": ndr_per_day, "rescue_rate_pct": rescue_rate_pct,
                       "messages_per_rescue": messages_per_rescue,
                       "inr_per_message": inr_per_message,
                       "avoided_rto_inr": avoided_rto_inr,
                       "handoff_rate_pct": handoff_rate_pct,
                       "platform_fee_per_day_inr": platform_fee_per_day_inr},
            "rescued_per_day": rescued, "handoffs_per_day": handoffs,
            "chat_cost_inr": round(chat, 2), "human_cogs": cogs,
            "total_cost_inr": round(total, 2),
            "cost_per_rescued_inr": round(total / rescued, 2) if rescued else None,
            "finance_line_inr": 10,
            "under_finance_line": bool(rescued and total / rescued <= 10),
            "avoided_rto_inr": round(avoided, 2),
            "net_value_inr": round(avoided - total, 2),
            "honest_label": "modelled, not measured; rescue/handoff rates are "
                            "assumptions until shadow pilot data exists"}


# ------------------------------------------------------------- connectors
CONNECTOR_MATRIX = [
    {"connector": "TMS sandbox (mock)", "capability": "poll NDR feed 50/page",
     "status": "verified_live", "evidence": "26 Dec: tenant created after retries, NDR list + awb lookup 200"},
    {"connector": "TMS sandbox (mock)", "capability": "write-back reattempt/address/prepaid/rto/opt-out",
     "status": "verified_live", "evidence": "26 Dec via eval hooks: reattempt/address/opt-out/prepaid timeline-confirmed"},
    {"connector": "TMS sandbox (mock)", "capability": "Idempotency-Key dedupe",
     "status": "verified_live", "evidence": "26 Dec: same key twice -> one REATTEMPT_SCHEDULED timeline entry"},
    {"connector": "TMS sandbox (mock)", "capability": "pincode serviceability check",
     "status": "verified_live", "evidence": "26 Dec: /v1/pincodes/{pin} 200 valid+serviceable fields"},
    {"connector": "TMS sandbox (mock)", "capability": "webhook events",
     "status": "implemented_defensively", "evidence": "transcript says webhook drops events; poll is source of truth"},
    {"connector": "WhatsApp / SMS provider", "capability": "outbound template + inbound chat",
     "status": "not_connected", "evidence": "no provider named in pack; open question for Dellivery"},
    {"connector": "Payment link", "capability": "COD->prepaid link",
     "status": "tms_owned", "evidence": "brief: TMS sends link; agent never collects payment"},
    {"connector": "LLM vendor", "capability": "free-text understanding",
     "status": "deliberately_absent", "evidence": "legal: no phone/address in third-party AI logs"},
]
QUIRK_LOG = [
    {"id": "Q1", "connector": "TMS", "quirk": "random 500s; slow",
     "source": "brief+transcript; observed: tenant creation timed out repeatedly, then succeeded on retry 26 Dec",
     "mitigation": "retry 5xx backoff, unknown-state outbox, reconcile by read"},
    {"id": "Q2", "connector": "TMS", "quirk": "30 req/min/key legacy rate limit",
     "source": "transcript", "mitigation": "client throttle + 429 Retry-After"},
    {"id": "Q3", "connector": "TMS", "quirk": "webhook drops events",
     "source": "transcript", "mitigation": "poll as source of truth; webhook dedupe/stale guard"},
    {"id": "Q4", "connector": "TMS", "quirk": "no idempotency unless header sent; vendor double-booked courier run last quarter",
     "source": "transcript", "mitigation": "deterministic Idempotency-Key on every write"},
    {"id": "Q5", "connector": "TMS", "quirk": "pincode often wrong; TMS rejects unserved pincodes",
     "source": "transcript", "mitigation": "validate format + serviceability pre-check before write"},
    {"id": "Q6", "connector": "customers", "quirk": "Hinglish Roman script north; Tamil script TN; Hindi script older UP/Bihar; some abusive",
     "source": "transcript (Fatima)", "mitigation": "4-language deterministic flows; abuse -> polite close"},
    {"id": "Q7", "connector": "customers", "quirk": "'never ordered' sometimes true, sometimes family member ordered",
     "source": "transcript (Ritu)", "mitigation": "confirm once; insistence -> RTO, never argue"},
]


def connector_report():
    return {"capability_matrix": CONNECTOR_MATRIX, "quirk_log": QUIRK_LOG,
            "honest_label": "statuses distinguish implemented vs verified-live; "
                            "TMS rows verified live 26 Dec 2026 (sandbox); WhatsApp still not connected"}
