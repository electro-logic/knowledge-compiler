#!/bin/bash
# Diagnostic arm: does the relation-focused v8 prompt fix the relation collapse?
# Same two models, same chunks, only the prompt differs.
source "$(dirname "$0")/_common.sh"
timeout 3600 "$PY" tools/v8_bench/run_bench.py --ctx 8192 \
  --prompts domain_prompts_v8.json \
  --models "phi-4@q4_k_m,microsoft/phi-4-reasoning-plus" \
  >> logs/v8/phase1/v8prompt.log 2>&1
echo "[kc-phase1] v8prompt arm done: $("$PY" tools/v8_bench/jobs/summarize.py v8prompt)"
mark_done v8prompt.DONE
