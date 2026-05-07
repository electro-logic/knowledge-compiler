"""
YAML frontmatter linter for Knowledge Compiler v7 atomic corpus.

Validates each Markdown file in a dataset directory against the
atomic_node.schema.json JSON Schema and pillar_taxonomy.json rules.

Validation rules (v7.6.4):
  - Hierarchical node_id format and pillar-prefix consistency.
  - target_node_id existence (catches dangling cross-references).
  - relation type ∈ VALID_RELATIONS.
  - causality_type ∈ VALID_CAUSALITY_TYPES = {hard, correlative} when present
    (optional; relation types like similar_to, trades_off omit it).
  - context_scope of cross-pillar / cross-subdomain bridges should match the
    target's canonical subdomain context (warning, derived from the directory
    structure — no hardcoded list).
  - confidence < 0.70 warns unless the slug ends with _unverified.
  - Behavioral-layer nodes warn if a relation uses causality_type=hard.

Usage:
  python tools/yaml_linter.py --dataset ./dataset_v7
  python tools/yaml_linter.py --file ./dataset_v7/03_applied_sciences/0001_metastability.md
  python tools/yaml_linter.py --dataset ./dataset_v7 --schema ./schemas
"""
import argparse
import json
import logging
import re
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple

import yaml

try:
    import jsonschema
    from jsonschema import validate, ValidationError as JsonSchemaValidationError
except ImportError:
    print("ERROR: jsonschema is required. Run: pip install jsonschema", file=sys.stderr)
    sys.exit(1)

logging.basicConfig(level=logging.WARNING, format="%(levelname)s: %(message)s")
logger = logging.getLogger("yaml_linter")

VALID_RELATIONS: Set[str] = {
    "causes", "prevents", "fixes", "enables", "depends_on", "implements",
    "part_of", "contradicts", "similar_to", "trades_off", "increases",
    "decreases", "used_in", "implies", "mitigates",
}

# v7.6.4: causality_type allowed values per docs/dataset.md.
# "hard" — logical or physical necessity; one fact requires another.
# "correlative" — observed association, including "best practice" or
#                 "often required" patterns that aren't strictly mechanical.
# Field is optional: relation types like similar_to and trades_off omit it.
VALID_CAUSALITY_TYPES: Set[str] = {"hard", "correlative"}

# v7.6.4: confidence values below this threshold are suspect — per dataset.md
# they should be omitted unless the slug indicates speculative content
# (e.g., a file named *_unverified.md).
CONFIDENCE_LOW_THRESHOLD: float = 0.70

_REPO_ROOT = Path(__file__).resolve().parent.parent
_DEFAULT_SCHEMA_DIR = _REPO_ROOT / "schemas"
_ALIAS_CONFLICT_LOG = _REPO_ROOT / "data" / "alias_conflicts.log"


def _is_meta_path(path: Path) -> bool:
    """Returns True if any path component starts with underscore."""
    return any(part.startswith("_") for part in path.parts)


def _id_subdomain_prefix(node_id: str) -> str:
    """Returns the subdomain prefix of a hierarchical node_id.

    "02.01.0001" → "02.01"            (3-part: pillar.subdomain.seq)
    "03.01.01.0101" → "03.01.01"      (4-part: pillar.subdomain.specialty.seq)
    """
    parts = node_id.split(".")
    return ".".join(parts[:-1]) if len(parts) > 1 else node_id


def _build_canonical_context_map(md_files: List[Path]) -> Dict[str, str]:
    """Maps each subdomain-prefix string to its canonical context name.

    Derived from the directory structure: each leaf subdomain directory
    (e.g. dataset_v7/02_natural_sciences/01_classical_mechanics) carries
    files whose node_id share a subdomain prefix (02.01). We strip the
    leading "NN_" from the leaf directory name and title-case the rest:
        01_classical_mechanics → "Classical Mechanics"
        01_digital_logic       → "Digital Logic"
        01_geometry_and_topology → "Geometry And Topology"
    """
    context_map: Dict[str, str] = {}
    for f in md_files:
        text = f.read_text(encoding="utf-8")
        yaml_block, _ = _extract_frontmatter(text)
        if yaml_block is None:
            continue
        try:
            fm = yaml.safe_load(yaml_block)
        except Exception:
            continue
        if not isinstance(fm, dict):
            continue
        nid = fm.get("node_id")
        if nid is None:
            continue
        prefix = _id_subdomain_prefix(str(nid))
        if prefix in context_map:
            continue
        # Find the deepest non-meta directory the file lives in. Files at
        # /dataset_v7/<pillar>/<sub>/<file.md> → use <sub>; if there's a
        # specialty layer (FPGA), use that.
        leaf = f.parent
        while leaf.name.startswith("_"):
            leaf = leaf.parent
        m = re.match(r"^\d+_(.+)$", leaf.name)
        if m is None:
            continue
        canonical = " ".join(w.capitalize() for w in m.group(1).split("_"))
        context_map[prefix] = canonical
    return context_map


def _bridge_tier_for_lint(src_node_id: str, tgt_node_id: str) -> str:
    """Linter-side mirror of pipeline.compile._compute_bridge_tier."""
    src_parts = src_node_id.split(".")
    tgt_parts = tgt_node_id.split(".")
    if not src_parts or not tgt_parts:
        return "same_subdomain"
    if src_parts[0] != tgt_parts[0]:
        return "cross_pillar"
    if _id_subdomain_prefix(src_node_id) == _id_subdomain_prefix(tgt_node_id):
        return "same_subdomain"
    return "cross_subdomain"


def _load_json(path: Path) -> Any:
    with open(path, "r", encoding="utf-8") as fh:
        return json.load(fh)


def _extract_frontmatter(text: str) -> Tuple[Optional[str], str]:
    """Splits a Markdown file into (yaml_block, body).

    Returns (None, full_text) if no YAML frontmatter is detected.
    """
    if not text.startswith("---"):
        return None, text
    end = text.find("\n---", 3)
    if end == -1:
        return None, text
    yaml_block = text[3:end].strip()
    body = text[end + 4:].strip()
    return yaml_block, body


HIER_ID_RE = re.compile(r"^\d{2}(\.\d{2}){0,2}\.\d{4}$")


def _collect_node_ids(md_files: List[Path]) -> Dict[str, Path]:
    """Builds a map of node_id → file path across all files."""
    ids: Dict[str, Path] = {}
    for f in md_files:
        text = f.read_text(encoding="utf-8")
        yaml_block, _ = _extract_frontmatter(text)
        if yaml_block is None:
            continue
        try:
            fm = yaml.safe_load(yaml_block)
            if isinstance(fm, dict) and "node_id" in fm:
                ids[str(fm["node_id"])] = f
        except Exception:
            pass
    return ids


def _collect_aliases(md_files: List[Path]) -> Dict[str, List[Path]]:
    """Builds alias → [files] map for cross-pillar collision detection."""
    alias_map: Dict[str, List[Path]] = {}
    for f in md_files:
        text = f.read_text(encoding="utf-8")
        yaml_block, _ = _extract_frontmatter(text)
        if yaml_block is None:
            continue
        try:
            fm = yaml.safe_load(yaml_block)
            if not isinstance(fm, dict):
                continue
            for alias in fm.get("aliases", []):
                alias_lower = str(alias).lower().strip()
                alias_map.setdefault(alias_lower, []).append(f)
        except Exception:
            pass
    return alias_map


def _pillar_from_path(file_path: Path, schema_dir: Path) -> Optional[str]:
    """Returns the pillar key detected in the file's directory path, or None."""
    taxonomy = _load_json(schema_dir / "pillar_taxonomy.json")
    valid_pillars = set(taxonomy["pillars"].keys())
    for part in file_path.parts:
        if part in valid_pillars:
            return part
    return None


def lint_file(
    file_path: Path,
    node_schema: Dict[str, Any],
    pillar_taxonomy: Dict[str, Any],
    schema_dir: Path,
    all_node_ids: Dict[str, Path],
    canonical_context: Dict[str, str],
    errors: List[str],
    warnings: List[str],
) -> bool:
    """Validates a single Markdown file. Returns True if all checks pass."""
    ok = True

    text = file_path.read_text(encoding="utf-8")
    yaml_block, body = _extract_frontmatter(text)

    # Files without frontmatter are skipped silently (not all .md files are nodes).
    if yaml_block is None:
        return True

    # ── Parse YAML ────────────────────────────────────────────────────────────
    try:
        fm = yaml.safe_load(yaml_block)
    except yaml.YAMLError as exc:
        errors.append(f"{file_path}: YAML parse error: {exc}")
        return False

    if not isinstance(fm, dict):
        errors.append(f"{file_path}: frontmatter is not a YAML mapping")
        return False

    # ── JSON Schema validation ────────────────────────────────────────────────
    try:
        validate(instance=fm, schema=node_schema)
    except JsonSchemaValidationError as exc:
        errors.append(f"{file_path}: schema violation: {exc.message}")
        ok = False

    # ── Pillar field vs taxonomy ──────────────────────────────────────────────
    valid_pillars = set(pillar_taxonomy["pillars"].keys())
    node_pillar = fm.get("pillar", "")
    if node_pillar not in valid_pillars:
        errors.append(
            f"{file_path}: pillar '{node_pillar}' is not a valid key in pillar_taxonomy.json"
        )
        ok = False

    # ── Pillar field vs directory path ────────────────────────────────────────
    dir_pillar = _pillar_from_path(file_path, schema_dir)
    if dir_pillar is not None and node_pillar != dir_pillar:
        errors.append(
            f"{file_path}: pillar field '{node_pillar}' does not match directory pillar '{dir_pillar}'"
        )
        ok = False

    # ── Hierarchical node_id format + pillar prefix ───────────────────────────
    raw_node_id = fm.get("node_id")
    if raw_node_id is not None:
        node_id_str = str(raw_node_id)
        if not HIER_ID_RE.match(node_id_str):
            errors.append(
                f"{file_path}: node_id '{node_id_str}' does not match hierarchical format NN[.NN[.NN]].NNNN"
            )
            ok = False
        elif dir_pillar is not None:
            id_pillar_prefix = node_id_str.split(".")[0]
            dir_pillar_num = dir_pillar.split("_")[0]
            if id_pillar_prefix != dir_pillar_num:
                errors.append(
                    f"{file_path}: node_id pillar prefix '{id_pillar_prefix}' does not match directory pillar '{dir_pillar}'"
                )
                ok = False

    # ── Behavioral layer + hard causality warning ─────────────────────────────
    node_layer = fm.get("layer", "")
    if node_layer == "behavioral":
        for rel in fm.get("relations", []):
            if isinstance(rel, dict) and rel.get("causality_type") == "hard":
                warnings.append(
                    f"{file_path}: behavioral layer node has causality_type=hard in relation to {rel.get('target_node_id')} — expected 'correlative' or absent"
                )

    # ── Exactly one H1 heading in body ───────────────────────────────────────
    h1_matches = re.findall(r"^# .+", body, re.MULTILINE)
    if len(h1_matches) == 0:
        errors.append(f"{file_path}: no H1 heading found in Markdown body")
        ok = False
    elif len(h1_matches) > 1:
        errors.append(
            f"{file_path}: {len(h1_matches)} H1 headings found — each file must define exactly one concept"
        )
        ok = False

    # ── Validate relation target_node_id references and relation types ────────
    src_hier_id = str(fm.get("node_id")) if fm.get("node_id") is not None else None
    file_slug = file_path.stem.lower()
    is_unverified_slug = "_unverified" in file_slug
    for rel in fm.get("relations", []):
        if not isinstance(rel, dict):
            continue
        tid = rel.get("target_node_id")
        if tid is not None and str(tid) not in all_node_ids:
            errors.append(
                f"{file_path}: relation references unknown target_node_id={tid}"
            )
            ok = False
        rel_type = rel.get("relation")
        if rel_type is not None and rel_type not in VALID_RELATIONS:
            errors.append(
                f"{file_path}: relation type '{rel_type}' is not in VALID_RELATIONS"
            )
            ok = False

        # v7.6.4: causality_type enum (optional field; reject 'soft' and any other typo).
        ctype = rel.get("causality_type")
        if ctype is not None and ctype not in VALID_CAUSALITY_TYPES:
            errors.append(
                f"{file_path}: causality_type '{ctype}' is not in VALID_CAUSALITY_TYPES "
                f"(must be 'hard', 'correlative', or absent)"
            )
            ok = False

        # v7.6.4: cross-pillar / cross-subdomain bridges must use the target's
        # canonical subdomain context, not the source's. Per docs/dataset.md.
        if src_hier_id and tid is not None:
            tier = _bridge_tier_for_lint(src_hier_id, str(tid))
            if tier in ("cross_pillar", "cross_subdomain"):
                tgt_prefix = _id_subdomain_prefix(str(tid))
                expected_ctx = canonical_context.get(tgt_prefix)
                actual_ctx = rel.get("context_scope")
                if expected_ctx and actual_ctx and actual_ctx != expected_ctx:
                    warnings.append(
                        f"{file_path}: bridge edge to {tid} ({tier}) has context_scope="
                        f"'{actual_ctx}' but target's canonical context is '{expected_ctx}'. "
                        f"Per dataset.md, bridges should use the target's context."
                    )

        # v7.6.4: confidence below 0.70 should be omitted unless slug marks it speculative.
        confidence = rel.get("confidence")
        if (
            confidence is not None
            and isinstance(confidence, (int, float))
            and confidence < CONFIDENCE_LOW_THRESHOLD
            and not is_unverified_slug
        ):
            warnings.append(
                f"{file_path}: relation to {tid} has confidence={confidence} "
                f"(below {CONFIDENCE_LOW_THRESHOLD} threshold; per dataset.md "
                f"these should be omitted unless the file is _unverified)"
            )

    return ok


def _check_alias_conflicts(
    alias_map: Dict[str, List[Path]],
    pillar_taxonomy: Dict[str, Any],
    schema_dir: Path,
) -> List[str]:
    """Returns warnings for aliases shared across different pillars."""
    conflicts: List[str] = []
    for alias, files in alias_map.items():
        if len(files) < 2:
            continue
        pillars_seen = set()
        for f in files:
            p = _pillar_from_path(f, schema_dir)
            if p:
                pillars_seen.add(p)
        if len(pillars_seen) > 1:
            conflicts.append(
                f"Alias '{alias}' appears in multiple pillars {sorted(pillars_seen)}: "
                + ", ".join(str(f) for f in files)
            )
    return conflicts


def run_lint(
    files: List[Path],
    schema_dir: Path,
    emit_json: bool = False,
) -> Tuple[int, int]:
    """Lints all provided files. Returns (passed, failed) counts.

    When emit_json=True (v6.8): structured findings are collected during the
    lint pass and dumped to stdout as a single JSON object after all files
    are validated. Stderr warnings and stdout per-file PASS lines are
    suppressed in JSON mode so the output is parseable.
    """
    node_schema = _load_json(schema_dir / "atomic_node.schema.json")
    pillar_taxonomy = _load_json(schema_dir / "pillar_taxonomy.json")

    all_node_ids = _collect_node_ids(files)
    alias_map = _collect_aliases(files)
    canonical_context = _build_canonical_context_map(files)

    findings: List[Dict[str, Any]] = []

    alias_conflicts = _check_alias_conflicts(alias_map, pillar_taxonomy, schema_dir)
    if alias_conflicts:
        _ALIAS_CONFLICT_LOG.parent.mkdir(parents=True, exist_ok=True)
        with open(_ALIAS_CONFLICT_LOG, "a", encoding="utf-8") as log_fh:
            for msg in alias_conflicts:
                log_fh.write(msg + "\n")
                if not emit_json:
                    print(f"  [WARN] {msg}", file=sys.stderr)
                findings.append({
                    "severity": "warning",
                    "file_path": "",
                    "message": msg,
                })

    # ── Check _schema/ directories exist for all second-level subdirectories ──
    schema_warnings: List[str] = []
    if files and hasattr(files[0], 'parent'):
        dataset_root = None
        for f in files:
            for parent in f.parents:
                if (parent / "_schema").exists() or (parent / "_meta").exists():
                    dataset_root = parent
                    break
            if dataset_root:
                break
        if dataset_root:
            for sub in sorted(dataset_root.iterdir()):
                if sub.is_dir() and not sub.name.startswith("_"):
                    if not (sub / "_schema").exists():
                        schema_warnings.append(f"Missing _schema/ directory in {sub}")
                    for subsub in sorted(sub.iterdir()):
                        if subsub.is_dir() and not subsub.name.startswith("_"):
                            if not (subsub / "_schema").exists():
                                schema_warnings.append(f"Missing _schema/ directory in {subsub}")
    for msg in schema_warnings:
        if not emit_json:
            print(f"  [WARN] {msg}", file=sys.stderr)
        findings.append({"severity": "warning", "file_path": "", "message": msg})

    passed = 0
    failed = 0

    for f in files:
        errors: List[str] = []
        warnings: List[str] = []
        try:
            ok = lint_file(
                file_path=f,
                node_schema=node_schema,
                pillar_taxonomy=pillar_taxonomy,
                schema_dir=schema_dir,
                all_node_ids=all_node_ids,
                canonical_context=canonical_context,
                errors=errors,
                warnings=warnings,
            )
        except Exception as exc:
            errors.append(f"{f}: unexpected linter error: {exc}")
            ok = False

        for w in warnings:
            if not emit_json:
                print(f"  [WARN] {w}", file=sys.stderr)
            # File path is the fixed leading "<path>: " portion of the message.
            file_path_str, _, msg = str(w).partition(": ")
            findings.append({
                "severity": "warning",
                "file_path": file_path_str,
                "message": msg or str(w),
            })
        if ok:
            passed += 1
            if not emit_json:
                print(f"  [PASS] {f}")
        else:
            failed += 1
            for err in errors:
                if not emit_json:
                    print(f"  [FAIL] {err}")
                file_path_str, _, msg = str(err).partition(": ")
                findings.append({
                    "severity": "error",
                    "file_path": file_path_str,
                    "message": msg or str(err),
                })

    if emit_json:
        json.dump(
            {"findings": findings, "summary": {"passed": passed, "failed": failed}},
            sys.stdout,
            indent=2,
            ensure_ascii=False,
        )
        sys.stdout.write("\n")

    return passed, failed


def _collect_files(root: Path) -> List[Path]:
    """Recursively collects .md files under root, skipping _meta/ paths."""
    return [
        f for f in root.rglob("*.md")
        if not _is_meta_path(f.relative_to(root))
    ]


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Lint Knowledge Compiler v7 atomic YAML corpus files."
    )
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--file", type=Path, help="Single file to validate")
    group.add_argument("--dataset", type=Path, help="Dataset directory to validate recursively")
    parser.add_argument(
        "--schema",
        type=Path,
        default=_DEFAULT_SCHEMA_DIR,
        help=f"Schema directory (default: {_DEFAULT_SCHEMA_DIR})",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Emit findings as a JSON document on stdout (suppresses human-readable lines)",
    )
    args = parser.parse_args()

    schema_dir: Path = args.schema.resolve()
    if not schema_dir.is_dir():
        print(f"ERROR: schema directory not found: {schema_dir}", file=sys.stderr)
        sys.exit(1)

    if args.file:
        files = [args.file.resolve()]
    else:
        files = _collect_files(args.dataset.resolve())

    if not files:
        print("No .md files found.", file=sys.stderr)
        sys.exit(0)

    passed, failed = run_lint(files, schema_dir, emit_json=args.json)

    if not args.json:
        print(f"\n{passed} passed / {failed} failed / {passed + failed} total")
    sys.exit(0 if failed == 0 else 1)


if __name__ == "__main__":
    main()
