#!/bin/bash
# v7.13 baseline RAG ablation. Mirrors logs/v7.12/eval/run_baseline.sh's
# folder order for consistency. Single value of k=10, same atomic corpus,
# same embedding + synthesis models. The only ablated variable is what
# the synthesis model sees in its context: graph-mode evidence matrix in
# v7.12, raw concatenated atomic file bodies here.
set -e
export CACHE_ENABLED=false

OUT="logs/v7.13_validation/rag"
LOG="$OUT/run.log"

mkdir -p "$OUT"
: > "$LOG"

run_folder() {
  local name="$1"
  local qfile="$2"
  echo "=== RAG $name start: $(date --iso-8601=seconds) ===" | tee -a "$LOG"
  python3 tools/baseline_rag_ablation.py \
    --questions "$qfile" \
    --output "$OUT/$name.json" 2>&1 | tee -a "$LOG"
  echo "=== RAG $name end: $(date --iso-8601=seconds) ===" | tee -a "$LOG"
}

run_folder analytic_geometry     "dataset_v7/01_formal_sciences/01_mathematics/03_analytic_geometry/_meta/questions.md"
run_folder complex_analysis      "dataset_v7/01_formal_sciences/01_mathematics/04_complex_analysis/_meta/questions.md"
run_folder fpga                  "dataset_v7/_meta/questions_fpga.md"
run_folder geometry_and_topology "dataset_v7/01_formal_sciences/01_mathematics/01_geometry_and_topology/_meta/questions.md"
run_folder linear_algebra        "dataset_v7/01_formal_sciences/01_mathematics/02_linear_algebra/_meta/questions.md"
run_folder mechanics             "dataset_v7/_meta/questions_mechanics.md"

echo "=== ALL RAG RUNS DONE: $(date --iso-8601=seconds) ===" | tee -a "$LOG"
