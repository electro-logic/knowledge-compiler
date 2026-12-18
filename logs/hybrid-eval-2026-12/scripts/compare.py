"""Score the three modes: python logs/hybrid-eval-2026-12/scripts/compare.py"""
import json, glob, os, sys
H = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
modes = ["graph", "rag", "hybrid"]
folders = sorted({os.path.basename(p)[:-5] for p in glob.glob(f"{H}/*/*.json")})
tot = {m: {"n": 0, "num": [0, 0], "kw": [0, 0], "err": 0, "empty": 0, "t": 0.0} for m in modes}
print(f"{'folder':24}" + "".join(f"{m:>22}" for m in modes))
for f in folders:
    row = f"{f:24}"
    for m in modes:
        p = f"{H}/{m}/{f}.json"
        if not os.path.exists(p):
            row += f"{'-':>22}"; continue
        qs = json.load(open(p))["questions"]
        T = tot[m]; num = [0, 0]; kw = [0, 0]
        for q in qs:
            T["n"] += 1; T["t"] += q.get("compute_time_seconds") or 0
            if q.get("errors"): T["err"] += 1
            if not (q.get("answer_text") or "").strip(): T["empty"] += 1
            sm = q.get("scoring_method") or "none"
            if sm == "none": continue
            k = kw if "keyword" in sm else num
            k[1] += 1; k[0] += 1 if q.get("passes_numeric_check") else 0
        for i in range(2): T["num"][i] += num[i]; T["kw"][i] += kw[i]
        row += f"{f'num {num[0]}/{num[1]} kw {kw[0]}/{kw[1]} n{len(qs)}':>22}"
    print(row)
print()
for m in modes:
    T = tot[m]
    print(f"{m:7} questions {T['n']:3}  numeric {T['num'][0]}/{T['num'][1]}  keyword {T['kw'][0]}/{T['kw'][1]}"
          f"  errors {T['err']}  empty {T['empty']}  avg {T['t']/max(T['n'],1):.1f}s")
