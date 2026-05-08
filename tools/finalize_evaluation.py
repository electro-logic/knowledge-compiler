"""
Cross-folder finalization for v7.7 baseline evaluation.

Reads every JSON report in --input-dir, computes:
  - headline numbers (total questions, overall numeric pass rate)
  - per-category and per-folder pass-rate tables
  - bridge-tier usage (compared to corpus distribution)
  - graph coverage gaps: nodes never reached, edges never fired
  - manual review observations stub

Appends the aggregate section to EVALUATION.md.
"""
from __future__ import annotations

import argparse
import json
import sqlite3
import sys
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any, Dict, List, Set, Tuple

DEFAULT_DB_PATH = "data/knowledge_compiler.db"


def _load_reports(input_dir: str) -> List[Dict[str, Any]]:
    out: List[Dict[str, Any]] = []
    for p in sorted(Path(input_dir).glob("*.json")):
        try:
            data = json.loads(p.read_text(encoding="utf-8"))
            data["_source_file"] = p.name
            out.append(data)
        except Exception as exc:
            print(f"[WARN] Skipped {p}: {exc}")
    return out


def _all_questions(reports: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    out = []
    for r in reports:
        for q in r.get("questions", []):
            q = dict(q)
            q["_source"] = r.get("_source_file", "?")
            out.append(q)
    return out


def _graph_state(db_path: str) -> Tuple[Dict[str, Dict], Dict[Tuple[str, str, str], Dict]]:
    """Returns (nodes_by_id, edges_by_key) — full corpus state for coverage analysis."""
    nodes: Dict[str, Dict] = {}
    edges: Dict[Tuple[str, str, str], Dict] = {}
    if not Path(db_path).exists():
        return nodes, edges
    conn = sqlite3.connect(db_path)
    c = conn.cursor()
    for nid, data in c.execute("SELECT id, data FROM nodes").fetchall():
        try:
            d = json.loads(data) or {}
        except Exception:
            d = {}
        nodes[str(nid)] = {
            "id": str(nid),
            "domain": d.get("domain", "?"),
            "name": d.get("name", str(nid)),
        }
    for src, tgt, rel, btier in c.execute(
        "SELECT source, target, relation, bridge_tier FROM edges"
    ).fetchall():
        edges[(str(src), str(tgt), str(rel))] = {
            "source": str(src), "target": str(tgt),
            "relation": str(rel), "bridge_tier": str(btier or "same_subdomain"),
        }
    conn.close()
    return nodes, edges


def _format_md_table(headers: List[str], rows: List[List[str]]) -> str:
    out = ["| " + " | ".join(headers) + " |",
           "|" + "|".join(["---"] * len(headers)) + "|"]
    for r in rows:
        out.append("| " + " | ".join(str(c) for c in r) + " |")
    return "\n".join(out)


def build_section(reports: List[Dict[str, Any]], db_path: str) -> str:
    questions = _all_questions(reports)
    n_total = len(questions)
    n_numeric = sum(1 for q in questions if q.get("is_numeric"))
    n_passed = sum(1 for q in questions if q.get("is_numeric") and q.get("passes_numeric_check"))
    overall_rate = (100 * n_passed / n_numeric) if n_numeric else 0.0

    cat_stats: Dict[str, Dict[str, int]] = defaultdict(lambda: {"total": 0, "numeric": 0, "passed": 0})
    for q in questions:
        cat = q.get("category", "?")
        cat_stats[cat]["total"] += 1
        if q.get("is_numeric"):
            cat_stats[cat]["numeric"] += 1
            if q.get("passes_numeric_check"):
                cat_stats[cat]["passed"] += 1
    cat_rows: List[List[str]] = []
    for cat in sorted(cat_stats):
        s = cat_stats[cat]
        rate = f"{s['passed']}/{s['numeric']} ({100*s['passed']/s['numeric']:.0f}%)" if s['numeric'] else "—"
        cat_rows.append([cat, str(s["total"]), str(s["numeric"]), rate])

    folder_rows: List[List[str]] = []
    for r in reports:
        qs = r.get("questions", [])
        n_t = len(qs)
        n_n = sum(1 for q in qs if q.get("is_numeric"))
        n_p = sum(1 for q in qs if q.get("is_numeric") and q.get("passes_numeric_check"))
        rate = f"{n_p}/{n_n} ({100*n_p/n_n:.0f}%)" if n_n else "—"
        folder_rows.append([r.get("_source_file", "?"), str(n_t), str(n_n), rate])

    eval_tier_counts: Counter = Counter()
    eval_node_visits: Counter = Counter()
    eval_edge_visits: Counter = Counter()
    for q in questions:
        for n in q.get("entry_nodes") or []:
            eval_node_visits[str(n)] += 1
        for e in q.get("trace_edges") or []:
            eval_tier_counts[e.get("bridge_tier", "unknown")] += 1
            eval_node_visits[str(e.get("source", ""))] += 1
            eval_node_visits[str(e.get("target", ""))] += 1
            eval_edge_visits[(str(e.get("source", "")), str(e.get("target", "")), str(e.get("relation", "")))] += 1

    nodes_corpus, edges_corpus = _graph_state(db_path)
    corpus_tier_counts: Counter = Counter(e["bridge_tier"] for e in edges_corpus.values())

    eval_tier_total = sum(eval_tier_counts.values()) or 1
    corpus_tier_total = sum(corpus_tier_counts.values()) or 1

    def _tier_pct(c: Counter, total: int, k: str) -> str:
        return f"{c.get(k, 0)} ({100*c.get(k, 0)/total:.1f}%)"

    tier_rows = [
        ["same_subdomain",
         _tier_pct(corpus_tier_counts, corpus_tier_total, "same_subdomain"),
         _tier_pct(eval_tier_counts, eval_tier_total, "same_subdomain")],
        ["cross_subdomain",
         _tier_pct(corpus_tier_counts, corpus_tier_total, "cross_subdomain"),
         _tier_pct(eval_tier_counts, eval_tier_total, "cross_subdomain")],
        ["cross_pillar",
         _tier_pct(corpus_tier_counts, corpus_tier_total, "cross_pillar"),
         _tier_pct(eval_tier_counts, eval_tier_total, "cross_pillar")],
    ]

    # Bridge interpretation
    if eval_tier_total > 1:
        eval_cross = eval_tier_counts.get("cross_subdomain", 0) + eval_tier_counts.get("cross_pillar", 0)
        corpus_cross = corpus_tier_counts.get("cross_subdomain", 0) + corpus_tier_counts.get("cross_pillar", 0)
        eval_cross_pct = 100 * eval_cross / eval_tier_total
        corpus_cross_pct = 100 * corpus_cross / corpus_tier_total
        if eval_cross_pct < 0.5 * corpus_cross_pct:
            bridge_note = (
                f"**Bridges are under-used.** Evaluation crosses subdomain/pillar boundaries "
                f"in {eval_cross_pct:.1f}% of edge visits vs the corpus's {corpus_cross_pct:.1f}% — "
                "the bridge-tier-blind traversal is preferring within-subdomain paths."
            )
        elif eval_cross_pct > 1.5 * corpus_cross_pct:
            bridge_note = (
                f"**Bridges are over-represented in traversal.** Evaluation hits cross-* edges at "
                f"{eval_cross_pct:.1f}%, well above the corpus's {corpus_cross_pct:.1f}%."
            )
        else:
            bridge_note = (
                f"**Bridge usage roughly proportional.** Evaluation uses cross-* edges at "
                f"{eval_cross_pct:.1f}% vs corpus {corpus_cross_pct:.1f}%."
            )
    else:
        bridge_note = "_(insufficient data for bridge-tier comparison)_"

    # Coverage gaps
    visited_nodes: Set[str] = {n for n, c in eval_node_visits.items() if c > 0}
    unreached = sorted(set(nodes_corpus.keys()) - visited_nodes)
    visited_edges: Set[Tuple[str, str, str]] = set(eval_edge_visits.keys())
    edges_unfired_keys = sorted(set(edges_corpus.keys()) - visited_edges)

    by_domain: Dict[str, int] = Counter()
    for n in unreached:
        by_domain[nodes_corpus.get(n, {}).get("domain", "?")] += 1
    domain_rows = [[d, str(c)] for d, c in sorted(by_domain.items(), key=lambda kv: -kv[1])]

    sample_unreached = []
    for n in unreached[:30]:
        info = nodes_corpus.get(n, {})
        sample_unreached.append([n, info.get("domain", "?"), info.get("name", "")])

    sample_unfired = []
    for k in edges_unfired_keys[:20]:
        e = edges_corpus.get(k, {})
        sample_unfired.append([e.get("source", "?"), e.get("relation", "?"),
                               e.get("target", "?"), e.get("bridge_tier", "?")])

    parts: List[str] = [
        "## Cross-folder aggregates",
        "",
        "### Headline numbers",
        f"- **Total questions:** {n_total}",
        f"- **Numeric questions:** {n_numeric} ({n_total - n_numeric} qualitative — manual review)",
        f"- **Numeric pass rate:** {n_passed}/{n_numeric} ({overall_rate:.0f}%)",
        f"- **Folders evaluated:** {len(reports)}",
        f"- **Graph state:** {len(nodes_corpus)} nodes / {len(edges_corpus)} edges",
        "",
        "### Per-category pass rate",
        "",
        _format_md_table(["Category", "Total", "Numeric", "Pass"], cat_rows),
        "",
        "### Per-folder pass rate",
        "",
        _format_md_table(["Folder JSON", "Total", "Numeric", "Pass"], folder_rows),
        "",
        "### Bridge tier usage (corpus vs evaluation)",
        "",
        _format_md_table(["Tier", "Corpus distribution", "Evaluation usage"], tier_rows),
        "",
        bridge_note,
        "",
        "### Graph coverage gaps",
        "",
        f"#### Nodes never reached during evaluation ({len(unreached)} of {len(nodes_corpus)})",
        "",
        "**Unreached nodes by domain:**",
        "",
        _format_md_table(["Domain", "Unreached count"], domain_rows) if domain_rows else "_(none)_",
        "",
    ]
    if sample_unreached:
        parts += [
            "**Sample (first 30):**",
            "",
            _format_md_table(["Node ID", "Domain", "Name"], sample_unreached),
            "",
        ]

    parts += [
        f"#### Edges never fired during evaluation ({len(edges_unfired_keys)} of {len(edges_corpus)})",
        "",
    ]
    if sample_unfired:
        parts += [
            "**Sample (first 20):**",
            "",
            _format_md_table(["Source", "Relation", "Target", "Tier"], sample_unfired),
            "",
        ]

    parts += [
        "These are candidates for: (a) **corpus pruning** if genuinely orphan content, "
        "(b) **question authoring** if the concept is real but not exercised by the eval set, "
        "or (c) **v7.7 traversal improvements** if entry-node selection prevents reachable nodes "
        "from being chosen.",
        "",
        "### Manual review observations",
        "",
        "_Stub — user fills in after reviewing all per-question sections._",
        "",
        "- TODO: bridge-aware traversal expectations vs reality",
        "- TODO: any miscategorised intents",
        "- TODO: any answers that pass the numeric check but reason poorly",
        "- TODO: notes on graph coverage gaps to address in future authoring",
        "",
        "---",
        "",
    ]
    return "\n".join(parts)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--input-dir", required=True, help="Directory of per-folder JSON reports")
    parser.add_argument("--append", required=True, help="EVALUATION.md to append to")
    parser.add_argument("--db-path", default=DEFAULT_DB_PATH, help="SQLite graph DB path")
    args = parser.parse_args()

    reports = _load_reports(args.input_dir)
    if not reports:
        print(f"[ERROR] No JSON reports found in {args.input_dir}")
        return 1

    section = build_section(reports, args.db_path)
    target = Path(args.append)
    target.parent.mkdir(parents=True, exist_ok=True)
    with open(target, "a", encoding="utf-8") as fh:
        fh.write(section)
        fh.write("\n")
    print(f"[INFO] Appended {len(section.splitlines())} lines of cross-folder aggregates to {target}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
