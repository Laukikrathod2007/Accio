#!/usr/bin/env python3
"""Run agent over 300 gold conversations; report action accuracy."""
import json, collections
from app import Conv
rows=[json.loads(l) for l in open("data/sample_conversations.jsonl",encoding="utf-8")]
ok=0; by=collections.Counter(); tot=collections.Counter(); fails=[]
for r in rows:
    c=Conv({"conversation_id":r["conversation_id"],"reason_code":r["reason_code"],"language":r["language"],"city":r["city"],"brand":r["brand"]})
    if not r["customer_turns"]:
        c.reminder(); res=c.reminder(); act=(res or {}).get("action",{}).get("action") if res else None
        # gold no_reply = one reminder then ops
        act="no_reply" if c.state=="ops_handoff" else act
    else:
        act=None
        for t in r["customer_turns"]:
            res=c.reply(t)
            if res.get("action"): act=res["action"]["action"]
            if c.action: act=c.action["action"]
        # pending unconfirmed counts as its action only if gold expects confirm flow done; turns include confirm
    gold=r["gold"]["action"]; tot[gold]+=1
    good = act==gold
    # extra checks
    if good and gold=="reattempt" and c.action:
        good = c.action.get("day_offset")==r["gold"]["day_offset"] and c.action.get("slot")==r["gold"]["slot"]
    if good and gold=="address_update" and c.action:
        good = c.action.get("pincode")==r["gold"]["pincode"] and c.action.get("landmark")==r["gold"]["landmark"]
    if good: ok+=1; by[gold]+=1
    else: fails.append((r["conversation_id"],gold,act,r["customer_turns"]))
print(f"accuracy {ok}/{len(rows)} = {ok/len(rows):.1%}")
for k in sorted(tot): print(k, f"{by[k]}/{tot[k]}")
for f in fails[:20]: print("FAIL",f)
