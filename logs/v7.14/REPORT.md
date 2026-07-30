# v7.14 Cross-Pillar Discrimination Test — Report

**Date**: 2026-05-13
**Corpus state**: v7.13 (464 nodes / 674 edges, 152 atomics)
**Test**: One composite question, 4 sub-questions, 5 pillars (math · mechanics · FPGA · nanoelectronics · biochemistry). The sub-questions were designed so single-atomic retrieval is insufficient and the v7.13 bridge edges should fire.

## TL;DR

**RAG wins 3 of 4 sub-questions (Q2, Q3, Q4). Both modes fail Q1 numerically.** Per the pre-committed interpretation, this lands in the "closure framing stands; consider removing the bridge machinery" bucket.

Critical mechanism finding: graph mode's entry-node selection (phi4 entity extraction over the query text) picked up **zero v7.13 atomic IDs as entry nodes for 3 of 4 sub-questions**. The bridges exist in the graph, but the BFS never starts near the bridge sources because the entity extractor doesn't recognize cross-pillar terminology like "near-threshold voltage" or "Michaelis-Menten" as graph anchors. The bridges are unreachable from where the BFS actually begins.

## Per-sub-question results

| Sub-Q | Graph correct? | RAG correct? | Verdict |
|---|---|---|---|
| Q1 (τ calc, numeric) | NO — wrong formula (used τ=1/GBP, got 333 ps) | NO — right formula but magnitude error (got 5.3 ps; arithmetic 1/(2π·3e9) ≈ 53.05e-12 s mis-stated) | **Both fail**, RAG closer to correct method |
| Q2 (quantum origin of oxide leakage) | NO — refused: "knowledge graph does not contain information about the quantum-mechanical phenomenon" | YES — named "direct quantum tunneling", gave I_leak ∝ e^(−2κt_ox) with κ formula | **RAG wins** decisively |
| Q3 (mechanics analog of latch loop) | PARTIAL — named "inverted pendulum", but A=[−λ] (wrong sign for unstable), no τ_m formula, answer truncated | YES — A=[1/τ] (correct), λ=1/τ, τ_m=√(L/g) explicit | **RAG wins** with more precise answer |
| Q4 (biochem ↔ FPGA bridge — THE TEST) | NO — τ_enz = 1/(k_cat·[E_total]) missing K_m factor; correctly identified eigenvalue sign | YES — τ_enz = K_m/(k_cat·[E_total]) correct; correctly identified eigenvalue sign | **RAG wins** on the formula |

## What graph mode's traces actually show

Entry-node selection (the phi4-extracted anchors that seed the BFS) per sub-question:

| Sub-Q | Entry nodes selected | v7.13 atomics among them |
|---|---|---|
| Q1 | `mosfet_threshold_voltage`, `phase_locked_loop`, `metastability` | only `mosfet_threshold_voltage` (1 of 3) |
| Q2 | `retention_registers`, `isolation_cells`, `power_gating_risks`, `retention_register`, `power_gating` | **none** |
| Q3 | `euclidean_geometry`, `linear_system`, `eigenvalue`, `matrix`, `kinematic_equations`, `eigenvector`, `imaginary_unit`, `square_matrix`, `metastability`, `matrix_transpose`, `newtons_second_law`, `force`, `matrix_inverse`, `characteristic_polynomial`, `kinetic_friction` | **none** |
| Q4 | `linear_system`, `recovery_removal_hazards`, `consistent_system`, `identity_matrix`, `kinematic_equations`, `eulers_formula`, `imaginary_unit`, `tangent_function`, `setup_hold_times`, `metastability` | **none** |

The 4 expected cross-pillar bridges that this test was designed to exercise:

| Sub-Q | Expected bridge | Status |
|---|---|---|
| Q1 | `near_threshold_computing → latch_regenerative_loop_dynamics` | **MISS** (neither in entry_nodes; BFS expanded toward synchronizer / reset patterns instead) |
| Q2 | `gate_oxide_tunneling → quantum_tunneling` | **MISS** (entry_nodes are all power-gating concepts; gate_oxide_tunneling never reached) |
| Q3 | `latch_regenerative_loop_dynamics → linearized_state_space_unstable → inverted_pendulum_unstable_equilibrium` | **MISS** (entry_nodes contained `eigenvalue` and `eigenvector` but no bridge sources) |
| Q4 | `michaelis_menten_kinetics → linearized_state_space_stable` AND `michaelis_menten_kinetics → latch_regenerative_loop_dynamics` | **MISS** (no biochemistry atomic in entry_nodes at all; BFS stayed in linear-algebra) |

**Zero of 4 expected bridges fired.** Yet graph mode answered Q3 and Q4 partially correctly anyway — relying on the synthesis model's pretrained knowledge of inverted pendulums and Michaelis-Menten kinetics, supplemented by generic linear-algebra context from the wrong-but-related entry nodes.

## What RAG retrieval surfaced

RAG's top-10 per question (filtered by relevance to the v7.13 bridges):

| Sub-Q | Bridge-relevant atomics retrieved | Cross-pillar context surfaced? |
|---|---|---|
| Q1 | metastability, two_ff_synchronizer, **latch_regenerative_loop**, **near_threshold_computing**, **transconductance**, **subthreshold_operation**, four_ff_synchronizer, setup_time, **mosfet_threshold_voltage**, reset_synchronizer | **YES** — all critical atomics retrieved |
| Q2 | **gate_oxide_tunneling**, **finfet_structure**, subthreshold_operation, mosfet_threshold_voltage, power_gating, DIBL, near_threshold_computing, transconductance, isolation_cell, ionizing_radiation | **NO quantum_tunneling** (02.04.0002) in top-10 — RAG missed the bridge target on the quantum side |
| Q3 | **latch_regenerative_loop**, **linearized_state_space_stable**, **linearized_state_space_unstable**, metastability, **inverted_pendulum_unstable_equilibrium**, two_ff_synchronizer, **quantum_harmonic_oscillator**, hold_time, FSM, reset_synchronizer | **YES** — every expected bridge target present |
| Q4 | **michaelis_menten**, saturation_kinetics, catalytic_efficiency, hill_equation, enzyme_substrate_complex, **linearized_state_space_unstable**, enzyme, competitive_inhibition, **linearized_state_space_stable**, **latch_regenerative_loop** | **YES** — biochemistry + math + FPGA all surfaced by embedding similarity alone |

For Q3 and Q4 — the test cases — embedding similarity alone is enough to gather the cross-pillar context the question requires. The bridge edges in the graph add no marginal value when retrieval already surfaces the same atomics.

For Q2, RAG retrieved the FPGA-side atomic (gate_oxide_tunneling) but missed the quantum-physics-side target (quantum_tunneling). The synthesis model still produced the correct answer — because **the FPGA atomic's body explicitly mentions the implements relation and the e^(-2κt_ox) form in its prose**. The "bridge" content is duplicated into the atomic body, so retrieving one side suffices.

## The structural finding

This test was supposed to discriminate between three outcomes (per the pre-committed interpretation). It cleanly lands in one: **RAG wins ≥1 sub-question through composition the graph couldn't muster**.

But the specific mechanism is different from what the test predicted. The expected mechanism was "RAG fails because top-k embedding retrieval doesn't surface the cross-pillar atomic, but graph mode walks the explicit bridge". The actual mechanism is the reverse:

- **Graph mode fails because entry-node selection doesn't pick up bridge sources.** The bridges are in the graph but unreachable from where the BFS begins. The conservatism of the synthesis rule (`Use ONLY the facts present in the KNOWLEDGE GRAPH EVIDENCE table`) compounds this: when the right atomic isn't traversed, graph mode either refuses (Q2) or uses pretraining (Q3, Q4) with formula errors.

- **RAG succeeds because embedding similarity surfaces the right atomics.** The synthesis model is given the relevant content in raw form and composes the answer.

This is a different shape of architectural critique than the v7.13-validation finding. v7.13-validation said the bridges don't help because RAG matches graph on retrievable surface vocabulary. v7.14 says the bridges don't help even on questions designed to need them, because the BFS doesn't start near them.

Two non-mutually-exclusive interpretations:

1. **The entry-node selection is the binding constraint, not the bridge inventory.** Even with 10 explicit bridges, traversal is gated by phi4's ability to extract bridge-source concepts from the query as anchors. For cross-pillar queries with descriptive (not name-dropping) phrasing, phi4 doesn't extract the right anchors. Fixing this requires either richer entity extraction or query-side seeding (e.g., embedding the query, retrieving top atomics, using those as entry nodes — which is exactly what RAG does).

2. **The bridge content is already duplicated into the atomic bodies.** Each new v7.13 atomic's prose explicitly describes its bridge relationship — gate_oxide_tunneling.md says "direct quantum tunneling … I_leak ∝ e^(-2κt_ox)" in its body. Michaelis-Menten's body says "1-D stable linearized state-space form dx/dt = −(1/τ)·x with eigenvalue λ = −1/τ < 0". When the synthesis model sees just one of these atomics, the bridge is in the prose; the explicit relation edge in the graph adds no marginal information.

Either way, the bridges as currently authored don't earn their keep on this question. The v7.13 corpus expansion's value is in **the atomic content itself** (which RAG can retrieve), not in **the graph relations** (which graph mode can't reach without better entry-node selection).

## Per the pre-committed interpretation

> **RAG wins ≥1 sub-question through composition the graph couldn't muster: the graph's conservatism is costing more than its protection earns. Closure framing stands; consider removing the bridge machinery.**

This is the outcome we landed in. RAG wins Q2, Q3, Q4 — three of the four discriminating sub-questions, with the win driven by both:
- Graph's strict-evidence rule producing a refusal on Q2.
- Graph's pretraining-supplemented synthesis producing formula errors on Q1 and Q4 (where it had to guess at content not in the evidence matrix).
- RAG's embedding similarity surfacing the right atomics, after which the synthesis model composes correctly.

The closure framing (Knowledge Compiler is feature-complete at v7.12; bridges in v7.13 add architectural surface area that hasn't earned discrimination value) stands.

## What this does NOT say

- **It does not say the bridges are wrong.** The Michaelis-Menten ↔ stable state-space and gate-oxide-tunneling ↔ quantum-tunneling relations are mathematically correct. They're useful as documentation of how the disciplines connect.
- **It does not say graph traversal is intrinsically worse than RAG.** It says that on this benchmark, with this entry-node selection, the bridges are unreachable. A different entry-node strategy (e.g., querying Qdrant with the query embedding before the BFS, and seeding entry_nodes from that retrieval) might unlock the bridges. But that strategy turns graph mode into "RAG + BFS expansion" — at which point the question is whether the BFS adds anything over the retrieval alone.
- **It does not invalidate the v7.13 corpus expansion.** The 22 new atomics are sound documents and the corpus is better for having them. The criticism is specific to the graph-mode traversal's ability to exploit them.

## Artifacts

- [logs/v7.14/graph.json](graph.json) — graph mode per-question report (4 questions, full trace edges + entry_nodes + answer text)
- [logs/v7.14/rag.json](rag.json) — RAG mode per-question report (same schema as graph)
- [logs/v7.14/side_by_side.md](side_by_side.md) — full side-by-side answer text for manual review
- [logs/v7.14/graph_run.log](graph_run.log) — graph mode raw run log
- [logs/v7.14/rag_run.log](rag_run.log) — RAG mode raw run log
- [dataset_v7/_meta/questions_v7_14_cross_pillar.md](../../dataset_v7/_meta/questions_v7_14_cross_pillar.md) — the test question file (uncommitted per anti-goal)

## What the test did NOT do

- No new atomic files. v7.13 corpus state used as-is.
- No edits to existing atomics, bridges, or prompts.
- No commits. Question file + logs are uncommitted; the user decides whether to commit.
- No follow-up sprint design. The result is the result; the next decision is the user's.
