"""
Defines the Knowledge Intermediate Representation (KIR) schema.
v5.3: Domain-agnostic upgrade. Relaxed Enum/Literal constraints for external schema compatibility.
"""
from typing import List, Dict, Any, Optional
from pydantic import BaseModel, Field

# v5.3: Sub-types used for fine-grained Negative Causal Constraints
# Examples: 'component', 'phenomenon', 'process', 'principle', 'requirement'
# These are validated by the OntologyValidator against the domain_schema.json.

class PatternNode(BaseModel):
    id: str
    canonical_id: Optional[str] = None
    layer: str = "architecture"  # Changed from Enum to str for modularity
    type: str = "pattern"
    sub_type: str = "design_pattern" # Added for v5.3 constraint parity
    name: str
    problem: str
    solution: str
    domain: str = "general_engineering"
    tradeoffs: List[str] = []

class ConceptNode(BaseModel):
    id: str
    canonical_id: Optional[str] = None
    layer: str = "logic_rtl"
    type: str = "concept"
    sub_type: str = "principle"
    name: str
    description: str
    aliases: List[str] = []
    domain: str = "general_engineering"
    importance: float = Field(default=0.5, ge=0.0, le=1.0)

class FailureNode(BaseModel):
    id: str
    canonical_id: Optional[str] = None
    layer: str = "physics"
    type: str = "failure"
    sub_type: str = "fault_condition" # Added for v5.3 constraint parity
    name: str
    symptom: str
    root_cause: str
    fix: str
    domain: str = "general_engineering"
    related_concepts: List[str] = []

class EvidenceNode(BaseModel):
    id: str
    content: str
    source_ref: str

class RelationEdge(BaseModel):
    id: str
    source: str
    target: str
    relation: str  # Changed from Literal to str to allow custom domain verbs
    confidence: float = 1.0
    weight: float = 1.0
    reasoning: str = ""
    citation_count: int = 1
    evidence_ids: List[str] = []
    context_scope: str = "Universal"

class IRBatch(BaseModel):
    """Container for a batch of compiled knowledge with v5.3 telemetry metadata."""
    concepts: List[ConceptNode] = Field(default_factory=list)
    patterns: List[PatternNode] = Field(default_factory=list)
    failures: List[FailureNode] = Field(default_factory=list)
    relations: List[RelationEdge] = Field(default_factory=list)
    evidence: List[EvidenceNode] = Field(default_factory=list)
    metadata: Dict[str, Any] = Field(default_factory=dict)