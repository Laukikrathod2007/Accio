#!/usr/bin/env python3
"""Standalone ledger verifier - no server, no trust in the agent.

Usage:
  curl localhost:8000/api/ledger > ledger.json
  python3 verify_ledger.py ledger.json [--expect-head <hash>]

Accepts either a bare list of receipts or {"receipts": [...]} /
{"ledger": [...]}. Exit 0 = chain intact, 1 = tampered/broken,
2 = usage/parse error. Truncation is only detectable against a head
hash recorded elsewhere (--expect-head) - say so, don't pretend.
"""
import json, sys
from redteam import verify_ledger


def main(argv):
    args = [a for a in argv[1:] if not a.startswith("--")]
    expect = None
    if "--expect-head" in argv:
        i = argv.index("--expect-head")
        if i + 1 >= len(argv):
            print("usage: verify_ledger.py <file> [--expect-head <hash>]")
            return 2
        expect = argv[i + 1]
    if len(args) != 1:
        print("usage: verify_ledger.py <file> [--expect-head <hash>]")
        return 2
    try:
        with open(args[0], encoding="utf-8") as f:
            data = json.load(f)
    except Exception as e:
        print(f"parse error: {e}")
        return 2
    receipts = data if isinstance(data, list) else (
        data.get("receipts") or data.get("ledger") or [])
    result = verify_ledger(receipts)
    if result["ok"] and expect and result["head_hash"] != expect:
        result = {"ok": False, "reason": "head_hash_mismatch_truncated_or_extended",
                  "head_hash": result["head_hash"], "expected": expect}
    print(json.dumps(result, indent=2))
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv))
