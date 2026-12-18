#!/bin/bash
cd "$(dirname "$0")/../../.."
source .venv/bin/activate; source lmstudio.env; export CACHE_ENABLED=false
H=${H:-/tmp/hybrid-eval}   # needs $H/graphdata: unzip the dataset-v7-compiled release there and build it (see README)
declare -A Q=(
 [analytic_geometry]=dataset_v7/01_formal_sciences/01_mathematics/03_analytic_geometry/_meta/questions.md
 [complex_analysis]=dataset_v7/01_formal_sciences/01_mathematics/04_complex_analysis/_meta/questions.md
 [fpga]=dataset_v7/_meta/questions_fpga.md
 [geometry_and_topology]=dataset_v7/01_formal_sciences/01_mathematics/01_geometry_and_topology/_meta/questions.md
 [linear_algebra]=dataset_v7/01_formal_sciences/01_mathematics/02_linear_algebra/_meta/questions.md
 [mechanics]=dataset_v7/_meta/questions_mechanics.md
 [cross_pillar]=dataset_v7/_meta/questions_playground_cross_pillar.md )
for name in "${!Q[@]}"; do
  for m in rag hybrid; do
    echo "=== $m $name $(date +%T)"
    python tools/hybrid_rag_graph.py --mode $m --graph-db $H/graphdata/knowledge_compiler.db --index $H/qdrant_rag \
      --questions "${Q[$name]}" --output $H/out/$m/$name.json 2>&1 | grep -E 'ERROR|Wrote'
  done
  echo "=== graph $name $(date +%T)"
  mkdir -p $H/out/graph
  python main.py --path ./dataset_v7 --db $H/graphdata --keep-graph --batch "${Q[$name]}" --report-json $H/out/graph/$name.json > $H/out/graph/$name.log 2>&1; echo "graph exit $?"
done
echo ALL DONE $(date +%T)
