"""
Defensive Pydantic schema for Knowledge Compiler v6.6.1.
v6.6.1: Added Layer Coercion to prevent pipeline crashes on LLM hallucinations.
"""
from typing import Annotated, List, Optional, Literal, Any, Dict
from pydantic import BaseModel, Field, BeforeValidator

def coerce_to_str(value: Any) -> str:
    if isinstance(value, list):
        return ", ".join(str(item) for item in value)
    return str(value)

def coerce_layer(value: Any) -> str:
    """Coerces LLM hallucinations into the 4 strict Grounded Authority layers."""
    val = str(value).lower()
    valid = ["physics", "timing", "architecture", "rtl"]
    if val in valid:
        return val
    # Heuristic mapping for common hardware hallucinations
    if any(x in val for x in ["phys", "device", "silicon", "semiconductor"]):
        return "physics"
    if any(x in val for x in ["time", "clock", "delay", "skew", "slack"]):
        return "timing"
    if any(x in val for x in ["arch", "logic", "system", "bus", "topology"]):
        return "architecture"
    return "rtl"

CoercedStr = Annotated[str, BeforeValidator(coerce_to_str)]
CoercedLayer = Annotated[
    Literal["physics", "timing", "architecture", "rtl"], 
    BeforeValidator(coerce_layer)
]

class BaseNode(BaseModel):
    id: CoercedStr
    name: CoercedStr
    domain: CoercedStr = Field(default="digital_logic")
    layer: CoercedLayer = Field(
        default="rtl",
        description="The hierarchical physics layer for causality ranking."
    )
    functional_role: Optional[CoercedStr] = Field(
        default=None,
        description="Intent-tagging role (e.g., 'power', 'timing', 'reset')."
    )

class ConceptNode(BaseNode):
    sub_type: Optional[CoercedStr] = None
    description: CoercedStr

class PatternNode(BaseNode):
    problem: CoercedStr
    solution: CoercedStr
    tradeoffs: List[CoercedStr] = Field(default_factory=list)

class FailureNode(BaseNode):
    symptom: CoercedStr
    root_cause: CoercedStr
    fix: Optional[CoercedStr] = None

class RelationEdge(BaseModel):
    id: CoercedStr
    source: CoercedStr
    target: CoercedStr
    relation: CoercedStr
    confidence: float = Field(ge=0.0, le=1.0)
    reasoning: CoercedStr
    context_scope: CoercedStr = Field(default="Universal")

class IRBatch(BaseModel):
    concepts: List[ConceptNode] = Field(default_factory=list)
    patterns: List[PatternNode] = Field(default_factory=list)
    failures: List[FailureNode] = Field(default_factory=list)
    relations: List[RelationEdge] = Field(default_factory=list)
    metadata: Optional[Dict[str, Any]] = Field(default_factory=dict)