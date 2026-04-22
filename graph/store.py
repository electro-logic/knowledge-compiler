from __future__ import annotations

from typing import Dict, List, Optional
from collections import defaultdict

from ir.schema import (
    ConceptNode,
    PatternNode,
    FailureNode,
    EvidenceNode,
    RelationEdge,
)


# -----------------------------
# Graph Store Core
# -----------------------------
class KnowledgeGraphStore:
    """
    In-memory + lightweight persistent-friendly graph store
    for Knowledge Compiler IR.
    """

    def __init__(self):
        # Node storage
        self.concepts: Dict[str, ConceptNode] = {}
        self.patterns: Dict[str, PatternNode] = {}
        self.failures: Dict[str, FailureNode] = {}
        self.evidence: Dict[str, EvidenceNode] = {}

        # Edge storage (adjacency list style)
        self.edges_out: Dict[str, List[RelationEdge]] = defaultdict(list)
        self.edges_in: Dict[str, List[RelationEdge]] = defaultdict(list)

    # -----------------------------
    # Node insertion
    # -----------------------------
    def add_concept(self, node: ConceptNode):
        self.concepts[node.id] = node

    def add_pattern(self, node: PatternNode):
        self.patterns[node.id] = node

    def add_failure(self, node: FailureNode):
        self.failures[node.id] = node

    def add_evidence(self, node: EvidenceNode):
        self.evidence[node.id] = node

    # -----------------------------
    # Edge insertion
    # -----------------------------
    def add_relation(self, edge: RelationEdge):
        self.edges_out[edge.source].append(edge)
        self.edges_in[edge.target].append(edge)

    # -----------------------------
    # Query primitives
    # -----------------------------
    def get_related(self, node_id: str) -> List[RelationEdge]:
        """
        Returns all outgoing relations from a node.
        """
        return self.edges_out.get(node_id, [])

    def get_backlinks(self, node_id: str) -> List[RelationEdge]:
        """
        Returns all incoming relations to a node.
        """
        return self.edges_in.get(node_id, [])

    # -----------------------------
    # High-level reasoning helpers
    # -----------------------------
    def get_concept_context(self, concept_id: str) -> dict:
        """
        Returns enriched context around a concept:
        - node
        - outgoing relations
        - incoming relations
        """

        concept = self.concepts.get(concept_id)

        return {
            "concept": concept,
            "outgoing": self.get_related(concept_id),
            "incoming": self.get_backlinks(concept_id),
        }

    # -----------------------------
    # Graph traversal (1-hop expansion)
    # -----------------------------
    def expand(self, node_id: str, depth: int = 1) -> set:
        """
        Simple BFS-style expansion (lightweight reasoning graph).
        """

        visited = set()
        frontier = {node_id}

        for _ in range(depth):
            next_frontier = set()

            for n in frontier:
                visited.add(n)

                for edge in self.edges_out.get(n, []):
                    if edge.target not in visited:
                        next_frontier.add(edge.target)

            frontier = next_frontier

        return visited

    # -----------------------------
    # Debug helpers
    # -----------------------------
    def stats(self) -> dict:
        return {
            "concepts": len(self.concepts),
            "patterns": len(self.patterns),
            "failures": len(self.failures),
            "evidence": len(self.evidence),
            "edges": sum(len(v) for v in self.edges_out.values()),
        }