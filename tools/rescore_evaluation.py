"""
Re-score v7.7 baseline evaluation JSON files.

The original `cli/query_runner.py` scoring path treated every question with an
`expected_value` field as numeric, regardless of whether the value was a
number or a string keyword. It also extracted the FIRST regex match in the
answer text, which usually grabs an input value or a coordinate, not the
final answer. Both are fixable post-hoc — the JSONs already capture the
question metadata and the full answer text.

For each question this script:
  - if `expected_value is None`        → is_numeric=False, no scoring
  - if `expected_value` is a number    → try `**Answer:**` marker extraction
                                          first, fall back to the question's
                                          extraction_pattern; score against
                                          expected ± tolerance
  - if `expected_value` is a string    → case-insensitive substring match
                                          against answer text

Updates `extracted_value`, `passes_numeric_check`, `is_numeric` in place and
adds a `scoring_method` field. JSON files are mutated in place; commit after
running so the diff is clear.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple


# Looks for "**Answer:**" / "Answer:" / "**Final answer:**" markers — Markdown
# bold + colon variants the synthesizer commonly emits at the end of structured
# answers.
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
    matches = list(_ANSWER_MARKER_RE.finditer(answer))
    if not matches:
        return None, "no_marker"
    tail = answer[matches[-1].end():]
    # Limit search window to the next 250 chars after the marker — answers
    # often follow with a blank line and unrelated commentary.
    val = _try_number_from_segment(tail[:250], pattern)
    return (val, "marker") if val is not None else (None, "no_match")


def _score_numeric(q: Dict[str, Any]) -> Tuple[Optional[float], bool, str]:
    """Returns (extracted, passes, scoring_method)."""
    expected = q.get("expected_value")
    tolerance = float(q.get("tolerance", 0.0) or 0.0)
    pattern = q.get("extraction_pattern")
    answer = q.get("answer_text", "") or ""

    extracted, src = _extract_after_marker(answer, pattern)
    if extracted is not None:
        method = "marker"
    else:
        # Fall back to whole-answer regex
        extracted = _try_number_from_segment(answer, pattern)
        method = "regex" if extracted is not None else "no_match"

    if extracted is None or expected is None:
        return extracted, False, method
    try:
        passes = abs(float(extracted) - float(expected)) <= tolerance
    except (TypeError, ValueError):
        passes = False
    return extracted, passes, method


def _score_keyword(q: Dict[str, Any]) -> Tuple[Optional[str], bool, str]:
    """Substring match (case-insensitive) of expected_value against answer.

    Returns (matched_substring_or_none, passes, scoring_method).
    """
    expected = str(q.get("expected_value", "") or "").strip()
    answer = q.get("answer_text", "") or ""
    if not expected:
        return None, False, "keyword"
    found = expected.lower() in answer.lower()
    matched = expected if found else None
    return matched, found, "keyword"


def rescore_question(q: Dict[str, Any]) -> Dict[str, Any]:
    expected = q.get("expected_value")
    if expected is None:
        # No ground truth → not numeric, no scoring
        q["is_numeric"] = False
        q["extracted_value"] = None
        q["passes_numeric_check"] = None
        q["scoring_method"] = "none"
        return q

    if isinstance(expected, (int, float)) and not isinstance(expected, bool):
        q["is_numeric"] = True
        extracted, passes, method = _score_numeric(q)
        q["extracted_value"] = extracted
        q["passes_numeric_check"] = passes
        q["scoring_method"] = method
        return q

    # String keyword → substring match
    q["is_numeric"] = False
    matched, passes, method = _score_keyword(q)
    q["extracted_value"] = matched
    q["passes_numeric_check"] = passes
    q["scoring_method"] = method
    return q


def rescore_file(path: Path) -> Dict[str, int]:
    data = json.loads(path.read_text(encoding="utf-8"))
    counts = {"numeric": 0, "keyword": 0, "none": 0,
              "marker": 0, "regex": 0, "no_match": 0,
              "passes": 0, "fails": 0}
    for q in data.get("questions", []):
        rescore_question(q)
        method = q.get("scoring_method", "none")
        if method in ("marker", "regex", "no_match"):
            counts["numeric"] += 1
            if method in counts:
                counts[method] += 1
        elif method == "keyword":
            counts["keyword"] += 1
        else:
            counts["none"] += 1
        if q.get("passes_numeric_check") is True:
            counts["passes"] += 1
        elif q.get("passes_numeric_check") is False:
            counts["fails"] += 1
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
    return counts


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("paths", nargs="+", help="JSON files to rescore in place")
    args = parser.parse_args()

    print(f"{'File':40s} {'numeric':>7} {'keyword':>7} {'none':>5} "
          f"{'marker':>6} {'regex':>5} {'no_match':>8} {'pass':>5} {'fail':>5}")
    print("-" * 100)

    total: Dict[str, int] = {"numeric": 0, "keyword": 0, "none": 0,
                              "marker": 0, "regex": 0, "no_match": 0,
                              "passes": 0, "fails": 0}
    for path in args.paths:
        c = rescore_file(Path(path))
        name = Path(path).name
        print(f"{name:40s} {c['numeric']:>7} {c['keyword']:>7} {c['none']:>5} "
              f"{c['marker']:>6} {c['regex']:>5} {c['no_match']:>8} "
              f"{c['passes']:>5} {c['fails']:>5}")
        for k, v in c.items():
            total[k] += v
    print("-" * 100)
    print(f"{'TOTAL':40s} {total['numeric']:>7} {total['keyword']:>7} {total['none']:>5} "
          f"{total['marker']:>6} {total['regex']:>5} {total['no_match']:>8} "
          f"{total['passes']:>5} {total['fails']:>5}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
