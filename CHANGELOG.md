# Changelog

All notable changes to Knowledge Compiler are documented here.
Format follows [Keep a Changelog](https://keepachangelog.com/en/1.0.0/).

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
