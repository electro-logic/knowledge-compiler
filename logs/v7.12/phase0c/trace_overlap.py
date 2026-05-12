"""Per-query overlap of trace edge sets between forward and both."""
import json


def main():
    fwd = {q["id"]: q for q in json.load(open("logs/v7.12/phase0c/forward.json"))["questions"]}
    both = {q["id"]: q for q in json.load(open("logs/v7.12/phase0c/both.json"))["questions"]}
    ids = sorted(set(fwd) | set(both))

    print(f"{'qid':<14} {'|fwd|':>6} {'|both|':>6} {'fwd∩both':>10} {'fwd-both':>10} {'both-fwd':>10}")
    print("-" * 70)
    for qid in ids:
        f = fwd.get(qid, {}).get("trace_edges") or []
        b = both.get(qid, {}).get("trace_edges") or []
        fset = {(e["source"], e["target"], e.get("relation", "")) for e in f}
        bset = {(e["source"], e["target"], e.get("relation", "")) for e in b}
        inter = fset & bset
        only_f = fset - bset
        only_b = bset - fset
        print(f"{qid:<14} {len(fset):>6} {len(bset):>6} {len(inter):>10} {len(only_f):>10} {len(only_b):>10}")


if __name__ == "__main__":
    main()
