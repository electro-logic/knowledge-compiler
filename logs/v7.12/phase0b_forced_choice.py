"""Phase 0b — phi4 forced-choice distinguishability test.

For each (queryA, queryB) pair drawn from clearly different natural
categories, ask phi4 which of the two type labels the query matches.
Score against manual ground truth.

Pair construction rule: queryA and queryB are in different categories
(per phase0a_natural_taxonomy.md). The forced choice asks phi4 to pick
the right type for ONE query at a time given the two labels.

Total trials: 10 pairs × 2 queries = 20 forced choices.
"""
import json
import requests
import re
import sys

OLLAMA_URL = "http://localhost:11434"
MODEL = "phi4:14b"

CATEGORIES = {
    "numeric_computation":
        "Given concrete numeric inputs, compute a single numeric "
        "(scalar/vector/dimension) answer by applying a known formula.",
    "conceptual_property":
        "Asks what a concept IS, what defines it, what condition applies, "
        "or what an algebraic fact implies — a single-concept lookup.",
    "mechanism_chain":
        "Asks to explain HOW something works or to trace a multi-step "
        "process/causal chain across ≥3 concepts.",
    "comparison_judgment":
        "Compares two approaches/spaces/options, judges whether a claim "
        "is true, or evaluates evidence quality.",
    "failure_diagnosis":
        "Asks for the root cause of a failure, what triggers a failure "
        "mode, or what goes wrong when condition X holds.",
}

# 10 pairs. Each pair = two queries from clearly different categories.
PAIRS = [
    ("ANA-Q1", "numeric_computation",
        "Two points on a Cartesian coordinate plane are located at (1, 2) "
        "and (4, 6). What is the Euclidean distance between these points?",
     "GEO-Q1", "conceptual_property",
        "What defines a right triangle and its longest side?"),

    ("MECH-Q1", "numeric_computation",
        "A 5 kg object experiences a net force of 50 N. What is its acceleration?",
     "TOPIC1-Q1", "failure_diagnosis",
        "What is the primary root cause of metastability, and what specific "
        "timing parameters are violated?"),

    ("Q34", "mechanism_chain",
        "Trace the mathematical relationship from the General Determinant to "
        "the Characteristic Polynomial. Explain how solving this polynomial "
        "yields the specific scalar Eigenvalues, and describe how pairing those "
        "values with a full set of linearly independent Eigenvectors enables "
        "the structural computation of Matrix Diagonalization.",
     "VEC-Q8", "conceptual_property",
        "What is the primary mathematical condition required for a minimal set "
        "of vectors to serve as a valid spanning basis for a vector space?"),

    ("TOPIC4-Q1", "comparison_judgment",
        "Compare ASIC and FPGA approaches to implementing Clock Domain Crossing "
        "synchronizers. What is the key risk of the ASIC approach that does "
        "not exist on FPGAs?",
     "VEC-Q10", "numeric_computation",
        "Calculate the determinant of the 3x3 matrix [[1, 2, 3], [0, 1, 4], [5, 6, 0]]."),

    ("TOPIC6-Q1", "failure_diagnosis",
        "What failures occur when isolation cells are missing from a "
        "power-gated design, and what is the root cause of X-propagation?",
     "TOPIC2-Q2", "mechanism_chain",
        "How do Phase-Locked Loops (PLLs) mitigate the risk of setup and "
        "hold time violations across an FPGA design?"),

    ("GEO-Q4", "numeric_computation",
        "A right triangle has legs of length 3 and 4. What is the length of "
        "the hypotenuse?",
     "CON-Q1", "comparison_judgment",
        "Do the interior angles of a triangle always sum to exactly 180 degrees, "
        "or are there geometric domains where this is false?"),

    ("Q9", "mechanism_chain",
        "Trace the mathematical relationship starting from the Cartesian "
        "rectangular form of a Complex Number to its Polar Form. Explain how "
        "Euler's Formula translates this geometric radius and angle into an "
        "exponential expression, and describe how this exponential form "
        "simplifies Complex Multiplication.",
     "VEC-Q3", "conceptual_property",
        "Unlike the scalar result of a dot product, what specific mathematical "
        "construct does the cross product generate when operating on "
        "three-dimensional vectors?"),

    ("TOPIC9-Q1", "comparison_judgment",
        "Is a four-flip-flop reset synchronizer measurably better than a "
        "two-flip-flop synchronizer in modern FPGA designs?",
     "TOPIC6-Q2", "failure_diagnosis",
        "A design team power-gates a DSP block but after resuming from "
        "power-off the DSP produces incorrect results. What is the most likely "
        "root cause, and what hardware component would prevent it?"),

    ("LIN-Q24", "numeric_computation",
        "An eigenvector representing a specific normal mode of vibration is "
        "subjected to this transformation and expands geometrically to a "
        "length exactly 4.5 times its original continuous span, without "
        "reversing its spatial direction. What is the value of the eigenvalue?",
     "CPLX-Q3", "conceptual_property",
        "If a complex number is plotted on an Argand diagram, what specific "
        "geometric transformation occurs to that coordinate point when its "
        "complex conjugate is calculated?"),

    ("TOPIC10-Q1", "comparison_judgment",
        "What evidence does the system have that Triple Modular Redundancy "
        "mitigates soft errors, and how strong is that evidence compared to "
        "the recommendation of Two-Flip-Flop Synchronizers for CDC?",
     "TOPIC1-Q2", "mechanism_chain",
        "Explain the chain of events that happens during a Clock Domain "
        "Crossing (CDC). How does it eventually lead to unpredictable "
        "logic values?"),
]


def ask_phi4(query: str, label_a: str, label_b: str) -> str:
    """Send a forced-choice prompt to phi4 and return its A/B verdict."""
    prompt = (
        f"Given this query:\n  \"{query}\"\n\n"
        f"And these two intent types:\n"
        f"  Type A: {label_a} — {CATEGORIES[label_a]}\n"
        f"  Type B: {label_b} — {CATEGORIES[label_b]}\n\n"
        f"Which type best describes the query? "
        f"Respond with just one letter: \"A\" or \"B\". No explanation."
    )
    resp = requests.post(
        f"{OLLAMA_URL}/api/generate",
        json={
            "model": MODEL,
            "prompt": prompt,
            "stream": False,
            "options": {"temperature": 0, "top_p": 0.1, "num_ctx": 1024},
        },
        timeout=120,
    )
    resp.raise_for_status()
    raw = resp.json().get("response", "").strip()
    # Find first A or B character ignoring whitespace/punctuation.
    m = re.search(r"\b([AB])\b", raw)
    if m:
        return m.group(1), raw
    # Fallback: first non-whitespace alpha char.
    for c in raw:
        if c.upper() in ("A", "B"):
            return c.upper(), raw
    return "?", raw


def main():
    results = []
    for i, (idA, gtA, qA, idB, gtB, qB) in enumerate(PAIRS, 1):
        # Randomize order across pairs: A-first for odd, B-first for even.
        # The "correct" answer is A if the query is gtA, else B.
        for qid, q_text, qid_other, gt_label, other_label, true_letter in [
            (idA, qA, idB, gtA, gtB, "A"),
            (idB, qB, idA, gtB, gtA, "A"),  # ground truth is always A for the queried item paired against the other label
        ]:
            # The intent: ask whether `qid` is gt_label or other_label. Correct = "A" (gt_label is shown as Type A).
            verdict, raw = ask_phi4(q_text, gt_label, other_label)
            correct = (verdict == "A")
            results.append({
                "pair_num": i,
                "query_id": qid,
                "ground_truth": gt_label,
                "decoy": other_label,
                "verdict": verdict,
                "correct": correct,
                "raw_response": raw[:200],
            })
            print(f"  Pair {i} :: {qid} (GT={gt_label} vs {other_label}) -> phi4={verdict} [{'✓' if correct else '✗'}]")
            sys.stdout.flush()

    # Bias correction: every "correct" answer is "A" in the above structure,
    # which lets phi4 cheat by always answering A. Flip half by swapping label order.
    # Re-run with swapped order for half the trials.
    print("\n--- Re-running with swapped label order (correct = 'B') ---", flush=True)
    flipped = []
    for i, (idA, gtA, qA, idB, gtB, qB) in enumerate(PAIRS, 1):
        for qid, q_text, gt_label, other_label, true_letter in [
            # Now ground truth is shown as Type B.
            (idA, qA, gtA, gtB, "B"),
            (idB, qB, gtB, gtA, "B"),
        ]:
            verdict, raw = ask_phi4(q_text, other_label, gt_label)
            correct = (verdict == "B")
            flipped.append({
                "pair_num": i,
                "query_id": qid,
                "ground_truth": gt_label,
                "decoy": other_label,
                "verdict": verdict,
                "correct": correct,
                "raw_response": raw[:200],
            })
            print(f"  Pair {i} :: {qid} (GT={gt_label} vs {other_label}, GT-as-B) -> phi4={verdict} [{'✓' if correct else '✗'}]")
            sys.stdout.flush()

    # Aggregate
    all_results = results + flipped
    n_correct = sum(1 for r in all_results if r["correct"])
    n_total = len(all_results)

    out = {
        "model": MODEL,
        "n_pairs": len(PAIRS),
        "n_trials": n_total,
        "n_correct": n_correct,
        "accuracy_pct": round(100 * n_correct / n_total, 1),
        "gt_as_A_trials": results,
        "gt_as_B_trials": flipped,
    }
    with open("logs/v7.12/phase0b_results.json", "w") as f:
        json.dump(out, f, indent=2)
    print(f"\nAccuracy: {n_correct}/{n_total} = {out['accuracy_pct']}%")


if __name__ == "__main__":
    main()
