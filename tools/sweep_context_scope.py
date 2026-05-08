"""
v7.6.6 disposable sweep: fix cross-subdomain bridge context_scope mismatches.

Reads the linter's JSON output, identifies context_scope warnings, computes the
expected canonical context for each, and patches the source files.

Usage:
    python tools/sweep_context_scope.py --dry-run    # print proposed changes
    python tools/sweep_context_scope.py              # apply changes

The script is intentionally narrow:
- Only edits context_scope fields, never anything else
- Only on relations whose target's subdomain prefix differs from the source's
- Only when the new value is computable from the target's directory location
- Refuses to change a field that doesn't currently say "Mathematics" (or one of
  the known free-text mistakes), unless --allow-any is passed
"""
import argparse
import re
import sys
from collections import Counter
from pathlib import Path
from typing import Dict, List

import yaml

DATASET = Path("dataset_v7")


def directory_to_canonical_context(dir_name: str) -> str:
    """Mirror tools/yaml_linter.py's canonical context derivation:
    every underscore-separated word is capitalised — including 'and'."""
    name = re.sub(r"^\d+_", "", dir_name)
    return " ".join(w.capitalize() for w in name.split("_"))


def build_context_map() -> Dict[str, str]:
    node_context: Dict[str, str] = {}
    for md_path in DATASET.rglob("*.md"):
        if "_meta" in md_path.parts or "_schema" in md_path.parts:
            continue
        if md_path.name == "glossary.md":
            continue
        text = md_path.read_text(encoding="utf-8")
        if not text.startswith("---"):
            continue
        parts = text.split("---", 2)
        if len(parts) < 3:
            continue
        try:
            fm = yaml.safe_load(parts[1])
        except Exception:
            continue
        if not fm:
            continue
        nid = fm.get("node_id")
        if not nid:
            continue
        node_context[str(nid)] = directory_to_canonical_context(md_path.parent.name)
    return node_context


def collect_proposed_changes(node_context: Dict[str, str]) -> List[dict]:
    proposed: List[dict] = []
    for md_path in sorted(DATASET.rglob("*.md")):
        if "_meta" in md_path.parts or "_schema" in md_path.parts:
            continue
        if md_path.name == "glossary.md":
            continue
        text = md_path.read_text(encoding="utf-8")
        if not text.startswith("---"):
            continue
        parts = text.split("---", 2)
        if len(parts) < 3:
            continue
        try:
            fm = yaml.safe_load(parts[1])
        except Exception:
            continue
        if not fm:
            continue

        src_nid = fm.get("node_id")
        if not src_nid:
            continue

        relations = fm.get("relations", []) or []
        for rel in relations:
            if not isinstance(rel, dict):
                continue
            tgt_nid = rel.get("target_node_id")
            if not tgt_nid:
                continue
            tgt_ctx = node_context.get(str(tgt_nid))
            if not tgt_ctx:
                continue

            src_subdomain = ".".join(str(src_nid).split(".")[:-1])
            tgt_subdomain = ".".join(str(tgt_nid).split(".")[:-1])
            if src_subdomain == tgt_subdomain:
                continue

            actual_ctx = rel.get("context_scope")
            if actual_ctx and actual_ctx != tgt_ctx:
                proposed.append({
                    "file": str(md_path),
                    "target_id": str(tgt_nid),
                    "current_value": actual_ctx,
                    "expected_value": tgt_ctx,
                    "relation": rel.get("relation"),
                })
    return proposed


def apply_change(file_path: str, target_id: str, current: str, expected: str) -> bool:
    """Surgical text edit: find the relation block by target_node_id, change its
    context_scope line. Returns True if changed.

    The current value must match exactly so we don't silently overwrite a
    different relation that happens to share the target_id.
    """
    path = Path(file_path)
    text = path.read_text(encoding="utf-8")

    pattern = re.compile(
        r'(  - target_node_id:\s*"' + re.escape(target_id) + r'"\n'
        r'(?:    [^\n]*\n)*?'
        r'    context_scope:\s*)'
        r'(' + re.escape(current) + r')'
        r'(\s*\n)',
        re.MULTILINE,
    )

    new_text, n = pattern.subn(r"\1" + expected + r"\3", text, count=1)
    if n == 0:
        return False
    path.write_text(new_text, encoding="utf-8")
    return True


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--dry-run", action="store_true",
                        help="Print proposed changes without applying")
    parser.add_argument("--allow-any", action="store_true",
                        help="Apply changes even if current value isn't 'Mathematics'")
    args = parser.parse_args()

    print("Building canonical context map…")
    node_context = build_context_map()
    print(f"  {len(node_context)} nodes mapped")

    print("Collecting proposed changes…")
    proposed = collect_proposed_changes(node_context)
    print(f"  {len(proposed)} mismatches found")
    print()

    by_current = Counter(p["current_value"] for p in proposed)
    print("By current value:")
    for v, n in by_current.most_common():
        print(f"  {v!r}: {n}")
    print()

    if not args.allow_any:
        unsafe = [p for p in proposed if p["current_value"] != "Mathematics"]
        proposed = [p for p in proposed if p["current_value"] == "Mathematics"]
        if unsafe:
            print(f"Skipping {len(unsafe)} non-Mathematics mismatches "
                  "(pass --allow-any to include):")
            for p in unsafe:
                short = "/".join(Path(p["file"]).parts[-2:])
                print(f"  {short} -> {p['target_id']}: {p['current_value']!r}")
            print()

    print(f"Will modify {len(proposed)} relations:")
    print()
    for p in proposed:
        short = "/".join(Path(p["file"]).parts[-2:])
        print(f"  {short} ({p['relation']} -> {p['target_id']})")
        print(f"    {p['current_value']!r} -> {p['expected_value']!r}")
    print()

    if args.dry_run:
        print("DRY RUN — no files modified. Re-run without --dry-run to apply.")
        return 0

    print("Applying changes…")
    succeeded = 0
    failed: List[dict] = []
    for p in proposed:
        ok = apply_change(p["file"], p["target_id"],
                          p["current_value"], p["expected_value"])
        if ok:
            succeeded += 1
        else:
            failed.append(p)

    print(f"Applied {succeeded} / {len(proposed)} changes.")
    if failed:
        print(f"Failed to apply ({len(failed)}):")
        for p in failed:
            short = "/".join(Path(p["file"]).parts[-2:])
            print(f"  {short} -> {p['target_id']}: pattern didn't match")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
