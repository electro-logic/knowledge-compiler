# Knowledge Compiler — Roadmap

> **Historical (December 2026).** The project closed on 2026-07-31 and nothing below is planned any more. The v8 track and its verdict are in [v8/CLOSING.md](v8/CLOSING.md); the current state is in the [README](../README.MD#project-status-closed).

**Status:** Living document. Reflects intent, not commitment. Updated at the end of each shipped phase.
**Current release:** v7.13 (Cross-pillar corpus expansion — 3 new subdomains [quantum_physics, biochemistry, nanoelectronics] + 22 atomic files + 10 explicit cross-domain bridge edges (6 cross-pillar + 4 cross-subdomain). Plus two ingestion-loop optimizations: per-term glossary cache and pre-flight GPU residency check. Atomic count: 130 → 152. Graph: 376 → 464 nodes, 554 → 674 edges. Linter 163/163 pass, 0 dangling targets.)
**Recent prior:** v7.12 (Diagnostic-led simplification — removed intent-aware direction selection. Phase 0c diagnostic showed `forward ⊂ both` for every query's trace and forward never wins on correctness; v7.11's effective behaviour (everything → `"both"` because every query collapsed to `root_cause`) is now the explicit code. 32/32 numeric + 4/6 keyword + 0 pass/fail transitions vs v7.11. Net −56 lines across 7 source files.)
v7.11 (SymPy-backed tiered unit comparison + parser robustness — 32/32 numeric, 31/32 unit_match vs v7.10's 5/32.)
v7.10 (Carryover cleanup — LIN-Q25 bidirectional union; GEO-Q3 header anchor; narrowed cache key.)
**Web UI:** v6.9.1 (auto-discover baselines + selector; defaults to newest. Reads per-baseline reviews from `logs/<baseline>/manual_reviews.json`.)
**Last updated:** 2026-05-13

This document is forward-looking. The ground truth for what shipped is `CHANGELOG.md`; the rationale per release lives in `docs/release notes.md`.

The plan below replaces the previous v7.7-onward plan after considering the v8.0 / v9.0 strategic specs. The decision was to **defer the full v8.0 strategic redesign** (full flattened-AST `SymbolicModule`, damped exponential consensus formula, MoE federation, sandboxed Conjecture Engine, strict SVG pipeline) and instead cherry-pick two specific, low-risk ideas from it. The rest is parked under a v9.0 R&D track to be revisited when the corpus and hardware envelope warrant it. See "Deferred Work" at the bottom for rationale.

---

## v7.9 — Bridge-Aware Traversal ✅ shipped

Closes the three traversal-layer defects the v7.7 baseline diagnosed: hardcoded `[:10]` entry-node cap, uniform `0.9^depth` BFS decay regardless of `bridge_tier`, and the intent-dict comparison bug at `reasoner.py:110` that silently disabled the backward-BFS branch for `root_cause` queries.

**Phase 0 — intent-coercion fix** (`reasoner.py:_coerce_analysis`). phi4 returns intent as a single-key dict whose KEY is the label (e.g. `{"root_cause": "A setup time violation occurs when..."}`). Coerce the dict to its first-key string; downstream comparison at line 110 then works unchanged. This alone narrowed math edges/query by ~50 and FPGA by ~86 (155→69).

**Phase 2 — adaptive entry-node selection** (`reasoning/traversal.py:_select_entry_nodes`). Keep every candidate within `gap_threshold=0.25` of the top score, bounded by `min_keep=3` / `max_keep=15`. FPGA queries narrow to 3-7 anchors (sharp score drop-off pattern); math queries keep up to 15 (tight cluster pattern). Replaces the fixed `[:10]` slice that was the worst of both.

**Phase 3 — bridge-tier-aware BFS decay** (`reasoning/traversal.py:TIER_DECAY`, `graph/sqlite_store.py:get_decayed_subgraph` `decay_by_tier` parameter). Per-edge decay lookup by `bridge_tier`: `same_subdomain=0.95` (propagates well), `cross_subdomain=0.80` (moderate), `cross_pillar=0.65` (strong attenuation — at depth 4 the cross_pillar weight drops from 0.66 to 0.18). The BRG-Q1 sine→inclined-plane bridge survives at depth 1-2.

**Headline measurement against v7.8 baseline (`logs/v7.8/BASELINE.md`):** 30/32 numeric + 5/6 keyword = 35/38 aggregate (same as v7.8 aggregate; case-shuffled — GEO-Q3 case-2 flake regressed, VEC-Q21 keyword recovered). BRG-Q1 cross-pillar bridge alive at 49.0. GEO-Q3 trace top edges now correctly geometric (cosine_function, sine_function, tangent_function at same_subdomain weight 0.850) — the v7.8 Newton's-law contamination is gone. Math edges/query down 17-28%; FPGA edges/query down 74%; cross-pillar fire rate down 0.6-0.8 pp in 4 of 6 folders. Full document at `logs/v7.9/EVALUATION.md` and `logs/v7.9/BASELINE.md`.

**No glossary recompile cost** — v7.9 touches `reasoner.py`, `reasoning/traversal.py`, `graph/sqlite_store.py`. None are in the `compilation_version` hash. Glossary cache stays hot across the v7.8 → v7.9 transition.

### Carryovers to v7.10 (all closed in v7.10 ✅)
- **GEO-Q3 case-2 flake** — closed by Phase 2a header anchor ("MANDATORY AND VERBATIM"). v7.10 extracts 5.0 via yaml_block.
- **LIN-Q25 directionality regression** — closed by Phase 3 bidirectional union for root_cause queries. v7.10 extracts 0.0; the eigenvector → span forward edge is reachable again.
- **Math edges/query** — rose from ~250 to ~310 with bidirectional restoration (still in budget). gap_threshold sweep to 0.15 was *not* run; defer to v7.11 if numbers want trimming.

---

## v7.8 — Structured Final Answer Block ✅ shipped

Lands before v7.7 (the bridge-aware traversal release) because the synthesis-prompt fix is independent and the v7.7 baseline made the case for it inescapable: 21/32 numeric FAILs were the regex grabbing the first signed number in the question's coordinate echo (e.g. ANA-Q1 extracted `1.0` from `(1, 2)` instead of `5.0` from "5 units"), not actual reasoning errors.

The synthesis LLM is now contractually required (rule 6 of `domain_prompts.json:reasoning.synthesis_instructions`) to end any numeric-answer response with a `### Final Answer` section containing a fenced YAML block: `value: <bare float>`, `unit: "<SymPy-parseable string>"`. The parser (`tools/_score_helpers.extract_from_yaml_block`) reads it directly. Both `cli/query_runner.py` (live `--report-json`) and `tools/rescore_evaluation.py` (post-hoc) import from the same helper module, so the two scoring paths can never drift again. 4-path chain: `yaml_block → yaml_malformed → marker → regex → no_match`; `yaml_malformed` is surfaced explicitly so prompt-iteration candidates show up in the analyzer instead of silently regex-falling-through.

Migration: 38 `> extraction_pattern:` lines stripped from `_meta/questions*.md` and 37 `extraction_pattern` keys from `test_matrix*.json` via `tools/strip_extraction_patterns.py --apply` (mandatory `--dry-run` discipline taken from the v7.6.6 sweep_context_scope lesson). Five stale `schema_notes.must_compute` description strings rewritten to point at the Synthesis Contract. `logs/v7.7_baseline/manual_reviews.json` moved to `manual_reviews_pre_v7_8.json.bak` (the review keys are answer-text-derived and become stale after v7.8 ships).

Cost: one-time ~45 min glossary recompile. Editing `domain_prompts.json` invalidates `graph/compilation_cache._compute_compilation_version()` (full-file SHA-256), forcing every glossary scope to re-extract on first run. A narrower cache key (hashing only the `extraction` section) was considered and deferred as out-of-scope. The cost amortises across all subsequent runs.

Headline numbers: written to `logs/v7.8/EVALUATION.md` and `logs/v7.8/BASELINE.md` after the v7.8 re-baseline against the 6 corpus folders (Phase 5).

### Numbering note for the user
The v7.8 slot was previously placeholder for a corpus-expansion sprint (linear algebra extension, complex analysis batch, etc.). That work needs renumbering — left to the user, not unilaterally renamed here.

### v6.10 candidate — **obsoleted by v7.8**
The "Skip all extraction artifacts" bulk action was queued to clear ~25% of the v7.7 baseline's auto-FAILs that were actually correct answers. v7.8 eliminates the failure mode at its source; there's nothing left to bulk-skip. The Web UI v6.10 slot is open for a different purpose.

---

## v7.7 Baseline Evaluation — Pipelined Per-Folder Measurement ✅ shipped

Not a tagged release. Pure evaluation tooling and a captured measurement against the linter-clean v7.6.6 corpus. v7.7's bridge-aware traversal will be measured against this. Web UI v6.9's Manual Review tab is the qualitative companion.

Tooling: `cli/query_runner.py` rewritten with a structured `parse_questions_md()` (handles both `# --- ID: Topic ---` and `# --- Topic N: Title ---` formats; attaches `> expected_value:` annotation lines) and a `--report-json` plumbed through `main.py`. `tools/analyze_evaluation.py` produces per-folder sections + checkpoint summaries. `tools/finalize_evaluation.py` produces cross-folder aggregates. `tools/rescore_evaluation.py` re-scores existing JSONs with 3-path logic (None / number with marker-then-regex fallback / string with substring match) and adds `scoring_method`.

Pipelined execution: six folders evaluated in spec order (mechanics → analytic_geometry → geometry → complex_analysis → fpga → linear_algebra) with explicit user checkpoints between folders. Total wall-clock ~62 min, but reading happens in parallel with later folders' compute. One commit per folder + rescore commit + finalize commit (`bc09a04` through `a547232`).

Headline numbers: **11/32 numeric pass (34%) + 4/6 keyword pass** post-rescore (was 8/38 on first pass — the loose regex was grabbing input values). **BRG-Q1 passed at 49 N** and its trace touched 9/9 cross-pillar + 19/19 cross-subdomain edges. Bridge tier usage 91.4% / 5.7% / 2.9% vs corpus 93.2% / 4.2% / 2.6%. Coverage: 78 of 314 nodes never reached, 10 of 455 edges never fired. Full document at `logs/v7.7_baseline/EVALUATION.md`.

### Defects surfaced (queued for v7.7)
- **Reasoner intent is a dict, not a string.** `reasoner.py:110`'s `intent == "root_cause"` is always False → backward-BFS root-cause optimisation never fires. Predates the sprint.
- **Graph drift in shared SQLite.** Mid-sprint state was 314 / 457 (+48 nodes, +21 edges) vs v7.6.6's 266 / 436, despite every batch using `--keep-graph`. Likely entry-resolution insertions in `reasoner.ask()`. Needs investigation before v7.7 quotes deltas.
- **Hard cap of 10 entry nodes** on every query produces flat 70%-of-graph fan-out for math queries (vs 20–85% for FPGA queries that anchor on specific patterns). The asymmetry is exactly what bridge-aware traversal should fix.
- **Inconsistent ground-truth conventions** across folders. Mechanics/FPGA carry it in `test_matrix_*.json`; math folders use inline `> expected_value:`; linear_algebra mixes numeric and string-keyword values in the same field.

---

## Web UI v6.9 — Manual Review Tab ✅ shipped

Pure UI sprint alongside v7.6.6. Adds a fourth tab to the dashboard for qualitative review of the v7.7 baseline (82 questions across 6 raw JSONs in `logs/v7.7_baseline/raw/`). Verdict (Correct / Partial / Wrong / Skip), 0–5 score, predefined + free-text tags, free-form notes per question. Atomic JSON persistence at `logs/v7.7_baseline/manual_reviews.json`, keyed by `<file_stem>::<question_id>` (because question IDs aren't globally unique — `Q9` collides between `complex_analysis.json` and `linear_algebra.json`). Sidebar list with progress meter and filters: reviewed/pending, folder, numeric/qualitative, and auto-result PASS/FAIL. "Show entry nodes in graph" reuses the v6.8 `focus_target` mechanism — no graph-view changes.

Adaptive layout: when the chat is hidden (sidebar `Hide Chat Panel` toggle, or the in-tab `◀ Hide chat / ▶ Show chat` button — both wired to the same `hide_chat` flag), the detail panel splits internally so the question and the review form sit side-by-side; otherwise they stack. Verdict buttons use a 2×2 grid in the form column.

Operational note: a `.streamlit/config.toml` (`fileWatcherType = "poll"`) ships in the repo to work around the host's exhausted inotify watch limit; permanent system-side fix is documented inline.

### v6.10 candidate
"Skip all extraction artifacts" bulk action that auto-marks numeric questions whose answer text contains the expected value as `Correct` + tag `extraction artifact`. The v7.7 baseline shows 21/32 numeric FAILs are this exact pattern (regex grabbed the first numeral in the question's coordinate echo), so the action would clear ~25% of the corpus in one click and let the user focus on the genuinely ambiguous cases.

---

## v7.6.6 — Context Scope Cleanup Sweep ✅ shipped

Mechanically swept the 24 `context_scope: Mathematics` warnings the v7.6.5 baseline left behind. Disposable `tools/sweep_context_scope.py` patches each offending YAML field with the target's canonical subdomain name (Linear Algebra, Geometry And Topology, Analytic Geometry, Classical Mechanics). Required two passes — the first script canonicalisation kept "and" lowercase, but the linter capitalises every word; second pass with `--allow-any` cleared the 13 casing residuals. Relink only (218 s, no LLM cost). Final state: 0 linter errors, 0 warnings, 135/135 files passing. Bridge tier 408/19/9 and graph totals (266 nodes / 436 edges) unchanged. v7.7 unblocked against a provably linter-clean corpus.

---

## v7.6.5 — Corpus Integrity Finalization + Clean v7.7 Baseline ✅ shipped

The parallel dataset cleanup that ran alongside v7.6.x engineering is closed. v7.6.5 is a finalization release, not a feature release: corpus_audit script added, two cog_psych files brought to canonical context_scope and ≥0.70 confidence, body-length spec updated to reflect the actual 512-token reality (180–300 hard ceiling 380), fresh cold rebuild, baseline benchmark numbers committed.

Final corpus state (post-rebuild): 0 errors, 24 warnings (all uniform style on cross-pillar bridges using `Mathematics` instead of target subdomain), 135/135 files passing the linter. Bridge tier 408/19/9. 13 si_unit nodes. 266 nodes / 436 edges. FPGA 19/19, Mechanics 5/5, BRG-Q1 49 N within tolerance. Frozen reference at `logs/v7.6.5/BASELINE.md`.

---

## v7.6.4 — Validation Tightening ✅ shipped

The linter, JSON schema, and `dataset.md` had drifted on `causality_type`. Pydantic didn't validate it at all. v7.6.4 brings four sources into agreement and adds two new linter checks:

1. `causality_type ∈ {hard, correlative}` enforced at three layers (JSON schema, Pydantic Literal, linter constant). The historically-permitted `soft` value is retired; 24 corpus instances across 19 files migrated to `correlative`.
2. Cross-pillar / cross-subdomain bridge `context_scope` consistency: warns when an edge's scope doesn't match the target's canonical subdomain context. Canonical names derived from the directory structure, not hardcoded.
3. Low-confidence warning: `confidence < 0.70` warns at lint time, with the established `_unverified` slug suffix as the legitimate exception.

Pre-investigation confirmed the existing target-existence check works correctly (synthetic dangling-target probe caught as expected). Three synthetic acceptance probes verify the new checks fire correctly.

Relink only (no LLM cost) via the v7.6.3 manifest restamp trick. Linter post-migration: 132/3/135 — the 3 remaining failures are pre-existing forward-reference dangling targets in mechanics files added between sessions, out of v7.6.4 scope. 28 new warnings — all genuine style issues that authoring discipline now catches automatically.

---

## v7.6.3 — Post-Rebuild Bug Fixes ✅ shipped

Two fixes surfaced by v7.6.2's cold-rebuild verification (`logs/REBUILD_REPORT.md`):

1. **`bridge_tier` computed at relation construction.** v7.6.2 called `_compute_bridge_tier` from the link phase with slug IDs (`concept_betti_number`), which always yielded `cross_pillar`. Fix moves the call to `ingestion/atomic_md_loader.py` where hierarchical IDs (`01.01.01.0301`) are still in scope. Result: 363 same_subdomain / 19 cross_subdomain / 9 cross_pillar — the distribution v7.7's traversal consumer needs.
2. **`si_unit` moved to `BaseNode`.** v7.6.2 only had it on `ConceptNode`; `negative_slack.md` is `node_type: failure` with `si_unit: "s"` and the field was silently dropped. Generalised the field so all node types carry it; the failure classification is preserved for arbitration laws.

Relink only (no LLM cost) thanks to a manifest-restamp trick that preserves the cached glossary artifacts. ~1-2 minutes total. Mechanics 5/5 + FPGA 19/19 baseline benchmarks pass.

---

## v7.6.2 — Cache Hardening, Bridge Tier Tagging, Multi-Glossary Loader, `si_unit` Metadata ✅ shipped

Originally scheduled as v7.6.1 + v7.6.2; merged after both turned out to require the same `compilation_version` bump. Seven interlocking changes bundled into one cold rebuild:

1. `_kir_stem` cache-key fix — both paths resolved before `relative_to`. Path-encoded artifact names land on disk.
2. `_manifest_key` helper — manifest dict keys are resolved-relative strings, portable across cwds. Legacy keys auto-migrate on next save.
3. `--rebuild` deprecated; cache always active; new `--keep-graph` to skip the SQLite/Qdrant wipe; legacy hash-skip path deleted.
4. `bridge_tier` field on every `RelationEdge`, populated at link time. SQLite `edges.bridge_tier` column added via idempotent `ALTER`. Schema accepts it as optional.
5. Multi-glossary loader: walks every `glossary.md`, derives a directory-based scope prefix, ingests each as a separate artifact.
6. Root glossary cleanup: 53 → 3 entries (cross-cutting only); subdomain glossaries own everything else; demoted acronyms preserved as parenthesised entries plus atomic-file aliases.
7. `si_unit` metadata field on `ConceptNode`. Optional, SymPy-parseable string. Twelve atomic files backfilled (6 mechanics, 6 timing). SQLite `nodes.si_unit` column added via idempotent `ALTER`. v7.10 (carryover unit normalization) / v7.12 (numeric guardrails) / v7.13 (equation nodes) will consume it.

Migration: `python tools/cache_admin.py --recompile dataset_v7 && python main.py --path ./dataset_v7 --densify`.

---

## v7.8 — Corpus Expansion (Phase 5, scoped down into smaller releases) — **needs renumbering**

> The v7.8 slot was taken by the Structured Final Answer Block release (see shipped section above). The corpus-expansion releases below retain their `v7.8.x` labels for git/PR history continuity, but the actual version assignments are open. Likely renumbering: bump each by 2-3 versions so they slot after the carryover (v7.10), Epistemic Schema Split (v7.11), Numeric Guardrails (v7.12), and Equation Nodes (v7.13) — i.e. v7.14.0+. Left to the user.

The v7.6 ROADMAP scheduled calculus + probability + electromagnetism in one release. That's three separate authoring batches and was unrealistic. Split into three point releases.

| Release | Subdomain | Target nodes | Notes |
|---|---|---|---|
| v7.8.0 | `01_formal_sciences/01_mathematics/02_linear_algebra` extension + `04_complex_analysis` (new) | already authored, ~20 nodes | The batch already in review. Merge after v7.6.2 ships. |
| v7.8.1 | `01_formal_sciences/01_mathematics/05_calculus_and_analysis` | ~30 (limits, derivatives, integrals, fundamental theorem, Taylor series) | Adds rich material for cross-pillar bridges into mechanics (kinematics ↔ derivatives). |
| v7.8.2 | `01_formal_sciences/01_mathematics/06_probability_and_statistics` | ~25 (random variables, distributions, CLT, hypothesis testing, Bayes) | Required by the v9.0 backlog's Dynamic Bayesian Truth Discovery; useful on its own. |
| v7.8.3 | `02_natural_sciences/02_electromagnetism` | ~25 (Maxwell's four equations, Coulomb, Gauss, Ohm at the field level) | Unlocks complex-number → AC circuit phasor bridges. |

Each release reuses the playbook: atomic file authoring → `yaml_linter` → `--rebuild --densify` → diagnostics → benchmark. Each ships with a per-subdomain `_meta/questions.md` and `_meta/test_matrix.json`. Each must include at least one `must_compute` numeric assertion to keep benchmarks honest.

### Acceptance per point release

- Linter: 0 errors on the merged corpus.
- Subdomain benchmarks ≥ 90% pass rate.
- All previous benchmarks (FPGA, mechanics, BRG-Q1, BRG-Q2) still pass.
- Graph diagnostics: isolated-node fraction stays under 25%.

---

## v7.12 — Diagnostic-Led Simplification ✅ SHIPPED 2026-05-12

Stepped back after v7.11 Phase 2's revert. Ran three Phase 0 diagnostics before iterating on prompts:

- **Phase 0a** — taxonomy of all 82 corpus queries, surfaced 5 distinct behavioural categories (top at 41.5%).
- **Phase 0b** — phi4 forced-choice with crisp 1-sentence definitions: **40/40 = 100% accuracy**. Model is capable; v7.11's "model unstable" diagnosis was incomplete.
- **Phase 0c** — direction-selection value experiment. `forward ⊂ both` for every query's trace; numeric pass 4/4 in either direction; forward never wins on correctness. Edges/query 115.3 vs 233.7 (forward narrower, no benefit).

Decision per criteria table: **Outcome C — remove the intent-direction machinery.** v7.11's effective behaviour (everything → "both") is now the explicit code. The intent classifier was decorative on this corpus and is gone; `functional_role` and `entities` extraction stay (still used downstream).

### Shipped

- **`reasoner.py:ask` direction selector removed.** `direction = "both"` always. Comments + module docstring rewritten.
- **`reasoner.py:_analyze_query`** — intent extraction removed from the LLM JSON spec. `_coerce_analysis` intent normalisation removed. Error-fallback dict no longer carries intent.
- **`reasoning/law_enforcer.py:enforce`** — `intent` positional parameter removed (breaking API change for direct callers; only caller `reasoner.py` updated). Law 1 in `_is_hardcoded_violation` is now unconditional (behaviourally equivalent to v7.11, where every query was `root_cause`).
- **`tools/analyze_evaluation.py`** — intent distribution line, "Intent classified as:" line, `_intent_label()`, and intent-related surprise detection all removed.
- **`extraction/prompt_templates.py:get_reasoning_intent_prompt`** removed (no callers).
- **`domain_prompts.json:reasoning.intent_analysis_prompt`** removed (was unused; reasoner used an inline prompt).
- **`ui/chat_view.py`** — intent badge gated to legacy labels only; v7.12+ traces don't render a chip.
- **Intent in per-question JSON output** kept as the literal stub `"removed_in_v7.12"` so historical reports still parse.

Net: **−56 lines** across 7 source files. `logs/v7.12/phase2c_simplification_audit.md` itemises every change.

### Measurement vs `logs/v7.11/BASELINE.md`

- Numeric 32/32 → **32/32** (zero change).
- Keyword 4/6 → **4/6** (zero change).
- Unit-match 31/32 → **31/32** (zero change).
- Pass/fail transitions: **0**.
- Edges/query drifts up modestly across folders (+0.6 to +12.8) — caused by phi4's entity list shifting when the analysis prompt drops the `intent` field. Synthesis is robust; no correctness impact.

### Phase 0 evidence (durable)

Even if the user later reopens intent-aware traversal, the v7.12 evidence chain is preserved:
- `logs/v7.12/phase0a_natural_taxonomy.md` — 5-category taxonomy with worked examples.
- `logs/v7.12/phase0b_distinguishability.md` + `phase0b_results.json` — phi4 forced-choice trial-by-trial.
- `logs/v7.12/phase0c_direction_value.md` + `phase0c/` — per-query forward-vs-both with trace overlap.

### Skipped (deferred to v7.13)

- **MECH-Q4 cosmetic block.** Prompt iteration is empirically dead-end (v7.10 + v7.11 ×2 + smoke test in this baseline all fail to close it). Next attempt: synthesis-side post-processing (strip the YAML block when prose has no numeric tokens and no unit literal).
- **`gap_threshold` sweep to 0.15.** Was conditional on Outcome A/B narrowing traversal; Outcome C didn't narrow traversal, so the sweep wasn't justified.
- **Cleanup persistence sidecar.** Cold rebuild → 266/436 transient state; documented in v7.11.

---

## v7.11 — SymPy Tiered Unit Comparison ✅ SHIPPED 2026-05-12 (untagged)

The originally-planned v7.11 ("Epistemic Schema Split") was deferred when SymPy unit comparison surfaced as higher-priority. v7.11 shipped Phase 0+1 (cold rebuild, drift resolution, parser robustness, SymPy tiered comparator); Phase 2 (intent classifier rewrite + MECH-Q4 rule 6c) was attempted twice and reverted ([`logs/v7.11/phase2_revert.md`](../logs/v7.11/phase2_revert.md)). The deferral is what v7.12 picked up via the diagnostic-first detour above.

Unit-match jumped from 5/32 → 31/32 (+26). Numeric pass 32/32 unchanged. No CHANGELOG/release-notes entry yet — v7.11 was committed to main but not tagged; the v7.12 release notes cite v7.11's revert as the precedent justifying the diagnostic approach.

---

## v7.13+ — Epistemic Schema Split (cherry-picked from v8.0, deferred from v7.11)

The one schema change from v8.0 that's worth pulling forward: split *literature consensus* (how many sources cite a claim) from *physical probability* (how often an event occurs). These are different things and the current single-`weight` field conflates them. Deferred from v7.11 (SymPy unit comparison preempted) and v7.12 (diagnostic-led simplification preempted); slot opens up when MECH-Q4 cosmetic-block fix and cleanup-persistence sidecar are addressed.

### Planned work

- **`RelationEdge.transition_probability`** (`Optional[float]`, default `None`). Used only on edges that model real-world frequencies — e.g., empirical failure rates, soft-error probabilities. Distinct from `weight` (literature consensus, computed by the existing source-weighted formula).
- **`RelationEdge.epistemic_type`** (`Literal["descriptive", "empirical", "simulated"]`, default `"descriptive"`). Authors declare what kind of edge this is. Pydantic `@model_validator` raises if `epistemic_type == "empirical"` but `transition_probability` is `None`.
- **No formula change.** The damped-exponential consensus formula proposed in the v8.0 spec is *not* adopted. Reasoning: it would silently invalidate every threshold currently tuned around the existing formula (the 0.85 / 0.95 authority cutoffs, the densifier prune threshold, the FPGA arbitration rules). The "infinite gradient" benefit is real in theory but no current query demonstrably fails because of saturation. Until one does, this is solving an unobserved problem at the cost of breaking observed working ones.
- **Migration script** (`scripts/migrate_v79_epistemic.py`): backfill `transition_probability = None` and `epistemic_type = "descriptive"` on existing SQLite rows and `.kir.json` artifacts.

### Acceptance

- All existing benchmarks pass unchanged (no formula change, no behavioural delta).
- Schema lints accept the new fields.
- An authored test atomic file with `epistemic_type: "empirical"` and `transition_probability: 0.000005` round-trips through compile→link→query without losing the field.

---

## v7.10 — Carryover Cleanup Sprint ✅ SHIPPED 2026-05-12

Closed the residual items surfaced during the v7.7-baseline → v7.8 → v7.9 sequence. No new features; pure refinement. Headline against `logs/v7.9/BASELINE.md`: numeric 30/32 → **32/32** (GEO-Q3 + LIN-Q25 recover); keyword 5/6 → 4/6 (VEC-Q21 reverts to v7.8-era state as Phase 0 predicted). Graph integrity unchanged (314/457).

### Shipped

- **Narrower `compilation_version` cache key** (Phase 1). `graph/compilation_cache.py:_compute_compilation_version()` hashes `domain_prompts.json` with the `reasoning` subtree removed, plus `ir/schema.py`. Synthesis-prompt edits no longer invalidate compiled artifacts. One-time recompile cost lands during the v7.10 first build (the hash shape changed); subsequent v7.10+ synthesis edits run cache-hot.
- **GEO-Q3 prompt anchor** (Phase 2a). Rule 6 of `domain_prompts.json` extended with: (e) the `### Final Answer` header is MANDATORY AND VERBATIM, must appear on its own line immediately before the fenced YAML block. The LLM stopped intermittently dropping it; GEO-Q3 extracts 5.0 via yaml_block instead of 30.0 via regex.
- **Mechanics rule 6 sharpening** (Phase 2b). Added a qualitative-question worked example (prose only) and an anti-pattern (bare YAML block without header). MECH-Q5 hybrid case now emits the correct 15.24 N block; MECH-Q4 pure-qualitative still emits a cosmetic junk block (no scoring impact). Partial sharpening; carryover to v7.11.
- **LIN-Q25 directionality fix** (Phase 3). `reasoner.py:110` becomes `direction = "both" if intent == "root_cause" else "forward"`. The v7.9 backward-only behaviour for root_cause queries dropped the forward edges that LIN-Q25 needs (eigenvector → span); bidirectional union restores them. Phase 0 confirmed all 81 corpus queries classify as root_cause, so this effectively reverts the whole eval to bidirectional traversal with forward-only as the new default for any future non-root_cause intent.
- **expected_unit validation (WARN-only)** (Phase 4). `tools/_score_helpers.score_numeric` now returns a 5-tuple including `unit_match` ∈ `{match, mismatch, expected_missing, extracted_missing}`. String equality after `.strip().lower()`; never blocks pass/fail. Analyzer + UI surface it. SUP-VEC7 backfilled (all 32 numeric questions now have `expected_unit`).
- **Build hygiene** (Phase 5). `main.py:138` argparse help: `Will be removed in v7.8.0.` → `Slated for removal in v8.0.`

### Skipped (deferred to v7.11)

- **SymPy unit algebra.** v7.10 ships with string-equality only. The two v7.10 mismatches ("units²" vs "units"; "m³" vs "m\*\*3") would resolve under dimensional-equivalence comparison.
- **`gap_threshold` sweep to 0.15.** Math edges/query rose from ~250 to ~310 with the bidirectional-union restoration; still in budget. No need to sweep yet.
- **MECH-Q4 cosmetic block.** Phase 2b only partially sharpened; one more prompt iteration in v7.11 should close it.
- **Intent classifier collapse.** Phase 0 found that phi4 classifies every query as `root_cause`. The four-way taxonomy does no traversal work on this corpus. Feeds into v7.11 Epistemic Schema Split.

### Artifacts

- [`logs/v7.10/BASELINE.md`](../logs/v7.10/BASELINE.md) — TL;DR + three pass/fail transitions + per-folder pass + unit-match.
- [`logs/v7.10/EVALUATION.md`](../logs/v7.10/EVALUATION.md) — per-folder analyzer output.
- [`logs/v7.10/phase0_direction_flips.md`](../logs/v7.10/phase0_direction_flips.md) — Phase 0 regression-case identification.

---

## v7.12 — Numeric Guardrails (Post-Synthesis Linter)

> Originally numbered v7.10 in the pre-shipping ROADMAP; renumbered to v7.12 after v7.10 was repurposed for the carryover cleanup sprint and v7.11 was repurposed for the Epistemic Schema Split (originally v7.9). Equation Nodes (originally v7.11) cascades to v7.13 below.

Promote the `must_compute` block from a benchmark-only check to a runtime guardrail. The numeric correctness of the mechanics benchmark answers (5/5 including the unit-conversion catch in Q5) is encouraging, but it's not protected by anything except the LLM's competence. Make it deterministic.

### Planned work

- **`pipeline/synthesis_linter.py`.** New module. After `deepseek-r1:14b` produces the final answer, regex-extract numeric values from the output and cross-check against the question's `expected_compute` block (when present) or against any equation node referenced in the evidence matrix. The `si_unit` metadata field (shipped in v7.6.2) gives this module dimensional awareness from day one — every concept's unit travels with the graph, ready to participate in unit-mismatch detection without a separate authoring pass.
- **Atomic-node `expected_compute` schema.** Optional block on equation-typed nodes (precursor to v7.13). When the synthesis layer references an equation node, the linter binds variables from the question and verifies the LLM's stated answer matches the SymPy evaluation within tolerance.
- **Mismatch behavior.** When a numeric mismatch is detected, the linter strips the offending sentence, appends a warning to the response, and surfaces the raw evidence matrix. The user sees: "the system computed X but the LLM said Y; here is the evidence the LLM had."
- **CLI flag.** `--strict-numeric` makes a mismatch a hard error (exit non-zero) for batch / CI use.

### Acceptance

- The mechanics benchmark passes with `--strict-numeric` enabled.
- A deliberately bad LLM response (e.g., "the answer is 42 N" when the equation gives 16 N) is caught and corrected.
- No false positives on questions without `must_compute`.

---

## v7.13 — Equation Nodes (narrow `SymbolicModule`)

> Originally numbered v7.11 in the pre-shipping ROADMAP; renumbered to v7.13 after the cascade described under v7.11 and v7.12.

This is the v8.0 `SymbolicModule` idea, *deliberately scoped down* to a tractable, low-risk implementation. Instead of a flattened-AST graph where variables, operators, and equations are all standard `ConceptNode`s, we add a single new `node_type: equation` carrying a `sympy_repr` string and a `variable_map`. The synthesis layer hands these to a sandboxed SymPy evaluator. No flattened AST. No graph-as-computational-graph. No symbolic inversion / dimensional traversal / autodiff. Just first-class equation nodes.

### Why this scope, not the full SymbolicModule

The full v8.0 spec proposes flattening every equation into individual `SymbolicVariable` and `SymbolicOperator` nodes connected by `is_symbolic` edges. That's elegant — and it's also a year of work for marginal benefit on the current benchmarks. The mechanics benchmark already produces correct numerics including unit conversions. The critical missing capability is *deterministic computation when the LLM gets the algebra right but the arithmetic wrong*. A SymPy-evaluated equation node solves that without graph-topology changes.

If quantitative trade-off questions later demand the full flattened AST (for symbolic inversion, dimensional checking, etc.), v7.13 stays compatible — the equation node already carries `sympy_repr`, which is exactly what a flattened AST would compile down to anyway. The `si_unit` field shipped in v7.6.2 lets the equation node's `variable_map` resolve each variable to its physical unit at evaluation time without any additional schema work.

### Planned work

- **`atomic_node.schema.json`** extended: new `node_type: "equation"` with required fields `sympy_repr` (parseable by `sympy.sympify`) and `variable_map` (local var name → global node ID).
- **`reasoning/equation_executor.py`.** Loads `sympy_repr` for an equation node, binds variables from the question intent + neighbour-node numeric values, computes the result, returns a `ComputeResult` (value, unit, provenance).
- **Trade-off pattern support.** Atomic files of `node_type: pattern` may declare an optional `tradeoff` block (e.g., `power: -30%`, `area: +5%`). Synthesis prompt receives a Trade-off table when comparing alternatives via `trades_off` edges.
- **Numeric provenance.** Every computed number cites the equation node, the variable bindings, and the source numeric values. Auditable end-to-end.

### Acceptance

- "Estimate the dynamic power saved by clock gating an N-bit register at frequency f" returns a closed-form expression and a numeric estimate when N and f are bound.
- A new equation node `02.01.0011_kinetic_energy` with `sympy_repr: "Eq(KE, m*v**2/2)"` answers "What is the kinetic energy of a 5 kg object at 10 m/s?" with 250 J — verified by the v7.12 numeric linter.
- v7.12's numeric linter integrates: equation-node-derived answers automatically pass the linter.

---

## v7.14 — Web UI Polish & Explorers

> Originally numbered v7.12 in the pre-shipping ROADMAP; renumbered to v7.14 after the v7.10-v7.13 cascade.

The current Streamlit UI shows the graph and chat well; conflict and bridge surfaces are not exposed.

### Planned work

- **Bridge Explorer tab.** Ranked list of cross-pillar and cross-subdomain bridges with composite weight, hop chain, and a graph mini-map highlighting the bridge.
- **Conflict Explorer tab.** All `contradicts` edges with one-click navigation to source files on both sides.
- **Pillar / subdomain filter on the Graph tab.** Toggle pillars and subdomains on/off for visual focus.
- **Live diagnostic panel.** `--diagnose` output rendered live: weight histogram, isolated-node list, threshold sensitivity curve, source-tier distribution.

---

## v8.0 — Backend Pluggability (renumbered from old v9.0 plan)

Optional cloud / alternative backends without compromising the local-first default.

### Planned work

- **`LLMClient` Protocol implementations.** Reference implementations for Anthropic Claude API and a local vLLM endpoint. Selection via `--llm-backend ollama|anthropic|vllm`.
- **Optional Postgres graph store.** `graph/postgres_store.py` mirroring the SQLite store API. Multi-user deployments share a graph.
- **Optional Qdrant Cloud.** Configurable Qdrant URL; falls back to the local persistent store when unset.
- **Authentication & rate limits.** Only relevant in the cloud path. The local path stays unauthenticated.

### Non-goals

- Hosted SaaS. The Knowledge Compiler stays a local-first solo-operator tool. Cloud is opt-in for users who want it; not the default story.

---

## Continuous Initiatives

These run alongside numbered phases.

### Determinism & Calibration

- Every release reproduces a frozen baseline benchmark (FPGA 19/19 + mechanics 5/5 + BRG-Q1 + the latest subdomain). Any drift is investigated before release.
- Calibration drift (LLM emitting different confidence distributions) is detected via `--diagnose` confidence histograms; recalibration prompts are added to `domain_prompts.json` when histograms shift.

### Documentation

- Every shipped phase updates `CHANGELOG.md`, `docs/release notes.md`, and the relevant section of `docs/development.md` or `docs/architecture_glossary.md`.
- This roadmap file is updated at the start of each phase to reflect the next-step plan, and trimmed of completed phases (which migrate to release notes).

### Linter & Schema Hardening

- Each new subdomain stresses the linter. Failures surface either a real authoring bug or a missing schema rule.
- `atomic_node.schema.json` evolves additively. Breaking changes require a `schema_version` bump and a one-shot migration script (per the v7.5 precedent).

---

## Deferred Work — v9.0+ R&D Track

These ideas are well-articulated in the v8.0 / v9.0 strategic specs but were judged too expensive, too risky, or premature for a v7.x release. They are not declined — just parked. Each requires a specific unlock before it becomes worth committing engineering to.

### Full flattened-AST `SymbolicModule`

Treating every variable and operator as a standard `ConceptNode` connected by `is_symbolic` edges. Real benefit (universal computational graph, symbolic inversion, autodiff, dimensional traversal, symbolic regression) but a year of work. **Unlock condition:** v7.13 equation nodes are in production and quantitative-trade-off queries explicitly demand symbolic inversion or dimensional checking that the narrower form cannot provide. Until then, equation nodes with `sympy_repr` cover 90% of the value at 10% of the cost.

### Damped Exponential Consensus Formula `1 − exp(−λ·N·C)`

Unbounded gradient instead of saturation at 1.0. **Unlock condition:** a query demonstrably fails because two edges with different evidence strengths score identically due to saturation. Currently no such query exists in the benchmark suite. Adopting this formula without a recalibration plan would silently invalidate every threshold tuned to the existing formula (authority language, densifier prune, FPGA arbitration).

### Logical MoE Federation with 1-Hop Bridge Safeguard

Pillar-restricted query subgraphs with explicit programmatic bridge expansion. **Unlock condition:** the graph reaches a size where loading all nodes into memory hits a real performance wall. Currently the graph is small enough that pillar filtering would be a query-time refinement, not a memory-management necessity. The 12GB VRAM ceiling concern in the v8.0 spec conflates *graph-in-RAM* with *model-weights-in-VRAM*; pillar filtering helps the former but not the latter.

### Sandboxed Conjecture Engine (Night Shift Daemon)

Background process that mines the graph for missing cross-domain edges, writes proposals to a quarantined `conjectures.db`, presents them in a UI tab for human review. **Unlock conditions, all required:** (a) corpus is large enough that latent intersections are signal not noise (rough estimate: 5,000+ nodes, vs current ~150), (b) hardware can run a generation model concurrently with the routing model (the v8.0 spec admits this needs a 32GB+ unified-memory machine), (c) v7.7's bridge-aware traversal has been in production long enough to validate the candidate-scoring heuristics.

### Strict SVG Pipeline (Zero-VRAM Visual Reasoning)

Hardware schematics and geometry diagrams parsed as XML DOMs into the LLM's text context, with client-side SVG rendering. **Unlock condition:** the corpus contains enough authored SVG diagrams to make the pipeline cost-effective. Currently zero. Authoring 10–20 reference SVGs in a v7.8.x release would be the natural precursor.

### Dynamic Bayesian Truth Discovery

Source credibility multipliers that update based on historical alignment with the rest of the graph. **Unlock condition:** the corpus reaches a size where individual source curation by hand is infeasible. Currently the source list per subdomain is short enough that authority decisions are best made manually.

### Code Property Graphs (Verilog / VHDL / Python)

Tree-sitter-based parsers ripping HDL into the same node/edge schema as math equations. **Unlock condition:** v7.13 equation nodes prove the SymPy-based execution model works, and v8.0 backend pluggability provides the parser-extension hook. The architecture absolutely supports this — but the ROI on a non-HDL corpus is zero today.

### Temporal & Contextual Reasoning

`effective_date` / `expiration_date` / `active_context` arrays on edges. **Unlock condition:** corpus contains content where truths are conditional (e.g., process-node-specific timing constraints). Current corpus does not.

### Socratic Sandbox UI (Real-Time Slider-Driven Simulation)

Client-side Markov RWR with live recalculation as users tweak edge probabilities. **Unlock condition:** v7.9's epistemic schema split is in production, and a use case demands real-time interactivity. The current UI is fast enough that page-reload-on-recompute is acceptable.

---

## Phase Tracker (one-liner status)

| Phase | Version | Status |
|---|---|---|
| Phase 0 — Benchmark lockdown | v7.0.0-alpha.0 | ✅ shipped |
| Phase 1 — Atomic schemas, additive consensus | v7.1.0-alpha.1 | ✅ shipped |
| Phase 1.5 — LLM/embedding cache | v7.1.5 | ✅ shipped |
| Phase 2 — Atomic ingestion, mechanics, must_compute | v7.2.0 | ✅ shipped |
| Phase 2.5 — Incremental compilation | v7.2.5 | ✅ shipped |
| Phase 3 — FPGA atomic corpus, relation validation | v7.3.0 | ✅ shipped |
| Migration M.1–M.6 — Polymath restructure | v7.5.0 | ✅ shipped |
| Phase 3.5 — Mathematics corpus & bridges | v7.6.0 | ✅ shipped |
| Cache hardening, bridge_tier, multi-glossary, `si_unit` metadata | v7.6.2 | ✅ shipped |
| Bug fixes from rebuild verification (bridge_tier hier-ID, si_unit on BaseNode) | v7.6.3 | ✅ shipped |
| Validation tightening (causality_type, context_scope, confidence) | v7.6.4 | ✅ shipped |
| Web UI v6.8 (Cleanup tab, v7.6.x field surfacing, linter --json) | webui v6.8 | ✅ shipped |
| Corpus integrity finalization, body-length spec update, clean baseline | v7.6.5 | ✅ shipped |
| Context scope cleanup sweep (linter-clean: 0/0/135) | v7.6.6 | ✅ shipped |
| Web UI v6.9 (Manual Review tab, adaptive layout, outcome filter) | webui v6.9 | ✅ shipped |
| v7.7 baseline evaluation (tooling + 82-question measurement, 11/32 numeric + 4/6 keyword) | (no tag) | ✅ shipped |
| Structured Final Answer block (YAML contract + shared scorer; closes 21/32 extraction artifacts) | v7.8 | ✅ shipped |
| Bridge-aware traversal (adaptive entry-node + per-tier BFS decay + intent-dict fix) | v7.9 | ✅ shipped |
| Deterministic glossary loader (separated from v7.9 bridge-aware traversal; no shared interface) | (no tag yet) | planned |
| Linear algebra + complex analysis batch | (renumber needed — was v7.8.0) | authored, awaiting v7.6.2 |
| Calculus subdomain | (renumber needed — was v7.8.1) | planned |
| Probability subdomain | (renumber needed — was v7.8.2) | planned |
| Electromagnetism subdomain | (renumber needed — was v7.8.3) | planned |
| Carryover cleanup sprint (GEO-Q3 anchor + LIN-Q25 bidirectional fix + expected_unit WARN + narrower cache key; SymPy unit algebra deferred to v7.11) | v7.10 | ✅ shipped |
| Epistemic schema split (`transition_probability` + `epistemic_type` — was v7.9, renumbered) | v7.11 | planned |
| Numeric guardrails / synthesis linter (was v7.10, renumbered) | v7.12 | planned |
| Equation nodes (narrow `SymbolicModule` — was v7.11, renumbered) | v7.13 | planned |
| Web UI polish, conflict & bridge explorers (was v7.12, renumbered) | v7.14 | planned |
| Backend pluggability, optional cloud | v8.0.0 | planned |
| v9.0+ R&D track (see Deferred Work) | — | research |

---

## Backlog

Items here are honest backlog — one will be done, one might never be. They sit outside the numbered phase tracker so they don't bloat the active sprint plans.

### Backlog item 1 — Deterministic glossary loader (target: v7.7 sprint)

**Surfaced from:** v7.6.1 + v7.6.2 cold rebuild. The rebuild took ~25 min of LLM extraction on glossary files alone — every line of every glossary matches `^\*\*(.+?)\*\*:\s*(.+)$`, but the current pipeline routes them through the prose loader and the LLM extractor.

**Fix.** New `GlossaryLoader` implementing the existing `FileLoader` Protocol, alongside `AtomicMarkdownLoader`/`MarkdownLoader`/`PDFLoader`/`_JSONBatchLoader`:

```python
class GlossaryLoader:
    def can_handle(self, path: Path) -> bool:
        return path.name.lower() == "glossary.md"

    def load(self, path: Path) -> Optional[IRBatch]:
        nodes = []
        for line in path.read_text(encoding="utf-8").splitlines():
            m = re.match(r"^\*\*(.+?)\*\*:\s*(.+)$", line.strip())
            if m:
                term, defn = m.group(1).strip(), m.group(2).strip()
                nodes.append(ConceptNode(
                    id=slugify(term),
                    name=term,
                    description=defn,
                    layer="axiomatic",
                    domain=_infer_domain_from_path(path),
                    pillar=_infer_pillar_from_path(path),
                ))
        return IRBatch(nodes=nodes, relations=[])
```

**Loader priority.** Insert *before* `AtomicMarkdownLoader` in `_make_loader_registry`. Filename match (`glossary.md`) is more specific than frontmatter-presence match, so the glossary loader should win.

**Glossary protection.** The scoped-protection logic from v7.6.1 operates on loaded `ConceptNode` objects, which have the same shape regardless of how they were produced. Likely no change needed; smoke-test to confirm.

**Cost estimate.** ~30 lines in `ingestion/glossary_loader.py`, ~3 lines in the registry. Saves ~20 min on every cold rebuild.

**Why v7.7 specifically.** v7.7 already touches the link phase for `bridge_tier` consumption. Folding the glossary loader into the same release amortises the rebuild — the loader change bumps `compilation_version` and forces one re-extraction. Doing it as its own sprint costs a separate rebuild for no architectural reason.

**Acceptance.**
- Cold rebuild time on the current corpus drops from ~25 min to ~5 min.
- All 8 glossaries produce the expected `ConceptNode` rows in SQLite (~137 entries total post-cleanup).
- Glossary-protected nodes from v7.6.1's scoped protection still resolve correctly.
- Linter still passes 123/123.

### Backlog item 2 — Equation-executor PoC (deferred, no target)

**Status:** deferred. Not on any sprint plan. Re-open when one of these becomes true:

- v7.12 (numeric guardrails) starts and the linter design needs to know whether SymPy can handle our LaTeX corpus deterministically.
- v7.13 (equation nodes) starts and we need to validate that `sympy_repr` execution + variable injection works before committing the schema.
- A user query surfaces a concrete numeric-correctness failure that requires deterministic execution to fix.

**Why deferred.** The PoC is genuinely useful but the project's recent risk has been "too many parallel threads." The current architecture is stable and the v7.8 → v7.9 → v7.10 → v7.11 → v7.12 sequence is well-defined. Inserting a spike now risks pulling focus from the fix-and-improve trajectory. When v7.12 or v7.13 actually starts, the spike becomes the natural first day of that sprint.

**Scope when revisited** (preserved here for handoff):

- Standalone directory outside the main repo.
- Two test equations: Heron's formula (pure scalar, formula-selection test) and constant-acceleration displacement `s = ½at²` (with `si_unit` flow-through, dimensional bookkeeping).
- Four test cases: happy-path numeric, happy-path with units, missing variable, wrong-unit input.
- Output: working scripts plus a 1-page report on what surprised the implementer. The report is the deliverable; the scripts are a byproduct.
- Strictly throwaway. v7.13 implementation, when it happens, uses lessons from the spike but is implemented fresh inside the main architecture.
