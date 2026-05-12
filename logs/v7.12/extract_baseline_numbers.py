"""Extract pass/fail + edge metrics from logs/v7.12/eval/*.json.

Compares against logs/v7.11/eval/*.json. Emits a compact summary suitable
for filling in BASELINE.md.template.
"""
import json
import glob
from collections import defaultdict


def stats(folder_path):
    out = {
        "n_total": 0,
        "n_numeric_total": 0,
        "n_numeric_pass": 0,
        "n_keyword_total": 0,
        "n_keyword_pass": 0,
        "edges_sum": 0,
        "unit_match_count": defaultdict(int),
        "questions": {},
    }
    d = json.load(open(folder_path))
    for q in d["questions"]:
        out["n_total"] += 1
        out["edges_sum"] += q.get("edges_used_count", 0)
        scoring = q.get("scoring_method", "")
        passes = q.get("passes_numeric_check")
        if q.get("is_numeric"):
            out["n_numeric_total"] += 1
            if passes:
                out["n_numeric_pass"] += 1
            um = q.get("unit_match")
            if um:
                out["unit_match_count"][um] += 1
        if scoring == "keyword":
            out["n_keyword_total"] += 1
            if passes:
                out["n_keyword_pass"] += 1
        out["questions"][q["id"]] = {
            "passes": passes,
            "scoring": scoring,
            "edges": q.get("edges_used_count", 0),
            "is_numeric": q.get("is_numeric"),
        }
    out["edges_avg"] = round(out["edges_sum"] / out["n_total"], 1) if out["n_total"] else 0
    return out


def main():
    v711 = {}
    v712 = {}
    for f in sorted(glob.glob("logs/v7.11/eval/*.json")):
        name = f.split("/")[-1].replace(".json", "")
        v711[name] = stats(f)
    for f in sorted(glob.glob("logs/v7.12/eval/*.json")):
        name = f.split("/")[-1].replace(".json", "")
        v712[name] = stats(f)

    print("=" * 75)
    print(f"{'folder':<24} {'num v7.11→v7.12':>20} {'kw v7.11→v7.12':>16} {'edges v7.11→v7.12':>20}")
    print("-" * 75)
    total_n11 = total_n12 = 0
    total_d11 = total_d12 = 0
    total_kw11 = total_kw12 = 0
    total_kwd11 = total_kwd12 = 0
    total_e11 = total_e12 = 0
    total_q11 = total_q12 = 0
    for folder in sorted(v712):
        s11 = v711.get(folder, {})
        s12 = v712[folder]
        num11 = f"{s11.get('n_numeric_pass',0)}/{s11.get('n_numeric_total',0)}"
        num12 = f"{s12['n_numeric_pass']}/{s12['n_numeric_total']}"
        kw11 = f"{s11.get('n_keyword_pass',0)}/{s11.get('n_keyword_total',0)}"
        kw12 = f"{s12['n_keyword_pass']}/{s12['n_keyword_total']}"
        e11 = s11.get("edges_avg", 0)
        e12 = s12["edges_avg"]
        print(f"{folder:<24} {f'{num11} → {num12}':>20} {f'{kw11} → {kw12}':>16} {f'{e11} → {e12}':>20}")
        total_n11 += s11.get("n_numeric_pass", 0)
        total_n12 += s12["n_numeric_pass"]
        total_d11 += s11.get("n_numeric_total", 0)
        total_d12 += s12["n_numeric_total"]
        total_kw11 += s11.get("n_keyword_pass", 0)
        total_kw12 += s12["n_keyword_pass"]
        total_kwd11 += s11.get("n_keyword_total", 0)
        total_kwd12 += s12["n_keyword_total"]
        total_e11 += s11.get("edges_sum", 0)
        total_e12 += s12["edges_sum"]
        total_q11 += s11.get("n_total", 0)
        total_q12 += s12["n_total"]
    print("-" * 75)
    print(f"{'TOTAL':<24} {f'{total_n11}/{total_d11} → {total_n12}/{total_d12}':>20} "
          f"{f'{total_kw11}/{total_kwd11} → {total_kw12}/{total_kwd12}':>16}")

    # Pass/fail transitions
    print("\n=== Pass/fail transitions (numeric + keyword) ===")
    transitions = []
    for folder in sorted(v712):
        s11 = v711.get(folder, {})
        s12 = v712[folder]
        for qid, q12 in s12["questions"].items():
            q11 = s11.get("questions", {}).get(qid)
            if not q11:
                continue
            if q12["passes"] != q11["passes"] and q12["passes"] is not None and q11["passes"] is not None:
                transitions.append((folder, qid, q11["passes"], q12["passes"]))
    if not transitions:
        print("None.")
    else:
        for t in transitions:
            print(f"  {t[0]}::{t[1]}  v7.11={t[2]}  v7.12={t[3]}")

    # Unit match summary
    print("\n=== Unit match distribution ===")
    um_total_11 = defaultdict(int)
    um_total_12 = defaultdict(int)
    for folder in sorted(v712):
        s11 = v711.get(folder, {})
        s12 = v712[folder]
        for k, v in s11.get("unit_match_count", {}).items():
            um_total_11[k] += v
        for k, v in s12["unit_match_count"].items():
            um_total_12[k] += v
    for k in ("match", "mismatch", "extracted_missing", "expected_missing"):
        print(f"  {k:<22} v7.11={um_total_11.get(k,0)}  v7.12={um_total_12.get(k,0)}")


if __name__ == "__main__":
    main()
