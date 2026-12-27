#!/usr/bin/env python3
"""Generate docs/EVAL_SEED_REPORT.md + .json deterministically (seeded)."""
import json, os
from app import Conv
from fde import eval_seed_report

BASE = os.path.dirname(os.path.abspath(__file__))
rows = [json.loads(l) for l in open(os.path.join(BASE, "data", "sample_conversations.jsonl"), encoding="utf-8")]
rep = eval_seed_report(rows, Conv)
os.makedirs(os.path.join(BASE, "docs"), exist_ok=True)
with open(os.path.join(BASE, "docs", "eval_seed_report.json"), "w", encoding="utf-8") as f:
    json.dump(rep, f, indent=2, ensure_ascii=False)

s, full = rep["seed_set"], rep["full_set"]
lines = [
    "# Eval seed report — Dellivery NDR Rescue",
    "",
    f"Seed `{rep['seed']}`, {rep['per_stratum']} rows per language×reason stratum,",
    f"seed set {s['n']} conversations, full set {full['n']}. Same seed => same set;",
    "a changed result means changed code, not changed sampling.",
    "",
    "## Gates",
    f"- Seed set exact match: **{s['exact_match']}/{s['n']}** (must be exact to promote)",
    f"- Full set exact match: **{full['exact_match']}/{full['n']}** ({full['accuracy']:.1%})",
    f"- Would-be writes (shadow): {full['would_be_writes']}; false writes: **{full['false_writes']}** (hard gate = 0, pass={full['false_write_gate_pass']})",
    f"- Ops handoffs in replay: {full['ops_handoff']}; sent={full['sent']}, written={full['written']} (shadow sends/writes nothing)",
    "",
    "## Honest label",
    full["honest_label"] + ". Sample turns are templated; this is coverage of",
    "known shapes. Production accuracy needs paraphrase/holdout sets written by",
    "someone who did not write the rules, then shadow-mode comparison vs desk.",
    "",
    "## Strata (language|reason: rows)",
] + [f"- {k}: {v}" for k, v in rep["strata"].items()] + [
    "", "## Seed set ids", ", ".join(rep["seed_set_ids"]),
    "", "## Failures (sample)",
] + ([f"- {f['id']} gold={f['gold']} proposed={f['proposed']} ({f['language']}/{f['reason_code']})"
      for f in full["failures_sample"]] or ["- none on full set"])
with open(os.path.join(BASE, "docs", "EVAL_SEED_REPORT.md"), "w", encoding="utf-8") as f:
    f.write("\n".join(lines) + "\n")
print(f"seed {s['exact_match']}/{s['n']} full {full['exact_match']}/{full['n']} "
      f"false_writes={full['false_writes']} -> docs/EVAL_SEED_REPORT.md")
