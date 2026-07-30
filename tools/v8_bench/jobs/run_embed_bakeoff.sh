#!/bin/bash
# Picks the Phase-2 embedder on measured retrieval, then it gets FROZEN.
source "$(dirname "$0")/_common.sh"
timeout 5400 "$PY" tools/v8_bench/embed_bakeoff.py \
  --models "text-embedding-mxbai-embed-large-v1,text-embedding-bge-m3,qwen3-embedding-0.6b,qwen3-embedding-8b,text-embedding-nomic-embed-text-v1.5" \
  >> logs/v8/phase1/embed.log 2>&1
echo "[kc-phase1] embedder bake-off done: $("$PY" tools/v8_bench/jobs/summarize.py embed)"
mark_done embed.DONE
