# dataset_mini — Knowledge Compiler Reference Benchmark

This is the reference test corpus for the Knowledge Compiler. It is
deliberately small (rebuilds in ~10 minutes on an RTX 3060) and engineered
to exercise specific compiler features rather than to provide comprehensive
domain coverage.

`dataset_local/` is the original organic FPGA corpus. `dataset_mini/` is
its purpose-built successor: smaller, faster to rebuild, and structured so
that each question maps to a known feature of the system under test.

## What This Dataset Tests

The corpus is partitioned into files that exercise distinct compiler
capabilities. Each file is intentionally narrow in scope.

| File | Purpose |
|---|---|
| `glossary.md` | Lexicon protection — terms here must be canonicalized consistently across all other files |
| `mini_fpga.md` | Within-pillar single-bit CDC core: metastability, setup/hold, 2FF synchronizer, PLL |
| `mini_cdc_advanced.md` | Multi-bit CDC + the explicit `contradicts` edge between ASIC and FPGA approaches |
| `mini_power_domains.md` | Power-gating, isolation cells, retention registers — exercises a different `functional_role` |
| `mini_cloud_data.json` | Pre-extracted KIR batch (TMR, SEU, configuration scrubbing) — exercises the JSON injection bypass and aerospace_hardware domain |
| `mini_team_dynamics.md` | Cross-pillar bridge content (organizational/behavioral influence on engineering outcomes) — v7 architecture validation |
| `mini_uncertain_evidence.md` | Single-source weakly-supported claim — tests that the synthesis layer expresses appropriate uncertainty rather than fabricating corroboration |
| `_meta/questions.md` | The benchmark question set, organized by topic group |

## Why a Reference Benchmark, Not a Production Corpus

This dataset is the safety net for every architectural change. The contract
is:

1. The 13+ questions in `questions.md` produce semantically correct answers
   on the current `main` branch.
2. Any change that regresses an answer here must be reverted or accompanied
   by an explicit, justified update to the expected-answer ground truth.
3. Architectural changes (Phase 1 onward of the v7 rollout) must produce
   answers that are at least as good as the locked baseline at every gate.

The corpus is small enough that a human can verify all answers in 10–15
minutes. That manual review is the validation step until the test matrix
is integrated into automated scoring.

## What Each Question Tests

Questions are grouped by topic and each group exercises a specific compiler
feature. See `test_matrix.json` for the machine-readable mapping.

### Topic 1 — Physics & Timing (within-pillar core)
Exercises the foundational causal chain: setup/hold violation → metastability.
Backward-BFS from a phenomenon to its physical root cause. Should always pass.

### Topic 2 — Single-Bit CDC Patterns
Tests forward-BFS from a problem to its canonical solution (2FF synchronizer)
and the chain through PLL → clock skew → setup/hold prevention.

### Topic 3 — Multi-Bit CDC
Specifically tests the v6.8 regression where the system recommended a 2FF
synchronizer for multi-bit data loss. The correct answer must distinguish
single-bit (2FF) from multi-bit (Asynchronous FIFO + Gray code).

### Topic 4 — ASIC vs FPGA Contradiction
Validates the `contradicts` edge surfacing and arbitration. The answer
should explicitly identify the cross-domain conflict and apply the FPGA
context arbitration rule.

### Topic 5 — Radiation & TMR
Validates the JSON injection path and the aerospace_hardware domain.
Tests that pre-extracted high-confidence batches integrate cleanly with
LLM-extracted prose content.

### Topic 6 — Power Domain Failures
Tests `functional_role` filtering. Power-domain queries should not pull in
CDC content via the metastability super-node, and vice versa.

### Topic 7 — Cross-Feature Interaction
Tests multi-hop reasoning across functional roles (clock gating × CDC).
This is the hardest within-pillar query class.

### Topic 8 — Cross-Pillar Bridge (v7 validation)
Expected to fail or produce a thin answer on v6.8. After v7 Phase 4–5 lands,
should surface the Conway's Law → missed-constraint → silicon-failure chain.
This is the regression test for v7 itself.

### Topic 9 — Uncertainty Handling
Tests calibration. The four-flip-flop synchronizer claim is intentionally
weak (single secondary source). The system must say "this claim is weakly
supported" rather than fabricate corroboration.

### Topic 10 — Provenance Distinction
Tests whether citation_count and weight produce visibly different confidence
in answers. With the v6.8 weight-saturation issue, this question's answer
will be flat. After diagnostic-driven calibration fixes, the answer should
distinguish strongly-supported claims from weakly-supported ones.

## Running the Benchmark

python benchmark/run_benchmark.py \
    --dataset ./dataset_mini \
    --questions ./dataset_mini/_meta/questions.md \
    --output-dir ./benchmark/results

Compare the resulting timestamped output file against the locked baseline
at `benchmark/results/baseline_v68.md` (or the most recent locked baseline
for the current architecture version).

## When to Update This Dataset

- **Add a question** when a real-world bug is found that the existing
  questions don't catch. The new question becomes part of the regression
  contract.
- **Add a file** when a new compiler capability needs targeted exercise
  (e.g., a new `functional_role`, a new domain).
- **Do not modify existing files** without re-baselining and documenting
  the change in `CHANGELOG.md`. Existing files are part of the regression
  contract.

## Relationship to Other Corpora

- `dataset_local/` — historical organic FPGA corpus, kept for archival
  comparison only. Not the primary benchmark.
- `dataset_eng_archive.zip` — the abandoned mid-scale corpus.
  Concept-mining reference for v7 Phase 6 generation.
- `dataset_v7/` (planned) — the YAML-frontmatter atomic corpus that will
  replace this benchmark when v7 is validated. Until then, `dataset_mini`
  remains the reference.