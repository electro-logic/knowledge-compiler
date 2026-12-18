"""Compare each run's glossary relations with the relations hand-written in the atomic files.

Usage: score_vs_atomics.py label=path/to/glossary.md.kir.json ...
Counts unique relations, those between two atomic topics, exact matches
(same ordered pair and type), same ordered pair, reversed-only, and how many
of the reference pairs (either direction) the run recovered.
"""
import glob
import json
import re
import sys
from pathlib import Path

import yaml

REPO = Path(__file__).resolve().parents[3]
FOLDER = REPO / "dataset_v7/01_formal_sciences/01_mathematics/01_geometry_and_topology"

gold, names = {}, {}
for f in sorted(glob.glob(str(FOLDER / "01.*.md"))):
    fm = yaml.safe_load(open(f).read().split("---")[1])
    names[fm["node_id"]] = [fm["name"]] + fm.get("aliases", [])
    for r in fm.get("relations", []):
        gold[(fm["node_id"], r["target_node_id"])] = r["relation"]
norm = lambda s: re.sub(r"[^a-z0-9]", "", s.lower().replace("concept_", "").replace("pattern_", ""))
key = {norm(n): nid for nid, ns in names.items() for n in ns}

print(f"| run | unique | between atomics | same pair+type | same pair | reversed only | pairs recovered (of {len(gold)}) |")
print("|---|---|---|---|---|---|---|")
for arg in sys.argv[1:]:
    label, path = arg.split("=", 1)
    d = json.load(open(path))
    b = d.get("batch", d)
    nm = {c["id"]: c["name"] for c in b["concepts"]}
    m = lambda i: key.get(norm(nm.get(i, i))) or key.get(norm(i))
    uniq = {(r["source"], r["target"], r["relation"]) for r in b["relations"]}
    both = [(m(s), m(t), r) for s, t, r in uniq if m(s) and m(t) and m(s) != m(t)]
    exact = sum(gold.get((s, t)) == r for s, t, r in both)
    pair = sum((s, t) in gold for s, t, r in both)
    rev = sum((t, s) in gold and (s, t) not in gold for s, t, r in both)
    found = {(s, t) for s, t, _ in both} | {(t, s) for s, t, _ in both}
    print(f"| {label} | {len(uniq)} | {len(both)} | {exact} | {pair} | {rev} | {sum(k in found for k in gold)} |")
