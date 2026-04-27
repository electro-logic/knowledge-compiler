# FILE: ir/schema.py
"""
Defines the Knowledge Intermediate Representation (KIR) schema.
v4.6: Added metadata to IRBatch and reasoning field to RelationEdge for white-box traceability.
"""

from typing import List, Literal, Dict, Any
from pydantic import BaseModel, Field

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

ConceptSubType = Literal["component", "property", "phenomenon", "process", "principle"]

class ConceptNode(BaseModel):
    id: str
    type: Literal["concept"] = "concept"
    sub_type: ConceptSubType = "principle"
    name: str
    description: str
    aliases: List[str] = []
    domain: str = "digital_logic"
    importance: float = Field(default=0.5, ge=0.0, le=1.0)

class FailureNode(BaseModel):
    id: str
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
    reasoning: str = ""  # v4.6: Added to support explanatory reasoning in the PKG
    citation_count: int = 1
    evidence_ids: List[str] = []

class IRBatch(BaseModel):
    """
    Container for a batch of extracted hardware knowledge.
    Includes a metadata dictionary for telemetric data and context usage monitoring.
    """
    concepts: List[ConceptNode] = Field(default_factory=list)
    patterns: List[PatternNode] = Field(default_factory=list)
    failures: List[FailureNode] = Field(default_factory=list)
    relations: List[RelationEdge] = Field(default_factory=list)
    evidence: List[EvidenceNode] = Field(default_factory=list)
    metadata: Dict[str, Any] = Field(default_factory=dict)