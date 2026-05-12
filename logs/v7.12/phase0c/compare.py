"""Compare phase0c/forward.json vs phase0c/both.json.

Emits a per-query table:
  query_id | numeric (fwd→both) | edges_used (fwd→both) | trace_overlap |

Aggregates:
  - Total numeric pass rate per direction
  - Total edges/query per direction
  - Per-query whether forward ever WINS on any metric
"""
import json
import sys


def load(path):
    with open(path) as f:
        return {q["id"]: q for q in json.load(f)["questions"]}


def main():
    fwd = load("logs/v7.12/phase0c/forward.json")
    both = load("logs/v7.12/phase0c/both.json")
    ids = sorted(set(fwd) | set(both))

    print(f"{'query_id':<14} {'fwd_num':>8} {'both_num':>8} {'fwd_edges':>10} {'both_edges':>10}  fwd_wins")
    print("-" * 80)

    fwd_pass = both_pass = numeric_total = 0
    fwd_edges_total = both_edges_total = 0
    fwd_ever_wins = 0
    detail = []
    for qid in ids:
        f = fwd.get(qid, {})
        b = both.get(qid, {})
        fn = f.get("passes_numeric_check")
        bn = b.get("passes_numeric_check")
        fe = f.get("edges_used_count", 0)
        be = b.get("edges_used_count", 0)
        if fn is not None or bn is not None:
            numeric_total += 1
            if fn:
                fwd_pass += 1
            if bn:
                both_pass += 1
        fwd_edges_total += fe
        both_edges_total += be
        # forward "wins" if: passes numeric where both fails, OR uses fewer edges while both also passes
        wins = ""
        if fn and not bn:
            wins = "FORWARD_BEATS_BOTH_NUMERIC"
            fwd_ever_wins += 1
        elif fe < be and (bn is None or bn == fn):
            # forward narrower with no correctness loss
            wins = f"narrower(-{be-fe})"
            if fe < be:
                fwd_ever_wins += 1
        elif bn and not fn:
            wins = "BOTH_BEATS_FWD_NUMERIC"
        detail.append({
            "query_id": qid, "fwd_numeric": fn, "both_numeric": bn,
            "fwd_edges": fe, "both_edges": be, "verdict": wins,
        })
        print(f"{qid:<14} {str(fn):>8} {str(bn):>8} {fe:>10} {be:>10}  {wins}")

    n = len(ids)
    print("-" * 80)
    print(f"Numeric pass:   fwd {fwd_pass}/{numeric_total}   both {both_pass}/{numeric_total}")
    print(f"Edges/query:    fwd {fwd_edges_total / n:.1f}   both {both_edges_total / n:.1f}")
    print(f"Forward 'ever wins' on some metric: {fwd_ever_wins} / {n} queries")

    out = {
        "n_queries": n,
        "numeric_pass": {"forward": fwd_pass, "both": both_pass, "denom": numeric_total},
        "edges_per_query": {
            "forward": round(fwd_edges_total / n, 1),
            "both": round(both_edges_total / n, 1),
        },
        "forward_ever_wins_count": fwd_ever_wins,
        "detail": detail,
    }
    with open("logs/v7.12/phase0c/compare.json", "w") as fp:
        json.dump(out, fp, indent=2)


if __name__ == "__main__":
    main()
