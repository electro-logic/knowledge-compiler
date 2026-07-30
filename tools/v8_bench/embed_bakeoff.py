#!/usr/bin/env python3
"""Embedder bake-off: which local embedding model retrieves the right atomic?

Why this exists. Every graph-vs-RAG comparison KC has run shares one component:
the embedder. v7.13's RAG baseline used mxbai-embed-large, whose 512-token
window forced the index to truncate each atomic to its first 1800 characters —
a documented confound. v7.14 then showed retrieval quality is the binding
constraint on graph mode too (entry-node selection missed every bridge). So the
embedder must be chosen on measured retrieval, then FROZEN and shared by both
modes before Phase 2 runs. This script is that measurement.

Design — the descriptive-probe test (primary, 152 automatic queries):
  index  = each atomic's body with YAML frontmatter stripped (what RAG indexes)
  query  = that atomic's body sentences 2..4, with every occurrence of its own
           name and aliases masked to "this concept"
  gold   = the atomic the probe came from
The mask is the point. Querying with the concept's name is a lexical-overlap
freebie that saturates at 100% and discriminates nothing — the exact ceiling
effect that made the v7.13 benchmark unable to answer its own question. Masking
forces a semantic match on description alone, which is the regime v7.14 showed
KC actually fails in ("near-threshold voltage", "Michaelis-Menten" phrased
descriptively were never retrieved).

Secondary (4 hand-labelled queries): the v7.14 cross-pillar sub-questions with
the bridge atomics that REPORT.md documents each one needed. Small, but it is
real labelled data in exactly the Phase-2 regime.

Metrics: recall@1, recall@5, recall@10, MRR@10, index build time, query latency.
No synthesis, no LLM — retrieval only, so it is cheap and CPU-friendly.

Usage:
  python tools/v8_bench/embed_bakeoff.py --models text-embedding-mxbai-embed-large-v1,text-embedding-bge-m3
"""
import argparse
import json
import re
import sys
import time
from pathlib import Path

import numpy as np

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))

from vector.embeddings import OpenAICompatEmbeddingModel  # noqa: E402

DATASET = REPO / "dataset_v7"
OUT = REPO / "logs/v8/phase1/embed_bakeoff.json"

# Models whose training expects an instruction-prefixed query. Applied to the
# QUERY side only, per each model's own documentation; documents stay bare.
QUERY_PREFIX = {
    "qwen3-embedding-0.6b": "Instruct: Given a technical question, retrieve the passage that explains it\nQuery: ",
    "qwen3-embedding-8b": "Instruct: Given a technical question, retrieve the passage that explains it\nQuery: ",
    "text-embedding-gte-qwen2-7b-instruct": "Instruct: Given a technical question, retrieve the passage that explains it\nQuery: ",
}

# v7.14 cross-pillar labels, transcribed from logs/v7.14/REPORT.md's
# "expected bridge" table. Each query lists the atomics that answering it needs.
CROSS_PILLAR = [
    {"q": "In a sub-threshold-biased latch, what sets the regenerative time constant, and how does operating near the threshold voltage change it?",
     "gold": ["03.02.05.0005", "03.01.01.0143", "03.02.05.0004", "03.02.05.0001"]},
    {"q": "What quantum-mechanical phenomenon explains why current leaks through a very thin gate insulator, and how does the leakage scale with its thickness?",
     "gold": ["03.02.05.0003", "02.04.0002"]},
    {"q": "Which mechanical system is the closest analogue of a cross-coupled latch's unstable equilibrium, and what is its time constant?",
     "gold": ["03.01.01.0143", "01.01.02.0444", "02.01.0035"]},
    {"q": "An enzyme approaching saturation and a metastable latch settling both follow first-order relaxation. What sets the enzymatic time constant?",
     "gold": ["02.07.0003", "01.01.02.0445", "03.01.01.0143"]},
]


def atomics() -> list[dict]:
    """Every atomic file: node_id, name, aliases, body (frontmatter stripped)."""
    out = []
    for path in sorted(DATASET.rglob("*.md")):
        if "_meta" in path.parts or path.name == "glossary.md":
            continue
        text = path.read_text(encoding="utf-8")
        if not text.startswith("---"):
            continue
        parts = text.split("---", 2)
        if len(parts) < 3:
            continue
        fm, body = parts[1], parts[2].strip()
        nid = re.search(r'^node_id:\s*"?([\d.]+)"?', fm, re.M)
        name = re.search(r'^name:\s*"?(.+?)"?\s*$', fm, re.M)
        aliases = re.findall(r"^\s+-\s+(.+?)\s*$", fm.split("aliases:")[1].split("sources:")[0], re.M) \
            if "aliases:" in fm and "sources:" in fm else []
        if not nid or not name or len(body) < 200:
            continue
        out.append({"node_id": nid.group(1), "name": name.group(1),
                    "aliases": [a.strip() for a in aliases], "body": body, "path": str(path)})
    return out


def descriptive_probe(atom: dict) -> str | None:
    """Body sentences 2..4 with the atomic's own name and aliases masked out."""
    prose = "\n".join(ln for ln in atom["body"].splitlines()
                      if ln.strip() and not ln.lstrip().startswith(("#", "-", "*", "|", ">", "`")))
    sentences = re.split(r"(?<=[.!?])\s+", prose)
    probe = " ".join(sentences[1:4]).strip()
    if len(probe) < 120:
        probe = " ".join(sentences[:4]).strip()
    if len(probe) < 80:
        return None
    for term in sorted([atom["name"]] + atom["aliases"], key=len, reverse=True):
        if len(term) > 2:
            probe = re.sub(re.escape(term), "this concept", probe, flags=re.I)
    return probe


def rank_metrics(sim: np.ndarray, gold_idx: list[list[int]]) -> dict:
    """recall@k and MRR@10 given a (queries x docs) similarity matrix."""
    r1 = r5 = r10 = 0
    mrr = 0.0
    for qi, gold in enumerate(gold_idx):
        order = np.argsort(-sim[qi])
        ranks = [int(np.where(order == g)[0][0]) for g in gold if g >= 0]
        if not ranks:
            continue
        best = min(ranks)
        r1 += best < 1
        r5 += best < 5
        r10 += best < 10
        mrr += 1.0 / (best + 1) if best < 10 else 0.0
    n = len(gold_idx)
    return {"recall@1": r1 / n, "recall@5": r5 / n, "recall@10": r10 / n, "mrr@10": mrr / n}


def run_model(model: str, docs: list[dict], probes: list[tuple[int, str]]) -> dict:
    print(f"\n=== {model} ===", flush=True)
    emb = OpenAICompatEmbeddingModel(model_name=model, timeout=300)
    prefix = QUERY_PREFIX.get(model, "")

    t0 = time.perf_counter()
    doc_vecs = np.array(emb.encode_batch([d["body"] for d in docs], batch_size=16), dtype=np.float32)
    index_s = time.perf_counter() - t0
    if doc_vecs.ndim != 2 or doc_vecs.shape[0] != len(docs):
        return {"model": model, "ok": False, "error": f"bad doc matrix {doc_vecs.shape}"}
    doc_vecs /= (np.linalg.norm(doc_vecs, axis=1, keepdims=True) + 1e-9)
    print(f"  indexed {len(docs)} atomics in {index_s:.1f}s, dim={doc_vecs.shape[1]}", flush=True)

    t0 = time.perf_counter()
    q_vecs = np.array(emb.encode_batch([prefix + p for _, p in probes], batch_size=16), dtype=np.float32)
    probe_s = time.perf_counter() - t0
    q_vecs /= (np.linalg.norm(q_vecs, axis=1, keepdims=True) + 1e-9)
    primary = rank_metrics(q_vecs @ doc_vecs.T, [[i] for i, _ in probes])

    id_to_idx = {d["node_id"]: i for i, d in enumerate(docs)}
    cp_vecs = np.array(emb.encode_batch([prefix + c["q"] for c in CROSS_PILLAR], batch_size=8), dtype=np.float32)
    cp_vecs /= (np.linalg.norm(cp_vecs, axis=1, keepdims=True) + 1e-9)
    cp_gold = [[id_to_idx.get(g, -1) for g in c["gold"]] for c in CROSS_PILLAR]
    cross = rank_metrics(cp_vecs @ doc_vecs.T, cp_gold)

    # How many of each cross-pillar question's gold atomics land in the top 10
    cp_sim = cp_vecs @ doc_vecs.T
    coverage = []
    for qi, gold in enumerate(cp_gold):
        top10 = set(np.argsort(-cp_sim[qi])[:10].tolist())
        present = [docs[g]["node_id"] for g in gold if g >= 0 and g in top10]
        coverage.append({"q": CROSS_PILLAR[qi]["q"][:60], "gold_n": len([g for g in gold if g >= 0]),
                         "in_top10": len(present), "found": present})

    print(f"  descriptive-probe  R@1 {primary['recall@1']:.3f}  R@5 {primary['recall@5']:.3f}  "
          f"R@10 {primary['recall@10']:.3f}  MRR {primary['mrr@10']:.3f}", flush=True)
    print(f"  cross-pillar(4)    R@1 {cross['recall@1']:.3f}  R@10 {cross['recall@10']:.3f}  "
          f"gold-in-top10 {sum(c['in_top10'] for c in coverage)}/{sum(c['gold_n'] for c in coverage)}", flush=True)

    return {"model": model, "ok": True, "dim": int(doc_vecs.shape[1]),
            "index_s": round(index_s, 1), "probe_s": round(probe_s, 1),
            "n_docs": len(docs), "n_probes": len(probes),
            "descriptive_probe": primary, "cross_pillar": cross, "cross_pillar_coverage": coverage}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--models", required=True)
    ap.add_argument("--out", default=str(OUT))
    args = ap.parse_args()

    docs = atomics()
    probes = [(i, p) for i, d in enumerate(docs) if (p := descriptive_probe(d))]
    print(f"corpus: {len(docs)} atomics · {len(probes)} descriptive probes")

    results = []
    for model in [m.strip() for m in args.models.split(",") if m.strip()]:
        try:
            results.append(run_model(model, docs, probes))
        except Exception as e:
            print(f"  FAILED: {type(e).__name__}: {str(e)[:200]}", flush=True)
            results.append({"model": model, "ok": False, "error": f"{type(e).__name__}: {str(e)[:300]}"})
    Path(args.out).write_text(json.dumps(results, indent=2) + "\n")
    print(f"\n-> {args.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
