from __future__ import annotations

from typing import List, Optional, Literal, Union
from pydantic import BaseModel, Field


# -----------------------------
# Base Node
# -----------------------------
class BaseNode(BaseModel):
    id: str
    type: str
    confidence: float = Field(ge=0.0, le=1.0, default=1.0)


# -----------------------------
# Evidence Node
# -----------------------------
class EvidenceNode(BaseNode):
    type: Literal["evidence"] = "evidence"
    
    source: str
    page: Optional[int] = None
    text_span: str


# -----------------------------
# Concept Node
# -----------------------------
class ConceptNode(BaseNode):
    type: Literal["concept"] = "concept"

    name: str
    description: str
    aliases: List[str] = []

    domain: List[str] = []
    importance: float = Field(default=0.5, ge=0.0, le=1.0)


# -----------------------------
# Pattern Node
# -----------------------------
class PatternNode(BaseNode):
    type: Literal["pattern"] = "pattern"

    name: str
    problem: str
    solution: str
    when_to_use: str

    tradeoffs: List[str] = []
    code_snippet: Optional[str] = None


# -----------------------------
# Failure Node
# -----------------------------
class FailureNode(BaseNode):
    type: Literal["failure"] = "failure"

    name: str
    symptoms: List[str]
    root_causes: List[str]
    fixes: List[str]

    related_concepts: List[str] = []


# -----------------------------
# Relation Edge
# -----------------------------
RelationType = Literal[
    "causes",
    "depends_on",
    "used_in",
    "fixes",
    "contradicts",
    "part_of",
    "similar_to",
    "implements",
]


class RelationEdge(BaseModel):
    id: str
    type: Literal["relation"] = "relation"

    source: str
    target: str
    relation: RelationType

    confidence: float = Field(default=1.0, ge=0.0, le=1.0)
    evidence_ids: List[str] = []


# -----------------------------
# Union Type (for validation pipelines)
# -----------------------------
KnowledgeNode = Union[
    ConceptNode,
    PatternNode,
    FailureNode,
    EvidenceNode,
    RelationEdge,
]


# -----------------------------
# Optional: Batch container (LLM output wrapper)
# -----------------------------
class IRBatch(BaseModel):
    concepts: List[ConceptNode] = []
    patterns: List[PatternNode] = []
    failures: List[FailureNode] = []
    evidence: List[EvidenceNode] = []
    relations: List[RelationEdge] = []