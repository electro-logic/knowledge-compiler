"""
Knowledge graph compilation pipeline for Knowledge Compiler v7.

KnowledgeCompiler is the single entry point for committing extracted knowledge
into the persistent graph stores (SQLite + Qdrant).  It handles LLM-fresh
extractions (compile_chunk), pre-extracted JSON bypass
(compile_pre_extracted_batch), and atomic YAML-frontmatter Markdown files
(compile_atomic_batch — no LLM, with source-type weighting).

Consensus formula (v7 Additive Bonus with source-type multiplier):
  source_multiplier = {"primary": 1.0, "secondary": 0.85, "tertiary": 0.70}
  weight = min(1.0, (confidence * source_multiplier) + 0.05 * (n_sources - 1))

  Prose LLM extractions use source_type="secondary" (multiplier=0.85).
  Hand-authored atomic files use the type declared in their YAML sources[0].type.
  Examples (primary, n=1): confidence=0.95 → 0.95  (multiplier=1.0, unchanged)
  Examples (secondary, n=1): confidence=0.95 → 0.8075
  Examples (secondary, n=2): confidence=0.85 → 0.85*0.85+0.05 = 0.7725

Edge identity is a deterministic MD5 hash of source_relation_target, so
overlapping extractions across chunks naturally merge rather than duplicate.

Post-batch sync assertion (v7.2):
  verify_store_sync() compares SQLite node count vs Qdrant vector count.
  Every node in SQLite must have a corresponding vector; mismatch is logged
  as ERROR.  Call this after all ingestion phases complete.
"""
import hashlib
import json
import logging
from typing import Any, Dict, List

from ir.schema import IRBatch

_SOURCE_MULTIPLIERS: Dict[str, float] = {
    "primary": 1.0,
    "secondary": 0.85,
    "tertiary": 0.70,
}


def _compute_bridge_tier(source_node_id: str, target_node_id: str) -> str:
    """Determines bridge tier from the dotted hierarchical node_id prefixes.

    Format: pillar.subdomain[.specialty].seq → e.g. "01.01.02.0405" or "02.01.0001".
    Returns one of "same_subdomain", "cross_subdomain", "cross_pillar".
    """
    src_parts = source_node_id.split(".")
    tgt_parts = target_node_id.split(".")
    if not src_parts or not tgt_parts:
        return "same_subdomain"  # defensive default for malformed IDs
    if src_parts[0] != tgt_parts[0]:
        return "cross_pillar"
    # Subdomain prefix: everything except the trailing sequence component.
    # Handles 3-part (02.01.0001 → 02.01) and 4-part (03.01.01.0101 → 03.01.01) IDs.
    src_subdomain = ".".join(src_parts[:-1])
    tgt_subdomain = ".".join(tgt_parts[:-1])
    if src_subdomain == tgt_subdomain:
        return "same_subdomain"
    return "cross_subdomain"


class KnowledgeCompiler:
    """Commits IRBatch objects to the graph and vector stores with consensus tracking."""

    def __init__(self, extractor: Any, graph_store: Any, vector_store: Any) -> None:
        self.extractor = extractor
        self.graph_store = graph_store
        self.vector_store = vector_store
        self.logger = logging.getLogger("KnowledgeCompiler")
        self.stats: Dict[str, int] = {"nodes": 0, "edges_processed": 0, "edges_dropped": 0}
        self.dataset_name: str = "unknown"

    def compile_chunk(self, text: str, source: str, lexicon: str = "") -> IRBatch:
        """Extracts and commits a batch of knowledge from a raw text chunk."""
        batch = self.extractor.extract(text, lexicon=lexicon)
        self._process_and_commit_batch(batch, source_file=source, source_type="secondary")
        return batch

    def compile_pre_extracted_batch(self, data: Dict[str, Any], source: str) -> IRBatch:
        """Directly ingests pre-extracted JSON, bypassing the LLM extraction loop."""
        batch = IRBatch(**data)
        self._process_and_commit_batch(batch, source_file=source, source_type="secondary")
        return batch

    def compile_atomic_batch(
        self,
        batch: IRBatch,
        source: str,
        source_type: str = "secondary",
    ) -> IRBatch:
        """Commits a pre-built IRBatch from an atomic Markdown file.

        Applies source-type weighting (primary/secondary/tertiary multiplier)
        to the consensus formula.  Runs alias conflict detection before committing.
        No LLM call is made.
        """
        from graph.canonicalizer import Canonicalizer
        canon = Canonicalizer(self.graph_store, self.vector_store)

        # Alias conflict check for all nodes in the batch.
        all_nodes_in_batch = (
            list(batch.concepts) + list(batch.patterns) + list(batch.failures)
        )
        for node in all_nodes_in_batch:
            pillar = getattr(node, "pillar", None) or (
                batch.metadata.get("pillar") if batch.metadata else None
            )
            aliases = list(getattr(node, "aliases", []))
            conflicts = canon.check_alias_conflicts(node.id, aliases, pillar)
            for existing_id, alias, conflict_type in conflicts:
                if conflict_type == "same_pillar":
                    self.logger.info(
                        "Alias match '%s': merging %s into %s", alias, node.id, existing_id
                    )
                    canon.merge_nodes(existing_id, node)
                    # Redirect all relations from the new node to the canonical node.
                    for rel in batch.relations:
                        if rel.source == node.id:
                            rel.source = existing_id
                        if rel.target == node.id:
                            rel.target = existing_id

        self._process_and_commit_batch(batch, source_file=source, source_type=source_type)
        return batch

    def link_artifact(
        self,
        batch: IRBatch,
        ingestion_source: str,
        source_type: str = "secondary",
        is_atomic: bool = False,
    ) -> None:
        """Links a pre-compiled IRBatch into SQLite + Qdrant (link phase).

        For atomic-file artifacts (is_atomic=True) the full compile_atomic_batch
        path runs, including alias-conflict detection.  For prose/JSON artifacts
        _process_and_commit_batch is called directly (no alias check — prose nodes
        are not expected to carry curated alias sets).
        """
        if is_atomic:
            self.compile_atomic_batch(batch, ingestion_source, source_type)
        else:
            self._process_and_commit_batch(batch, source_file=ingestion_source, source_type=source_type)

    def verify_store_sync(self) -> bool:
        """Asserts that every SQLite node has a corresponding Qdrant vector.

        Logs an ERROR identifying the mismatch if counts differ.
        Returns True if stores are in sync, False otherwise.
        """
        sqlite_count = len(self.graph_store.get_all_nodes())
        try:
            result = self.vector_store.client.count(
                collection_name=self.vector_store.collection_name, exact=True
            )
            qdrant_count = result.count
        except Exception as exc:
            self.logger.error("Cannot query Qdrant for sync check: %s", exc)
            return False

        if sqlite_count != qdrant_count:
            self.logger.error(
                "STORE SYNC MISMATCH: SQLite has %d nodes but Qdrant has %d vectors. "
                "Some nodes are missing embeddings.",
                sqlite_count,
                qdrant_count,
            )
            return False

        self.logger.info("Store sync OK: %d nodes in SQLite == %d vectors in Qdrant", sqlite_count, qdrant_count)
        return True

    def _process_and_commit_batch(
        self, batch: IRBatch, source_file: str, source_type: str = "secondary"
    ) -> None:
        """Commits nodes and edges using Source-Normalized Consensus logic."""
        node_groups = [
            ("concept", batch.concepts),
            ("pattern", batch.patterns),
            ("failure", batch.failures)
        ]

        all_nodes = []
        for node_type, node_list in node_groups:
            for node in node_list:
                all_nodes.append((node.id, node.model_dump(), node_type))
                self.stats["nodes"] += 1

        if all_nodes:
            self.graph_store.upsert_nodes_batch(all_nodes, dataset_name=self.dataset_name)
            self.vector_store.upsert_nodes_batch(all_nodes)

        for rel in batch.relations:
            # Guard: null-sentinel endpoints should have been dropped by IRBatch
            # validator, but keep a belt-and-suspenders check here.
            null_sentinels = {"none", "null", "unknown", "n/a", "undefined", ""}
            if (str(rel.source).strip().lower() in null_sentinels or
                    str(rel.target).strip().lower() in null_sentinels):
                self.logger.warning(
                    f"Dropping edge with null endpoint: {rel.source} → {rel.target}"
                )
                self.stats["edges_dropped"] += 1
                continue

            self.stats["edges_processed"] += 1
            deterministic_id = hashlib.md5(
                f"{rel.source}_{rel.relation}_{rel.target}".encode()
            ).hexdigest()

            # bridge_tier is computed at relation-construction time in the
            # atomic loader (v7.6.3+), where hierarchical node_ids are still
            # in scope. The slug IDs visible here split to one-element lists
            # and would always yield cross_pillar — see logs/REBUILD_REPORT.md.

            multiplier = _SOURCE_MULTIPLIERS.get(source_type, 0.85)
            existing = self.graph_store.get_edge(deterministic_id)
            if existing:
                sources = set(json.loads(existing.get("source_files", "[]")))
                sources.add(source_file)
                new_citation_count = existing["citation_count"] + 1
                # v7.2 Additive Bonus with source-type multiplier:
                # weight = min(1.0, (confidence * multiplier) + 0.05*(n-1))
                new_weight = min(
                    1.0,
                    (rel.confidence * multiplier) + 0.05 * (len(sources) - 1),
                )
                self.graph_store.update_edge_consensus(
                    deterministic_id,
                    weight=new_weight,
                    citation_count=new_citation_count,
                    source_files=json.dumps(list(sources)),
                    confidence=rel.confidence,
                )
            else:
                rel.id = deterministic_id
                rel_data = rel.model_dump()
                rel_data["weight"] = rel.confidence * multiplier  # n=1: multiplier only
                rel_data["source_files"] = json.dumps([source_file])
                rel_data["dataset_name"] = self.dataset_name
                rel_data["bridge_tier"] = rel.bridge_tier
                self.graph_store.insert_edge(rel_data)

    def densify_graph(self) -> None:
        """Prunes low-consensus single-source edges to reduce graph noise.

        Threshold (v6.8): with the new logarithmic formula a single-source edge
        at confidence 0.75 has weight ≈ 0.81.  Pruning below 0.72 removes edges
        where confidence was < 0.67 — plausible but weakly-supported claims.
        """
        self.logger.info("Phase 3: Graph Densification")
        self._prune_weak_edges(min_weight=0.72, min_sources=1)

    def _prune_weak_edges(self, min_weight: float, min_sources: int) -> None:
        """Deletes edges below the weight threshold that have only one source file."""
        edges = self.graph_store.get_all_edges()
        dropped = 0
        for edge in edges:
            try:
                sources = json.loads(edge.get("source_files", "[]"))
            except (json.JSONDecodeError, TypeError):
                sources = []
            if edge["weight"] < min_weight and len(sources) <= min_sources:
                self.graph_store.delete_edge(edge["id"])
                dropped += 1

        self.stats["edges_dropped"] = dropped
        self.logger.info(f"Pruned {dropped} low-consensus edges (threshold: {min_weight}).")

    def resolve_vector_synonyms(
        self, min_merge_score: float = 0.95, min_edge_score: float = 0.85
    ) -> Dict[str, Any]:
        """Post-processes the graph to merge near-duplicate nodes via vector similarity.

        Pairs with cosine similarity >= min_merge_score are hard-merged (one
        node is deleted and all its edges redirected to the surviving node).
        Pairs with similarity in [min_edge_score, min_merge_score) receive a
        'similar_to' edge so BFS traversal can still cross the synonym boundary.

        Returns a summary dict with keys 'merged' and 'similar_edges'.
        """
        from graph.merge_util import merge_explicit_pairs

        self.logger.info("Synonym resolution: scanning vector store for near-duplicates...")
        all_nodes = self.graph_store.get_all_nodes()
        if not all_nodes:
            return {"merged": 0, "similar_edges": 0}

        # Build degree map once to decide which node to keep when merging.
        degree: Dict[str, int] = {}
        for e in self.graph_store.get_all_edges():
            degree[e["source"]] = degree.get(e["source"], 0) + 1
            degree[e["target"]] = degree.get(e["target"], 0) + 1

        merge_pairs: List[tuple] = []
        seen_pairs: set = set()
        similar_edges = 0

        for node in all_nodes:
            node_id = node["id"]
            neighbors = self.vector_store.find_similar_nodes(
                node_id, top_k=6, min_score=min_edge_score
            )
            for nbr in neighbors:
                nbr_id = nbr["id"]
                score = nbr["score"]
                pair_key = (min(node_id, nbr_id), max(node_id, nbr_id))
                if pair_key in seen_pairs:
                    continue
                seen_pairs.add(pair_key)

                if score >= min_merge_score:
                    keep = node_id if degree.get(node_id, 0) >= degree.get(nbr_id, 0) else nbr_id
                    drop = nbr_id if keep == node_id else node_id
                    merge_pairs.append((keep, drop))
                else:
                    edge_id = hashlib.md5(
                        f"{node_id}_similar_to_{nbr_id}".encode()
                    ).hexdigest()
                    if not self.graph_store.get_edge(edge_id):
                        # bridge_tier defaults to "same_subdomain" on insert;
                        # vector synonyms are typically within-subdomain anyway,
                        # and slug IDs here can't drive _compute_bridge_tier.
                        self.graph_store.insert_edge({
                            "id": edge_id,
                            "source": node_id,
                            "target": nbr_id,
                            "relation": "similar_to",
                            "weight": round(score, 4),
                            "confidence": round(score, 4),
                            "reasoning": f"Vector similarity: {score:.3f}",
                            "context_scope": "Universal",
                            "citation_count": 1,
                            "source_files": "[]",
                            "data": "{}",
                        })
                        similar_edges += 1

        merged = merge_explicit_pairs(self.graph_store.db_path, merge_pairs)
        self.logger.info(
            f"Synonym resolution: {merged} nodes hard-merged, {similar_edges} similar_to edges inserted."
        )
        return {"merged": merged, "similar_edges": similar_edges}

    def reset_stats(self) -> None:
        self.stats = {"nodes": 0, "edges_processed": 0, "edges_dropped": 0}