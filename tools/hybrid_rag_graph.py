"""
Hybrid RAG + graph runner (December 2026 experiment, branch hybrid-rag-graph).

v7.13 found that naive RAG tied or beat graph mode, and v7.14 found why graph
mode lost the cross-pillar test: its entry-node selection never started the
walk near the right atomics, while plain embedding retrieval found them. This
runner keeps RAG's retrieval and adds the graph on top of it, instead of
replacing it:

  1. Retrieve the top-k atomic bodies exactly as tools/baseline_rag_ablation.py
     does (same index, same embedder, same prompt).
  2. Map each retrieved atomic to its graph node by name.
  3. Collect the typed edges touching those nodes from the compiled graph
     (SQLite), `contradicts` edges first, then by consensus weight.
  4. Add the bodies of the strongest-linked neighbours that retrieval missed.
  5. Insert the edges as a "KNOWLEDGE GRAPH LINKS" block before the question.

`--mode rag` runs the unchanged baseline prompt through the same code path, so
the two modes differ only in the graph context. Scoring and the report schema
are the baseline's (cli.query_runner._score_record).

Usage:
    python tools/hybrid_rag_graph.py --mode hybrid \\
        --graph-db <db dir>/knowledge_compiler.db --index <dir> \\
        --questions dataset_v7/_meta/questions_fpga.md --output out/fpga.json
"""
from __future__ import annotations

import argparse
import datetime as _dt
import json
import logging
import os
import sqlite3
import sys
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

import tools.baseline_rag_ablation as rag  # noqa: E402
from cli.query_runner import _score_record, parse_questions_md  # noqa: E402
from llm_client import OllamaClient, OpenAICompatClient  # noqa: E402
from vector.embeddings import get_embedding_model  # noqa: E402

log = logging.getLogger("HybridRAG")


def load_atomic_by_name() -> Dict[str, Dict[str, Any]]:
    """name (lower-case) -> {id, name, body} for every atomic file."""
    out: Dict[str, Dict[str, Any]] = {}
    for fp in rag.collect_atomic_files(rag.ATOMIC_ROOT):
        fm, body = rag.split_frontmatter(fp.read_text(encoding="utf-8"))
        name = rag._parse_frontmatter_name(fm) or fp.stem
        out[name.lower()] = {"id": fp.name, "name": name, "body": body}
    return out


def graph_neighbourhood(con: sqlite3.Connection, names: List[str],
                        max_edges: int, max_neighbours: int
                        ) -> Tuple[List[Dict[str, Any]], List[str]]:
    """Edges touching the named nodes, and the names of linked nodes that
    are not among them (strongest-linked first)."""
    if not names:
        return [], []
    q = ",".join("?" * len(names))
    seeds = {r[0]: r[1] for r in con.execute(
        f"SELECT id, name FROM nodes WHERE lower(name) IN ({q})",
        [n.lower() for n in names])}
    if not seeds:
        return [], []
    ids = list(seeds)
    q = ",".join("?" * len(ids))
    rows = con.execute(
        f"SELECT source, target, relation, weight, bridge_tier, data FROM edges "
        f"WHERE source IN ({q}) OR target IN ({q})", ids + ids).fetchall()
    endpoint_ids = {r[0] for r in rows} | {r[1] for r in rows}
    q2 = ",".join("?" * len(endpoint_ids))
    names_by_id = {r[0]: r[1] for r in con.execute(
        f"SELECT id, name FROM nodes WHERE id IN ({q2})", list(endpoint_ids))}

    edges: List[Dict[str, Any]] = []
    for src, tgt, rel, w, tier, data in rows:
        try:
            d = json.loads(data or "{}")
        except Exception:
            d = {}
        edges.append({
            "source": names_by_id.get(src, src), "target": names_by_id.get(tgt, tgt),
            "source_id": src, "target_id": tgt,
            "relation": rel, "weight": float(w or 0.0), "bridge_tier": tier or "",
            "context": d.get("context_scope") or "",
            "reasoning": (d.get("reasoning") or "").strip(),
        })
    # Conflicts first, then edges between two retrieved nodes, then weight.
    edges.sort(key=lambda e: (e["relation"] != "contradicts",
                              not (e["source_id"] in seeds and e["target_id"] in seeds),
                              -e["weight"]))
    edges = edges[:max_edges]

    score: Dict[str, float] = {}
    for e in edges:
        for nid in (e["source_id"], e["target_id"]):
            if nid not in seeds:
                score[nid] = score.get(nid, 0.0) + e["weight"]
    neighbours = [names_by_id.get(n, n) for n, _ in
                  sorted(score.items(), key=lambda kv: -kv[1])][:max_neighbours]
    return edges, neighbours


def format_graph_block(edges: List[Dict[str, Any]]) -> str:
    lines = [
        "=== KNOWLEDGE GRAPH LINKS ===",
        "Typed relations from the same knowledge base, linking the entries above. "
        "Entries marked 'added via graph link' were not retrieved by similarity; they "
        "are included because they are linked. 'contradicts' marks a context-dependent "
        "conflict: say which context each side applies to. Weight is the consensus "
        "weight (0-1).",
    ]
    for e in edges:
        why = f" — {e['reasoning'][:200]}" if e["reasoning"] else ""
        ctx = f" [{e['context']}]" if e["context"] else ""
        lines.append(f"- {e['source']} --{e['relation']}--> {e['target']} "
                     f"(w={e['weight']:.2f}){ctx}{why}")
    lines.append("=== END KNOWLEDGE GRAPH LINKS ===\n")
    return "\n".join(lines)


def build_prompt(mode: str, query: str, hits: List[Dict[str, Any]],
                 edges: List[Dict[str, Any]]) -> str:
    prompt = rag.build_synthesis_prompt(query, hits)
    if mode == "hybrid" and edges:
        marker = f"### QUESTION\n{query}\n"
        assert prompt.count(marker) == 1
        prompt = prompt.replace(marker, format_graph_block(edges) + "\n" + marker)
    return prompt


def run(args: argparse.Namespace) -> None:
    rag.RAG_QDRANT_PATH = Path(args.index)  # read at call time by build_or_load_index
    questions = parse_questions_md(Path(args.questions).read_text(encoding="utf-8"))
    if args.limit:
        questions = questions[: args.limit]
    embedder = get_embedding_model(rag.EMBEDDING_MODEL)
    index = rag.build_or_load_index(embedder)
    compat = os.environ.get("KC_LLM_PROVIDER", "ollama").lower() in (
        "lmstudio", "openai-compat", "openai_compat")
    synth = (OpenAICompatClient if compat else OllamaClient)(
        model=rag.SYNTHESIS_MODEL, context_window=args.ctx)
    atomics = load_atomic_by_name()
    con = sqlite3.connect(args.graph_db) if args.mode == "hybrid" else None

    records: List[Dict[str, Any]] = []
    for i, q in enumerate(questions, start=1):
        text = q["question_text"]
        log.info(f"[{i}/{len(questions)}] {args.mode} {q['id']}: {text[:70]}")
        t0 = time.perf_counter()
        answer, errors, hits, edges, added = "", [], [], [], []
        try:
            hits = rag.retrieve_atomic_bodies(index, embedder.encode(text), top_k=args.top_k)
            if con is not None:
                edges, neighbours = graph_neighbourhood(
                    con, [h["name"] for h in hits], args.max_edges, args.max_neighbours)
                have = {h["name"].lower() for h in hits}
                for n in neighbours:
                    a = atomics.get(n.lower())
                    if a and n.lower() not in have:
                        hits.append({"id": a["id"], "name": f"{a['name']} (added via graph link)",
                                     "body": a["body"], "score": 0.0, "path": ""})
                        added.append(a["id"])
            prompt = build_prompt(args.mode, text, hits, edges)
            answer = synth.generate(prompt, json_mode=False)
        except Exception as exc:
            errors.append(f"{type(exc).__name__}: {exc}")
            log.exception(f"Query {q['id']} failed")
        rec: Dict[str, Any] = dict(q)
        rec.update({
            "answer_text": answer,
            "intent": f"{args.mode}_dec2026",
            "entry_nodes": [], "trace_edges": [],
            "edges_used_count": len(edges),
            "retrieved_atomic_ids": [h["id"] for h in hits],
            "graph_neighbours_added": added,
            "graph_edges": [f"{e['source']} --{e['relation']}--> {e['target']}" for e in edges],
            "compute_time_seconds": round(time.perf_counter() - t0, 3),
            "errors": errors,
        })
        _score_record(rec, answer)
        records.append(rec)
        log.info(f"  -> {rec['compute_time_seconds']:.1f}s edges={len(edges)} added={len(added)} "
                 f"scoring={rec.get('scoring_method')} pass={rec.get('passes_numeric_check')}")

    out = Path(args.output)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps({
        "question_file": str(args.questions),
        "run_timestamp": _dt.datetime.now(_dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "git_commit": rag._git_commit(),
        "mode": args.mode,
        "config": {"embedding_model": rag.EMBEDDING_MODEL, "synthesis_model": rag.SYNTHESIS_MODEL,
                   "top_k": args.top_k, "max_edges": args.max_edges,
                   "max_neighbours": args.max_neighbours, "graph_db": Path(args.graph_db).name},
        "questions": records,
    }, indent=2, ensure_ascii=False), encoding="utf-8")
    log.info(f"Wrote {out} ({len(records)} questions).")


def main() -> int:
    p = argparse.ArgumentParser(description="Hybrid RAG + graph runner")
    p.add_argument("--mode", choices=["rag", "hybrid"], required=True)
    p.add_argument("--questions", required=True)
    p.add_argument("--output", required=True)
    p.add_argument("--graph-db", default=str(REPO_ROOT / "data" / "knowledge_compiler.db"))
    p.add_argument("--index", default=str(rag.RAG_QDRANT_PATH),
                   help="Qdrant directory for the atomic-body index (built if missing)")
    p.add_argument("--top-k", type=int, default=10)
    p.add_argument("--max-edges", type=int, default=30)
    p.add_argument("--max-neighbours", type=int, default=3)
    p.add_argument("--ctx", type=int, default=24576)
    p.add_argument("--limit", type=int, default=None)
    args = p.parse_args()
    logging.basicConfig(level="INFO", format="%(asctime)s %(levelname)s %(name)s: %(message)s",
                        datefmt="%H:%M:%S")
    run(args)
    return 0


if __name__ == "__main__":
    sys.exit(main())
