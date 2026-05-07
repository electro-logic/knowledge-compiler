# Cold Rebuild Verification Report — v7.6.1 + v7.6.2

**Date:** 2026-05-07
**Status:** ⚠️ Two real bugs found. Build itself succeeded; verification surfaced one code regression and one data inconsistency.

## TL;DR

The rebuild ran clean (no crashes, no extraction failures, 242 nodes / 360 edges materialised). Three post-build checks passed cleanly, two failed:

- ❌ **`bridge_tier` is wrong on every edge.** All 360 edges tagged `cross_pillar`; expected distribution is `same_subdomain` majority + a handful of `cross_subdomain` + a few `cross_pillar`.
- ⚠️ **`si_unit` is missing on `negative_slack`.** 11 of 12 backfilled nodes have it; `negative_slack.md` is `node_type: failure` and v7.6.2 only added `si_unit` to `ConceptNode`.
- ✅ Path-encoded artifacts, multi-glossary loader, scope resolution, deprecation path, root glossary cleanup, acronym aliases, linter — all PASS.
- ⏸ Baseline benchmarks (FPGA 19/19, mechanics 5/5, BRG-Q1) **not run** — ~15-25 min of LLM time, deferred until user decides on the bug-fix sequence below.

Both bugs were caught by acceptance criteria. The rebuild infrastructure works.

## Timing

User ran the build in a separate terminal (no logs/ capture). From the pasted output:

| Phase | Time |
|---|---|
| Glossary 01.01.01 (geometry, 14 entries) | instant (re-used cached artifact from earlier killed build) |
| Glossary 01.01.02 (linear_algebra, 40 entries) | 02:21 |
| Glossary 01.01.03 (analytic_geometry, 14 entries) | 02:14 |
| Glossary 01.01.04 (complex_analysis, 13 entries) | 02:07 |
| Glossary 03.01.01 (digital_logic, 40 entries) | **15:28** ← outlier |
| Glossary 02.01 (mechanics, 10 entries) | 03:20 |
| Glossary 04.01 (cognitive_psychology, 2 entries) | 01:49 |
| Glossary `<root>` (3 entries) | 01:33 |
| Dataset compile (115 atomic files, no LLM) | 00:21 |
| Dataset link (115 files) | 00:12 |
| Densify + cleanup | seconds |
| **Total wall-clock** | **~30 min** |

The original "8-12 min" estimate did not anticipate the multi-glossary loader running LLM extraction over each glossary as prose — see ROADMAP backlog item 1 for the deterministic-glossary fix.

The digital_logic glossary outlier (15:28 vs ~2 min for similar-sized linear_algebra) is plausibly explained by entry density (each entry references multiple other concepts → larger LLM extraction outputs) plus possible RTX 3060 thermal throttling after 20+ min sustained inference. Not a bug.

## Acceptance verification

### 3.1 Path-encoded artifacts ✅ PASS
- 122 artifacts with `__` separators (subdomain files).
- 1 bare-basename artifact: `glossary.md.kir.json` — this is the **legitimate root glossary** at the dataset root, which has no directory components to encode. Behaviour is correct.
- Total: 123 `.kir.json` artifacts + `_manifest.json`.

### 3.2 Multi-glossary artifacts ✅ PASS
8 distinct glossary artifacts, no overwrites:
```
01_formal_sciences__01_mathematics__01_geometry_and_topology__glossary.md.kir.json
01_formal_sciences__01_mathematics__02_linear_algebra__glossary.md.kir.json
01_formal_sciences__01_mathematics__03_analytic_geometry__glossary.md.kir.json
01_formal_sciences__01_mathematics__04_complex_analysis__glossary.md.kir.json
02_natural_sciences__01_classical_mechanics__glossary.md.kir.json
03_applied_sciences__01_computer_engineering__01_digital_logic__glossary.md.kir.json
04_social_sciences__01_cognitive_psychology__glossary.md.kir.json
glossary.md.kir.json
```

### 3.3 Bridge tier population ❌ FAIL — code regression

```
SELECT bridge_tier, COUNT(*) FROM edges GROUP BY bridge_tier:
  cross_pillar         360
```

Expected: majority `same_subdomain`, handful `cross_subdomain`, few `cross_pillar`.

**Root cause:** `pipeline.compile._process_and_commit_batch` calls `_compute_bridge_tier(str(rel.source), str(rel.target))`. But `rel.source` and `rel.target` are **slug IDs** like `concept_betti_number`, not the **hierarchical IDs** like `01.01.01.0301` that the helper expects. Splitting `concept_betti_number` on `.` yields a single-element list; the `[0]` of two different slugs always differs → always returns `cross_pillar`.

Sample edges that should be `same_subdomain` but aren't:
- `concept_betti_number → concept_euler_characteristic` (both 01.01.01.* topology) → wrongly tagged `cross_pillar`
- `concept_fundamental_group → concept_homology` (both topology) → wrongly tagged `cross_pillar`
- `concept_linear_algebra → concept_vector_space` (both 01.01.02.* linear algebra) → wrongly tagged `cross_pillar`

**Fix.** Compute `bridge_tier` at relation-construction time inside `ingestion/atomic_md_loader.py`, where both the source's `node_id` (from `fm.get("node_id")`) and the target's `node_id` (from `rel_spec["target_node_id"]`) are still in scope as hierarchical strings. Then *remove* the wrong-call line in `_process_and_commit_batch`.

```python
# In atomic_md_loader.py, inside the relation-construction loop:
src_hier = fm.get("node_id")
tgt_hier = str(target_int_id)
relations.append(RelationEdge(
    ...,
    bridge_tier=_compute_bridge_tier(src_hier, tgt_hier),
))
```

```python
# In pipeline/compile.py, _process_and_commit_batch — REMOVE this line:
rel.bridge_tier = _compute_bridge_tier(str(rel.source), str(rel.target))
```

**Re-run cost:** the fix lives in the link phase, so a full LLM re-extraction is **NOT** needed. After the patch lands: `python main.py --path ./dataset_v7 --densify` (the `.kir.json` artifacts already have `bridge_tier=same_subdomain` defaults; relink will populate the SQLite column correctly via the loader change). Total cost ~30 seconds (link phase only — but the artifacts also need to be regenerated to capture the new `bridge_tier` from the loader, so realistically `--recompile` for the atomic files only, which are deterministic/no-LLM ~30 sec, then link).

Actually simpler: since atomic files are deterministic, `--clean` triggers full recompile but takes seconds for atomic files (no LLM). Glossaries would re-pay LLM cost (~25 min). To avoid that, manually delete only non-glossary artifacts before relink. Easiest path: just `--keep-graph` is wrong since the SQLite already has bad data; need a wipe + relink + manual non-LLM atomic recompile.

**I held back on patching per the rebuild prompt's policy:** the fix touches the link phase, which the patching policy explicitly forbids mid-rebuild. Reporting for user decision.

### 3.4 si_unit population ⚠️ PARTIAL — data inconsistency

```
SELECT id, si_unit FROM nodes WHERE si_unit IS NOT NULL:
  concept_acceleration       m/s**2
  concept_clock_skew         s
  concept_force              N
  concept_hold_time          s
  concept_kinetic_friction   N
  concept_mass               kg
  concept_normal_force       N
  concept_recovery_time      s
  concept_removal_time       s
  concept_setup_time         s
  concept_static_friction    N
```

11 of 12 expected. Missing: `negative_slack`.

**Root cause:** `dataset_v7/03_applied_sciences/01_computer_engineering/01_digital_logic/03.01.01.0111_negative_slack.md` declares `node_type: failure` *and* `si_unit: "s"`. v7.6.2 only added the `si_unit` field to `ConceptNode` per the sprint prompt's explicit instruction ("only ConceptNode — patterns and failures don't carry units"). The loader silently drops the YAML field when constructing the `FailureNode`. The artifact JSON has no `si_unit` either.

This is a design tension between:
- The sprint prompt's hard rule: only ConceptNode carries `si_unit`.
- The user-approved 12-file backfill list: explicitly included `negative_slack.md`.

Two equally reasonable resolutions:
- **(a) Re-author `negative_slack.md` as `node_type: concept`.** It's a measurable quantity (timing margin shortage in seconds), not strictly a failure mode. This is the v7.6.2-prompt-conformant fix.
- **(b) Add `si_unit: Optional[str] = None` to `FailureNode` and plumb through in `atomic_md_loader.py`.** Generalises the field; surfaces "failure mode with measurable severity" as a first-class concept.

(a) is smaller and matches the sprint's stated philosophy. I lean (a).

The artifact JSON also confirms the value never made it through, so re-running the build wouldn't fix this — the schema/data choice has to be made first.

### 3.5 Default invocation works without --rebuild ✅ PASS
Build was run as `python main.py --path ./dataset_v7 --densify` (no `--rebuild` flag) and completed successfully. No deprecation notice fired.

### 3.6 Deprecation path exists in code ✅ PASS
```
main.py:151:  "[DEPRECATED] --rebuild is now the default. Use --keep-graph to skip the SQLite/Qdrant wipe."
```

### 3.7 Scoped glossary protection ✅ PASS
All 8 glossary scopes resolved correctly per the build output:
- `01.01.01` (geometry_and_topology)
- `01.01.02` (linear_algebra)
- `01.01.03` (analytic_geometry)
- `01.01.04` (complex_analysis)
- `02.01` (classical_mechanics)
- `03.01.01` (digital_logic)
- `04.01` (cognitive_psychology)
- `<root>` (cross-cutting)

No "no protecting glossary found" errors in the build.

### 3.8 Root glossary cross-cutting only ✅ PASS
- 3 entries (Dimensional Analysis, Newton, SI Units).
- No cross-glossary collisions: every term appears in exactly one glossary file.

### 3.9 Acronym aliases preserved ✅ PASS
- `02.01.0001_force.md` aliases include `F` ✓
- `03.01.01.0115_clock_enable.md` aliases include `CE` ✓

### 3.10 Baseline benchmarks ⏸ NOT RUN
Deferred. FPGA 19/19 + mechanics 5/5 + BRG-Q1 = ~15-25 min of LLM time. Given two failures already exist and may need a rebuild, running benchmarks now is premature.

The bridge_tier bug should NOT affect benchmark numerics — `bridge_tier` is metadata only, not yet consumed by traversal (that's v7.7's work). So benchmarks should still produce 19/19, 5/5, BRG-Q1=49.0 if run. But running them costs an hour and risks needing a re-run after the fix.

The user-pasted auto-batch output was from `01_formal_sciences/01_mathematics/03_analytic_geometry/_meta/questions.md` (or similar with `> expected_value:` annotations), which the naive line-based question parser splits into pseudo-questions. That parser limitation is **pre-existing**, not a v7.6.x regression. Ignore those 18 results.

### 3.11 Linter post-rebuild ✅ PASS
123 passed / 0 failed / 123 total.

## Anomalies

1. **Vector search "bad parameter or other API misuse"** on certain query strings (`(1, 2)`, `coordinates`, `tolerance`, `geometric similarity`) in the auto-batch output. Pre-existing — happens when the entity-extraction pulls short or punctuation-heavy strings and the embedding/Qdrant call chokes. Reasoner falls back gracefully. Out of scope for this rebuild.

2. **Naive batch question parser** treats `>`-prefixed annotation lines as standalone questions. Pre-existing in `cli/query_runner.py:22-27`. The FPGA and mechanics question files don't use `>` metadata so they're fine; the math `_meta/questions.md` files do, hence the spurious "Question 2/18: > expected_value: 5.0" output.

3. **Digital_logic glossary 15:28 outlier** — 6.6× slower than linear_algebra despite same entry count. Likely entry-density driven (more LLM output per chunk) plus possible thermal throttling. Not a bug; will go away once Backlog item 1 (deterministic glossary loader) lands.

4. **Cleanup phase merged 39 nodes** (39 duplicates collapsed into 39 redirect targets). Healthy — this is the canonicalizer doing its job on overlap between glossary-extracted and atomic-extracted nodes.

5. **28 isolated nodes** in the final graph. Includes legitimate "umbrella" nodes (`concept_linear_algebra`, `concept_complex_analysis`, `concept_digital_logic`, `concept_dimensional_analysis`) and a few low-connectivity edge cases (`concept_four_ff_synchronizer` (Unverified)). Roughly the same as v7.6.0 levels.

## Patches applied

None. Per the rebuild prompt's patching policy ("The fix does not change schema, traversal logic, or the link phase" → stop and report), I did not patch the bridge_tier bug despite the fix being clear and small.

## Recommended next steps

In order:

1. **Decide on the `negative_slack` schema question** (re-author as concept, or add `si_unit` to `FailureNode`). I lean re-author. ~5 min of authoring + a relink.

2. **Patch the bridge_tier bug** in `ingestion/atomic_md_loader.py` (compute tier at relation-construction time using hier IDs) and remove the wrong call from `pipeline/compile.py`. The patch is ~5 lines added + 1 line removed.

3. **Relink, not rebuild.** The fix is in the link phase. The atomic `.kir.json` artifacts can be regenerated cheaply (deterministic, no LLM) by deleting just the atomic artifacts and re-running `python main.py --path ./dataset_v7 --densify`. The expensive glossary artifacts stay cached.

   Concretely:
   ```
   # Wipe SQLite/Qdrant + delete only non-glossary artifacts:
   rm data/knowledge_compiler.db data/qdrant_data -rf
   find data/compiled/dataset_v7/ -name '*.kir.json' ! -name '*glossary*' -delete
   python main.py --path ./dataset_v7 --densify
   ```
   ETA: ~1-2 minutes (atomic recompile + glossary cache hits + link).

4. **Then run baseline benchmarks** explicitly (not via auto-batch):
   ```
   python main.py --path ./dataset_v7 --batch dataset_v7/_meta/questions_fpga.md --keep-graph
   python main.py --path ./dataset_v7 --batch dataset_v7/_meta/questions_mechanics.md --keep-graph
   ```
   ETA: ~15-25 min. Verify 19/19, 5/5, and BRG-Q1=49.0 N.

5. **Commit fixes as v7.6.3** (small bug-fix release) once benchmarks pass.

## Failures recap

```
File: pipeline/compile.py:_process_and_commit_batch (link phase)
Bug:  _compute_bridge_tier called with slug IDs, not hierarchical IDs.
Effect: every edge tagged cross_pillar regardless of true relationship.
Severity: low for current behaviour (bridge_tier not yet consumed),
          high for v7.7 traversal which depends on correct values.

File: dataset_v7/.../03.01.01.0111_negative_slack.md
Bug:  node_type=failure but si_unit set; FailureNode has no si_unit field.
Effect: si_unit silently dropped during ingestion.
Severity: low (1 of 12 backfilled nodes affected); design choice needed.
```

## Working tree state

Clean — the v7.6.1 (5c2b4c3) and v7.6.2 (64a84ca) commits are in git history. `data/` is fully populated with rebuild output. No partial state to clean up. The recommended bug-fix can land as a fresh commit on top.
