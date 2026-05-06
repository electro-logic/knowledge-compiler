# dataset_fpga_atomic — Phase 3 Atomic Corpus

Hand-authored atomic Knowledge Compiler v7 nodes covering the full FPGA
benchmark question set. Each file contains exactly one concept, pattern, or
failure in structured YAML frontmatter plus a substantive prose body.

This corpus is the v7 validation dataset. It replaces the prose-extracted
dataset_mini corpus as the primary FPGA benchmark source.

## Coverage

- Nodes 0001–0039: Applied-science FPGA/ASIC concepts (pillar 03_applied_sciences)
- Nodes 0040–0041: Organizational bridge concepts (pillar 04_social_sciences)
- Node 0042: Deliberately weak single-source claim for uncertainty testing

## Questions

See `_meta/questions.md` for the 15 benchmark questions.
See `_meta/test_matrix.json` for machine-readable pass/fail criteria.

## Schema

All files validated against `schemas/atomic_node.schema.json` (schema_version 7.0).
