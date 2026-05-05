# Changelog

All notable changes to Knowledge Compiler are documented here.
Format follows [Keep a Changelog](https://keepachangelog.com/en/1.0.0/).

---

## [7.1.0-alpha.1] — 2026-05-05  Phase 1: Formula Fix, Schema Foundation, Linter

### Added

- **`_meta/` skip in ingestion** — `cli/ingestion.py` now exports `_is_meta_path(path)`
  which skips any file whose path contains a component starting with `_`  (covers
  `_meta/`, `_archive/`, `_drafts/`, etc.).  The filter is applied at the top of
  `process_ingestion_queue()` before hashing or queueing, eliminating ~20 garbage
  concept nodes that were generated from `README.md` and `test_matrix.json` in
  `dataset_mini/_meta/`.

- **Consensus formula v7 (Additive Bonus)** — Replaced the v6.8 Logarithmic-Scaled
  formula `min(1.0, confidence * (1 + 0.2 * log1p(n)/log1p(5)))` with:
  `weight = min(1.0, confidence + 0.05 * (n_sources - 1))`
  Changed in `pipeline/compile.py` and `graph/merge_util.py`.  Initial edge inserts
  now use `confidence` as weight (n=1 → 0 bonus) instead of defaulting to 1.0.
  This is the root cause fix for 100% of edges landing in the [0.9–1.0) bucket.
  Formula entry in `docs/architecture_glossary.md` updated with worked examples
  and archived previous formulas.

- **`schemas/` directory** — Three JSON Schema documents created at repo root:
  - `schemas/atomic_node.schema.json` — JSON Schema (draft-07) for v7 atomic YAML
    frontmatter.  Required fields: `node_id`, `name`, `node_type`, `pillar`, `layer`,
    `domain`, `functional_role`, `aliases`, `sources`, `schema_version`.
  - `schemas/pillar_taxonomy.json` — Defines five valid pillars (`01_formal_sciences`
    through `99_cross_cutting`) with their valid layers and domains.
  - `schemas/bridge_schema.json` — Rules for cross-pillar edges: verb whitelist,
    causality types, traversal thresholds, promotion eligibility, depth penalty.

- **`tools/yaml_linter.py`** — Standalone validation tool for the v7 atomic corpus.
  Accepts `--file PATH` or `--dataset DIR` with `--schema DIR` (default: `./schemas/`).
  Checks per file: YAML parseable, JSON Schema valid, pillar in taxonomy, pillar
  matches directory, exactly one H1 heading, relation `target_node_id` references
  exist in dataset.  Cross-file: alias collisions across pillars logged to
  `data/alias_conflicts.log`.  Per-file failures are isolated (run continues).
  Exit code 0 = all pass, 1 = any fail.

- **`dataset_v7/` directory tree** — Empty pillar directories scaffolded with
  `.gitkeep` and `_meta/README.md` documenting the atomic YAML format.

### Fixed

- **`merge_util.py` schema resilience (Task F)** — `merge_duplicate_nodes()` now
  uses `PRAGMA table_info(edges)` to discover columns dynamically instead of a
  hardcoded list.  The wipe-and-reinsert deduplication pass now preserves all
  columns automatically, preventing silent data loss when new columns are added
  in future phases (e.g. `is_bridge`, `causality_type`).

- **Initial edge weight bug** — Edges were being inserted with `weight=1.0` (the
  `insert_edge` default) instead of the LLM-emitted `confidence`.  Fixed in
  `pipeline/compile.py` by explicitly setting `rel_data["weight"] = rel.confidence`
  before the first insert.

### Benchmark

- `benchmark/results/baseline_mini_v7alpha1.md` — Post-formula-fix benchmark run
  against `dataset_mini`.
- `benchmark/results/diagnostic_mini_v7alpha1.json` — Post-formula-fix diagnostic.

### Migration notes

- **Must use `--rebuild`** after this release to get correct weights.  Existing
  databases have all weights at 1.0 due to the initial-insert bug.

---

## [7.0.0-alpha.0] — 2026-05-04  Phase 0: Observability Before Architecture

This release adds provenance tracking, a locked regression benchmark, and a
diagnostic harness to the working v6.8 system.  **No architectural changes are
made in this release.**  Phases 1–6 begin only after explicit instruction.

### Added

- **Benchmark lockdown** — `benchmark/questions_v1.md` is now the immutable
  answer-quality reference for all future phases.  Future question sets must use
  `questions_v2.md`, `questions_bridge_v1.md`, etc.  Do not edit `questions_v1.md`.

- **Benchmark runner** — `benchmark/run_benchmark.py` accepts `--dataset`,
  `--questions`, and `--output-dir` arguments.  For each question it captures a
  per-question trace (intent, entry nodes, traversed nodes/edges, response time)
  via the new `trace_callback` API, writes a timestamped Markdown results file,
  and appends one summary row to `benchmark/results/history.csv`.

- **Trace callback API** — `ReasoningEngine.ask()` now accepts an optional
  `trace_callback: Callable[[dict], None]` keyword argument.  When provided it
  is called once before returning with
  `{intent, entry_node_ids, traversed_node_ids, traversed_edge_ids, response_time_seconds}`.
  All existing callers are unaffected (default is `None`).

- **`dataset_name` provenance column** — Both the `nodes` and `edges` SQLite
  tables now carry a `dataset_name TEXT DEFAULT 'unknown'` column.  The column
  is added via a self-healing migration guard in `SQLiteGraphStore._initialize_db()`
  that runs every startup and is idempotent (no `OperationalError` on repeated runs).

- **Provenance stamping** — `KnowledgeCompiler` gains a `dataset_name` attribute
  (default `'unknown'`).  `cli/ingestion.py` sets it from
  `os.path.basename(os.path.normpath(path))` before each ingestion pass, so every
  node and edge written during that pass carries the correct dataset label.

- **`--diagnose` flag** — `python main.py --path <dataset> --diagnose` produces a
  calibration and structural health report:
  - (A) 10-bucket histogram of edge consensus weights (0.0–1.0)
  - (B) 10-bucket histogram of raw LLM-emitted confidence values (exposes
    whether the extractor emits calibrated uncertainty or always rounds up)
  - (C) Edge count by relation type, with `contradicts` count called out explicitly
  - (D) Isolated node count broken down by `node_type` (concept/pattern/failure)
  - (E) Top 10 nodes by aggregated citation count
  Output goes to stdout and to `data/diagnostic_report.json` for programmatic comparison.

### Changed

- `benchmark/results/baseline_v68.md` — first run of the benchmark wrapper
  against `./dataset_local` after `--rebuild --densify`.  This is the answer-quality
  reference point for all future phases.  Answers are semantically equivalent to
  the verified v6.8 output.

### Archived

- `dataset_eng/` has been zipped into `dataset_eng_archive.zip` at the repo root
  and removed from the active workspace.  The 16-domain engineering dataset is
  preserved in the archive but is not ingested in this or future phases unless
  explicitly re-enabled.

### Migration notes

- **First run after this release must use `--rebuild`** so the new `dataset_name`
  column is populated from scratch.  Rows ingested before this release will carry
  the migration default `'unknown'`.  A clean `--rebuild` against `./dataset_local`
  will populate `dataset_name = 'dataset_local'` on every row.

### Known v6.8 issues measured but not fixed in Phase 0

- **Weight calibration** — 100 % of edges fall into the High consensus band
  (≥ 0.80).  The bounded logarithmic formula does correct math; the root cause is
  that the LLM extractor rounds all confidence values to ≥ 0.80.  The `--diagnose`
  report exposes this in histograms A and B.
- **Isolated nodes** — ~39 nodes (e.g. `clock_signal`, `clock_period`, `bus`)
  have no surviving edges.  Reported in diagnostic section D.
- **`contradicts` regression** — edge count dropped from 8 to 4 between runs.
  Reported in diagnostic section C.

---

## [6.8.0] — 2026-05-04  Neuro-Symbolic Consensus Engine

- Logarithmic-Scaled Consensus formula replacing old Bayesian formula
- Split-model architecture: phi4:14b for fast intent analysis, deepseek-r1:14b
  for synthesis (saves ~4 min per 13-question batch)
- Vector-similarity synonym resolution (`--resolve-synonyms`)
- Structural repairs in Pydantic IR schema for cross-node hallucinations
- `dataset_local/` as primary active dataset
