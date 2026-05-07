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
    valid = ["axiomatic", "empirical", "mechanistic", "computational", "systemic", "behavioral", "applied"]
    if val in valid:
        return val
    # Legacy fallback for old 4-value enum (LLM-extracted nodes, cached KIRs)
    if val == "physics" or any(x in val for x in ["phys", "device", "silicon", "semiconductor"]):
        return "empirical"
    if val == "timing" or any(x in val for x in ["time", "clock", "delay", "skew", "slack"]):
        return "computational"
    if val == "architecture" or any(x in val for x in ["arch", "system", "bus", "topology"]):
        return "systemic"
    if val == "rtl" or "logic" in val:
        return "computational"
    return "computational"

CoercedStr = Annotated[str, BeforeValidator(coerce_to_str)]
CoercedLayer = Annotated[
    Literal["axiomatic", "empirical", "mechanistic", "computational", "systemic", "behavioral", "applied"],
    BeforeValidator(coerce_layer)
]

class BaseNode(BaseModel):
    id: CoercedStr
    name: CoercedStr
    pillar: Optional[str] = Field(default=None)
    domain: CoercedStr = Field(default="digital_logic")
    layer: CoercedLayer = Field(default="computational")
    functional_role: Optional[CoercedStr] = Field(default=None)
    aliases: List[CoercedStr] = Field(default_factory=list)
    # SI unit of the quantity this node represents, if any.
    # Format: SymPy-parseable string. Multiplication is "*", division is "/",
    # power is "**". Examples: "kg", "m/s**2", "kg*m/s**2", "s".
    # Common derived units are also acceptable: "N", "J", "Hz", "Pa", "W".
    # Optional and orthogonal to node_type — failure nodes can carry units
    # when they represent measurable quantities (e.g., negative_slack in seconds).
    # Moved here from ConceptNode in v7.6.3 after `negative_slack` (a FailureNode
    # with si_unit: "s") surfaced the original placement bug.
    # v7.10 will add a normaliser; v7.11 will add dimensional checking.
    si_unit: Optional[str] = None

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
    # causality_type is optional and validates against a strict enum.
    # Allowed values: "hard" (logical/physical necessity) or "correlative"
    # (observed association, including "best practice" or "often required" cases).
    # The field may be omitted entirely for relation types that don't carry
    # causality semantics (similar_to, trades_off). See docs/dataset.md.
    # Authored as v7.6.4; "soft" was historically permitted by the linter and
    # JSON schema and is now rejected — corpus migrated soft → correlative.
    causality_type: Optional[Literal["hard", "correlative"]] = None
    # bridge_tier is computed at link time from the dotted node_id prefixes;
    # the default ensures backwards-compatible deserialisation of v7.6 .kir.json
    # artifacts that pre-date this field. See pipeline.compile._compute_bridge_tier.
    bridge_tier: Literal["same_subdomain", "cross_subdomain", "cross_pillar"] = "same_subdomain"

class IRBatch(BaseModel):
    concepts: List[ConceptNode] = Field(default_factory=list)
    patterns: List[PatternNode] = Field(default_factory=list)
    failures: List[FailureNode] = Field(default_factory=list)
    relations: List[RelationEdge] = Field(default_factory=list)
    metadata: Optional[Dict[str, Any]] = Field(default_factory=dict)

    def to_json(self) -> Dict[str, Any]:
        """Returns a JSON-serializable dict; round-trips through from_json()."""
        return self.model_dump(mode="json")

    @classmethod
    def from_json(cls, data: Dict[str, Any]) -> "IRBatch":
        """Reconstructs an IRBatch from a dict produced by to_json()."""
        return cls.model_validate(data)

    @classmethod
    def merge(cls, batches: "List[IRBatch]") -> "IRBatch":
        """Concatenates all nodes and relations from multiple batches into one.

        Does NOT deduplicate — _process_and_commit_batch handles upsert/update
        for nodes and the consensus formula for repeated edges.
        """
        concepts: List[ConceptNode] = []
        patterns: List[PatternNode] = []
        failures: List[FailureNode] = []
        relations: List[RelationEdge] = []
        combined_meta: Dict[str, Any] = {}
        for b in batches:
            concepts.extend(b.concepts)
            patterns.extend(b.patterns)
            failures.extend(b.failures)
            relations.extend(b.relations)
            if b.metadata:
                combined_meta.update(b.metadata)
        return cls(
            concepts=concepts,
            patterns=patterns,
            failures=failures,
            relations=relations,
            metadata=combined_meta,
        )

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