#!/bin/bash
# Kill-bar completeness: the 4 candidates the curtailed sweep never reached.
# Legacy prompt + json_mode, i.e. the pre-registered arm. Load failures are a
# real result on this box and are recorded, not retried.
source "$(dirname "$0")/_common.sh"
timeout 7200 "$PY" tools/v8_bench/run_bench.py --ctx 8192 \
  --models "gpt-oss-20b,gemma-4-12b-it,qwen/qwen3.6-27b,gemma-4-26b-a4b-it" \
  >> logs/v8/phase1/remaining.log 2>&1
FAILED=$(grep -c "LOAD FAILED" logs/v8/phase1/remaining.log 2>/dev/null || echo 0)
echo "[kc-phase1] remaining models done: $("$PY" tools/v8_bench/jobs/summarize.py remaining); load failures=$FAILED"
mark_done remaining.DONE
