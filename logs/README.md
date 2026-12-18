# logs/

This directory tracks per-release evaluation artifacts and verification reports. The convention is enforced by `.gitignore`: only the README, version subdirs (`v*/`), extractor evaluations (`extractor-eval-*/`) and the hybrid evaluation (`hybrid-eval-*/`) are tracked.

`extractor-eval-2026-12/` holds the December 2026 extractor comparison. It contains the blind review bundle and its key, each round's review with a README, and the scripts that score and rebuild it.

## Layout

Each tagged release gets its own subdirectory:

```
logs/
├── README.md             # this file
├── v7.6.2/               # one subdir per release
│   ├── REBUILD_REPORT.md
│   ├── 00_timing.txt
│   ├── 01_recompile.log
│   └── 02_build.log
├── v7.6.3/
│   ├── FINAL_REPORT.md
│   └── relink.log
├── v7.6.4/
│   ├── FINAL_REPORT.md
│   └── relink.log
├── v7.6.5/
│   └── BASELINE.md
├── v7.6.6/
├── v7.7_baseline/        # immutable measurement (see note below)
│   ├── EVALUATION.md
│   ├── raw/              # per-folder --report-json output
│   └── manual_reviews*.json
└── v7.8/
    ├── BASELINE.md
    ├── EVALUATION.md
    └── eval/             # per-folder --report-json output
```

## Conventions

A release subdir typically contains some subset of:

| File | Purpose |
|---|---|
| `BASELINE.md` | Headline pass rates, graph state, bridge tier distribution. The comparison reference for the next release. |
| `EVALUATION.md` | Per-folder analysis from `tools/analyze_evaluation.py` + cross-folder aggregates from `tools/finalize_evaluation.py`. |
| `eval/` or `raw/` | Per-folder `--report-json` output, one JSON per question file. |
| `FINAL_REPORT.md` | Sprint retrospective for larger sprints. Optional. |
| `REBUILD_REPORT.md` | Cold-rebuild verification when one happens. Optional. |
| `relink.log` | Wall-clock output from the relink phase. Optional. |
| `manual_reviews.json` | Web UI v6.9+ Manual Review tab output. Keyed by `<file_stem>::<question_id>`. |

## v7.7_baseline — the immutable exception

`logs/v7.7_baseline/` is the only subdir not named after a release tag. It captures the 82-question pipelined measurement against linter-clean v7.6.6 corpus that the v7.7 baseline sprint produced. It is the reference state for evaluating any subsequent traversal or synthesis change. Treat it as immutable: do not re-run, do not overwrite, do not delete.

## Top-level scatter is transient

`.gitignore` blocks anything at the top level of `logs/` except `README.md` and `v*/` subdirs. Ad-hoc build outputs (`00_timing.txt`, `build.log`, etc.) land here during local iteration but are never committed. If you want a capture to survive, move it into a version subdir before committing.
