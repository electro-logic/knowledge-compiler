#!/bin/bash
# Picks the Phase-2 embedder on measured retrieval, then it gets FROZEN.
source "$(dirname "$0")/_common.sh"
timeout 5400 "$PY" tools/v8_bench/embed_bakeoff.py \
  --models "text-embedding-mxbai-embed-large-v1,text-embedding-bge-m3,qwen3-embedding-0.6b,qwen3-embedding-8b,text-embedding-nomic-embed-text-v1.5" \
  >> logs/v8/phase1/embed.log 2>&1
SUMMARY=$("$PY" - <<'PY'
import json,pathlib
p=pathlib.Path("logs/v8/phase1/embed_bakeoff.json")
if not p.exists(): print("no results file"); raise SystemExit
rows=[r for r in json.loads(p.read_text()) if r.get("ok")]
rows.sort(key=lambda r:-r["descriptive_probe"]["recall@1"])
print(" | ".join(f"{r['model'].replace('text-embedding-','')} R@1={r['descriptive_probe']['recall@1']:.3f} "
                 f"R@10={r['descriptive_probe']['recall@10']:.3f}" for r in rows[:3]))
PY
)
echo "[kc-phase1] embedder bake-off done: $SUMMARY"
mark_done embed.DONE
