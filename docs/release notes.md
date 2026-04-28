# Release Notes: Knowledge Compiler v6.7 (The "Grounded Authority" Update)

**Release Date:** April 28, 2026
**Theme:** From consensus to *arbitration* — the engine now detects and resolves cross-domain conflicts rather than smoothing over them.

---

## Why This Release

v6.6 established the "Grounded Authority" foundation: physics-first layer hierarchy, intent-aware traversal, functional role filtering, and the Evidence Matrix. However, the system still could not detect that Clock Gating is correct ASIC practice and a dangerous FPGA anti-pattern at the same time. When fed both an ASIC manual and an FPGA manual, it would produce hedged, non-committal answers instead of authoritative domain arbitration.

v6.7 closes that gap.

---

## Major Features

### 1. Domain Conflict Detection — The `contradicts` Relation

Three new few-shot examples in `domain_prompts.json` explicitly teach the extraction model to identify cross-domain contradictions. When the LLM sees that Clock Gating is recommended in one domain but forbidden in another, it now emits a `contradicts` edge between the two concepts rather than silently picking one.

The `contradicts` relation is treated as inviolable — it is never pruned by ontology laws, always surfaces in the Evidence Matrix, and directly triggers authority-language synthesis.

### 2. Structured Law Enforcement

`domain_schema.json` now contains a `structured_laws` array — machine-readable objects that the `_enforce_ontology_laws` method evaluates programmatically. Three laws are active:

- **`ontology_law_no_phoenix`:** Failure nodes cannot fix things. Eliminates the class of hallucinations where a failure symptom is presented as a cure.
- **`functional_law_power_reset_isolation`:** Power-domain nodes cannot directly fix reset-domain failures. Prevents spurious cross-contamination between unrelated functional hierarchies.
- **`arbitration_law_fpga_supremacy`:** In FPGA-context queries, ASIC curative edges are suppressed when a `contradicts` edge exists for that node. FPGA Fabric knowledge overrides ASIC Design knowledge.

New laws can be added to `domain_schema.json` without any Python code changes.

### 3. Priority Evidence Matrix — Conflicts Before Causes

The Evidence Matrix injected into the synthesis prompt now has two sections. The `⚠️ DOMAIN CONFLICTS DETECTED` table appears *before* the causal evidence table. The synthesis LLM reads the conflict arbitration first, before processing supporting relationships, which forces it to resolve contradictions rather than ignore them.

### 4. Split LLM Architecture

`ReasoningEngine` now accepts a separate `analysis_llm_client` parameter. Intent classification and entity extraction use `phi4:14b` (fast, no chain-of-thought). Final synthesis is reserved for `deepseek-r1:14b`. This eliminates 15–25 seconds of `<think>` token overhead per query on the analysis step — saving approximately 4 minutes per 13-question batch.

### 5. Bounded Bayesian Consensus

Replaced the unbounded log-multiplicative accumulation formula with:

```
weight = min(1.0, 1 - (1 - confidence)^n_sources)
```

Consensus weights are now guaranteed to stay in `[0, 1]`. The old formula produced values like `1.61`, which made weight comparisons meaningless and caused false "low confidence" filtering on well-supported edges.

---

## Bug Fixes

**Edge deduplication during BFS traversal**
The old `get_decayed_subgraph` deduplication compared full edge dicts, which included the `decayed_weight` field that changed at each traversal depth. The same edge could appear multiple times in the subgraph. Fixed by deduplicating on `edge["id"]`.

**Incorrect decay compounding**
Queue entries were using `edge["decayed_weight"] * decay_factor` instead of `edge["weight"] * current_weight * decay_factor`, squaring the decay on re-visited paths. Fixed.

**`_node_type` not available in law enforcement**
Structured laws evaluate `src.get("_node_type")` but this field was never populated in the node dict returned from `get_decayed_subgraph` — it lived only in the SQLite `type` column. Fixed by injecting `node_data["_node_type"] = n_row["type"]` during graph traversal.

**Entry nodes silently pruned**
When all edges from a query entry node were pruned by ontology laws, the entry node itself disappeared from the final node list, producing false "topic not in graph" responses. Fixed by always preserving `entry_node_ids` in the surviving node set.

**N full table scans per query**
`_get_node_consensus_metrics` called `get_all_edges()` once per candidate node. For 12 candidates, that was 12 full table scans. Fixed with a `cached_edges` parameter loaded once before the scoring loop.

---

## Performance Improvements (v6.6.x backported context)

These optimizations were developed alongside v6.7 and are part of the current release:

- **Batch node upserts:** All nodes from a compilation batch are written to SQLite in a single `executemany` and to Qdrant in a single HTTP call. Eliminates N×(embed + write) overhead per batch.
- **SQLite WAL mode:** `PRAGMA journal_mode=WAL; PRAGMA synchronous=NORMAL` enables concurrent reads during writes and reduces fsync overhead.
- **numpy-accelerated chunker:** Centroid rolling average and cosine similarity use numpy vectorized operations instead of pure-Python loops.

---

## What's Next

The core graph now enforces domain conflict arbitration and bounded consensus. The next phase will focus on:

- **Quantitative trade-off calculations:** Mathematically estimating area/power/latency penalties when recommending architectural patterns.
- **Multi-document conflict scoring:** Weighting `contradicts` edges by the number of sources on each side rather than treating all conflicts as equal.
- **Interactive conflict explorer:** Web UI tab showing all known `contradicts` edges with domain context and arbitration outcome.
