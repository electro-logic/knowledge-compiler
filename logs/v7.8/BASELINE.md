# v7.8 Baseline — Structured Final Answer Block

**Date:** 2026-05-11
**Comparison reference:** `logs/v7.7_baseline/EVALUATION.md` (v7.7 baseline, 11/32 numeric pass)
**Sprint commits:** `29af75c` (synthesis prompt) → Phase 4 commit (analyzer + parser + docs)
**Corpus state:** 314 nodes / 457 edges (no change from v7.7 baseline measurement; atomic files untouched, only `domain_prompts.json` edited)

---

## Headline

| Metric | v7.7 baseline | v7.8 | Δ |
|---|---|---|---|
| Numeric pass rate | 11/32 (34%) | **31/32 (97%)** | +20 pass · +63 pp |
| Keyword pass rate | 4/6 (67%) | 4/6 (67%) | unchanged |
| Aggregate (numeric + keyword) | 15/38 (39%) | **35/38 (92%)** | +20 pass · +53 pp |

Target from the v7.8 sprint plan was 25–29/32 (78–91%). Actual: **31/32 (97%) — exceeds upper target.**

The single numeric failure is GEO-Q3 (case 2 per the sprint plan — see "Residual failures" below).

---

## Per-folder breakdown

| Folder | Numeric pass | v7.7 baseline | Methods (numeric) |
|---|---|---|---|
| `mechanics` | n/a (0 numeric) | n/a | n/a |
| `analytic_geometry` | 3/3 (100%) | 0/3 (0%) | 3 yaml_block |
| `geometry_and_topology` | 5/6 (83%) | 1/6 (17%) | 5 yaml_block · 1 regex |
| `complex_analysis` | 6/6 (100%) | 1/6 (17%) | 6 yaml_block |
| `fpga` | n/a (0 numeric) | n/a | n/a |
| `linear_algebra` | 17/17 (100%) | 9/17 (53%) | 17 yaml_block |
| **TOTAL** | **31/32 (97%)** | **11/32 (34%)** | **31 yaml_block · 1 regex** |

Linear algebra keyword: 4/6 (unchanged from v7.7 baseline — string-keyword scoring path was not touched in this sprint).

---

## Scoring method distribution (numeric questions)

| Method | Count | % of numeric |
|---|---|---|
| `yaml_block` | 31 | 97% |
| `yaml_malformed` | 0 | 0% |
| `marker` | 0 | 0% |
| `regex` | 1 | 3% |
| `no_match` | 0 | 0% |

The `yaml_block`-dominant distribution validates the v7.8 synthesis-side contract end-to-end:

- The synthesis LLM (`deepseek-r1:14b`) emitted the structured `### Final Answer` YAML block on **31 of 32 numeric questions** (97%).
- Zero `yaml_malformed` cases — every block that was emitted parsed cleanly through `yaml.safe_load` with a numeric `value` field.
- The single `regex` fallback (GEO-Q3) is documented below.

---

## Residual failures

### GEO-Q3 (right answer, no_block per sprint plan's case 2)

- **Question:** "A right triangle has an angle of 30° and a hypotenuse of 10. What is the length of the opposite side?"
- **Expected:** 5.0
- **Extracted:** 30.0 (via `regex` fallback)
- **Scoring method:** `regex`

The synthesis answer contained a valid YAML block with `value: 5.0`, but **dropped the `### Final Answer` section header**:

```
... the length of the opposite side is:

```yaml
value: 5.0
unit: ""
```

This result aligns with the sine function relationship ...
```

The parser anchors on `### Final Answer\n\`\`\`yaml`, so the bare-yaml block didn't match and the chain fell through to whole-answer regex, which grabbed `30` from "30°". The right answer was in the response; the prompt-follow miss was on the section header.

**Disposition:** logged for v7.10. Two viable fixes:
1. Strengthen the synthesis prompt to make the header non-optional (e.g., few-shot example).
2. Relax the parser to accept yaml blocks containing a numeric `value:` key even without the header anchor.

Fix (2) risks false positives (any yaml block in an answer would be scored); fix (1) is the safer move. Either way it's a one-line change scoped to v7.10's clean-up sprint.

---

## Mechanics over-application

All 5 mechanics questions are qualitative (no `expected_value`) but the synthesis LLM emitted `### Final Answer` blocks on **5/5** of them anyway. The blocks are harmless — they aren't scored when `expected_value` is None — but they indicate the LLM is over-applying rule 6.

**Disposition:** cosmetic. The synthesis prompt's "omit for qualitative questions" clause needs sharper few-shot anchoring. Queued for v7.10 alongside the GEO-Q3 fix.

---

## Anti-goals (held)

- **No traversal, reasoner, or graph-store changes.** v7.7's bridge-aware traversal is still planned; the graph state is unchanged from the v7.7-baseline measurement (314 nodes / 457 edges).
- **No corpus content changes.** Atomic `.md` files untouched. The only dataset edits were the `> extraction_pattern:` annotation strips and `schema_notes` description rewrites in `_meta/` files.
- **No SymPy unit normalization.** The `extracted_unit` field is populated (`"N"`, `"square units"`, `"°"`, `"degrees"`, etc.) but not validated against `expected_unit`. Unit-aware comparison is v7.10 territory.

---

## Corpus integrity

- **YAML linter:** `0 errors, 0 warnings, 135/135 files passing` (unchanged from v7.6.6 baseline).
- **Corpus audit:** `127 atomic files / 127 unique node IDs / 278 relation references / 0 dangling targets`.

---

## Cost

- **One-time glossary recompile:** ~52 minutes wall-clock. Editing `domain_prompts.json` invalidates the `compilation_version` hash in `graph/compilation_cache.py` (which is the SHA-256 of the full file + `ir/schema.py`), forcing all 8 glossary scopes to re-extract on the first v7.8 run. Per-scope variance was wide (1:39 to 14:02), driven by glossary content size. Amortised: every subsequent v7.8+ run hits the cache.
- **Phase 3 reasoning** (cache-hot, 4 folders): 67 minutes wall-clock (geometry 12:45 + complex_analysis 9:14 + fpga 14:36 + linear_algebra 30:32).
- **Total v7.8 measurement run:** ~2 hours wall-clock from canary start. Cumulative LLM compute: cached across runs.

The narrower cache-key optimisation (hash only `extraction` section, not `reasoning`) is documented in `docs/CHANGELOG.md`'s migration notes as a deferred follow-up.

---

## What's next

- **Tag v7.8** at the Phase 4 commit. Done after this baseline is reviewed.
- **v7.7 (the traversal release)** is now unblocked. It will be measured against THIS baseline (`logs/v7.8/EVALUATION.md`), not the pre-traversal `v7.7_baseline/` snapshot — that one is preserved untouched as the v7.6.6 corpus reference.
- **v7.10** picks up: GEO-Q3 case-2 fix, qualitative-question prompt-follow, SymPy unit normalization on `extracted_unit`.
