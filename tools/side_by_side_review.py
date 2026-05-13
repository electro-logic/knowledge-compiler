"""
Side-by-side review generator: pairs graph-mode (v7.12) and RAG-mode (v7.13)
answers per question into one markdown file per folder, plus an INDEX.md.
For manual review only; not committed to the repo by default.

Inputs:  logs/v7.12/eval/<folder>.json  +  logs/v7.13_validation/rag/<folder>.json
Output:  logs/v7.13_validation/side_by_side/<folder>.md  +  INDEX.md
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, List, Optional

REPO = Path(__file__).resolve().parent.parent
GRAPH_DIR = REPO / "logs" / "v7.12" / "eval"
RAG_DIR = REPO / "logs" / "v7.13_validation" / "rag"
OUT_DIR = REPO / "logs" / "v7.13_validation" / "side_by_side"


def load_questions(path: Path) -> List[Dict[str, Any]]:
    if not path.exists():
        return []
    return json.loads(path.read_text(encoding="utf-8")).get("questions", [])


def expected_block(q: Dict[str, Any]) -> str:
    """Render the 'Expected: ...' line per the field-handling rules."""
    method = q.get("scoring_method")
    if method == "none" or method is None:
        return "**Expected**: qualitative (no automated scoring)"
    if q.get("is_numeric"):
        ev = q.get("expected_value")
        eu = q.get("expected_unit", "")
        tol = q.get("tolerance", 0)
        unit_part = f" {eu}" if eu else ""
        return f"**Expected**: numeric, {ev}{unit_part} (tolerance ±{tol})"
    kws = q.get("expected_keywords") or q.get("must_contain")
    if kws:
        joined = ", ".join(str(k) for k in kws) if isinstance(kws, list) else str(kws)
        return f"**Expected keywords**: {joined}"
    # String expected_value (keyword scoring path) — score_keyword reads expected_value as the string to match.
    if method == "keyword" and q.get("expected_value") is not None:
        return f"**Expected keyword**: `{q.get('expected_value')}`"
    return "**Expected**: qualitative (no automated scoring)"


def pass_label(q: Optional[Dict[str, Any]]) -> str:
    if q is None:
        return "*[no entry]*"
    method = q.get("scoring_method")
    if method == "none" or method is None:
        return "qualitative (not scored)"
    if q.get("is_numeric"):
        p = q.get("passes_numeric_check")
        return "PASS" if p else "FAIL"
    if method == "keyword":
        # keyword path also stores result in passes_numeric_check (see cli/query_runner._score_record)
        p = q.get("passes_numeric_check")
        if p is None:
            p = q.get("passes_keyword_check")
        return "PASS" if p else "FAIL"
    return "qualitative (not scored)"


def metadata_lines(q: Optional[Dict[str, Any]], mode: str) -> List[str]:
    if q is None:
        return ["- *[no entry]*"]
    out: List[str] = [f"- **Pass**: {pass_label(q)}"]
    method = q.get("scoring_method")
    if method and method != "none":
        out.append(f"- **Scoring method**: {method}")
    ev = q.get("extracted_value")
    if ev is not None:
        out.append(f"- **Extracted value**: {ev}")
    if mode == "graph":
        out.append(f"- **Edges used**: {q.get('edges_used_count', 0)}")
    else:
        out.append(f"- **Retrieved**: {len(q.get('retrieved_atomic_ids') or [])} atomic files")
    t = q.get("compute_time_seconds")
    if t is not None:
        out.append(f"- **Latency**: {t:.1f}s")
    return out


def agreement_marker(graph_q: Optional[Dict[str, Any]], rag_q: Optional[Dict[str, Any]]) -> str:
    if graph_q is None and rag_q is None:
        return "*[both missing]*"
    gl = pass_label(graph_q)
    rl = pass_label(rag_q)
    if gl == rl:
        return f"**Agreement**: Both modes: {gl}"
    return f"**Agreement**: Graph: {gl} · RAG: {rl}"


def render_question(qid: str,
                    graph_q: Optional[Dict[str, Any]],
                    rag_q: Optional[Dict[str, Any]]) -> str:
    # Pick whichever side has the question text + topic.
    src = graph_q or rag_q or {}
    topic = src.get("topic", "")
    qtext = src.get("question_text", "")
    header = f"## {qid}" + (f" — {topic}" if topic else "")

    # Use the side that has expected_value / scoring_method for the expected block.
    exp_src = graph_q if (graph_q and graph_q.get("scoring_method")) else (rag_q or graph_q or {})
    expected = expected_block(exp_src)

    parts: List[str] = [
        header,
        "",
        f"**Question**: {qtext}",
        "",
        expected,
        "",
        agreement_marker(graph_q, rag_q),
        "",
        "### Graph mode (v7.12)",
        "",
        *metadata_lines(graph_q, "graph"),
        "",
        "**Answer:**",
        "",
        (graph_q.get("answer_text") if graph_q else None) or "*[no answer text]*",
        "",
        "### RAG mode (v7.13)",
        "",
        *metadata_lines(rag_q, "rag"),
        "",
        "**Answer:**",
        "",
        (rag_q.get("answer_text") if rag_q else None) or "*[no answer text]*",
        "",
        "---",
        "",
    ]
    return "\n".join(parts)


def render_folder(folder: str,
                  graph_qs: List[Dict[str, Any]],
                  rag_qs: List[Dict[str, Any]]) -> str:
    by_id_g = {q["id"]: q for q in graph_qs}
    by_id_r = {q["id"]: q for q in rag_qs}
    # Preserve graph-mode order; append RAG-only ids at the end.
    order: List[str] = [q["id"] for q in graph_qs]
    for q in rag_qs:
        if q["id"] not in by_id_g:
            order.append(q["id"])

    body = [f"# Side-by-side review — `{folder}`",
            "",
            f"Graph entries: {len(graph_qs)} · RAG entries: {len(rag_qs)} · Joined questions: {len(order)}",
            "",
            "---",
            ""]
    if not order:
        return "\n".join(body) + "*[no questions in either source]*\n"

    for qid in order:
        g = by_id_g.get(qid)
        r = by_id_r.get(qid)
        if g is None and r is not None:
            # Annotate the missing side inside the question block; render_question handles it.
            pass
        body.append(render_question(qid, g, r))
    return "\n".join(body)


def main() -> int:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    graph_files = {p.stem: p for p in GRAPH_DIR.glob("*.json")}
    rag_files = {p.stem: p for p in RAG_DIR.glob("*.json")}
    all_folders = sorted(set(graph_files) | set(rag_files))

    rows: List[tuple] = []
    for folder in all_folders:
        gp, rp = graph_files.get(folder), rag_files.get(folder)
        if gp is None or rp is None:
            print(f"[skip] {folder}: missing on {'graph' if gp is None else 'RAG'} side.")
            continue
        graph_qs = load_questions(gp)
        rag_qs = load_questions(rp)
        out_path = OUT_DIR / f"{folder}.md"
        out_path.write_text(render_folder(folder, graph_qs, rag_qs), encoding="utf-8")
        n = max(len(graph_qs), len(rag_qs))
        size_kb = out_path.stat().st_size // 1024
        rows.append((folder, n, out_path.name, size_kb))
        print(f"[ok]   {folder}: {n} questions → {out_path.relative_to(REPO)} ({size_kb} KB)")

    index_lines = [
        "# Side-by-side review index",
        "",
        "Generated from `logs/v7.12/eval/` and `logs/v7.13_validation/rag/`.",
        "",
        "| Folder | Questions | Size | File |",
        "|---|---:|---:|---|",
    ]
    for folder, n, fname, size_kb in rows:
        index_lines.append(f"| `{folder}` | {n} | {size_kb} KB | [{fname}]({fname}) |")
    (OUT_DIR / "INDEX.md").write_text("\n".join(index_lines) + "\n", encoding="utf-8")
    print(f"[ok]   wrote {OUT_DIR / 'INDEX.md'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
