# Release Notes: Knowledge Compiler

---

# v7.2.5 — Incremental Compilation

**Release Date:** May 2026
**Theme:** Compile once, link fast — `.kir.json` artifact cache eliminates redundant LLM extraction on unchanged files.

## Why This Release

Full rebuilds on a 10-file dataset took ~10 minutes because every file was re-sent to the LLM regardless of whether it had changed. Editing a single document meant waiting for the entire dataset to re-extract. v7.2.5 introduces a two-phase compile→link model that makes single-file changes near-instant.

## Major Features

### 1. Compile → Link Pipeline

Ingestion is now split into two phases:

- **Compile phase:** Each source file is compiled to a `.kir.json` artifact stored in `data/compiled/{dataset_name}/`. A `_manifest.json` tracks file hashes and compilation versions. Files are recompiled only when stale.
- **Link phase:** All artifacts are loaded and committed to SQLite + Qdrant from a cleared graph. The link phase is always reproducible — consensus weights and citation counts are never accumulated across separate link runs.

### 2. Staleness Detection

An artifact is considered stale when:
- The source file's MD5 hash has changed (content edit), OR
- The file is non-deterministic (prose/PDF/JSON) AND `compilation_version` changed.

`compilation_version = SHA-256(domain_prompts.json || ir/schema.py)`. Atomic `.md` files are immune to compilation version changes and recompile only on content edits.

### 3. New CLI Flags

| Flag | Effect |
|---|---|
| `--rebuild` | Clear graph, compile stale only, link all artifacts |
| `--rebuild --recompile` | Force recompile all files before linking |
| `--rebuild --clean` | Delete compiled artifacts, force full cold recompile |

### 4. `IRBatch` Serialization

Three new methods on `IRBatch` in `ir/schema.py`:
- `to_json()` — serialize to dict for artifact storage
- `from_json(data)` — deserialize from artifact
- `merge(batches)` — concatenate multiple chunk batches into one artifact (dedup happens at link time)

### 5. Cache Administration Tool

`tools/cache_admin.py` gains two new subcommands:
- `--compilation-stats` — artifact counts, sizes, stale counts per dataset
- `--recompile DATASET` — delete artifacts to force next rebuild to recompile

## Performance

| Scenario | Time |
|---|---|
| Cold rebuild (no artifacts) | ~10 min (unchanged) |
| Warm rebuild (all artifacts fresh) | < 30 s |
| Single-file change | ≈ LLM extraction time for that file only |

---

# v7.2.0 — Atomic Ingestion & Classical Mechanics Domain

**Release Date:** May 2026
**Theme:** Structured YAML-frontmatter `.md` files bypass the LLM entirely for deterministic, curated knowledge injection.

## Major Features

### 1. Atomic Markdown Loader

`ingestion/atomic_md_loader.py` — new `AtomicMarkdownLoader` implementing the `FileLoader` Protocol. YAML-frontmatter `.md` files with `id`, `name`, `node_type`, `layer`, `relations`, etc. are parsed directly into an `IRBatch` without any LLM call. Output is identical across every run for the same input.

### 2. FileLoader Protocol

`ingestion/loaders.py` defines a `FileLoader` Protocol with `can_handle(path)` and `load(path)` methods. Loaders are checked in priority order. `AtomicMarkdownLoader` is checked before `MarkdownLoader`, ensuring structured files are never sent to the LLM.

### 3. Source-Type Weighting

The consensus formula now incorporates source authority:

```
multiplier = {primary: 1.0, secondary: 0.85, tertiary: 0.70}[source_type]
weight = min(1.0, confidence * multiplier + 0.05 * (n_sources - 1))
```

Glossary nodes (primary) retain full confidence. Standard dataset files (secondary) are scaled to 0.85×. This prevents low-authority sources from elevating edges to the authority-language threshold (≥ 0.85).

### 4. Physical Law Mediator Check

`reasoning/law_enforcer.py` — post-traversal check that warns when a source→target direct edge exists but the required physical mediator node is absent from the retrieved subgraph. Prevents the synthesis LLM from reaching causal conclusions without the intermediate mechanism in evidence.

### 5. Alias Conflict Detection

`graph/canonicalizer.py` — detects when a new node's slug collides with an existing node. Same-pillar: deterministic merge. Cross-pillar: logged to `data/alias_conflicts.log`.

### 6. `pillar` Field

`BaseNode` gains an optional `pillar` field (e.g., `digital_logic`, `classical_mechanics`). Required for alias conflict classification. Propagated through atomic loaders and the KIR JSON payload.

### 7. Classical Mechanics Domain

New `classical_mechanics` domain value in `BaseNode` and `domain_schema.json`. Enables the mechanics dataset (`dataset_mechanics_mini/`) with 10 atomic files + glossary. Verified: 5/5 benchmark questions pass, 3/3 numeric assertions match.

---

# v7.1.5 — LLM & Embedding Cache

**Release Date:** April 2026
**Theme:** Eliminate redundant Ollama API calls with a persistent SQLite cache for both LLM responses and embedding vectors.

## Major Features

### 1. LLM Response Cache

`graph/llm_cache.py` — `LLMCache` caches prompt→response pairs keyed by SHA-256(model + call_type + prompt). Cache hits skip the Ollama API call entirely. Configurable per call type (`extraction`, `analysis`, `synthesis`).

### 2. Embedding Cache

Embedding vectors for node text are cached in the same SQLite DB. Qdrant batch upserts reuse cached vectors, eliminating GPU inference for nodes seen in prior runs.

### 3. Cache Administration

`tools/cache_admin.py` with subcommands: `--stats`, `--clear`, `--invalidate-model MODEL`, `--invalidate-older-than N`, `--inspect KEY`.

## Performance

Warm rebuild of 10-file dataset from 10 min → < 60 s (LLM + embedding cache hits cover all unchanged content).

---

# v6.7 — The "Grounded Authority" Update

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
