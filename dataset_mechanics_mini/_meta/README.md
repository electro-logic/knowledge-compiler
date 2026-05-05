# dataset_mechanics_mini — Classical Mechanics Atomic Corpus

Proof-of-concept dataset for the Knowledge Compiler v7 atomic ingestion path.
Each numbered file is a hand-authored atomic Markdown node with YAML frontmatter
following `schemas/atomic_node.schema.json`.  No LLM extraction is used — these
files bypass the extraction pipeline entirely.

## Purpose

1. **Atomic ingestion proof-of-concept**: validates that `ingestion/atomic_md_loader.py`
   and the Protocol-based dispatch in `cli/ingestion.py` correctly load YAML-frontmatter
   Markdown files into the graph without LLM calls.

2. **Numeric reasoning regression coverage**: the 5 benchmark questions exercise
   numeric computation (F=ma, friction) that the FPGA dataset cannot provide.

3. **Unit consistency failure detection**: MECH-Q5 tests that the reasoning engine
   surfaces the `unit_consistency_failure` node when confronted with mixed-unit arithmetic.

## Files

| File | Node | Type |
|---|---|---|
| `glossary.md` | Glossary | prose (LLM-extracted) |
| `0001_force.md` | Force | concept |
| `0002_mass.md` | Mass | concept |
| `0003_acceleration.md` | Acceleration | concept |
| `0004_newtons_second_law.md` | Newton's Second Law | pattern |
| `0005_friction_kinetic.md` | Kinetic Friction | concept |
| `0006_friction_static.md` | Static Friction | concept |
| `0007_normal_force.md` | Normal Force | concept |
| `0008_inclined_plane.md` | Inclined Plane Analysis | pattern |
| `0009_free_body_diagram.md` | Free Body Diagram | pattern |
| `0010_unit_consistency.md` | Unit Consistency Failure | failure |
| `_meta/questions.md` | Benchmark questions | metadata |
| `_meta/test_matrix.json` | Numeric validation specs | metadata |

## Acceptance Criteria

A. Rebuild produces exactly 10 nodes (one per atomic file) plus relations.
B. No LLM extraction calls (cache stats: extraction entries created = 0).
C. SQLite node count == Qdrant vector count (post-batch sync assertion passes).
D. MECH-Q1, Q2, Q3 pass `must_compute` numeric checks.
E. MECH-Q4 mentions both "mass" and "force".
F. MECH-Q5 identifies the unit inconsistency.

## Running the Benchmark

```
python main.py --path ./dataset_mechanics_mini --rebuild --densify
python benchmark/run_benchmark.py \
    --dataset ./dataset_mechanics_mini \
    --questions ./dataset_mechanics_mini/_meta/questions.md \
    --output-dir ./benchmark/results/
```
