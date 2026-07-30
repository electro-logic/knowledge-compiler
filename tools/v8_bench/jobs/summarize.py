#!/usr/bin/env python3
"""Emits the one-line [kc-phase1] result an unattended job posts to the hub inbox.

Kept as a real file rather than a heredoc inside each job script: heredocs nest
badly (the inner terminator closes the outer one) and, more importantly, this way
the summary logic is testable before it runs unattended overnight.

Usage: python tools/v8_bench/jobs/summarize.py {v8prompt|schema|remaining|embed}
"""
import json
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
ANCHOR = "phi-4@q4_k_m"


def scored():
    out = subprocess.run([str(REPO / ".venv/bin/python"),
                          str(REPO / "tools/v8_bench/score_bench.py"), "--json"],
                         capture_output=True, text=True, cwd=str(REPO)).stdout
    try:
        return [r for r in json.loads(out) if r.get("load_ok")]
    except Exception:
        return []


def anchor_row(rows):
    return next((r for r in rows if r["model"] == ANCHOR and r["mode"] == "json"
                 and r.get("prompt") == "legacy"), None)


def short(m):
    return m.split("/")[-1]


def v8prompt(rows):
    a = anchor_row(rows)
    v8 = [r for r in rows if r.get("prompt") == "v8"]
    if not v8:
        return "v8-prompt arm produced no scored rows"
    parts = []
    for r in sorted(v8, key=lambda x: x["error"]):
        base = next((b for b in rows if b["model"] == r["model"]
                     and b.get("prompt") == "legacy" and b["mode"] == "json"), None)
        delta = ""
        if base:
            rel = (base["e2"] - r["e2"]) / base["e2"] * 100 if base["e2"] else 0.0
            delta = (f" [legacy err={base['error']:.3f} e2rel={base['e2']:.3f}"
                     f" -> relation gap {rel:+.0f}%]")
        parts.append(f"{short(r['model'])} err={r['error']:.3f} e2rel={r['e2']:.3f}{delta}")
    bar = f"; anchor {a['error']:.3f}, bar {a['error'] * 0.8:.3f}" if a else ""
    return " | ".join(parts) + bar


def schema(rows):
    a = anchor_row(rows)
    sc = [r for r in rows if r["mode"] == "schema"]
    if not sc:
        return "schema arm produced no scored rows"
    parts = []
    for r in sorted(sc, key=lambda x: x["error"]):
        empty = sum(1 for c in r["per_chunk"].values() if c["valid"] and c["n_nodes"] == 0)
        parts.append(f"{short(r['model'])} err={r['error']:.3f} e2rel={r['e2']:.3f} "
                     f"empty-batches={empty}")
    bar = f"; anchor {a['error']:.3f}, bar {a['error'] * 0.8:.3f}" if a else ""
    return " | ".join(parts) + bar + " (json_mode had 1 empty batch: reasoning-plus S2)"


def remaining(rows):
    a = anchor_row(rows)
    pre = [r for r in rows if r["mode"] == "json" and r.get("prompt") == "legacy"]
    if not a or len(pre) < 2:
        return "insufficient pre-registered rows to judge the bar"
    best = min((r for r in pre if r is not a), key=lambda r: r["error"])
    cut = (a["error"] - best["error"]) / a["error"] * 100
    verdict = "CLEARS" if cut >= 20 else "MISSES"
    return (f"best={short(best['model'])} err={best['error']:.3f} vs anchor {a['error']:.3f} "
            f"= {cut:+.1f}% -> {verdict} the 20% bar "
            f"({len(pre)} candidates scored on the pre-registered arm)")


def embed(_rows):
    p = REPO / "logs/v8/phase1/embed_bakeoff.json"
    if not p.exists():
        return "no embed_bakeoff.json produced"
    rows = [r for r in json.loads(p.read_text()) if r.get("ok")]
    if not rows:
        return "embedder bake-off produced no successful rows"
    rows.sort(key=lambda r: -r["descriptive_probe"]["recall@1"])
    parts = [f"{r['model'].replace('text-embedding-', '')} "
             f"R@1={r['descriptive_probe']['recall@1']:.3f} "
             f"R@10={r['descriptive_probe']['recall@10']:.3f} "
             f"xpillar@10={r['cross_pillar']['recall@10']:.2f}" for r in rows[:4]]
    return " | ".join(parts) + f"  (winner: {rows[0]['model']})"


ARMS = {"v8prompt": v8prompt, "schema": schema, "remaining": remaining, "embed": embed}

if __name__ == "__main__":
    arm = sys.argv[1] if len(sys.argv) > 1 else ""
    if arm not in ARMS:
        print(f"usage: summarize.py {{{'|'.join(ARMS)}}}", file=sys.stderr)
        sys.exit(2)
    try:
        print(ARMS[arm](scored()))
    except Exception as e:  # never let a summary bug hide that the arm ran
        print(f"{arm} finished but summary failed: {type(e).__name__}: {e}")
