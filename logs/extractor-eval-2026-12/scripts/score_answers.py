"""Score KC batch reports against the folder's test_matrix.json.

Per question: numeric pass (KC's own scorer), must_contain / must_not_contain
hits, and whether the expected atomic nodes were reached (entry nodes or any
traversed edge endpoint). Usage: score_eval.py MATRIX label=report.json ...
"""
import glob
import json
import re
import sys
from pathlib import Path

import yaml

# Atomic node ids (01.01.01.0301) appear in the graph under their names
# (concept_right_triangle), so compare normalised names.
_norm = lambda x: re.sub(r"[^a-z0-9]", "", x.lower().replace("concept_", "").replace("pattern_", ""))
_folder = Path(sys.argv[1]).parent.parent
ID2NAMES = {}
for f in glob.glob(str(_folder / "01.*.md")):
    fm = yaml.safe_load(open(f).read().split("---")[1])
    ID2NAMES[fm["node_id"]] = {_norm(n) for n in [fm["name"]] + fm.get("aliases", [])}

matrix = {q["id"]: q for q in json.load(open(sys.argv[1]))["questions"]}
runs = [a.split("=", 1) for a in sys.argv[2:]]
rows = {}
tot = {}
for label, path in runs:
    t = tot.setdefault(label, {"num": [0, 0], "kw": [0, 0], "node": [0, 0], "time": 0.0})
    for r in json.load(open(path))["questions"]:
        m = matrix.get(r["id"], {})
        ans = (r.get("answer_text") or "").lower()
        cells = []
        if r.get("expected_value") is not None:
            ok = bool(r.get("passes_numeric_check"))
            t["num"][0] += ok; t["num"][1] += 1
            cells.append(f"num {'PASS' if ok else 'FAIL'}({r.get('extracted_value')})")
        need = m.get("must_contain", [])
        bad = m.get("must_not_contain", [])
        if need or bad:
            hit = sum(1 for s in need if s.lower() in ans)
            neg = sum(1 for s in bad if s.lower() in ans)
            t["kw"][0] += hit - neg; t["kw"][1] += len(need)
            cells.append(f"kw {hit}/{len(need)}" + (f" -{neg}" if neg else ""))
        exp = m.get("expected_nodes", [])
        if exp:
            seen = set(r.get("entry_nodes") or [])
            for e in r.get("trace_edges") or []:
                seen.update((e["source"], e["target"]))
            seen = {_norm(x) for x in seen} | seen
            got = sum(1 for n in exp if n in seen or ID2NAMES.get(n, set()) & seen)
            t["node"][0] += got; t["node"][1] += len(exp)
            cells.append(f"nodes {got}/{len(exp)}")
        t["time"] += r.get("compute_time_seconds") or 0
        rows.setdefault(r["id"], {})[label] = ", ".join(cells)

labels = [l for l, _ in runs]
print("| question | " + " | ".join(labels) + " |")
print("|---" * (len(labels) + 1) + "|")
for qid, cells in rows.items():
    print(f"| {qid} | " + " | ".join(cells.get(l, "-") for l in labels) + " |")
print("| **total** | " + " | ".join(
    f"num {t['num'][0]}/{t['num'][1]}, kw {t['kw'][0]}/{t['kw'][1]}, nodes {t['node'][0]}/{t['node'][1]}, {t['time']:.0f}s"
    for t in (tot[l] for l in labels)) + " |")
