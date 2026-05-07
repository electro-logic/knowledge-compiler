"""
System initialisation and data-loading helpers for the web UI.

load_system() is a Streamlit cached resource — it boots the LLM clients,
graph/vector stores, and reasoning engine exactly once per process.
load_graph_data() is a short-TTL cached query that keeps the graph view
fresh without hammering SQLite on every Streamlit re-run.

# TODO(v6.8): Expose a /healthz-style sidebar indicator that pings Ollama
# and shows model load status so users know if the engine is warming up.
"""
import json
import os
import sqlite3
from typing import Dict, List, Tuple

import streamlit as st

from extraction.prompt_templates import IRPrompts
from glossary_loader import GlossaryLoader
from graph.sqlite_store import SQLiteGraphStore
from llm_client import get_llm
from pipeline.compile import KnowledgeCompiler
from reasoner import ReasoningEngine
from vector.embeddings import OllamaEmbeddingModel
from vector.qdrant_store import QdrantVectorStore
from ui.constants import (
    DB_DIR, DATASET_DIR,
    EXTRACTION_MODEL, REASONER_MODEL, EMBEDDING_MODEL,
)


@st.cache_resource
def load_system() -> Tuple[SQLiteGraphStore, ReasoningEngine, str]:
    """Boots all engine components and returns (graph_store, reasoner, lexicon).

    Cached as a Streamlit resource so expensive LLM initialisation and model
    pulls only happen once per server process. Failures show an actionable
    error with a retry button instead of a raw traceback.
    """
    sqlite_path = os.path.join(DB_DIR, "knowledge_compiler.db")
    qdrant_path = os.path.join(DB_DIR, "qdrant_data")

    try:
        lexicon = _load_lexicon()

        extraction_llm = get_llm(
            provider="ollama", model=EXTRACTION_MODEL, context_window=6144
        )
        reasoning_llm = get_llm(
            provider="ollama", model=REASONER_MODEL, context_window=8192
        )
        embedding = OllamaEmbeddingModel(model_name=EMBEDDING_MODEL)
        prompt_manager = IRPrompts(config_path="./domain_prompts.json")
        graph_store = SQLiteGraphStore(db_path=sqlite_path)

        try:
            vector_store = QdrantVectorStore(
                embedding_model=embedding, storage_path=qdrant_path
            )
        except Exception as q_err:
            if "already accessed" in str(q_err):
                st.error(
                    "Qdrant is locked by another process. "
                    "Close all other instances of the app and retry."
                )
                st.stop()
            raise

        # extractor=None is intentional: the web UI only runs reasoning, not ingestion.
        compiler = KnowledgeCompiler(
            extractor=None, graph_store=graph_store, vector_store=vector_store
        )
        reasoner = ReasoningEngine(
            llm_client=reasoning_llm,
            analysis_llm_client=extraction_llm,
            compiler=compiler,
            prompt_manager=prompt_manager,
        )
        return graph_store, reasoner, lexicon

    except Exception as err:
        st.error(f"**Initialisation failed:** {err}")
        if st.button("Clear cache and retry"):
            st.cache_resource.clear()
            st.rerun()
        st.stop()


@st.cache_data(ttl=30)
def load_graph_data(db_path: str) -> Tuple[Dict, List]:
    """Reads nodes and edges from SQLite. Cached for 30 s to stay fresh.

    Returns (nodes_dict, edges_list) where nodes_dict is keyed by node ID.
    """
    conn = sqlite3.connect(db_path)
    cur = conn.cursor()

    cur.execute("SELECT id, type, data FROM nodes")
    nodes: Dict[str, dict] = {}
    for nid, ntype, raw in cur.fetchall():
        meta = json.loads(raw) if raw else {}
        meta["_type"] = ntype
        nodes[nid] = meta

    cur.execute(
        "SELECT id, source, target, relation, weight, citation_count, data FROM edges"
    )
    edges: List[dict] = []
    for eid, src, tgt, rel, wt, cites, raw in cur.fetchall():
        edges.append({
            "id": eid, "source": src, "target": tgt,
            "relation": rel, "weight": float(wt), "citations": int(cites),
            "meta": json.loads(raw) if raw else {},
        })

    conn.close()
    return nodes, edges


def get_distinct_domains(nodes: dict) -> List[str]:
    """Returns sorted unique domain values present in the loaded graph.

    Used by the sidebar to populate the domain multiselect dynamically rather
    than from a hardcoded list — the corpus is no longer FPGA-only.
    """
    return sorted({
        meta.get("domain") for meta in nodes.values()
        if meta.get("domain")
    })


def compute_statistics(nodes: dict, edges: list, raw_stats: dict) -> dict:
    """Aggregates node/edge metadata into counts suitable for bar charts."""
    type_counts: Dict[str, int] = {}
    domain_counts: Dict[str, int] = {}
    for meta in nodes.values():
        t = meta.get("_type", "concept")
        type_counts[t] = type_counts.get(t, 0) + 1
        d = meta.get("domain", "digital_logic")
        domain_counts[d] = domain_counts.get(d, 0) + 1

    rel_counts: Dict[str, int] = {}
    for e in edges:
        r = e["relation"]
        rel_counts[r] = rel_counts.get(r, 0) + 1

    top_edges = sorted(
        edges, key=lambda x: (x["citations"], x["weight"]), reverse=True
    )[:15]

    return {
        "type_counts": type_counts,
        "domain_counts": domain_counts,
        "rel_counts": rel_counts,
        "top_edges": top_edges,
        "raw": raw_stats,
    }


# ── Private ───────────────────────────────────────────────────────────────────

def _load_lexicon() -> str:
    """Loads the glossary lexicon string if the file exists."""
    glossary_path = os.path.join(DATASET_DIR, "glossary.md")
    if not os.path.exists(glossary_path):
        return ""
    return GlossaryLoader(glossary_path).load_lexicon(
        strip_comments=True, terms_only=False
    )
