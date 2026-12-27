#!/usr/bin/env python3
"""Regenerate claims manifest + ablation + worst-slice docs from data.
CI runs this and fails if committed docs drift from recomputed numbers."""
import json, os, sys
from app import Conv
import redteam

rows = redteam.load_rows()
abl = redteam.ablation_report(rows, Conv)
worst = redteam.worst_slice_gates(rows, Conv)
manifest = redteam.claims_manifest(rows, Conv, test_count=redteam.count_tests())

os.makedirs("docs", exist_ok=True)
with open("docs/claims_manifest.json", "w", encoding="utf-8") as f:
    json.dump(manifest, f, indent=2, ensure_ascii=False)

lines = ["# Claims manifest — every number, labelled", "",
         manifest["generated_from"], "", f"Rule: {manifest['rule']}", "",
         "| ID | Claim | Label | n | Evidence | Verify | NOT claimed |",
         "|---|---|---|---|---|---|---|"]
for c in manifest["claims"]:
    lines.append(f"| {c['id']} | {c['claim']} | **{c['label']}** | "
                 f"{c['n'] if c['n'] is not None else '—'} | {c['evidence']} | "
                 f"`{c['verify']}` | {c['not_claimed']} |")
lines += ["", "Labels: proven = test/live-sandbox checked · templated = "
          "true on templated sample only · assumption = modelled input · "
          "unproven = explicitly not claimed."]
open("docs/CLAIMS_MANIFEST.md", "w", encoding="utf-8").write("\n".join(lines) + "\n")

b = abl["baselines"]
lines = ["# Ablation — agent vs dumb baselines (same 300 gold)", "",
         f"Agent: **{abl['agent']['ok']}/{abl['n']} "
         f"({abl['agent']['accuracy']:.1%})**, Wilson 95% CI "
         f"{abl['agent']['wilson_95ci']}, false writes "
         f"**{abl['agent']['false_writes']}**.", "",
         "| Baseline | Accuracy | False writes | Note |",
         "|---|---|---|---|",
         f"| Majority class ({b['majority_class']['action']}) | "
         f"{b['majority_class']['accuracy']:.1%} | — | {b['majority_class']['note']} |",
         f"| Dumb buttons (tomorrow morning) | "
         f"{b['dumb_buttons_tomorrow_morning']['accuracy_exact']:.1%} exact slot / "
         f"{b['dumb_buttons_tomorrow_morning']['accuracy_action_only']:.1%} action-only | "
         f"{b['dumb_buttons_tomorrow_morning']['false_writes']} | "
         f"{b['dumb_buttons_tomorrow_morning']['note']} |",
         f"| Keyword, no confirmation gate | "
         f"{b['keyword_no_confirmation']['accuracy']:.1%} | "
         f"{b['keyword_no_confirmation']['false_writes']} | "
         f"{b['keyword_no_confirmation']['note']} |",
         f"| Ops-only (do nothing) | 0.0% | 0 | {b['ops_only_do_nothing']['note']} |",
         "",
         f"Delta vs best baseline: **+{abl['delta_vs_best_baseline_pp']}pp**.",
         "", f"Honest label: {abl['honest_label']}."]
open("docs/ABLATION.md", "w", encoding="utf-8").write("\n".join(lines) + "\n")

lines = ["# Worst-slice gates — average hides failure, slices don't", "",
         f"Gate applies to slices with n>={worst['min_n_for_gate']}; "
         "smaller slices listed, not hidden.", "", "## Gates"]
for g in worst["gates"]:
    lines.append(f"- {'PASS' if g['pass'] else 'FAIL'} `{g['gate']}` — {g['detail']}")
lines += ["", "## Slices, worst CI-lower first", "",
          "| Kind | Slice | n | Accuracy | Wilson 95% CI | False writes | Gated |",
          "|---|---|---|---|---|---|---|"]
for s in worst["slices_worst_first"]:
    lines.append(f"| {s['kind']} | {s['slice']} | {s['n']} | "
                 f"{s['accuracy']:.1%} | {s['wilson_95ci'][0]}–{s['wilson_95ci'][1]} | "
                 f"{s['false_writes']} | {'yes' if s['gated'] else 'no (small n)'} |")
lines += ["", f"Honest label: {worst['honest_label']}."]
open("docs/WORST_SLICE_GATES.md", "w", encoding="utf-8").write("\n".join(lines) + "\n")

print(f"claims={len(manifest['claims'])} agent={abl['agent']['ok']}/{abl['n']} "
      f"delta=+{abl['delta_vs_best_baseline_pp']}pp "
      f"gates={[g['pass'] for g in worst['gates']]}")
if not all(g["pass"] for g in worst["gates"]):
    sys.exit(1)
