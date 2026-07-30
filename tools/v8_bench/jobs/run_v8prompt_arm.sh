#!/bin/bash
# Diagnostic arm: does the relation-focused v8 prompt fix the relation collapse?
# Same two models, same chunks, only the prompt differs.
source "$(dirname "$0")/_common.sh"
timeout 3600 "$PY" tools/v8_bench/run_bench.py --ctx 8192 \
  --prompts domain_prompts_v8.json \
  --models "phi-4@q4_k_m,microsoft/phi-4-reasoning-plus" \
  >> logs/v8/phase1/v8prompt.log 2>&1
"$PY" tools/v8_bench/score_bench.py >> logs/v8/phase1/v8prompt.log 2>&1
SUMMARY=$("$PY" - <<'PY'
import json,subprocess,sys
out=subprocess.run([".venv/bin/python","tools/v8_bench/score_bench.py","--json"],
                   capture_output=True,text=True).stdout
rows=[r for r in json.loads(out) if r.get("load_ok")]
v8=[r for r in rows if r.get("mode")=="json" and "v8prompt" in str(r.get("model",""))+str(r)]
parts=[f"{r['model'].split('/')[-1]} err={r['error']:.3f} e2rel={r['e2']:.3f}" for r in rows]
print(" | ".join(parts) if parts else "no scored rows")
PY
)
echo "[kc-phase1] v8prompt arm done: $SUMMARY"
mark_done v8prompt.DONE
