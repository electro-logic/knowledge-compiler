"""
Defines the Knowledge Intermediate Representation (KIR) schema.
v5.0: Implemented structural layering, canonical ID mapping, and contextual edge scopes.
"""
from enum import Enum
from typing import List, Literal, Dict, Any, Optional
from pydantic import BaseModel, Field

class KnowledgeLayer(str, Enum):
    """Engineering layers for hierarchical causality enforcement."""
    PHYSICS = "physics"
    TIMING = "timing"
    ARCHITECTURE = "architecture"
    LOGIC_RTL = "logic_rtl"
    TOOLING = "tooling"

RelationType = Literal[
    "causes", "depends_on", "used_in", "fixes", 
    "contradicts", "part_of", "similar_to", "implements",
    "prevents", "mitigates", "increases", "decreases", 
    "trades_off", "enables", "violates", "correlates_with"
]

class PatternNode(BaseModel):
    id: str
    canonical_id: Optional[str] = None
    layer: KnowledgeLayer = KnowledgeLayer.ARCHITECTURE
    name: str
    problem: str
    solution: str
    tradeoffs: List[str] = []

ConceptSubType = Literal["component", "property", "phenomenon", "process", "principle"]

class ConceptNode(BaseModel):
    id: str
    canonical_id: Optional[str] = None
    layer: KnowledgeLayer = KnowledgeLayer.LOGIC_RTL
    type: Literal["concept"] = "concept"
    sub_type: ConceptSubType = "principle"
    name: str
    description: str
    aliases: List[str] = []
    domain: str = "general_engineering"
    importance: float = Field(default=0.5, ge=0.0, le=1.0)

class FailureNode(BaseModel):
    id: str
    canonical_id: Optional[str] = None
    layer: KnowledgeLayer = KnowledgeLayer.PHYSICS
    type: Literal["failure"] = "failure"
    name: str
    symptom: str
    root_cause: str
    fix: str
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
    weight: float = 1.0
    reasoning: str = ""
    citation_count: int = 1
    evidence_ids: List[str] = []
    context_scope: str = "Universal"

class IRBatch(BaseModel):
    """Container for a batch of compiled knowledge with v5.0 metadata."""
    concepts: List[ConceptNode] = Field(default_factory=list)
    patterns: List[PatternNode] = Field(default_factory=list)
    failures: List[FailureNode] = Field(default_factory=list)
    relations: List[RelationEdge] = Field(default_factory=list)
    evidence: List[EvidenceNode] = Field(default_factory=list)
    metadata: Dict[str, Any] = Field(default_factory=dict)