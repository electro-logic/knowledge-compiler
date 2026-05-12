"""
Per-folder evaluation analyzer.

Reads a single JSON file produced by `main.py --batch ... --report-json` and
emits either:
  --append <PATH>: a markdown section appended to EVALUATION.md, OR
  --summary:        a 2-3 sentence checkpoint summary printed to stdout.

The append mode is the per-folder section in EVALUATION.md. The summary mode
is the post-folder checkpoint Claude posts before pausing for user review.

Aware of v7.8 scoring methods: yaml_block (preferred), yaml_malformed (block
present but unparseable — flag for prompt iteration), marker, regex,
no_match. When yaml_block extraction supplies a unit, it is shown alongside
the expected value.
"""
from __future__ import annotations

import argparse
import json
import statistics
import sys
from collections import Counter
from pathlib import Path
from typing import Any, Dict, List


def _intent_label(q: Dict[str, Any]) -> str:
    """Coerce intent to a hashable label even when reasoner returns a dict."""
    raw = q.get("intent", "?")
    if isinstance(raw, dict):
        return next(iter(raw.keys()), "explanation")
    return str(raw or "?")


def _load(path: str) -> Dict[str, Any]:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def _infer_folder_name(question_file: str) -> str:
    """Best-effort folder name from the question file path."""
    p = Path(question_file)
    if p.name == "questions.md":
        # subdomain dir → take the parent of _meta
        if p.parent.name == "_meta":
            return p.parent.parent.name.replace("_", " ").title()
    name = p.stem
    if name.startswith("questions_"):
        return name[len("questions_"):].replace("_", " ").title()
    return name.title()


def _format_per_question_md(q: Dict[str, Any]) -> str:
    """Render a single question's section in the per-folder body."""
    is_numeric = q.get("is_numeric")
    extracted = q.get("extracted_value")
    passed = q.get("passes_numeric_check")
    expected = q.get("expected_value")
    tolerance = q.get("tolerance", 0)
    expected_unit = q.get("expected_unit", "")
    intent = _intent_label(q)
    entry_nodes = q.get("entry_nodes") or []
    edges = q.get("trace_edges") or []
    ed_count = q.get("edges_used_count", len(edges))
    compute_t = q.get("compute_time_seconds", 0.0)

    method = q.get("scoring_method", "?")
    extracted_unit = q.get("extracted_unit")
    unit_match = q.get("unit_match")
    if is_numeric:
        result_icon = "✅ PASS" if passed else "❌ FAIL"
        extracted_str = f"{extracted}"
        if extracted_unit:
            extracted_str += f" `{extracted_unit}`"
        unit_line = f"**Unit match:** `{unit_match}`\n" if unit_match else ""
        result_block = (
            f"**Type:** numeric  ·  **Scoring:** `{method}`\n"
            f"**Expected:** {expected} {expected_unit} (tolerance {tolerance})\n"
            f"**Extracted:** {extracted_str}\n"
            f"{unit_line}"
            f"**Result:** {result_icon}\n"
        )
    elif method == "keyword":
        result_icon = "✅ PASS" if passed else "❌ FAIL"
        result_block = (
            f"**Type:** keyword (substring match)  ·  **Scoring:** `{method}`\n"
            f"**Expected substring:** `{expected}`\n"
            f"**Matched:** {extracted}\n"
            f"**Result:** {result_icon}\n"
        )
    else:
        result_block = "**Type:** qualitative — manual review required\n"

    tier_counts = Counter(e.get("bridge_tier", "unknown") for e in edges)
    tier_breakdown_parts = []
    for k in ("same_subdomain", "cross_subdomain", "cross_pillar", "unknown"):
        if tier_counts.get(k):
            tier_breakdown_parts.append(f"{tier_counts[k]} {k}")
    tier_line = ", ".join(tier_breakdown_parts) if tier_breakdown_parts else "—"

    edges_table_rows: List[str] = []
    for e in sorted(edges, key=lambda x: -float(x.get("weight", 0)))[:5]:
        edges_table_rows.append(
            f"| `{e.get('source','')}` | {e.get('relation','')} | "
            f"`{e.get('target','')}` | {e.get('weight', 0):.3f} | "
            f"{e.get('bridge_tier','?')} |"
        )

    answer = q.get("answer_text", "")
    snippet = answer.strip().replace("\n", "\n> ")
    if not snippet:
        snippet = "_(no answer)_"

    parts = [
        f"#### {q.get('id', '?')}: {q.get('topic', '')}",
        "",
        result_block,
        f"**Compute time:** {compute_t}s",
        "",
        "**Question:**",
        f"> {q.get('question_text','')}",
        "",
        f"**Intent classified as:** {intent}",
        f"**Entry nodes:** {', '.join(f'`{n}`' for n in entry_nodes) if entry_nodes else '_(none)_'}",
        f"**Edges traversed:** {ed_count}",
        f"**Bridge tiers used:** {tier_line}",
        "",
    ]

    if edges_table_rows:
        parts += [
            "**Top edges in path (by weight):**",
            "",
            "| Source | Relation | Target | Weight | Tier |",
            "|---|---|---|---|---|",
            *edges_table_rows,
            "",
        ]

    parts += [
        "**Answer:**",
        f"> {snippet}",
        "",
        "**Manual review:** _(blank — user fills in)_",
        "",
        "---",
        "",
    ]
    return "\n".join(parts)


def _format_folder_section(report: Dict[str, Any]) -> str:
    folder_name = _infer_folder_name(report.get("question_file", ""))
    questions: List[Dict[str, Any]] = report.get("questions", [])
    n_total = len(questions)
    n_numeric = sum(1 for q in questions if q.get("is_numeric"))
    n_keyword = sum(1 for q in questions if q.get("scoring_method") == "keyword")
    n_qual = n_total - n_numeric - n_keyword
    n_num_passed = sum(1 for q in questions if q.get("is_numeric") and q.get("passes_numeric_check"))
    n_kw_passed = sum(1 for q in questions if q.get("scoring_method") == "keyword" and q.get("passes_numeric_check"))
    times = [q.get("compute_time_seconds", 0.0) for q in questions]
    avg_time = round(statistics.mean(times), 2) if times else 0.0
    avg_edges = round(statistics.mean(q.get("edges_used_count", 0) for q in questions), 1) if questions else 0.0

    num_pct = (100 * n_num_passed / n_numeric) if n_numeric else None
    pass_line = (
        f"**Numeric pass rate:** {n_num_passed}/{n_numeric} "
        f"({num_pct:.0f}%)" if num_pct is not None else "**Numeric pass rate:** n/a (no numeric questions in folder)"
    )
    if n_keyword:
        kw_pct = 100 * n_kw_passed / n_keyword
        pass_line += f"  ·  **Keyword pass rate:** {n_kw_passed}/{n_keyword} ({kw_pct:.0f}%)"

    intent_dist = Counter(_intent_label(q) for q in questions)
    intent_line = ", ".join(f"{k}={v}" for k, v in intent_dist.most_common())

    # Folder-level scoring-method distribution (numeric questions only).
    method_dist = Counter(
        q.get("scoring_method", "?") for q in questions if q.get("is_numeric")
    )
    method_order = ("yaml_block", "yaml_malformed", "marker", "regex", "no_match")
    method_parts = [
        f"{method_dist[k]} {k}" for k in method_order if method_dist.get(k)
    ]
    extras = [k for k in method_dist if k not in method_order]
    for k in extras:
        method_parts.append(f"{method_dist[k]} {k}")
    method_line = ", ".join(method_parts) if method_parts else "—"

    # Folder-level unit_match distribution (numeric questions only — WARN-level).
    unit_dist = Counter(
        q.get("unit_match") for q in questions if q.get("is_numeric")
    )
    unit_order = ("match", "mismatch", "extracted_missing", "expected_missing")
    unit_parts = [f"{unit_dist[k]} {k}" for k in unit_order if unit_dist.get(k)]
    unit_line = ", ".join(unit_parts) if unit_parts else "—"

    # Folder-level bridge-tier usage
    tier_counts: Counter = Counter()
    for q in questions:
        for e in q.get("trace_edges") or []:
            tier_counts[e.get("bridge_tier", "unknown")] += 1
    tier_total = sum(tier_counts.values()) or 1
    tier_line = ", ".join(
        f"{tier_counts[k]} ({100*tier_counts[k]/tier_total:.0f}%) {k}"
        for k in ("same_subdomain", "cross_subdomain", "cross_pillar", "unknown")
        if tier_counts.get(k)
    )

    head = [
        f"## Folder: {folder_name}",
        "",
        f"**Source:** `{report.get('question_file','')}`",
        f"**Run timestamp:** {report.get('run_timestamp','')}  ·  commit `{report.get('git_commit','?')}`",
        f"**Questions:** {n_total} total "
        f"({n_numeric} numeric, {n_keyword} keyword, {n_qual} qualitative)",
        pass_line,
        f"**Average compute time:** {avg_time}s",
        f"**Average edges per query:** {avg_edges}",
        f"**Intent distribution:** {intent_line}",
        f"**Scoring methods (numeric):** {method_line}",
        f"**Unit match (numeric, WARN):** {unit_line}",
        f"**Bridge-tier usage (this folder):** {tier_line or '—'}",
        "",
        "### Per-question results",
        "",
    ]
    body = "\n".join(_format_per_question_md(q) for q in questions)
    return "\n".join(head) + body


def _format_summary(report: Dict[str, Any]) -> str:
    folder_name = _infer_folder_name(report.get("question_file", ""))
    questions: List[Dict[str, Any]] = report.get("questions", [])
    n_total = len(questions)
    n_numeric = sum(1 for q in questions if q.get("is_numeric"))
    n_passed = sum(1 for q in questions if q.get("is_numeric") and q.get("passes_numeric_check"))
    times = [q.get("compute_time_seconds", 0.0) for q in questions]
    avg_time = round(statistics.mean(times), 1) if times else 0.0

    pct = (100 * n_passed / n_numeric) if n_numeric else None
    rate_str = f"{n_passed}/{n_numeric} ({pct:.0f}%)" if pct is not None else "n/a"

    # Surprise detection
    surprise = _detect_one_surprise(questions)

    lines = [
        f"### Checkpoint after {folder_name}",
        "",
        f"{n_total} questions, {n_numeric} numeric. Numeric pass rate: {rate_str}. "
        f"Average compute time: {avg_time}s.",
    ]
    if surprise:
        lines.append("")
        lines.append(surprise)
    lines.append("")
    lines.append("EVALUATION.md updated. Ready to continue?")
    return "\n".join(lines)


def _detect_one_surprise(questions: List[Dict[str, Any]]) -> str:
    """At most one flagged surprise per checkpoint, or empty string."""
    if not questions:
        return ""

    times = [q.get("compute_time_seconds", 0.0) for q in questions]
    if times:
        max_t = max(times)
        med_t = statistics.median(times)
        if med_t > 0 and max_t > 3 * med_t and max_t > 60:
            slow = max((q for q in questions), key=lambda q: q.get("compute_time_seconds", 0.0))
            return (
                f"Surprise: {slow['id']} took {max_t:.0f}s — "
                f"~{max_t/med_t:.1f}× the folder median ({med_t:.0f}s)."
            )

    edge_counts = [q.get("edges_used_count", 0) for q in questions]
    if edge_counts and any(c == 0 for c in edge_counts):
        zeros = [q["id"] for q in questions if q.get("edges_used_count", 0) == 0]
        return f"Surprise: {len(zeros)} question(s) traversed zero edges — {', '.join(zeros[:3])}."

    numeric = [q for q in questions if q.get("is_numeric")]
    if numeric:
        failed = [q for q in numeric if not q.get("passes_numeric_check")]
        if 0 < len(failed) < len(numeric):
            ids = ", ".join(q["id"] for q in failed[:3])
            return f"Surprise: {len(failed)} numeric failure(s) ({ids})."

    intent_dist = Counter(_intent_label(q) for q in questions)
    if intent_dist:
        most_common, count = intent_dist.most_common(1)[0]
        if count == len(questions) and len(questions) > 3:
            return (
                f"Surprise: every question classified as `{most_common}` intent — "
                "no diversity in intent classification this folder."
            )

    return "Nothing unusual to flag."


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", required=True, help="JSON report from --report-json")
    grp = parser.add_mutually_exclusive_group(required=True)
    grp.add_argument("--append", help="Append per-folder section to this EVALUATION.md")
    grp.add_argument("--summary", action="store_true", help="Print 2-3 sentence checkpoint summary")
    args = parser.parse_args()

    report = _load(args.input)

    if args.summary:
        print(_format_summary(report))
        return 0

    section = _format_folder_section(report)
    target = Path(args.append)
    target.parent.mkdir(parents=True, exist_ok=True)
    if not target.exists():
        # Initialize EVALUATION.md with a header on first append. Discover the
        # version label from the parent directory name (e.g. logs/v7.8/ → v7.8)
        # so the same tool works for v7.7_baseline, v7.8, and any later run.
        version = target.parent.name
        target.write_text(
            f"# {version} Evaluation\n\n"
            "This document grows as folders are evaluated. Each folder appends a section\n"
            "below. The cross-folder aggregates and graph coverage analysis are appended\n"
            "by `tools/finalize_evaluation.py` after all folders complete.\n\n"
            "---\n\n",
            encoding="utf-8",
        )
    with open(target, "a", encoding="utf-8") as fh:
        fh.write(section)
        fh.write("\n")
    print(f"[INFO] Appended {len(section.splitlines())} lines to {target}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
