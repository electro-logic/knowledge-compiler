"""
Implements semantic entity resolution and canonicalization.
v3.8: Added Auto-Correction, Self-Loop dropping, and Contradiction Filters.
"""
import logging
from typing import Dict, List, Any, Optional
from ir.schema import IRBatch, ConceptNode, RelationEdge
from vector.qdrant_store import QdrantVectorStore

class ConceptResolver:
    def __init__(self, vector_store: QdrantVectorStore, semantic_threshold: float = 0.70) -> None:
        self.vector_store = vector_store
        self.threshold = semantic_threshold
        self.logger = logging.getLogger(__name__)

    def _normalize_prefix(self, node_id: str) -> str:
        """Canonicalizes inconsistent LLM prefixes."""
        if node_id.startswith("failure_"):
            return node_id.replace("failure_", "fail_", 1)
        return node_id

    def resolve_batch(self, batch: IRBatch) -> IRBatch:
        """Processes a batch of extracted entities, merging concepts and applying physics rules."""
        id_map: Dict[str, str] = {}
        
        resolved_concepts: List[ConceptNode] = []
        for concept in batch.concepts:
            norm_id = self._normalize_prefix(concept.id)
            canonical_id = self._resolve_node(norm_id, concept.name, concept.description, "concept")
            id_map[concept.id] = canonical_id
            if canonical_id == norm_id:
                concept.id = norm_id
                resolved_concepts.append(concept)
                
        for pattern in batch.patterns:
            norm_id = self._normalize_prefix(pattern.id)
            canonical_id = self._resolve_node(norm_id, pattern.name, pattern.problem, "pattern")
            id_map[pattern.id] = canonical_id
            pattern.id = norm_id
            
        for failure in batch.failures:
            norm_id = self._normalize_prefix(failure.id)
            canonical_id = self._resolve_node(norm_id, failure.name, failure.root_cause, "failure")
            id_map[failure.id] = canonical_id
            failure.id = norm_id

        preliminary_relations: List[RelationEdge] = []
        for rel in batch.relations:
            rel.source = id_map.get(rel.source, self._normalize_prefix(rel.source))
            rel.target = id_map.get(rel.target, self._normalize_prefix(rel.target))
            
            # --- AUTO-CORRECTION LAYER ---
            # If the LLM says a "Failure" fixes a "Pattern", it wrote it backwards. Flip it!
            if rel.source.startswith("fail_") and rel.target.startswith("pattern_") and rel.relation in ["fixes", "prevents"]:
                print(f"  [GATEKEEPER] Auto-correcting inverted logic: [{rel.source}] -> [{rel.target}]")
                rel.source, rel.target = rel.target, rel.source
            # -----------------------------
            
            if self._is_logical_relation(rel):
                preliminary_relations.append(rel)

        # --- CONTRADICTION FILTER LAYER ---
        batch.relations = self._filter_contradictions(preliminary_relations)
        batch.concepts = resolved_concepts
        return batch

    def _filter_contradictions(self, relations: List[RelationEdge]) -> List[RelationEdge]:
        """Removes contradictory edges between the exact same source and target nodes."""
        pair_map = {}
        for rel in relations:
            pair = (rel.source, rel.target)
            if pair not in pair_map:
                pair_map[pair] = []
            pair_map[pair].append(rel)

        filtered = []
        for (src, tgt), edges in pair_map.items():
            if len(edges) == 1:
                filtered.append(edges[0])
                continue

            causal_edges = [e for e in edges if e.relation in ["causes", "increases"]]
            prevent_edges = [e for e in edges if e.relation in ["prevents", "fixes", "decreases"]]

            # If there is a direct contradiction detected
            if causal_edges and prevent_edges:
                print(f"  [GATEKEEPER] Contradiction detected: [{src}] causes and prevents [{tgt}]")
                
                # Intelligent Tie-Breaker
                if src.startswith("fail_"):
                    print(f"    -> Resolved: [{src}] is a Failure. Keeping 'causes'.")
                    filtered.extend(causal_edges)
                elif src.startswith("pattern_"):
                    print(f"    -> Resolved: [{src}] is a Pattern. Keeping 'prevents'.")
                    filtered.extend(prevent_edges)
                else:
                    # Default: pick the highest confidence edge
                    best_edge = max(causal_edges + prevent_edges, key=lambda e: e.confidence)
                    print(f"    -> Resolved: Kept '{best_edge.relation}' based on confidence.")
                    filtered.append(best_edge)
                    
                # Retain any non-contradictory edge types (e.g., used_in, similar_to)
                other_edges = [e for e in edges if e.relation not in ["causes", "increases", "prevents", "fixes", "decreases"]]
                filtered.extend(other_edges)
            else:
                # Ensure we don't save duplicate relation types for the same pair
                seen_rels = set()
                for e in edges:
                    if e.relation not in seen_rels:
                        filtered.append(e)
                        seen_rels.add(e.relation)

        return filtered

    def _resolve_node(self, node_id: str, name: str, description: str, node_type: str) -> str:
        query = f"{name} {description}"
        results = self.vector_store.search(query, top_k=1)
        if results and results[0]["score"] >= self.threshold:
            match = results[0]
            self.logger.info(f"[RESOLVER] Merging '{name}' -> Existing Node '{match['metadata'].get('name')}'")
            return match["id"]
        return node_id

    def _is_logical_relation(self, edge: RelationEdge) -> bool:
        """Enforces causal integrity rules to prevent 'Hallucinated Edges'."""
        
        # Rule 0: No Self-Loops (A node cannot cause or fix itself)
        if edge.source == edge.target:
            return False

        # Rule 1: A Failure cannot fix or prevent another Failure
        if edge.source.startswith("fail_") and edge.target.startswith("fail_") and edge.relation in ["fixes", "prevents"]:
            return False

        # Rule 2: Metastability is an outcome, not a root cause
        forbidden_inversions = {
            "concept_metastability": ["causes"],
            "fail_metastability": ["causes"]
        }
        if edge.source in forbidden_inversions and edge.relation in forbidden_inversions[edge.source]:
            return False

        # Rule 3: Synchronizers and FIFOs PREVENT/FIX issues, they do not CAUSE them
        if edge.relation == "causes" and any(keyword in edge.source for keyword in ["synchronizer", "fifo", "pipelining", "clock_enable"]):
            if any(bad_target in edge.target for bad_target in ["metastability", "violation", "data_loss", "skew"]):
                return False

        return True