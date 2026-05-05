# dataset_v7 — Atomic YAML Corpus

This directory contains the v7 atomic corpus for Knowledge Compiler.
Each `.md` file defines exactly one node (concept, pattern, or failure)
with YAML frontmatter validated by `schemas/atomic_node.schema.json`.

See `schemas/` for the full format specification:
- `atomic_node.schema.json` — required fields and types
- `pillar_taxonomy.json` — valid pillar directories and their domains
- `bridge_schema.json` — rules for cross-pillar edges

Validate files with: `python tools/yaml_linter.py --dataset ./dataset_v7`
