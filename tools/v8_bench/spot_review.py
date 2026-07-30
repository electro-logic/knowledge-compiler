#!/usr/bin/env python3
"""Dumps a model's extraction beside its source chunk for manual review.

METHOD.md commits the winner to a manual spot-review, because the automatic
score measures hallucination narrowly (pre-registered traps + dangling edges)
and cannot catch a fluent, plausible, wrong claim. This renders every node and
relation next to the text it came from so a reader can judge.

Usage: python tools/v8_bench/spot_review.py <run.json> [--chunk S4_a10_clock_networks]
"""
import argparse
import json
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
SAMPLE = REPO / "logs/v8/phase1/sample"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("run")
    ap.add_argument("--chunk", default=None)
    args = ap.parse_args()

    run = json.loads(Path(args.run).read_text())
    print(f"# Spot review — {run['model']} (mode={run.get('mode')}, ctx={run.get('ctx')})\n")

    for cid, rec in run["chunks"].items():
        if args.chunk and cid != args.chunk:
            continue
        src = (SAMPLE / f"{cid}.txt")
        print(f"\n{'='*78}\n## {cid}   {rec['call_s']}s   valid={rec['valid']}"
              f"{'  (repaired)' if rec.get('repair_used') else ''}\n{'='*78}")
        if src.exists():
            print("\n### SOURCE\n")
            print(src.read_text(encoding="utf-8"))
        b = rec.get("batch")
        if not b:
            print(f"\n### NO VALID BATCH — {rec.get('error')}\n")
            continue
        print("\n### EXTRACTED NODES\n")
        for kind in ("concepts", "patterns", "failures"):
            for n in b.get(kind) or []:
                extra = n.get("description") or n.get("problem") or n.get("symptom") or ""
                print(f"- [{kind[:4]}] `{n.get('id')}`  **{n.get('name')}**"
                      f"{'  — ' + str(extra)[:160] if extra else ''}")
        print("\n### EXTRACTED RELATIONS\n")
        for r in b.get("relations") or []:
            print(f"- `{r.get('source')}` --{r.get('relation')}--> `{r.get('target')}`"
                  f"  (conf {r.get('confidence')}, scope {r.get('context_scope')})")
            if r.get("reasoning"):
                print(f"    - reasoning: {str(r['reasoning'])[:220]}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
