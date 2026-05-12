"""
Shared scoring helpers for v7.8+ evaluation.

Numeric extraction chain (in priority order):
  1. yaml_block — structured `### Final Answer\n```yaml\nvalue: ...\nunit: ...\n``` `
                  block emitted by the v7.8 synthesis prompt.
  2. marker     — `**Answer:**` / `Answer:` / `**Final answer:**` markers
                  followed by a number. Legacy synthesis outputs.
  3. regex      — extraction_pattern (or generic signed-number regex) applied
                  to the whole answer text. Last-resort, prone to coordinate-
                  echo artifacts (the v7.7 baseline gap this module closes).
  4. no_match   — nothing extractable.

Both `cli/query_runner.py` (live `--report-json`) and
`tools/rescore_evaluation.py` (legacy JSON re-scoring) import from here so
the two paths can never drift again.
"""
from __future__ import annotations

import re
from typing import Any, Dict, Optional, Tuple

import yaml


# ──────────────────────────────────────────────────────────────────────────────
# v7.8: structured YAML block
# ──────────────────────────────────────────────────────────────────────────────

_YAML_BLOCK_RE = re.compile(
    r"###\s*Final\s*Answer\s*\n+```yaml\s*\n(.*?)\n```",
    re.IGNORECASE | re.DOTALL,
)


def extract_from_yaml_block(answer: str) -> Tuple[Optional[float], Optional[str], str]:
    """Returns (value, unit, source).

    source ∈ {"yaml_block", "yaml_malformed", "no_block"}.
    """
    m = _YAML_BLOCK_RE.search(answer or "")
    if not m:
        return None, None, "no_block"
    try:
        data = yaml.safe_load(m.group(1))
    except yaml.YAMLError:
        return None, None, "yaml_malformed"
    if not isinstance(data, dict):
        return None, None, "yaml_malformed"
    val = data.get("value")
    unit = data.get("unit")
    try:
        val_f = float(val) if val is not None else None
    except (TypeError, ValueError):
        return None, None, "yaml_malformed"
    if val_f is None:
        return None, None, "yaml_malformed"
    unit_str = str(unit).strip() if unit is not None else None
    return val_f, unit_str, "yaml_block"


# ──────────────────────────────────────────────────────────────────────────────
# Legacy: marker + regex fallbacks (moved from rescore_evaluation.py)
# ──────────────────────────────────────────────────────────────────────────────

# Markdown bold + colon variants the synthesizer commonly emits at the end of
# structured answers ("**Answer:**", "**Final answer:**", bare "Answer:" line).
_ANSWER_MARKER_RE = re.compile(
    r"(?:\*\*\s*(?:final\s*answer|answer|result)\s*\*\*\s*[:\-]?\s*"
    r"|(?:^|\n)\s*(?:final\s*answer|answer|result)\s*[:\-]\s*)",
    re.IGNORECASE,
)


def _try_number_from_segment(segment: str, pattern: Optional[str]) -> Optional[float]:
    """Try the question's extraction_pattern first; fall back to a generic
    signed-number regex. Returns the FIRST capture in the segment."""
    if pattern:
        try:
            m = re.search(pattern, segment)
        except re.error:
            m = None
        if m:
            try:
                return float(m.group(1) if m.groups() else m.group(0))
            except (ValueError, IndexError):
                pass
    m = re.search(r"(-?\d+(?:\.\d+)?)", segment)
    if m:
        try:
            return float(m.group(1))
        except ValueError:
            return None
    return None


def _extract_after_marker(answer: str, pattern: Optional[str]) -> Tuple[Optional[float], str]:
    """If a `**Answer:**`-style marker is present, extract the first number
    after the LAST such marker. Returns (value, source) where source is one
    of: 'marker', 'no_marker', 'no_match'."""
    matches = list(_ANSWER_MARKER_RE.finditer(answer or ""))
    if not matches:
        return None, "no_marker"
    tail = answer[matches[-1].end():]
    # Search window: 250 chars after the marker. Answers often follow with a
    # blank line and unrelated commentary that would otherwise be picked up.
    val = _try_number_from_segment(tail[:250], pattern)
    return (val, "marker") if val is not None else (None, "no_match")


# ──────────────────────────────────────────────────────────────────────────────
# Public scoring API
# ──────────────────────────────────────────────────────────────────────────────

def _compare_units(expected_unit: Optional[str], extracted_unit: Optional[str]) -> str:
    """Returns one of: match | mismatch | expected_missing | extracted_missing.

    String equality after .strip().lower(). WARN-only; never blocks pass/fail.
    Treats empty string as "missing" because the corpus convention for
    dimensionless values is unit: "" — and the rubric should not be expected
    to populate something specifically for the dimensionless case.
    """
    eu = (expected_unit or "").strip().lower()
    xu = (extracted_unit or "").strip().lower()
    if not eu:
        return "expected_missing"
    if not xu:
        return "extracted_missing"
    return "match" if eu == xu else "mismatch"


def score_numeric(q: Dict[str, Any]) -> Tuple[Optional[float], bool, str, Optional[str], Optional[str]]:
    """Returns (extracted, passes, scoring_method, extracted_unit, unit_match).

    scoring_method ∈ {"yaml_block", "yaml_malformed", "marker", "regex", "no_match"}.
    extracted_unit is non-None only when scoring_method == "yaml_block".
    unit_match ∈ {"match", "mismatch", "expected_missing", "extracted_missing", None}.
    unit_match is None when the answer did not score (no_match / yaml_malformed).
    Unit comparison is WARN-only — value tolerance alone controls passes_numeric_check.
    """
    expected = q.get("expected_value")
    expected_unit = q.get("expected_unit")
    tolerance = float(q.get("tolerance", 0.0) or 0.0)
    pattern = q.get("extraction_pattern")
    answer = q.get("answer_text", "") or ""

    # 1. Prefer the v7.8 structured YAML block.
    value, unit, src = extract_from_yaml_block(answer)
    if src == "yaml_block":
        method, extracted, extracted_unit = "yaml_block", value, unit
    elif src == "yaml_malformed":
        # Block present but unparseable — surface explicitly so analyzer can
        # flag it for prompt iteration; do not silently fall through to regex.
        return None, False, "yaml_malformed", None, None
    else:
        # 2. Legacy marker extraction.
        extracted_marker, _ = _extract_after_marker(answer, pattern)
        if extracted_marker is not None:
            method, extracted, extracted_unit = "marker", extracted_marker, None
        else:
            # 3. Last-resort regex on the whole answer.
            extracted_regex = _try_number_from_segment(answer, pattern)
            if extracted_regex is not None:
                method, extracted, extracted_unit = "regex", extracted_regex, None
            else:
                return None, False, "no_match", None, None

    unit_match = _compare_units(expected_unit, extracted_unit)
    if expected is None:
        return extracted, False, method, extracted_unit, unit_match
    try:
        passes = abs(float(extracted) - float(expected)) <= tolerance
    except (TypeError, ValueError):
        passes = False
    return extracted, passes, method, extracted_unit, unit_match


def score_keyword(q: Dict[str, Any]) -> Tuple[Optional[str], bool, str]:
    """Case-insensitive substring match of expected_value against answer text.

    Returns (matched_substring_or_none, passes, scoring_method).
    """
    expected = str(q.get("expected_value", "") or "").strip()
    answer = q.get("answer_text", "") or ""
    if not expected:
        return None, False, "keyword"
    found = expected.lower() in answer.lower()
    return (expected if found else None), found, "keyword"
