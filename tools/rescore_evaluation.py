"""
Re-score evaluation JSON files using the v7.8+ scoring chain.

Use this for legacy JSONs (pre-v7.8) whose `--report-json` output was scored
with the old whole-answer-regex path. v7.8+ JSONs are already correctly
scored at write time by `cli/query_runner.py` (both paths share
`tools/_score_helpers.py`), so re-running this on them is idempotent but
unnecessary.

For each question:
  - `expected_value is None`     → is_numeric=False, scoring_method='none'
  - `expected_value` is a number → 4-path numeric scoring
                                    (yaml_block → marker → regex → no_match)
  - `expected_value` is a string → case-insensitive substring match

Updates `extracted_value`, `extracted_unit`, `passes_numeric_check`,
`is_numeric`, `scoring_method` in place. JSON files are mutated in place;
commit after running so the diff is clear.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any, Dict

# When invoked directly as `python tools/rescore_evaluation.py ...`, Python
# adds tools/ to sys.path but not the repo root, so the absolute import below
# would fail. Make the repo root importable so `tools._score_helpers` resolves
# the same way it does for the live `cli/query_runner.py` consumer.
_REPO_ROOT = Path(__file__).resolve().parent.parent
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from tools._score_helpers import score_keyword, score_numeric


_METHOD_COLUMNS = ("yaml_block", "yaml_malformed", "marker", "regex", "no_match")


def rescore_question(q: Dict[str, Any]) -> Dict[str, Any]:
    expected = q.get("expected_value")
    if expected is None:
        q["is_numeric"] = False
        q["extracted_value"] = None
        q["passes_numeric_check"] = None
        q["scoring_method"] = "none"
        q["extracted_unit"] = None
        q["unit_match"] = None
        return q

    if isinstance(expected, (int, float)) and not isinstance(expected, bool):
        extracted, passes, method, unit, unit_match = score_numeric(q)
        q["is_numeric"] = True
        q["extracted_value"] = extracted
        q["passes_numeric_check"] = passes
        q["scoring_method"] = method
        q["extracted_unit"] = unit
        q["unit_match"] = unit_match
        return q

    matched, passes, method = score_keyword(q)
    q["is_numeric"] = False
    q["extracted_value"] = matched
    q["passes_numeric_check"] = passes
    q["scoring_method"] = method
    q["extracted_unit"] = None
    q["unit_match"] = None
    return q


def rescore_file(path: Path) -> Dict[str, int]:
    data = json.loads(path.read_text(encoding="utf-8"))
    counts: Dict[str, int] = {k: 0 for k in ("numeric", "keyword", "none",
                                              *_METHOD_COLUMNS, "passes", "fails")}
    for q in data.get("questions", []):
        rescore_question(q)
        method = q.get("scoring_method", "none")
        if method in _METHOD_COLUMNS:
            counts["numeric"] += 1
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


def _print_header() -> None:
    cols = ["File", "numeric", "keyword", "none", *_METHOD_COLUMNS, "pass", "fail"]
    widths = [38, 7, 7, 5, 10, 14, 6, 5, 8, 5, 5]
    line = " ".join(f"{c:>{w}s}" if i > 0 else f"{c:<{w}s}" for i, (c, w) in enumerate(zip(cols, widths)))
    print(line)
    print("-" * len(line))


def _print_row(name: str, c: Dict[str, int]) -> None:
    widths = [38, 7, 7, 5, 10, 14, 6, 5, 8, 5, 5]
    cols = [name, c["numeric"], c["keyword"], c["none"],
            c["yaml_block"], c["yaml_malformed"], c["marker"], c["regex"],
            c["no_match"], c["passes"], c["fails"]]
    line = " ".join(f"{str(v):>{w}s}" if i > 0 else f"{str(v):<{w}s}" for i, (v, w) in enumerate(zip(cols, widths)))
    print(line)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("paths", nargs="+", help="JSON files to rescore in place")
    args = parser.parse_args()

    _print_header()

    total: Dict[str, int] = {k: 0 for k in ("numeric", "keyword", "none",
                                             *_METHOD_COLUMNS, "passes", "fails")}
    for path in args.paths:
        c = rescore_file(Path(path))
        _print_row(Path(path).name, c)
        for k, v in c.items():
            total[k] += v
    print("-" * 120)
    _print_row("TOTAL", total)
    return 0


if __name__ == "__main__":
    sys.exit(main())
