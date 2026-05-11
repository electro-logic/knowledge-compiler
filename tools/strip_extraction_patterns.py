"""
Strip the now-obsolete `extraction_pattern` annotation from benchmark
question files.

v7.8 replaced the per-question regex with a structured `### Final Answer`
YAML block emitted by the synthesis LLM and parsed by
`tools/_score_helpers.py`. The old `extraction_pattern` is a no-op (the
fallback regex is hard-coded in the helper) and a footgun: stale patterns
that capture the wrong group silently re-introduce the v7.7 coordinate-echo
artifact.

Targets:
  - `dataset_v7/**/_meta/questions*.md`   → drop lines matching
                                            `^>\\s*extraction_pattern\\s*:`
  - `dataset_v7/**/_meta/test_matrix*.json` → drop the
                                              `extraction_pattern` key from
                                              every `must_compute` object
                                              and from `schema_notes`

Usage:
  python tools/strip_extraction_patterns.py --dry-run   # default, shows diff
  python tools/strip_extraction_patterns.py --apply     # writes changes

The dry-run-by-default discipline is taken from v7.6.6's sweep_context_scope
lesson: a one-shot mass edit is exactly when you want a preview gate.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any, Iterable, List, Tuple


DATASET_ROOT = Path("dataset_v7")
_PATTERN_LINE_RE = re.compile(r"^>\s*extraction_pattern\s*:", re.IGNORECASE)


def _iter_md_files(root: Path) -> Iterable[Path]:
    # ** matches zero or more directories, so this covers both
    # `dataset_v7/_meta/questions_*.md` and
    # `dataset_v7/<pillar>/<domain>/<subdomain>/_meta/questions.md`.
    yield from sorted({p for p in root.glob("**/_meta/questions*.md")})


def _iter_json_files(root: Path) -> Iterable[Path]:
    yield from sorted({p for p in root.glob("**/_meta/test_matrix*.json")})


def _strip_md(text: str) -> Tuple[str, List[Tuple[int, str]]]:
    """Returns (new_text, removed_lines).

    removed_lines is a list of (1-based-line-number, original-line) for
    every line we stripped — used for dry-run reporting.
    """
    new_lines: List[str] = []
    removed: List[Tuple[int, str]] = []
    for i, line in enumerate(text.splitlines(keepends=True), start=1):
        if _PATTERN_LINE_RE.match(line):
            removed.append((i, line.rstrip("\n")))
            continue
        new_lines.append(line)
    return "".join(new_lines), removed


def _strip_json(data: Any) -> Tuple[Any, int]:
    """Recursively remove every 'extraction_pattern' key.

    Returns (mutated_data, count_removed). Strings/numbers pass through;
    `must_compute` blocks and `schema_notes` are dicts so they get walked.
    """
    if isinstance(data, dict):
        count = 0
        new = {}
        for k, v in data.items():
            if k == "extraction_pattern":
                count += 1
                continue
            sub, sub_count = _strip_json(v)
            new[k] = sub
            count += sub_count
        return new, count
    if isinstance(data, list):
        count = 0
        new = []
        for item in data:
            sub, sub_count = _strip_json(item)
            new.append(sub)
            count += sub_count
        return new, count
    return data, 0


def process_md(path: Path, apply: bool) -> int:
    text = path.read_text(encoding="utf-8")
    new_text, removed = _strip_md(text)
    if not removed:
        return 0
    print(f"\n--- {path} ({len(removed)} line{'s' if len(removed) != 1 else ''}) ---")
    for line_no, line in removed:
        print(f"  - L{line_no}: {line}")
    if apply:
        path.write_text(new_text, encoding="utf-8")
        print(f"  → wrote {path}")
    return len(removed)


def process_json(path: Path, apply: bool) -> int:
    raw = path.read_text(encoding="utf-8")
    data = json.loads(raw)
    new_data, count = _strip_json(data)
    if count == 0:
        return 0
    print(f"\n--- {path} ({count} key{'s' if count != 1 else ''}) ---")
    print(f"  - removed {count} 'extraction_pattern' key(s)")
    if apply:
        # Preserve trailing newline if the original had one.
        out = json.dumps(new_data, indent=2, ensure_ascii=False)
        if raw.endswith("\n") and not out.endswith("\n"):
            out += "\n"
        path.write_text(out, encoding="utf-8")
        print(f"  → wrote {path}")
    return count


def main() -> int:
    parser = argparse.ArgumentParser()
    grp = parser.add_mutually_exclusive_group()
    grp.add_argument("--dry-run", action="store_true",
                     help="(default) Show what would change; do not write.")
    grp.add_argument("--apply", action="store_true",
                     help="Apply changes in place.")
    parser.add_argument("--root", default=str(DATASET_ROOT),
                        help=f"Dataset root (default: {DATASET_ROOT}).")
    args = parser.parse_args()
    apply = bool(args.apply)
    if not apply:
        # dry-run is the default; print a banner so it's obvious.
        print("[DRY-RUN] No files will be modified. Pass --apply to write.\n")

    root = Path(args.root)
    if not root.is_dir():
        print(f"[ERROR] Root {root} not found.", file=sys.stderr)
        return 1

    md_total = 0
    json_total = 0
    md_files_touched = 0
    json_files_touched = 0
    for p in _iter_md_files(root):
        n = process_md(p, apply)
        if n:
            md_files_touched += 1
            md_total += n
    for p in _iter_json_files(root):
        n = process_json(p, apply)
        if n:
            json_files_touched += 1
            json_total += n

    print(f"\n[SUMMARY] {md_total} .md line(s) across {md_files_touched} file(s); "
          f"{json_total} JSON key(s) across {json_files_touched} file(s).")
    if not apply:
        print("Re-run with --apply to write these changes.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
