"""
Baseline RAG ablation runner (v7.13 validation).

Tests the architectural-value claim that motivates the v7.6.0 → v7.12 sprints:
that the structured knowledge graph (entry-node selection, bidirectional BFS,
law enforcement, evidence-matrix synthesis) adds value over naive retrieval-
augmented generation on the same atomic corpus.

For each benchmark question:
  1. Embed the query with the SAME Ollama mxbai-embed-large model used for
     entry-node retrieval in graph mode.
  2. Retrieve the top-k=10 atomic file BODIES (YAML frontmatter stripped) from
     a SEPARATE Qdrant collection indexed only over the dataset's atomic
     markdown files. The graph-mode Qdrant store indexes graph-node metadata
     payloads (name + description + problem/solution aggregations), not raw
     atomic bodies; this separate collection isolates the ablation and
     indexes the same content the extraction pipeline originally saw.
  3. Concatenate the retrieved bodies into a context block.
  4. Call deepseek-r1:14b — same synthesis model graph mode uses — with the
     context + query + the Final Answer Block contract. Nothing else from
     the graph synthesis prompt: no evidence matrix, no arbitration laws,
     no contradicts handling, no bridge tiers.
  5. Score via tools._score_helpers (through cli.query_runner._score_record),
     so the per-question JSON is directly comparable to logs/v7.12/eval/*.json
     through tools/analyze_evaluation.py.

Output: logs/v7.13_validation/rag/<folder>.json, schema-compatible with the
graph-mode reports (id, question_text, answer_text, extracted_value,
passes_numeric_check, scoring_method, expected_value, expected_unit,
unit_match, compute_time_seconds). Graph-only fields (entry_nodes,
trace_edges, edges_used_count) are emitted as empty/zero so the analyzer
parses both report types without branching. retrieved_atomic_ids is added
for visibility into what the RAG path saw.

Usage:
    python tools/baseline_rag_ablation.py \\
        --questions dataset_v7/_meta/questions_mechanics.md \\
        --output logs/v7.13_validation/rag/mechanics.json

    # Limit run for smoke-test:
    python tools/baseline_rag_ablation.py --questions ... --output ... --limit 2
"""
from __future__ import annotations

import argparse
import datetime as _dt
import json
import logging
import re
import subprocess
import sys
import time
import uuid
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from qdrant_client import QdrantClient
from qdrant_client.http import models as qm

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from cli.query_runner import _score_record, parse_questions_md  # noqa: E402
from llm_client import OllamaClient, OpenAICompatClient, DEFAULT_REASONER_MODEL, DEFAULT_EMBEDDING_MODEL  # noqa: E402
from vector.embeddings import get_embedding_model  # noqa: E402

ATOMIC_ROOT = REPO_ROOT / "dataset_v7"
RAG_QDRANT_PATH = REPO_ROOT / "data" / "qdrant_rag_baseline"
RAG_COLLECTION = "atomic_bodies"

EMBEDDING_MODEL = DEFAULT_EMBEDDING_MODEL
SYNTHESIS_MODEL = DEFAULT_REASONER_MODEL
SYNTHESIS_CTX = 8192  # Larger than the 4096 default — 10 atomic bodies fit.

# mxbai-embed-large has a 512-token context. Math-heavy bodies tokenize
# denser than the 3.5 chars/token rule of thumb (formula symbols, single
# letters, subscripts each become a token). 1200 chars (~340 tokens at
# 3.5 chars/token) leaves enough headroom for the densest atomic bodies
# in the v7.13 corpus to fit. 71/152 atomic bodies exceed this length;
# we truncate the indexed text but keep the full body in the Qdrant
# payload so the retrieved context the synthesis model sees is uncropped.
EMBED_TEXT_MAX_CHARS = 1200

_FRONTMATTER_RE = re.compile(r"^---\n(.*?)\n---\n?(.*)$", re.DOTALL)


# ──────────────────────────────────────────────────────────────────────────────
# Atomic-corpus collection
# ──────────────────────────────────────────────────────────────────────────────

def collect_atomic_files(root: Path) -> List[Path]:
    """Returns the 127 atomic .md files under dataset_v7/, excluding _meta/
    question specs and glossary files (which are not atomic concept nodes)."""
    out: List[Path] = []
    for p in sorted(root.rglob("*.md")):
        if "_meta" in p.parts:
            continue
        if p.name == "glossary.md":
            continue
        if p.name == "README.md":
            continue
        out.append(p)
    return out


def split_frontmatter(text: str) -> Tuple[str, str]:
    """Splits a YAML-frontmatter markdown file into (frontmatter, body)."""
    m = _FRONTMATTER_RE.match(text)
    if not m:
        return "", text
    return m.group(1), m.group(2).lstrip("\n")


def _parse_frontmatter_name(fm: str) -> Optional[str]:
    """Best-effort extraction of the 'name:' field from YAML frontmatter
    without importing yaml (the body content already carries the title)."""
    for line in fm.splitlines():
        line = line.strip()
        if line.startswith("name:"):
            return line.split(":", 1)[1].strip().strip('"').strip("'")
    return None


# ──────────────────────────────────────────────────────────────────────────────
# Qdrant index (build-once, reuse across folders)
# ──────────────────────────────────────────────────────────────────────────────

def _atomic_qdrant_id(file_path: Path) -> str:
    """Deterministic UUID per atomic file so re-runs upsert in place."""
    return str(uuid.uuid5(uuid.NAMESPACE_DNS, f"atomic:{file_path.name}"))


def build_or_load_index(embedding_model: OllamaEmbeddingModel,
                        force_rebuild: bool = False) -> QdrantClient:
    """Builds the atomic-body collection if missing or empty; returns the
    Qdrant client either way.

    The collection is keyed by deterministic UUIDs derived from the file
    name, so repeated runs upsert in place. Set force_rebuild=True to drop
    and re-embed (e.g. after dataset edits)."""
    log = logging.getLogger("RAGAblation.index")
    RAG_QDRANT_PATH.mkdir(parents=True, exist_ok=True)
    client = QdrantClient(path=str(RAG_QDRANT_PATH))

    existing = {c.name for c in client.get_collections().collections}
    if RAG_COLLECTION in existing and force_rebuild:
        log.info("Dropping existing RAG-baseline collection (force rebuild).")
        client.delete_collection(RAG_COLLECTION)
        existing.discard(RAG_COLLECTION)

    if RAG_COLLECTION not in existing:
        # Probe dimension from the embedding model — keeps us in sync with
        # whatever Ollama is serving (mxbai-embed-large → 1024).
        dim = len(embedding_model.encode("dimension probe"))
        client.create_collection(
            collection_name=RAG_COLLECTION,
            vectors_config=qm.VectorParams(size=dim, distance=qm.Distance.COSINE),
        )

    info = client.get_collection(RAG_COLLECTION)
    files = collect_atomic_files(ATOMIC_ROOT)
    if info.points_count >= len(files):
        log.info(f"RAG-baseline index ready: {info.points_count} points for {len(files)} atomic files.")
        return client

    log.info(f"Building RAG-baseline index over {len(files)} atomic files…")
    points: List[qm.PointStruct] = []
    texts: List[str] = []
    metas: List[Dict[str, Any]] = []
    for fp in files:
        raw = fp.read_text(encoding="utf-8")
        fm, body = split_frontmatter(raw)
        name = _parse_frontmatter_name(fm)
        # Prepend the human name (if any) to give the embedding model the
        # canonical concept label up front — the body already contains a
        # header but the first 600 chars dominate the cosine score.
        # Truncate to the embedder's 512-token window (full body still goes
        # into the Qdrant payload so synthesis sees the uncropped text).
        text_for_index = (f"{name}\n\n{body}" if name else body)[:EMBED_TEXT_MAX_CHARS]
        texts.append(text_for_index)
        metas.append({
            "path": str(fp.relative_to(REPO_ROOT)),
            "filename": fp.name,
            "name": name or fp.stem,
            "body": body,
        })

    # Batch through Ollama (the embedding model handles GPU batching internally).
    vectors = embedding_model.encode_batch(texts, batch_size=32)
    for fp, vec, meta in zip(files, vectors, metas):
        points.append(qm.PointStruct(
            id=_atomic_qdrant_id(fp),
            vector=vec,
            payload=meta,
        ))
    client.upsert(collection_name=RAG_COLLECTION, points=points)

    info = client.get_collection(RAG_COLLECTION)
    log.info(f"RAG-baseline index built: {info.points_count} points.")
    return client


def retrieve_atomic_bodies(client: QdrantClient,
                           query_vector: List[float],
                           top_k: int) -> List[Dict[str, Any]]:
    """Returns the top-k atomic-body hits by cosine similarity, each as a dict
    with id, filename, name, body, and score."""
    resp = client.query_points(
        collection_name=RAG_COLLECTION,
        query=query_vector,
        limit=top_k,
        with_payload=True,
    )
    out: List[Dict[str, Any]] = []
    for p in resp.points:
        payload = p.payload or {}
        out.append({
            "id": payload.get("filename", str(p.id)),
            "name": payload.get("name", ""),
            "body": payload.get("body", ""),
            "score": float(p.score),
            "path": payload.get("path", ""),
        })
    return out


# ──────────────────────────────────────────────────────────────────────────────
# RAG synthesis prompt
# ──────────────────────────────────────────────────────────────────────────────

# Just the Final Answer Block contract — pulled verbatim from
# domain_prompts.json reasoning.synthesis_instructions[5]. No evidence
# matrix, no arbitration hierarchy, no contradicts protocol. This is the
# ablation's whole point.
_FINAL_ANSWER_CONTRACT = """\
FINAL ANSWER BLOCK: For any question whose answer is a numeric value with a unit, you MUST end your response with a '### Final Answer' section containing a fenced YAML block. Example:

### Final Answer
```yaml
value: 49.0
unit: "N"
```

Rules: (a) 'value' is a bare float — not a string, not 'approximately 49', not '49 ± 0.1'; a single number. (b) 'unit' is a SymPy-parseable string in double quotes: "N", "m/s**2", "kg", "rad", "s", "" (empty string for dimensionless) — match the corpus si_unit convention. (c) Omit this section entirely for qualitative questions (those asking 'why', 'how', 'what happens when'). (d) The block is in addition to your prose answer, not instead of it. State the answer in prose first, then emit the YAML block as the final section. (e) HEADER IS MANDATORY AND VERBATIM: the exact string '### Final Answer' MUST appear on its own line, immediately preceding the fenced YAML block, with no abbreviation, reformatting, or omission. The parser anchors on this exact header; without it the block is unreachable."""


def build_synthesis_prompt(query: str, hits: List[Dict[str, Any]]) -> str:
    """Constructs the RAG-mode synthesis prompt.

    Structure: reference-material header, k labelled body blocks, the query,
    and the Final Answer Block contract. Deliberately omits everything
    graph-specific so the ablation isolates the value of the graph machinery
    vs. the value of putting atomic content in front of deepseek-r1:14b at all.
    """
    parts: List[str] = []
    parts.append(
        "You are answering a technical question in physics / mathematics / "
        "FPGA engineering. The following knowledge base entries are provided "
        "as reference material. They are independent documents retrieved by "
        "semantic similarity to the query — they are NOT a curated chain of "
        "reasoning."
    )
    parts.append("\n=== REFERENCE MATERIAL ===\n")
    for i, h in enumerate(hits, start=1):
        name = h.get("name") or h.get("id")
        body = h.get("body", "").strip()
        parts.append(f"--- [{i}] {name} (source: {h.get('id')}) ---\n{body}\n")
    parts.append("=== END REFERENCE MATERIAL ===\n")
    parts.append(f"### QUESTION\n{query}\n")
    parts.append(
        "### INSTRUCTIONS\n"
        "Answer the question using only the reference material above. "
        "If the material is insufficient, say so rather than inventing facts. "
        "For numeric questions, end with the Final Answer block per the contract below; "
        "for qualitative questions, omit the block.\n"
    )
    parts.append(_FINAL_ANSWER_CONTRACT)
    return "\n".join(parts)


# ──────────────────────────────────────────────────────────────────────────────
# Per-folder run
# ──────────────────────────────────────────────────────────────────────────────

def _git_commit() -> str:
    try:
        return subprocess.check_output(
            ["git", "rev-parse", "--short", "HEAD"],
            stderr=subprocess.DEVNULL,
        ).decode().strip()
    except Exception:
        return "unknown"


def run_folder(questions_file: Path,
               output_file: Path,
               top_k: int,
               limit: Optional[int] = None) -> None:
    log = logging.getLogger("RAGAblation")
    log.info(f"Loading questions from {questions_file}")
    questions = parse_questions_md(Path(questions_file).read_text(encoding="utf-8"))
    if limit is not None:
        questions = questions[:limit]
    log.info(f"Running {len(questions)} questions (top_k={top_k})")

    embedder = get_embedding_model(EMBEDDING_MODEL)
    index = build_or_load_index(embedder)
    # Uncached, like the original direct OllamaClient; KC_LLM_PROVIDER picks the runtime.
    import os as _os
    _compat = _os.environ.get("KC_LLM_PROVIDER", "ollama").lower() in ("lmstudio", "openai-compat", "openai_compat")
    synth = (OpenAICompatClient if _compat else OllamaClient)(model=SYNTHESIS_MODEL, context_window=SYNTHESIS_CTX)

    records: List[Dict[str, Any]] = []
    for i, q in enumerate(questions, start=1):
        qid = q["id"]
        text = q["question_text"]
        log.info(f"[{i}/{len(questions)}] {qid}: {text[:80]}")
        t0 = time.perf_counter()
        retrieval_s = generation_s = 0.0
        answer_text = ""
        retrieved: List[Dict[str, Any]] = []
        errors: List[str] = []
        try:
            tr0 = time.perf_counter()
            qv = embedder.encode(text)
            retrieved = retrieve_atomic_bodies(index, qv, top_k=top_k)
            retrieval_s = time.perf_counter() - tr0

            prompt = build_synthesis_prompt(text, retrieved)
            tg0 = time.perf_counter()
            answer_text = synth.generate(prompt, json_mode=False)
            generation_s = time.perf_counter() - tg0
        except Exception as exc:
            errors.append(f"{type(exc).__name__}: {exc}")
            log.exception(f"Query {qid} failed")

        elapsed = time.perf_counter() - t0
        record: Dict[str, Any] = dict(q)
        record.update({
            "answer_text": answer_text,
            "intent": "rag_baseline_v7.13",
            "entry_nodes": [],  # graph-only — empty in RAG mode
            "trace_edges": [],  # graph-only — empty in RAG mode
            "edges_used_count": 0,
            "retrieved_atomic_ids": [h["id"] for h in retrieved],
            "retrieval_seconds": round(retrieval_s, 3),
            "generation_seconds": round(generation_s, 3),
            "compute_time_seconds": round(elapsed, 3),
            "errors": errors,
        })
        _score_record(record, answer_text)
        records.append(record)
        log.info(f"  → {elapsed:.1f}s (retrieval {retrieval_s:.1f}s, gen {generation_s:.1f}s)  "
                 f"scoring_method={record.get('scoring_method')}  pass={record.get('passes_numeric_check')}")

    report = {
        "question_file": str(questions_file),
        "run_timestamp": _dt.datetime.utcnow().strftime("%Y-%m-%dT%H:%M:%SZ"),
        "git_commit": _git_commit(),
        "mode": "rag_baseline",
        "ablation_config": {
            "embedding_model": EMBEDDING_MODEL,
            "synthesis_model": SYNTHESIS_MODEL,
            "synthesis_context_window": SYNTHESIS_CTX,
            "top_k": top_k,
            "atomic_corpus_size": len(collect_atomic_files(ATOMIC_ROOT)),
        },
        "questions": records,
    }
    output_file.parent.mkdir(parents=True, exist_ok=True)
    output_file.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    log.info(f"Wrote {output_file} ({len(records)} questions).")


def main() -> int:
    parser = argparse.ArgumentParser(description="Baseline RAG ablation runner")
    parser.add_argument("--questions", help="Path to questions .md file")
    parser.add_argument("--output", help="Path to write per-folder JSON report")
    parser.add_argument("--top-k", type=int, default=10, help="Atomic files to retrieve (default 10)")
    parser.add_argument("--limit", type=int, default=None,
                        help="Only run the first N questions (smoke testing)")
    parser.add_argument("--build-index-only", action="store_true",
                        help="Build/refresh the atomic-body Qdrant index and exit. "
                             "Does not require --questions/--output. Use after corpus changes "
                             "(e.g. rm -rf data/qdrant_rag_baseline && python ... --build-index-only).")
    parser.add_argument("--log-level", default="INFO")
    args = parser.parse_args()

    logging.basicConfig(
        level=args.log_level,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
        datefmt="%H:%M:%S",
    )

    if args.build_index_only:
        embedder = get_embedding_model(EMBEDDING_MODEL)
        build_or_load_index(embedder)
        return 0

    if not (args.questions and args.output):
        parser.error("--questions and --output are required unless --build-index-only is set")

    run_folder(Path(args.questions), Path(args.output),
               top_k=args.top_k, limit=args.limit)
    return 0


if __name__ == "__main__":
    sys.exit(main())
