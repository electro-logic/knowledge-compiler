"""
Defines the Knowledge Intermediate Representation (KIR) schema.
v3.2: Expanded with domain-specific engineering relations for FPGA/ASIC logic.
"""

from typing import List, Optional, Literal, Dict, Any
from pydantic import BaseModel, Field

# Point 1: Domain-Specific Verbs
# Expanded to include nuanced engineering relationships.
RelationType = Literal[
    "causes", "depends_on", "used_in", "fixes", 
    "contradicts", "part_of", "similar_to", "implements",
    "prevents", "mitigates", "increases", "decreases", "trades_off"
]

class PatternNode(BaseModel):
    id: str
    name: str
    problem: str
    solution: str
    tradeoffs: List[str]

class ConceptNode(BaseModel):
    type: Literal["concept"] = "concept"
    name: str
    description: str
    aliases: List[str] = []
    domain: str = "digital_logic"
    importance: float = Field(default=0.5, ge=0.0, le=1.0)

class FailureNode(BaseModel):
    type: Literal["failure"] = "failure"
    name: str
    symptom: str     # FIXED: Singular string
    root_cause: str  # FIXED: Singular string
    fix: str         # FIXED: Singular string
    related_concepts: List[str] = []

class EvidenceNode(BaseModel):
    id: str
    content: str
    source_ref: str

class RelationEdge(BaseModel):
    id: str
    source: str
    target: str
    relation: RelationType
    confidence: float = 1.0
    evidence_ids: List[str] = []

class IRBatch(BaseModel):
    """A collection of extracted knowledge units from a single text chunk."""
    concepts: List[ConceptNode] = Field(default_factory=list)
    patterns: List[PatternNode] = Field(default_factory=list)
    failures: List[FailureNode] = Field(default_factory=list)
    relations: List[RelationEdge] = Field(default_factory=list)
    evidence: List[EvidenceNode] = Field(default_factory=list)