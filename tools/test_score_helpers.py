"""Focused tests for v7.11 tiered unit comparison in `tools._score_helpers`.

Run with: `python -m pytest tools/test_score_helpers.py -v` (or as a plain
script: `python tools/test_score_helpers.py`).

These tests pin the comparison behaviour at three tiers:
  Tier 1 — Unicode normalization + case-insensitive string equality.
  Tier 2 — SymPy structural equivalence (m**3 vs m³, units*units vs units²).
  Dimensionless rubric — accepts empty extracted when expected is a known
                         dimensionless token (dimensionless / scalar / units / ratio).
"""
from __future__ import annotations

import sys
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parent.parent
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from tools._score_helpers import compare_units, extract_from_yaml_block


def _expect(expected, extracted, want):
    got = compare_units(expected, extracted)
    assert got == want, f"compare_units({expected!r}, {extracted!r}) = {got!r}, want {want!r}"


def test_unicode_superscript_match():
    _expect("m³", "m**3", "match")
    _expect("m**3", "m³", "match")
    _expect("kg/s²", "kg/s**2", "match")


def test_dimensional_equivalence():
    # units² and units*units are structurally equivalent under SymPy.
    _expect("units²", "units*units", "match")
    # units² and plain units are genuinely different dimensions.
    _expect("units²", "units", "mismatch")


def test_dimensionless_empty_extracted():
    _expect("dimensionless", "", "match")
    _expect("scalar", "", "match")
    _expect("units", "", "match")
    _expect("ratio", "", "match")
    # v7.11 Phase 1b: 'roots' and 'dimensions' added to dimensionless tokens
    # (corpus rubric uses these "count of things" labels for integer answers).
    _expect("roots", "", "match")
    _expect("dimensions", "", "match")
    # Non-dimensionless rubric + empty extracted → extracted_missing.
    _expect("N", "", "extracted_missing")
    _expect("m/s**2", None, "extracted_missing")


def test_case_insensitive():
    _expect("Newton", "newton", "match")
    _expect("N", "n", "match")


def test_whitespace_strip():
    _expect("  N ", "n", "match")
    _expect("N", "  N  ", "match")


def test_expected_missing():
    _expect(None, "N", "expected_missing")
    _expect("", "N", "expected_missing")
    _expect("   ", "N", "expected_missing")


def test_v710_known_mismatches():
    # The two real cases from logs/v7.10/BASELINE.md.
    # "m³" vs "m**3" — notation only; v7.11 resolves to match.
    _expect("m**3", "m³", "match")
    # "units²" vs "units" — genuine dimensional mismatch; stays mismatch.
    _expect("units²", "units", "mismatch")


def test_unicode_multiplication_dot():
    # SymPy can parse "kg*m/s**2"; "kg·m/s²" normalizes to the same.
    _expect("kg·m/s²", "kg*m/s**2", "match")


def test_simple_match_unchanged():
    _expect("N", "N", "match")
    _expect("kg", "kg", "match")
    _expect("degrees", "degrees", "match")


def test_parse_error_falls_through():
    # SymPy can't parse arbitrary unit strings (e.g. "weird unit name with spaces");
    # Tier 2 returns False → mismatch (Tier 1 already failed).
    _expect("weird unit name", "different weird unit", "mismatch")


def test_degree_symbol_normalization():
    # v7.11 Phase 1b: LLM emits unit: "°"; rubric has "degrees".
    _expect("degrees", "°", "match")
    _expect("°", "degrees", "match")


def test_yaml_block_extraction_basic():
    a = "Some prose.\n\n### Final Answer\n```yaml\nvalue: 49.0\nunit: \"N\"\n```"
    v, u, src = extract_from_yaml_block(a)
    assert (v, u, src) == (49.0, "N", "yaml_block"), (v, u, src)


def test_yaml_block_with_prose_between_header_and_fence():
    # v7.11 Phase 1b: LIN-Q23 case. LLM puts prose under header before YAML.
    a = (
        "Some calculation prose.\n\n"
        "### Final Answer\n"
        "The absolute physical volume of the object following the transformation is **25.5 cubic meters**.\n\n"
        "```yaml\nvalue: 25.5\nunit: \"m**3\"\n```"
    )
    v, u, src = extract_from_yaml_block(a)
    assert v == 25.5, f"expected 25.5, got {v}"
    assert src == "yaml_block"


def test_yaml_block_first_after_header():
    # If there's an early YAML block (before the header) AND a later one (after),
    # the parser anchors on the header and grabs the FIRST YAML block after it.
    a = (
        "Early block (should be ignored):\n```yaml\nvalue: 99.0\nunit: \"\"\n```\n\n"
        "### Final Answer\n"
        "Some prose between.\n\n"
        "```yaml\nvalue: 25.5\nunit: \"m³\"\n```"
    )
    v, u, src = extract_from_yaml_block(a)
    assert v == 25.5, f"expected 25.5 (the post-header block), got {v}"
    assert src == "yaml_block"


def _run_all():
    """Plain-script driver for environments without pytest installed."""
    import inspect
    mod = sys.modules[__name__]
    tests = [(n, f) for n, f in inspect.getmembers(mod, inspect.isfunction)
             if n.startswith("test_")]
    failures = []
    for name, fn in tests:
        try:
            fn()
            print(f"  PASS  {name}")
        except AssertionError as e:
            print(f"  FAIL  {name}: {e}")
            failures.append((name, e))
    print()
    print(f"{len(tests) - len(failures)}/{len(tests)} passed.")
    return 0 if not failures else 1


if __name__ == "__main__":
    sys.exit(_run_all())
