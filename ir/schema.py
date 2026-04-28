"""
Defensive Pydantic schema for Knowledge Compiler v6.6.
Enforces Grounded Authority fields ('layer', 'functional_role') to validate LLM outputs.
"""
from typing import Annotated, List, Optional, Literal, Any, Dict
from pydantic import BaseModel, Field, BeforeValidator

def coerce_to_str(value: Any) -> str:
    if isinstance(value, list):
        return ", ".join(str(item) for item in value)
    return str(value)

CoercedStr = Annotated[str, BeforeValidator(coerce_to_str)]

class BaseNode(BaseModel):
    id: CoercedStr
    name: CoercedStr
    domain: CoercedStr = Field(default="digital_logic")
    layer: Literal["physics", "timing", "architecture", "rtl"] = Field(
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

# FIXED: Renamed to RelationEdge to match compile.py and extractor.py
class RelationEdge(BaseModel):
    id: CoercedStr
    source: CoercedStr
    target: CoercedStr
    relation: CoercedStr
    confidence: float = Field(ge=0.0, le=1.0)
    reasoning: CoercedStr
    context_scope: CoercedStr = Field(default="Universal")

# FIXED: Renamed to IRBatch to match compile.py and extractor.py
class IRBatch(BaseModel):
    concepts: List[ConceptNode] = Field(default_factory=list)
    patterns: List[PatternNode] = Field(default_factory=list)
    failures: List[FailureNode] = Field(default_factory=list)
    relations: List[RelationEdge] = Field(default_factory=list)
    # FIXED: Added metadata field to catch the telemetry injected by extractor.py
    metadata: Optional[Dict[str, Any]] = Field(default_factory=dict)