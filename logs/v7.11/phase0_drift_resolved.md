# v7.11 Phase 0 — Graph drift resolved

**Outcome:** #2 (cold rebuild yields fewer nodes/edges than live).
**Action taken:** cold rebuild already replaced live DB; backup retained as `data/knowledge_compiler.db.pre_v7_11_backup`.

## Snapshot diff

|                  | live (pre-v7.11) | cold (v7.11 reference) | drift |
|------------------|---:|---:|---:|
| Nodes            | 314 | **266** | −48 |
| Edges            | 457 | **436** | −21 |
| cross_pillar     | 12  | 9   | −3 |
| cross_subdomain  | 19  | 19  | 0 |
| same_subdomain   | 426 | 408 | −18 |

## Origin of the drift

48 `concept_*`, `pattern_*`, and `failure_*` nodes appear in live but not in cold. These are LLM-extracted entity names from prose-era corpus iterations that were never reconciled with the atomic-file replacements added later.

**Mechanism:** every v7.10 build used `--keep-graph` (canary + Phase 6 baseline). `--keep-graph` skips the SQLite/Qdrant wipe; the link phase added new nodes (atomic hierarchical IDs) on top of the existing graph without removing the old prose-extracted node IDs. Over many iterations through v7.6.6 → v7.7_baseline → v7.8 → v7.9 → v7.10 sprints, ~48 stale nodes accumulated.

## Examples of stale live-only nodes

Each has an atomic-file equivalent in cold under its hierarchical ID:

| stale live node                                | atomic-file replacement (in cold) |
|------------------------------------------------|------------------------------------|
| `concept_newtons_second_law`                   | `02.01.0004_newtons_second_law`    |
| `concept_complex_multiplication`               | `01.01.04.0007_complex_multiplication` |
| `concept_matrix_multiplication`                | `01.01.02.0414_matrix_multiplication` |
| `concept_kinematic_equations`                  | `02.01.0031_kinematic_equations`   |
| `concept_two_ff_synchronizer`                  | (FPGA atomic atomic)               |
| `failure_metastability`                        | (FPGA atomic)                      |
| `pattern_two_ff_synchronizer`                  | (FPGA atomic)                      |

Plus near-duplicates like `concept_triple_modular_redundancy` and `concept_triple_module_redundancy` in the same live state — typical of unreconciled LLM-extracted synonyms.

## Examples of stale live-only edges (19 total)

Mostly low-consensus and a few self-loops:

| edge | tier |
|---|---|
| `(concept_determinant) -[indicates]-> (concept_determinant)` | same_subdomain (self-loop) |
| `(concept_matrix_transpose) -[involutive_property]-> (concept_matrix_transpose)` | same_subdomain (self-loop) |
| `(concept_basis_vectors) -[example_of]-> (concept_standard_basis)` | same_subdomain |
| `(concept_x_propagation) -[causes]-> (failure_x_propagation)` | same_subdomain |
| ... 15 more, mostly `similar_to` / `extends` / `claims to improve` | (mix) |

Zero cold-only edges. No information was lost; what cold removed was duplicate / synonym noise.

## Implications for v7.11 baseline

v7.10's BASELINE.md (32/32 numeric, 4/6 keyword) was measured against the **drifted** 314/457 graph. v7.11's Phase 1b and Phase 3 measurements run against the **clean** 266/436 graph. Any numeric pass/fail or edges-per-query differences need attribution between:

1. Graph-drift removal (this Phase 0 cleanup).
2. SymPy unit comparison (Phase 1a — shouldn't affect value pass/fail because unit_match is WARN-only).
3. Intent classifier sharpening + per-intent direction selection (Phase 2 — could substantially shift edges/query if direction map distributes queries across forward/backward/both).

Phase 1b isolates effect (1) cleanly: only Phase 1a is applied; any pass/fail change vs v7.10 is attributable to drift removal.

## Backup retention

- `data/knowledge_compiler.db.pre_v7_11_backup` — the drifted v7.10 live state. Keep until v7.11 ships; delete in v7.12 cleanup.
- `data/qdrant_data.pre_v7_11_backup/` — corresponding Qdrant snapshot. Same retention.
