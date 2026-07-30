#!/bin/bash
# Diagnostic arm: is the empty-{} response a property of the permissive json_mode
# contract rather than the model? Strict json_schema forces the four arrays.
source "$(dirname "$0")/_common.sh"
timeout 3600 "$PY" tools/v8_bench/run_bench.py --ctx 8192 --mode schema \
  --models "phi-4@q4_k_m,microsoft/phi-4-reasoning-plus" \
  >> logs/v8/phase1/schema.log 2>&1
echo "[kc-phase1] schema arm done: $("$PY" tools/v8_bench/jobs/summarize.py schema)"
mark_done schema.DONE
