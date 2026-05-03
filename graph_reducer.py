"""
graph_reducer.py — Reduce phase of the Knowledge Graph Cloud Pipeline.

Loads all batch JSON files produced by cloud_mapper.py (or any other mapper
that emits IRBatch-compatible JSON), resolves synonym groups, and commits the
densified graph to SQLite + Qdrant.

Synonym resolution happens in two independent passes:
  1. Alias arrays     — exact string-match via the aliases[] field on every node.
  2. Vector clustering — cosine similarity via sentence-transformers; nodes above
                         the merge threshold are hard-merged; nodes in the soft
                         band get a "similar_to" edge.

All merges are applied in-memory before any DB write, so the database receives
a clean, deduplicated graph on the first write.

Usage:
    python graph_reducer.py \\
        --batches graph_batches/ \\
        --db      ./data \\
        [--merge-threshold 0.95] \\
        [--edge-threshold  0.85] \\
        [--embedding-model all-MiniLM-L6-v2] \\
        [--no-vector]
        [--embedding-backend ollama --ollama-model mxbai-embed-large]
"""

import argparse
import hashlib
import json
import logging
import math
import re
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple

import numpy as np

from graph.sqlite_store import SQLiteGraphStore
from vector.qdrant_store import QdrantVectorStore
from vector.embeddings import OllamaEmbeddingModel

# ── Logging ────────────────────────────────────────────────────────────────────
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s  %(levelname)-8s  %(name)s  %(message)s",
    handlers=[logging.StreamHandler(sys.stdout)],
)
logger = logging.getLogger("graph_reducer")

_NULL_SENTINELS = {"none", "null", "unknown", "n/a", "undefined", ""}


# ── Helpers ────────────────────────────────────────────────────────────────────

def _norm(s: str) -> str:
    """Lowercases and collapses non-alphanumeric runs to a single space."""
    return re.sub(r"[^a-z0-9]+", " ", s.lower()).strip()


def _node_text(node: Dict[str, Any]) -> str:
    """Builds a single text string from the most semantically-rich node fields."""
    parts = [
        node.get("name", ""),
        node.get("description", ""),
        node.get("problem", ""),
        node.get("symptom", ""),
        node.get("solution", ""),
    ]
    return " | ".join(p for p in parts if p)


def _edge_id(src: str, rel: str, tgt: str) -> str:
    return hashlib.md5(f"{src}_{rel}_{tgt}".encode()).hexdigest()[:12]


# ── Phase 1: Load batches ──────────────────────────────────────────────────────

def load_batches(
    batches_dir: Path,
) -> Tuple[Dict[str, Dict], Dict[str, Dict], Dict[str, Dict], List[Dict]]:
    """Loads all validated batch files from *batches_dir*.

    Returns (concepts, patterns, failures, relations) as flat dicts/lists.
    Duplicate node IDs across batches are resolved by last-write-wins — a later
    batch with the same id overwrites an earlier one (same concept, richer data).
    Null-sentinel node IDs and relation endpoints are silently dropped.
    """
    concepts:  Dict[str, Dict] = {}
    patterns:  Dict[str, Dict] = {}
    failures:  Dict[str, Dict] = {}
    relations: List[Dict]       = []

    # Accept both cloud_mapper output and legacy dataset_cloud JSONs
    batch_files = sorted(
        p for p in batches_dir.glob("*.json")
        if "_raw" not in p.name
    )
    if not batch_files:
        logger.warning(f"No batch files in {batches_dir}")
        return concepts, patterns, failures, relations

    logger.info(f"Loading {len(batch_files)} batch file(s)...")
    for bf in batch_files:
        try:
            data = json.loads(bf.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError) as exc:
            logger.error(f"Cannot load {bf.name}: {exc}")
            continue

        source_label = bf.name
        for c in data.get("concepts", []):
            nid = str(c.get("id", "")).strip()
            if nid and _norm(nid) not in _NULL_SENTINELS:
                c["_source_file"] = source_label
                concepts[nid] = c

        for p in data.get("patterns", []):
            nid = str(p.get("id", "")).strip()
            if nid and _norm(nid) not in _NULL_SENTINELS:
                p["_source_file"] = source_label
                patterns[nid] = p

        for f in data.get("failures", []):
            nid = str(f.get("id", "")).strip()
            if nid and _norm(nid) not in _NULL_SENTINELS:
                f["_source_file"] = source_label
                failures[nid] = f

        for r in data.get("relations", []):
            src = str(r.get("source", "")).strip().lower()
            tgt = str(r.get("target", "")).strip().lower()
            if src not in _NULL_SENTINELS and tgt not in _NULL_SENTINELS:
                r["_source_file"] = source_label
                relations.append(r)

    n_nodes = len(concepts) + len(patterns) + len(failures)
    logger.info(
        f"Loaded {n_nodes} nodes "
        f"({len(concepts)} concepts / {len(patterns)} patterns / {len(failures)} failures), "
        f"{len(relations)} relations."
    )
    return concepts, patterns, failures, relations


# ── Phase 2: Alias resolution ──────────────────────────────────────────────────

def resolve_aliases(
    concepts: Dict[str, Dict],
    patterns: Dict[str, Dict],
    failures: Dict[str, Dict],
) -> List[Tuple[str, str]]:
    """Returns (keep_id, drop_id) pairs found via aliases[] arrays.

    A merge is declared when node A has an alias whose normalised form matches
    the normalised primary name of node B.  Node B (the one being named directly)
    is kept as canonical; node A is dropped.
    """
    all_nodes = {**concepts, **patterns, **failures}

    # name_norm → node_id  (first-seen wins for ties)
    name_index: Dict[str, str] = {}
    for nid, node in all_nodes.items():
        norm = _norm(str(node.get("name") or nid))
        if norm:
            name_index.setdefault(norm, nid)

    pairs: List[Tuple[str, str]] = []
    seen:  Set[Tuple[str, str]] = set()

    for nid, node in all_nodes.items():
        aliases   = node.get("aliases") or []
        own_norm  = _norm(str(node.get("name") or nid))
        for alias in aliases:
            alias_norm = _norm(str(alias))
            if not alias_norm or alias_norm == own_norm:
                continue
            target_id = name_index.get(alias_norm)
            if target_id is None or target_id == nid:
                continue
            pair = (min(nid, target_id), max(nid, target_id))
            if pair not in seen:
                seen.add(pair)
                # Keep the node whose primary name matches the alias (more canonical)
                pairs.append((target_id, nid))

    logger.info(f"Alias resolution: {len(pairs)} merge pair(s) identified.")
    return pairs


# ── Phase 3: Vector clustering ─────────────────────────────────────────────────

def vector_cluster(
    concepts: Dict[str, Dict],
    patterns: Dict[str, Dict],
    failures: Dict[str, Dict],
    already_dropped: Set[str],
    merge_threshold: float = 0.95,
    edge_threshold:  float = 0.85,
    model_name:      str   = "all-MiniLM-L6-v2",
    backend:         str   = "sentence_transformers",
    ollama_model:    str   = "mxbai-embed-large",
) -> Tuple[List[Tuple[str, str]], List[Tuple[str, str, float]]]:
    """Finds synonym pairs by cosine similarity.

    Returns:
        merge_pairs — (keep_id, drop_id) for score >= merge_threshold
        edge_pairs  — (id_a, id_b, score) for edge_threshold <= score < merge_threshold
    """
    active_nodes: Dict[str, Dict] = {
        nid: node
        for d in (concepts, patterns, failures)
        for nid, node in d.items()
        if nid not in already_dropped
    }
    if len(active_nodes) < 2:
        logger.info("Vector clustering: fewer than 2 active nodes — skipped.")
        return [], []

    node_ids = list(active_nodes.keys())
    texts    = [_node_text(active_nodes[nid]) for nid in node_ids]

    # ── Load embedding model ──────────────────────────────────────────────────
    if backend == "sentence_transformers":
        try:
            from sentence_transformers import SentenceTransformer  # type: ignore
            logger.info(f"Vector clustering: encoding {len(node_ids)} nodes with '{model_name}'...")
            st = SentenceTransformer(model_name)
            embeddings = np.array(
                st.encode(texts, batch_size=64, show_progress_bar=True, normalize_embeddings=True),
                dtype=np.float32,
            )
        except ImportError:
            logger.error(
                "sentence-transformers is not installed.\n"
                "  pip install sentence-transformers\n"
                "Or pass --no-vector to skip, or --embedding-backend ollama."
            )
            return [], []
    else:
        # Ollama backend — requires Ollama server to be running
        try:
            logger.info(f"Vector clustering: encoding {len(node_ids)} nodes via Ollama/{ollama_model}...")
            emb_model  = OllamaEmbeddingModel(model_name=ollama_model)
            vecs       = emb_model.encode_batch(texts)
            embeddings = np.array(vecs, dtype=np.float32)
            # L2-normalise for cosine via dot product
            norms = np.linalg.norm(embeddings, axis=1, keepdims=True)
            norms[norms == 0] = 1.0
            embeddings /= norms
        except Exception as exc:
            logger.error(f"Ollama encoding failed ({exc}). Skipping vector clustering.")
            return [], []

    # ── Chunked pairwise cosine similarity ────────────────────────────────────
    merge_pairs: List[Tuple[str, str]]        = []
    edge_pairs:  List[Tuple[str, str, float]] = []
    seen:        Set[Tuple[str, str]]         = set()
    chunk = 256

    for i in range(0, len(node_ids), chunk):
        block = embeddings[i : i + chunk]       # (chunk, dim)
        sims  = block @ embeddings.T            # (chunk, N)  — cosine via dot
        for local_i, row in enumerate(sims):
            global_i = i + local_i
            for j in range(global_i + 1, len(node_ids)):
                score = float(row[j])
                if score < edge_threshold:
                    continue
                id_a = node_ids[global_i]
                id_b = node_ids[j]
                pair = (min(id_a, id_b), max(id_a, id_b))
                if pair in seen:
                    continue
                seen.add(pair)
                if score >= merge_threshold:
                    merge_pairs.append((id_a, id_b))
                else:
                    edge_pairs.append((id_a, id_b, score))

    logger.info(
        f"Vector clustering: {len(merge_pairs)} hard-merge pair(s) (≥{merge_threshold}), "
        f"{len(edge_pairs)} similar_to pair(s) ({edge_threshold}–{merge_threshold})."
    )
    return merge_pairs, edge_pairs


# ── Phase 4: Apply merges in memory ───────────────────────────────────────────

def apply_merges(
    concepts:    Dict[str, Dict],
    patterns:    Dict[str, Dict],
    failures:    Dict[str, Dict],
    relations:   List[Dict],
    merge_pairs: List[Tuple[str, str]],
) -> Tuple[Dict[str, Dict], Dict[str, Dict], Dict[str, Dict], List[Dict], int]:
    """Merges (keep, drop) pairs into the in-memory node/edge dicts.

    All merges happen before any DB write, so the database receives a clean graph.
    Returns updated (concepts, patterns, failures, relations, n_merged).
    """
    if not merge_pairs:
        return concepts, patterns, failures, relations, 0

    # Build a redirect map, resolving chains (A→B→C becomes A→C)
    redirect: Dict[str, str] = {}
    for keep_id, drop_id in merge_pairs:
        # Walk the chain for keep_id
        canon = keep_id
        while canon in redirect:
            canon = redirect[canon]
        redirect[drop_id] = canon

    # Remove dropped nodes from all dicts
    for node_dict in (concepts, patterns, failures):
        for drop_id in list(redirect.keys()):
            node_dict.pop(drop_id, None)

    # Redirect relation endpoints
    for rel in relations:
        rel["source"] = redirect.get(rel["source"], rel["source"])
        rel["target"] = redirect.get(rel["target"], rel["target"])

    # Remove self-loops created by merges
    relations = [r for r in relations if r["source"] != r["target"]]

    # Deduplicate: keep highest-confidence relation per (source, relation, target)
    best: Dict[Tuple, Dict] = {}
    for rel in relations:
        key = (rel["source"], rel.get("relation", ""), rel["target"])
        if key not in best or rel.get("confidence", 0) > best[key].get("confidence", 0):
            best[key] = rel
    relations = list(best.values())

    n_merged = len(redirect)
    logger.info(f"In-memory merge: {n_merged} nodes removed, "
                f"{len(relations)} relations after deduplication.")
    return concepts, patterns, failures, relations, n_merged


# ── Phase 5: Commit to stores ──────────────────────────────────────────────────

def commit(
    concepts:    Dict[str, Dict],
    patterns:    Dict[str, Dict],
    failures:    Dict[str, Dict],
    relations:   List[Dict],
    edge_pairs:  List[Tuple[str, str, float]],
    sqlite_path: str,
    qdrant_path: str,
    ollama_model: str = "mxbai-embed-large",
) -> None:
    """Writes the densified graph to SQLite and Qdrant."""
    graph_store = SQLiteGraphStore(db_path=sqlite_path)

    try:
        emb_model    = OllamaEmbeddingModel(model_name=ollama_model)
        vector_store = QdrantVectorStore(
            embedding_model=emb_model, storage_path=qdrant_path
        )
        use_qdrant = True
    except Exception as exc:
        logger.warning(f"Qdrant/Ollama init failed ({exc}) — committing to SQLite only.")
        use_qdrant   = False
        vector_store = None

    # ── Nodes ─────────────────────────────────────────────────────────────────
    all_node_tuples = []
    for ntype, node_dict in [("concept", concepts), ("pattern", patterns), ("failure", failures)]:
        for nid, data in node_dict.items():
            all_node_tuples.append((nid, data, ntype))

    logger.info(f"Committing {len(all_node_tuples)} nodes to SQLite...")
    graph_store.upsert_nodes_batch(all_node_tuples)

    if use_qdrant:
        logger.info("Committing nodes to Qdrant...")
        vector_store.upsert_nodes_batch(all_node_tuples)

    # ── Relations ─────────────────────────────────────────────────────────────
    logger.info(f"Committing {len(relations)} relations...")
    for rel in relations:
        src = rel.get("source", "")
        tgt = rel.get("target", "")
        r   = rel.get("relation", "")
        eid = _edge_id(src, r, tgt)

        existing = graph_store.get_edge(eid)
        if existing:
            sources  = set(json.loads(existing.get("source_files", "[]") or "[]"))
            sf_label = rel.get("_source_file", "graph_reducer")
            sources.add(sf_label)
            n_cite   = existing["citation_count"] + 1
            boost    = math.log1p(len(sources)) / math.log1p(5)
            new_w    = min(1.0, rel.get("confidence", 0.7) * (1.0 + 0.2 * boost))
            graph_store.update_edge_consensus(
                eid, weight=new_w,
                citation_count=n_cite,
                source_files=json.dumps(sorted(sources)),
            )
        else:
            sf_label = rel.get("_source_file", "graph_reducer")
            graph_store.insert_edge({
                "id":            eid,
                "source":        src,
                "target":        tgt,
                "relation":      r,
                "weight":        rel.get("confidence", 0.7),
                "confidence":    rel.get("confidence", 0.7),
                "reasoning":     rel.get("reasoning", ""),
                "context_scope": rel.get("context_scope", "Universal"),
                "citation_count": 1,
                "source_files":  json.dumps([sf_label]),
                "data":          json.dumps(rel),
            })

    # ── similar_to edges from vector clustering ────────────────────────────────
    logger.info(f"Inserting {len(edge_pairs)} similar_to edges from vector clustering...")
    for id_a, id_b, score in edge_pairs:
        eid = _edge_id(id_a, "similar_to", id_b)
        if not graph_store.get_edge(eid):
            graph_store.insert_edge({
                "id":             eid,
                "source":         id_a,
                "target":         id_b,
                "relation":       "similar_to",
                "weight":         round(score, 4),
                "confidence":     round(score, 4),
                "reasoning":      f"Vector cosine similarity: {score:.3f}",
                "context_scope":  "Universal",
                "citation_count": 1,
                "source_files":   json.dumps(["graph_reducer_vector_cluster"]),
                "data":           "{}",
            })

    stats = graph_store.get_connectivity_stats()
    logger.info(
        f"Reduce phase complete — "
        f"{stats['total_nodes']} nodes, {stats['total_edges']} edges, "
        f"{stats['isolated_count']} isolated nodes."
    )


# ── CLI entry point ────────────────────────────────────────────────────────────

def main() -> None:
    parser = argparse.ArgumentParser(
        description="Graph Reduce phase — merge synonyms and commit to SQLite + Qdrant."
    )
    parser.add_argument("--batches",    default="graph_batches", help="Batch JSON directory")
    parser.add_argument("--db",         default="./data",        help="Database root directory")
    parser.add_argument("--merge-threshold", type=float, default=0.95,
                        help="Cosine score for hard node merge (default 0.95)")
    parser.add_argument("--edge-threshold",  type=float, default=0.85,
                        help="Cosine score for similar_to edge (default 0.85)")
    parser.add_argument("--embedding-model", default="all-MiniLM-L6-v2",
                        help="sentence-transformers model name (default all-MiniLM-L6-v2)")
    parser.add_argument("--no-vector",  action="store_true",
                        help="Skip vector clustering (alias resolution only)")
    parser.add_argument("--embedding-backend", choices=["sentence_transformers", "ollama"],
                        default="sentence_transformers",
                        help="Embedding backend for vector clustering (default sentence_transformers)")
    parser.add_argument("--ollama-model", default="mxbai-embed-large",
                        help="Ollama embedding model (used when --embedding-backend=ollama)")
    args = parser.parse_args()

    batches_dir = Path(args.batches)
    sqlite_path = str(Path(args.db) / "knowledge_compiler.db")
    qdrant_path = str(Path(args.db) / "qdrant_data")
    Path(args.db).mkdir(parents=True, exist_ok=True)

    # ── Phase 1: Load ──────────────────────────────────────────────────────────
    concepts, patterns, failures, relations = load_batches(batches_dir)
    if not (concepts or patterns or failures):
        logger.error("No nodes loaded — nothing to commit.")
        sys.exit(1)

    # ── Phase 2: Alias resolution ──────────────────────────────────────────────
    alias_pairs = resolve_aliases(concepts, patterns, failures)

    # ── Phase 3: Vector clustering ─────────────────────────────────────────────
    if args.no_vector:
        vector_merge_pairs: List[Tuple[str, str]]        = []
        edge_pairs:         List[Tuple[str, str, float]] = []
        logger.info("Vector clustering skipped (--no-vector).")
    else:
        dropped_by_alias = {drop for _, drop in alias_pairs}
        vector_merge_pairs, edge_pairs = vector_cluster(
            concepts, patterns, failures,
            already_dropped=dropped_by_alias,
            merge_threshold=args.merge_threshold,
            edge_threshold=args.edge_threshold,
            model_name=args.embedding_model,
            backend=args.embedding_backend,
            ollama_model=args.ollama_model,
        )

    # ── Phase 4: Apply all merges in memory ────────────────────────────────────
    all_merge_pairs = alias_pairs + vector_merge_pairs
    concepts, patterns, failures, relations, n_merged = apply_merges(
        concepts, patterns, failures, relations, all_merge_pairs
    )
    logger.info(f"Total nodes merged: {n_merged} ({len(alias_pairs)} alias, "
                f"{len(vector_merge_pairs)} vector).")

    # ── Phase 5: Commit ────────────────────────────────────────────────────────
    commit(
        concepts, patterns, failures, relations, edge_pairs,
        sqlite_path=sqlite_path,
        qdrant_path=qdrant_path,
        ollama_model=args.ollama_model,
    )


if __name__ == "__main__":
    main()
