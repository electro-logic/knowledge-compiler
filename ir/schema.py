"""
Defines the Knowledge Intermediate Representation (KIR) schema.
v6.3: Implements robust list-to-string coercion and fallback defaults for IDs.
"""
import uuid
from typing import List, Dict, Any, Optional, Annotated
from pydantic import BaseModel, Field, BeforeValidator

def coerce_to_string(value: Any) -> str:
    """Standardizes LLM output by converting lists or None to a valid string."""
    if value is None:
        return "unspecified"
    if isinstance(value, list):
        return "; ".join(str(item) for item in value)
    return str(value)

# Annotation for resilient string fields
CoercedStr = Annotated[str, BeforeValidator(coerce_to_string)]

def generate_id() -> str:
    """Generates a unique 8-character hash for missing identifiers."""
    return uuid.uuid4().hex[:8]

class PatternNode(BaseModel):
    id: CoercedStr = Field(default_factory=generate_id)
    canonical_id: Optional[str] = None
    layer: str = "architecture"
    type: str = "pattern"
    sub_type: str = "design_pattern"
    name: CoercedStr
    problem: CoercedStr
    solution: CoercedStr
    domain: str = "general_engineering"
    tradeoffs: List[str] = []

class ConceptNode(BaseModel):
    id: CoercedStr = Field(default_factory=generate_id)
    canonical_id: Optional[str] = None
    layer: str = "logic_rtl"
    type: str = "concept"
    sub_type: str = "principle"
    name: CoercedStr
    description: CoercedStr
    aliases: List[str] = []
    domain: str = "general_engineering"
    importance: float = Field(default=0.5, ge=0.0, le=1.0)

class FailureNode(BaseModel):
    id: CoercedStr = Field(default_factory=generate_id)
    canonical_id: Optional[str] = None
    layer: str = "physics"
    type: str = "failure"
    sub_type: str = "fault_condition"
    name: CoercedStr
    symptom: CoercedStr
    root_cause: CoercedStr
    fix: CoercedStr
    domain: str = "general_engineering"
    related_concepts: List[str] = []

class EvidenceNode(BaseModel):
    id: CoercedStr = Field(default_factory=generate_id)
    content: str
    source_ref: str

class RelationEdge(BaseModel):
    id: CoercedStr = Field(default_factory=generate_id)
    source: CoercedStr
    target: CoercedStr
    relation: str
    confidence: float = 1.0
    weight: float = 1.0
    reasoning: str = ""
    citation_count: int = 1
    evidence_ids: List[str] = []
    context_scope: str = "Universal"

class IRBatch(BaseModel):
    """Container for a batch of compiled knowledge with telemetry metadata."""
    concepts: List[ConceptNode] = Field(default_factory=list)
    patterns: List[PatternNode] = Field(default_factory=list)
    failures: List[FailureNode] = Field(default_factory=list)
    relations: List[RelationEdge] = Field(default_factory=list)
    evidence: List[EvidenceNode] = Field(default_factory=list)
    metadata: Dict[str, Any] = Field(default_factory=dict)