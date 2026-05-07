"""
Atomic Markdown loader for Knowledge Compiler v7.2.

Reads a single atomic Markdown file with YAML frontmatter and emits an IRBatch
directly — no chunker, no LLM extraction.  Bypass path for hand-authored or
tool-generated atomic node files that follow schemas/atomic_node.schema.json.

Node-id derivation: {node_type}_{slug(name)}  where slug lowercases, strips
punctuation, and collapses whitespace to underscores.  This is deterministic
and reproducible, so the same name always maps to the same string ID.

Relation target resolution: the YAML declares target_node_id as a hierarchical
string ID (e.g. "02.01.0001").  The loader builds a one-time scan map
({hier_id_str → kir_str}) from all .md files in the dataset directory so
relation endpoints resolve to KIR string IDs automatically.
Files that cannot be resolved are skipped with a warning rather than aborting
the whole batch.

Per-file validation failures are written to data/ingest_failures.log and the
file is skipped.  Batch construction continues for all remaining files.
"""
import hashlib
import json
import logging
import re
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import yaml

try:
    import jsonschema
    from jsonschema import validate as jsonschema_validate, ValidationError as JsonSchemaValidationError
except ImportError:
    jsonschema = None  # type: ignore

from ir.schema import ConceptNode, FailureNode, IRBatch, PatternNode, RelationEdge
from pipeline.compile import _compute_bridge_tier

_REPO_ROOT = Path(__file__).resolve().parent.parent
_SCHEMA_DIR = _REPO_ROOT / "schemas"
_FAILURES_LOG = _REPO_ROOT / "data" / "ingest_failures.log"

logger = logging.getLogger("AtomicMDLoader")


# ── ID helpers ────────────────────────────────────────────────────────────────

def _slug(text: str) -> str:
    """Converts a human-readable name to a lowercase_snake_case slug."""
    s = text.lower()
    s = re.sub(r"[''']", "", s)           # drop apostrophes
    s = re.sub(r"[^\w\s]", "_", s)        # non-word chars → underscore
    s = re.sub(r"\s+", "_", s.strip())    # spaces → underscore
    return re.sub(r"_+", "_", s).strip("_")


def make_string_node_id(node_type: str, name: str) -> str:
    """Derives the canonical string node_id from node_type and name."""
    return f"{node_type}_{_slug(name)}"


def _make_relation_id(source: str, relation: str, target: str) -> str:
    return hashlib.md5(f"{source}_{relation}_{target}".encode()).hexdigest()[:12]


# ── Frontmatter extraction ────────────────────────────────────────────────────

def _has_frontmatter(path: Path) -> bool:
    """Returns True if the file begins with a YAML frontmatter block (---)."""
    try:
        with path.open("r", encoding="utf-8") as fh:
            return fh.read(3) == "---"
    except OSError:
        return False


def _parse_frontmatter(text: str) -> Tuple[Optional[Dict], str]:
    """Splits text into (frontmatter_dict, body).

    Returns (None, full_text) if no valid frontmatter block is found.
    """
    if not text.startswith("---"):
        return None, text
    end = text.find("\n---", 3)
    if end == -1:
        return None, text
    yaml_block = text[3:end].strip()
    body = text[end + 4:].strip()
    try:
        fm = yaml.safe_load(yaml_block)
        return (fm if isinstance(fm, dict) else None), body
    except yaml.YAMLError as exc:
        logger.warning("YAML parse error: %s", exc)
        return None, text


# ── Failure logging ───────────────────────────────────────────────────────────

def _log_failure(file_path: Path, message: str) -> None:
    _FAILURES_LOG.parent.mkdir(parents=True, exist_ok=True)
    with _FAILURES_LOG.open("a", encoding="utf-8") as fh:
        fh.write(f"[AtomicLoader] {file_path}: {message}\n")
    logger.warning("Ingest failure (%s): %s", file_path.name, message)


# ── Schema validation ─────────────────────────────────────────────────────────

def _load_schemas() -> Tuple[Optional[Dict], Optional[Dict]]:
    """Returns (node_schema, pillar_taxonomy) or (None, None) on missing files."""
    try:
        node_schema_path = _SCHEMA_DIR / "atomic_node.schema.json"
        pillar_path = _SCHEMA_DIR / "pillar_taxonomy.json"
        with node_schema_path.open() as f:
            node_schema = json.load(f)
        with pillar_path.open() as f:
            pillar_taxonomy = json.load(f)
        return node_schema, pillar_taxonomy
    except OSError as exc:
        logger.error("Cannot load validation schemas: %s", exc)
        return None, None


_NODE_SCHEMA, _PILLAR_TAXONOMY = _load_schemas()


# ── Main loader class ─────────────────────────────────────────────────────────

class AtomicMarkdownLoader:
    """Loads a single atomic Markdown file and emits an IRBatch without LLM extraction.

    Implements the FileLoader Protocol (can_handle / load).

    Args:
        dataset_path: Root of the dataset directory.  Used to build the
                      int→str node_id resolution map on first access.
    """

    def __init__(self, dataset_path: Optional[Path] = None) -> None:
        self._dataset_path = dataset_path
        self._node_id_map: Optional[Dict[str, str]] = None
        # Cache source_type from YAML for the compile path to consume.
        self._last_source_type: str = "secondary"

    def can_handle(self, path: Path) -> bool:
        """Returns True only if the file has a YAML frontmatter block."""
        return path.suffix.lower() == ".md" and _has_frontmatter(path)

    def load(self, path: Path) -> Optional[IRBatch]:
        """Parses a single atomic Markdown file and returns an IRBatch.

        Returns None on validation failure (already logged to ingest_failures.log).
        """
        text = path.read_text(encoding="utf-8")
        fm, body = _parse_frontmatter(text)
        if fm is None:
            _log_failure(path, "No valid YAML frontmatter found")
            return None

        # ── JSON Schema validation ────────────────────────────────────────────
        if jsonschema is not None and _NODE_SCHEMA is not None:
            try:
                jsonschema_validate(instance=fm, schema=_NODE_SCHEMA)
            except JsonSchemaValidationError as exc:
                _log_failure(path, f"Schema violation: {exc.message}")
                return None
        else:
            logger.debug("jsonschema unavailable — skipping schema validation for %s", path.name)

        # ── Pillar taxonomy check ─────────────────────────────────────────────
        if _PILLAR_TAXONOMY is not None:
            valid_pillars = set(_PILLAR_TAXONOMY["pillars"].keys())
            node_pillar = fm.get("pillar", "")
            if node_pillar not in valid_pillars:
                _log_failure(path, f"Invalid pillar '{node_pillar}'")
                return None

        # ── Build node ────────────────────────────────────────────────────────
        node_type = fm.get("node_type", "concept")
        name = fm.get("name", path.stem)
        string_id = make_string_node_id(node_type, name)

        # Store source_type for use by the compile path (Task 2.3).
        sources = fm.get("sources", [])
        self._last_source_type = sources[0].get("type", "secondary") if sources else "secondary"

        base_fields = {
            "id": string_id,
            "name": name,
            "pillar": fm.get("pillar"),
            "domain": fm.get("domain", "digital_logic"),
            "layer": fm.get("layer", "rtl"),
            "functional_role": fm.get("functional_role"),
            "aliases": fm.get("aliases", []),
        }

        concepts: List[ConceptNode] = []
        patterns: List[PatternNode] = []
        failures: List[FailureNode] = []

        # si_unit lives on BaseNode (v7.6.3+), so all three node types accept it.
        if "si_unit" in fm:
            base_fields["si_unit"] = fm.get("si_unit")

        if node_type == "concept":
            concepts.append(ConceptNode(description=body, **base_fields))
        elif node_type == "pattern":
            patterns.append(PatternNode(
                problem=body,
                solution=body,
                **base_fields,
            ))
        elif node_type == "failure":
            failures.append(FailureNode(
                symptom=body,
                root_cause=fm.get("root_cause", "See description."),
                fix=fm.get("fix"),
                **base_fields,
            ))
        else:
            _log_failure(path, f"Unknown node_type '{node_type}'")
            return None

        # ── Build relations ───────────────────────────────────────────────────
        relations: List[RelationEdge] = []
        id_map = self._get_node_id_map()
        src_hier_id = str(fm.get("node_id", ""))

        for rel_spec in fm.get("relations", []):
            if not isinstance(rel_spec, dict):
                continue
            target_int_id = rel_spec.get("target_node_id")
            if target_int_id is None:
                continue
            target_str_id = id_map.get(str(target_int_id))
            if target_str_id is None:
                logger.warning(
                    "%s: cannot resolve target_node_id=%s — skipping relation",
                    path.name, target_int_id,
                )
                continue

            rel_id = _make_relation_id(string_id, rel_spec.get("relation", ""), target_str_id)
            try:
                # Compute bridge_tier from the dotted hierarchical IDs while
                # they're still in scope — the link phase only sees slug IDs.
                bridge_tier = _compute_bridge_tier(src_hier_id, str(target_int_id))
                relations.append(RelationEdge(
                    id=rel_id,
                    source=string_id,
                    target=target_str_id,
                    relation=rel_spec.get("relation", "related_to"),
                    confidence=float(rel_spec.get("confidence", 0.8)),
                    reasoning=rel_spec.get("reasoning", "Declared in atomic file."),
                    context_scope=rel_spec.get("context_scope", "Universal"),
                    causality_type=rel_spec.get("causality_type"),
                    bridge_tier=bridge_tier,
                ))
            except Exception as exc:
                logger.warning("%s: skipping malformed relation: %s", path.name, exc)

        return IRBatch(
            concepts=concepts,
            patterns=patterns,
            failures=failures,
            relations=relations,
            metadata={"source_type": self._last_source_type, "source_file": str(path)},
        )

    # ── Node-id map ───────────────────────────────────────────────────────────

    def _get_node_id_map(self) -> Dict[str, str]:
        """Returns (and lazily builds) the hier_id_str→kir_str node_id resolution map.

        Scans all .md files in the dataset directory for atomic frontmatter.
        """
        if self._node_id_map is not None:
            return self._node_id_map
        self._node_id_map = {}
        if self._dataset_path is None:
            return self._node_id_map
        for md_file in self._dataset_path.rglob("*.md"):
            if not _has_frontmatter(md_file):
                continue
            try:
                text = md_file.read_text(encoding="utf-8")
                fm, _ = _parse_frontmatter(text)
                if not isinstance(fm, dict):
                    continue
                hier_id = fm.get("node_id")
                node_type = fm.get("node_type", "concept")
                name = fm.get("name", md_file.stem)
                if hier_id is not None:
                    self._node_id_map[str(hier_id)] = make_string_node_id(node_type, name)
            except Exception as exc:
                logger.debug("Cannot parse node_id map from %s: %s", md_file.name, exc)
        return self._node_id_map

    def set_dataset_path(self, dataset_path: Path) -> None:
        """Updates the dataset path and clears the cached node_id_map."""
        self._dataset_path = dataset_path
        self._node_id_map = None
