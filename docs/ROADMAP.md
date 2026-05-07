# Knowledge Compiler — Roadmap

**Status:** Living document. Reflects intent, not commitment. Updated at the end of each shipped phase.
**Current release:** v7.6.0 (Mathematics Corpus & Cross-Pillar Bridges)
**Last updated:** 2026-05-07

This document is a forward-looking plan. The ground truth for what shipped is `CHANGELOG.md`; the rationale per release lives in `docs/release notes.md`.

---

## Phase 4 — Bridge-Aware Traversal (v7.7, next)

The v7.6 corpus contains hand-authored cross-pillar bridge edges (math → mechanics) and proves they work end-to-end (BRG-Q1 = 49.0 N). Phase 4 makes them first-class citizens in the reasoner.

### Planned work

- **`is_bridge` tagging at compile time.** Detect when an edge's `source.pillar != target.pillar` and set `is_bridge=true` on the `RelationEdge`. Persist in SQLite and the `.kir.json` artifact.
- **Bridge-aware BFS decay.** Replace the uniform `0.85^depth` decay with a compound decay that adds a per-bridge-hop penalty:
  ```
  bridge_decay = 0.7 ^ max(0, bridge_hops − 1)
  total_weight = base_weight × (0.85 ^ depth) × bridge_decay
  ```
  First bridge hop is free; subsequent bridge hops compound. A 3-bridge chain at depth 4 yields weight 0.255 — visible as weak evidence rather than silently truncated.
- **Bridge promotion rule.** A bridge edge becomes traversable only when supported by:
  - 2 secondary sources, OR
  - 1 primary + 1 secondary source, OR
  - 1 primary source with citation_count ≥ 3.
  Single-source bridges are stored but not traversed. Catches the consensus-starvation failure mode for genuinely novel cross-domain insights.
- **Dedicated Bridge section in the Evidence Matrix.** New `🌉 BRIDGE EVIDENCE` table appears between DOMAIN CONFLICTS and CAUSAL EVIDENCE. Each row tagged `[BRIDGE: pillar_A → pillar_B]` with the source/target pillars and `causality_type`.
- **`tools/bridge_health.py`.** Diagnostic that reports: total bridges, bridges traversable under the promotion rule, longest bridge chain, top 10 bridges by composite weight, isolated bridges (one node missing).

### Acceptance

- BRG-Q1 still resolves to 49.0 N. ✓ (already passes)
- A new BRG-Q2 ("circle area from radius using π") composes geometry → analytic geometry through a bridge chain.
- FPGA / mechanics regressions remain 19/19 and 5/5.

---

## Phase 5 — Calculus, Probability, and Electromagnetism Corpus (v7.8)

Extend the formal- and natural-sciences pillars to give the bridge architecture more material to compose.

### Planned subdomains

| Pillar | Subdomain | Target nodes |
|---|---|---|
| `01_formal_sciences` | `04_calculus_and_analysis` | ~30 (limits, derivatives, integrals, fundamental theorem, Taylor series) |
| `01_formal_sciences` | `05_probability_and_statistics` | ~25 (random variables, distributions, CLT, hypothesis testing, Bayes) |
| `02_natural_sciences` | `02_electromagnetism` | ~25 (Maxwell's four equations, Coulomb, Gauss, Ohm at the field level) |
| `99_cross_cutting` | bridges | Add probability ↔ FPGA radiation hardening, calculus ↔ control systems |

### Engineering work

- Reuse the v7.6 batch ingestion playbook (atomic file authoring → `yaml_linter` → `--rebuild --densify` → diagnostics → benchmark).
- Add per-subdomain `_meta/questions.md` and `test_matrix.json`. Each must include at least one `must_compute` numeric assertion to keep benchmarks honest.
- Stress-test the schema cascade with a fourth nesting level if any new subdomain warrants it.

### Acceptance

- Linter passes 0 errors on the merged corpus.
- Subdomain benchmarks ≥ 90% pass rate.
- BRG-Q1 still passes.
- Graph diagnostics: isolated-node fraction stays under 25%.

---

## Phase 6 — Multi-Document Conflict Scoring (v7.9)

The current `contradicts` edge is binary. Two sources disagreeing weighs the same as twenty sources disagreeing. Phase 6 fixes this.

### Planned changes

- **Weighted `contradicts` edges.** Score conflicts by `n_sources_for / n_sources_against` and the source-authority multipliers on each side. The DOMAIN CONFLICTS table surfaces this ratio.
- **Arbitration outcome.** Synthesis prompt receives an explicit verdict per conflict: `WINS_BY_AUTHORITY`, `WINS_BY_VOLUME`, `UNRESOLVED` (5%–95% on either side, no clear arbitration). The synthesis LLM uses authority language only for `WINS_BY_AUTHORITY`.
- **Conflict explorer in the Web UI.** A new tab listing all `contradicts` edges with: source pair, context, weight ratio, arbitration verdict, and a click-through to the source files on each side.

### Acceptance

- A test corpus with 3-vs-1 source split on Clock Gating produces an arbitration verdict that scales with source count, not just confidence.
- FPGA benchmark Q7 (Clock Gating) still passes.

---

## Phase 7 — Quantitative Trade-off Calculations (v7.10)

Currently the engine answers "should I do X?" qualitatively. The mechanics corpus and BRG-Q1 prove it can compose numerics across domains, but only for hand-authored equations. Phase 7 generalises this.

### Planned work

- **Equation nodes.** New `node_type: equation` carrying a SymPy-parseable `expression` field and a `variable_map`. Reasoner can substitute neighbour-node numeric values into the expression at synthesis time.
- **Trade-off patterns.** Atomic files of `node_type: pattern` may declare a `tradeoff` block (`area`, `power`, `latency` deltas relative to the alternative). Synthesis prompt receives a Trade-off table when comparing alternatives.
- **Numeric provenance.** Every computed number cites the equation node, the variable bindings, and the source numeric values. Auditable end-to-end.

### Acceptance

- "Estimate the dynamic power saved by clock gating an N-bit register at frequency f" returns a closed-form expression and a numeric estimate when N and f are bound.
- Trade-off table appears for any `alternative_to` query with two competing patterns.

---

## Phase 8 — Web UI Polish & Conflict Explorer (v7.11)

The current Streamlit UI shows the graph and chat well; conflict and bridge surfaces are not exposed.

### Planned work

- **Bridge Explorer tab.** Ranked list of cross-pillar bridges with composite weight, hop chain, and a graph mini-map highlighting the bridge.
- **Conflict Explorer tab.** Phase 6 verdicts surfaced with one-click navigation to source files on both sides.
- **Pillar filter on the Graph tab.** Toggle pillars on/off for visual focus.
- **Diagnostic panel.** `--diagnose` output rendered live: weight histogram, isolated-node list, threshold sensitivity curve.

---

## Phase 9 — Backend Pluggability & Cloud Deployments (v8.0)

Up to this point the system is local-first by design (Ollama, SQLite, Qdrant on disk). Phase 9 enables optional cloud deployment without compromising the local-first default.

### Planned work

- **`LLMClient` Protocol implementations.** Reference implementations for Anthropic Claude API and a local vLLM endpoint. Selection via `--llm-backend ollama|anthropic|vllm`.
- **Optional Postgres graph store.** `graph/postgres_store.py` mirroring the SQLite store API. Lets multi-user deployments share a graph.
- **Optional Qdrant Cloud.** Configurable Qdrant URL; falls back to the local persistent store when unset.
- **Authentication & rate limits.** Only relevant in the cloud path. The local path stays unauthenticated.

### Non-goals

- Hosted SaaS. The Knowledge Compiler stays a local-first solo-operator tool. Cloud is opt-in for users who want it; not the default story.

---

## Continuous Initiatives

These run alongside numbered phases.

### Determinism & Calibration

- Every release reproduces a frozen baseline benchmark (FPGA 19/19 + mechanics 5/5 + the latest subdomain). Any drift is investigated before release.
- Calibration drift (LLM emitting different confidence distributions) is detected via `--diagnose` confidence histograms; recalibration prompts are added to `domain_prompts.json` when histograms shift.

### Documentation

- Every shipped phase updates `CHANGELOG.md`, `docs/release notes.md`, and the relevant section of `docs/development.md` or `docs/architecture_glossary.md`.
- This roadmap file is updated at the start of each phase to reflect the next-step plan, and trimmed of completed phases (which migrate to release notes).

### Linter & Schema Hardening

- Each new subdomain stresses the linter. Failures surface either a real authoring bug or a missing schema rule.
- `atomic_node.schema.json` evolves additively. Breaking changes require a `schema_version` bump and a one-shot migration script (per the v7.5 precedent).

---

## Out of Scope (for now)

These have been considered and intentionally deferred or declined.

- **Hosted multi-tenant deployment.** Conflicts with the local-first ethos.
- **Real-time graph editing UI.** Atomic files are the source of truth; editing through a UI would split that.
- **Auto-generation of atomic files from LLM only.** The AI Authoring Prompt (`docs/dataset.md`) is intentionally human-in-the-loop. Fully automated authoring is a quality risk.
- **Replacing Qdrant with a numpy-only ANN.** Qdrant earns its complexity for the persistence and metadata-filter features.
- **Switching off SQLite for a graph DB (Neo4j, etc.).** SQLite + WAL handles the current scale fine and is zero-dep. Revisit when graph size > 10⁶ edges.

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
| Phase 4 — Bridge-aware traversal | v7.7.0 | 🔜 next |
| Phase 5 — Calculus / probability / EM corpus | v7.8.0 | planned |
| Phase 6 — Multi-document conflict scoring | v7.9.0 | planned |
| Phase 7 — Quantitative trade-offs | v7.10.0 | planned |
| Phase 8 — Web UI polish, conflict explorer | v7.11.0 | planned |
| Phase 9 — Backend pluggability, optional cloud | v8.0.0 | planned |
