"""
Defensive Pydantic schema for Knowledge Compiler v6.6.2.
v6.6.2: Added structural repair logic to handle cross-node attribute hallucinations.
"""
from typing import Annotated, List, Optional, Literal, Any, Dict
from pydantic import BaseModel, Field, BeforeValidator, model_validator

_NULL_SENTINELS = {"none", "null", "unknown", "n/a", "undefined", ""}

def coerce_to_str(value: Any) -> str:
    if isinstance(value, list):
        return ", ".join(str(item) for item in value)
    return str(value)

def reject_null_id(value: Any) -> str:
    """Raises ValueError for null-sentinel IDs that indicate LLM extraction failures."""
    s = str(value).strip().lower()
    if s in _NULL_SENTINELS:
        raise ValueError(f"Null-sentinel node ID '{value}' rejected — LLM failed to identify this endpoint.")
    return str(value)

NullSafeId = Annotated[str, BeforeValidator(reject_null_id)]

def coerce_layer(value: Any) -> str:
    val = str(value).lower()
    valid = ["physics", "timing", "architecture", "rtl"]
    if val in valid:
        return val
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
    pillar: Optional[str] = Field(default=None)
    domain: CoercedStr = Field(default="digital_logic")
    layer: CoercedLayer = Field(default="rtl")
    functional_role: Optional[CoercedStr] = Field(default=None)
    aliases: List[CoercedStr] = Field(default_factory=list)

class ConceptNode(BaseNode):
    sub_type: Optional[CoercedStr] = None
    description: CoercedStr = Field(default="No description provided.")

    @model_validator(mode='before')
    @classmethod
    def repair_concept(cls, data: Any) -> Any:
        if isinstance(data, dict) and "description" not in data:
            # Se l'LLM ha usato 'problem' o 'symptom' al posto di 'description'
            data["description"] = data.get("problem") or data.get("symptom") or "Contextual node."
        return data

class PatternNode(BaseNode):
    problem: CoercedStr = Field(default="Issue not explicitly defined.")
    solution: CoercedStr = Field(default="Mitigation strategy not provided.")
    tradeoffs: List[CoercedStr] = Field(default_factory=list)

    @model_validator(mode='before')
    @classmethod
    def repair_pattern(cls, data: Any) -> Any:
        if isinstance(data, dict):
            # Se l'LLM ha usato la struttura Concept (description) per un Pattern
            if "description" in data:
                if "problem" not in data: data["problem"] = data["description"]
                if "solution" not in data: data["solution"] = "Refer to description."
        return data

class FailureNode(BaseNode):
    symptom: CoercedStr = Field(default="Unspecified symptom.")
    root_cause: CoercedStr = Field(default="Unknown root cause.")
    fix: Optional[CoercedStr] = None

    @model_validator(mode='before')
    @classmethod
    def repair_failure(cls, data: Any) -> Any:
        if isinstance(data, dict):
            if "description" in data and "symptom" not in data:
                data["symptom"] = data["description"]
            if "problem" in data and "symptom" not in data:
                data["symptom"] = data["problem"]
        return data

class RelationEdge(BaseModel):
    id: CoercedStr
    source: NullSafeId
    target: NullSafeId
    relation: CoercedStr
    confidence: float = Field(ge=0.0, le=1.0, default=0.5)
    reasoning: CoercedStr = Field(default="Inferred relation.")
    context_scope: CoercedStr = Field(default="Universal")

class IRBatch(BaseModel):
    concepts: List[ConceptNode] = Field(default_factory=list)
    patterns: List[PatternNode] = Field(default_factory=list)
    failures: List[FailureNode] = Field(default_factory=list)
    relations: List[RelationEdge] = Field(default_factory=list)
    metadata: Optional[Dict[str, Any]] = Field(default_factory=dict)

    @model_validator(mode="before")
    @classmethod
    def drop_null_relations(cls, data: Any) -> Any:
        """Silently drops relations with null-sentinel endpoints before Pydantic validates them.

        A single bad relation (LLM wrote target='None') would otherwise raise a
        ValidationError that aborts the entire batch.  Dropping at this stage lets
        good relations in the same extraction survive.
        """
        if not isinstance(data, dict):
            return data
        valid_rels = []
        for r in data.get("relations", []):
            if not isinstance(r, dict):
                valid_rels.append(r)
                continue
            src = str(r.get("source", "")).strip().lower()
            tgt = str(r.get("target", "")).strip().lower()
            if src in _NULL_SENTINELS or tgt in _NULL_SENTINELS:
                continue  # silently drop; pipeline logs a warning
            valid_rels.append(r)
        data["relations"] = valid_rels
        return data