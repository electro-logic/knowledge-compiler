"""Corpus integrity audit. Reports findings without modifying anything.

Per-file lint lives in `tools/yaml_linter.py`; this script reports cross-corpus
health (dangling references, body-length distribution, threshold breaches) so
sprint/release work can be gated on a single quick check.
"""
import re
import sys
import yaml
from pathlib import Path
from collections import defaultdict

DATASET = Path("dataset_v7")


def main():
    findings = defaultdict(list)
    all_node_ids = set()
    all_target_refs = []

    atomic_files = []
    for md_path in sorted(DATASET.rglob("*.md")):
        if "_meta" in md_path.parts or "_schema" in md_path.parts:
            continue
        if md_path.name == "glossary.md":
            continue
        atomic_files.append(md_path)

    for md_path in atomic_files:
        text = md_path.read_text(encoding="utf-8")
        if not text.startswith("---"):
            findings["no_frontmatter"].append(str(md_path))
            continue
        parts = text.split("---", 2)
        if len(parts) < 3:
            findings["bad_frontmatter"].append(str(md_path))
            continue
        try:
            fm = yaml.safe_load(parts[1])
        except Exception as e:
            findings["yaml_parse_error"].append(f"{md_path}: {e}")
            continue
        if not fm:
            continue

        nid = fm.get("node_id")
        if nid:
            all_node_ids.add(str(nid))

        body = parts[2].strip()
        body_no_heading = re.sub(r"^#.*\n", "", body, count=1).strip()
        word_count = len(body_no_heading.split())
        if word_count < 150:
            findings["body_too_short"].append(f"{md_path}: {word_count} words")
        elif word_count > 380:
            findings["body_too_long"].append(f"{md_path}: {word_count} words")

        relations = fm.get("relations", []) or []
        for i, rel in enumerate(relations):
            if not isinstance(rel, dict):
                continue
            tgt = rel.get("target_node_id")
            if tgt:
                all_target_refs.append((str(md_path), str(tgt), rel.get("relation")))
            if not rel.get("context_scope"):
                findings["missing_context_scope"].append(f"{md_path} rel#{i}")
            rt = rel.get("relation")
            if rt in ("similar_to", "trades_off") and rel.get("causality_type"):
                findings["spurious_causality_on_similar"].append(
                    f"{md_path} rel#{i} ({rt})"
                )
            conf = rel.get("confidence")
            if conf is not None and conf < 0.70:
                if "_unverified" not in md_path.stem:
                    findings["below_threshold_confidence"].append(
                        f"{md_path} rel#{i}: {conf}"
                    )

    dangling = []
    for src, tgt, rt in all_target_refs:
        if tgt not in all_node_ids:
            dangling.append((src, tgt, rt))

    print(f"Atomic files: {len(atomic_files)}")
    print(f"Node IDs: {len(all_node_ids)}")
    print(f"Relation references: {len(all_target_refs)}")
    print(f"Dangling targets: {len(dangling)}")
    print()

    if dangling:
        print("DANGLING TARGETS (BLOCKER):")
        for src, tgt, rt in dangling[:20]:
            print(f"  {Path(src).name} -> {tgt} ({rt})")
        print()

    for category, items in sorted(findings.items()):
        print(f"{category}: {len(items)}")
        for item in items[:10]:
            print(f"  {item}")
        if len(items) > 10:
            print(f"  ... and {len(items)-10} more")
        print()

    blockers = ["no_frontmatter", "bad_frontmatter", "yaml_parse_error",
                "missing_context_scope"]
    has_blockers = any(findings[b] for b in blockers) or len(dangling) > 0
    return 1 if has_blockers else 0


if __name__ == "__main__":
    sys.exit(main())
