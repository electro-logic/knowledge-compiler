#!/bin/bash
# Kill-bar completeness: the 4 candidates the curtailed sweep never reached.
# Legacy prompt + json_mode, i.e. the pre-registered arm. Load failures are a
# real result on this box and are recorded, not retried.
source "$(dirname "$0")/_common.sh"
timeout 7200 "$PY" tools/v8_bench/run_bench.py --ctx 8192 \
  --models "gpt-oss-20b,gemma-4-12b-it,qwen/qwen3.6-27b,gemma-4-26b-a4b-it" \
  >> logs/v8/phase1/remaining.log 2>&1
BEST=$("$PY" - <<'PY'
import json,subprocess
out=subprocess.run([".venv/bin/python","tools/v8_bench/score_bench.py","--json"],
                   capture_output=True,text=True).stdout
rows=sorted([r for r in json.loads(out) if r.get("load_ok")],key=lambda r:r["error"])
anchor=next((r for r in rows if r["model"]=="phi-4@q4_k_m" and r["mode"]=="json"),None)
if rows and anchor:
    b=rows[0]; cut=(anchor["error"]-b["error"])/anchor["error"]*100
    print(f"best={b['model'].split('/')[-1]} err={b['error']:.3f} vs anchor {anchor['error']:.3f} = {cut:+.1f}% "
          f"({'CLEARS' if cut>=20 else 'MISSES'} the 20% bar)")
else: print("scoring produced no rows")
PY
)
FAILED=$(grep -c "LOAD FAILED" logs/v8/phase1/remaining.log 2>/dev/null || echo 0)
echo "[kc-phase1] remaining models done: $BEST; load failures=$FAILED"
mark_done remaining.DONE
