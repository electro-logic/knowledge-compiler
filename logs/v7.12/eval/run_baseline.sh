#!/bin/bash
# v7.12 Phase 3 re-baseline. Mirrors the v7.11 sequence with the same folders
# and question files, against the v7.12 reasoner (Outcome C: direction="both"
# universally; no intent classification).
set -e

DATASET="./dataset_v7"
OUT="logs/v7.12/eval"
LOG="$OUT/eval.log"

mkdir -p "$OUT"
: > "$LOG"

run_folder() {
  local name="$1"
  local qfile="$2"
  echo "=== EVAL $name start: $(date --iso-8601=seconds) ===" | tee -a "$LOG"
  python3 main.py \
    --path "$DATASET" \
    --keep-graph \
    --batch "$qfile" \
    --report-json "$OUT/$name.json" 2>&1 | tee -a "$LOG"
  echo "=== EVAL $name end: $(date --iso-8601=seconds) ===" | tee -a "$LOG"
}

run_folder analytic_geometry     "dataset_v7/01_formal_sciences/01_mathematics/03_analytic_geometry/_meta/questions.md"
run_folder complex_analysis      "dataset_v7/01_formal_sciences/01_mathematics/04_complex_analysis/_meta/questions.md"
run_folder fpga                  "dataset_v7/_meta/questions_fpga.md"
run_folder geometry_and_topology "dataset_v7/01_formal_sciences/01_mathematics/01_geometry_and_topology/_meta/questions.md"
run_folder linear_algebra        "dataset_v7/01_formal_sciences/01_mathematics/02_linear_algebra/_meta/questions.md"
run_folder mechanics             "dataset_v7/_meta/questions_mechanics.md"

echo "=== ALL EVALS DONE: $(date --iso-8601=seconds) ==="
