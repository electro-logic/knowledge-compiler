# Knowledge Compiler — Product Requirements Document

> **Status (December 2026):** the project is closed. This PRD is the v7.13 design record; the [README](../README.MD#project-status-closed) has what the validation runs found.
>
> **Models (December 2026).** Model names in this document (`phi4:14b`, `deepseek-r1:14b`, `mxbai-embed-large` on Ollama) are the v7 setup it was written for. The code now runs on any OpenAI-compatible server (LM Studio by default) or the Anthropic API, and each role's model comes from `KC_EXTRACTION_MODEL`, `KC_REASONER_MODEL` and `KC_EMBEDDING_MODEL`; see [getting_started.md](getting_started.md). The roles and the pipeline are unchanged.

**Version:** v7.13 (Cross-pillar corpus expansion — quantum physics, nanoelectronics, biochemistry)
**Status:** Living document. Updated at the end of each phase.
**Hardware envelope:** RTX 3060 12GB VRAM baseline.

## 1. What This System Does

The Knowledge Compiler transforms raw engineering documents and hand-authored atomic concept files into a queryable, physics-aware knowledge graph. Unlike standard RAG, which retrieves text snippets and lets an LLM weave them together, this system compiles knowledge into structured nodes and weighted causal edges, applies ontology rules, detects contradictions across architectural domains, and synthesizes answers grounded in an auditable evidence matrix.

The target user is a solo technical operator who needs a high-trust knowledge base spanning multiple disciplines — primarily hardware engineering (FPGA timing, ASIC design), with planned expansion into adjacent domains (physics, systems engineering, organizational dynamics) where cross-domain causal chains add value.

## 2. Core Concepts

### 2.1 The Knowledge Intermediate Representation (KIR)

Every fact in the system is represented as one of three node types:

- **Concept**: A principle, component, or phenomenon (e.g., metastability, clock domain crossing).
- **Pattern**: A verified design solution or applied principle (e.g., two-flip-flop synchronizer, F=ma).
- **Failure**: A hazard, symptom, or anti-pattern (e.g., multi-bit CDC corruption, unit inconsistency).

Nodes are connected by **probabilistic relations** carrying:
- `relation` type (causes, fixes, prevents, contradicts, depends_on, etc.)
- `confidence` ∈ [0, 1] — the original LLM-assigned certainty per source
- `weight` ∈ [0, 1] — the consensus-adjusted weight after multi-source aggregation
- `citation_count` — number of independent sources supporting the edge
- `context_scope` — architectural domain (FPGA Fabric, ASIC Design, Aerospace Hardware)
- `reasoning` — the white-box justification for the relation

### 2.2 Two Authoring Paths

The system accepts two input formats:

**Atomic Markdown (v7+)**: Hand-authored or LLM-generated `.md` files with YAML frontmatter declaring the node and its relations explicitly. One file per concept. Deterministic ingestion — no LLM extraction needed. Authoritative source format going forward.

**Prose Markdown / PDF (legacy v6.8)**: Free-form documents that the chunker splits and the LLM extractor processes into IRBatches. Used for ingesting existing documentation, datasheets, and literature where atomic authoring is impractical.

Both paths converge on the same SQLite + Qdrant storage layer.

## 3. Data Architecture

### 3.1 Atomic File Schema

Every atomic file has YAML frontmatter validated against `schemas/atomic_node.schema.json`:

```yaml
---
node_id: "03.01.01.0101"
name: "Metastability"
node_type: concept
pillar: 03_applied_sciences
layer: empirical
domain: digital_logic
functional_role: timing
aliases: ["metastable state", "MS"]
sources:
  - type: primary
    citation: "Cummings 2008, SNUG"
schema_version: "7.0"
relations:
  - target_node_id: "03.01.01.0102"
    relation: causes
    confidence: 0.95
    causality_type: hard
    context_scope: Digital Logic
    reasoning: "Setup/hold violations directly produce metastable flip-flop output."
---
```

`node_id` is a hierarchical string of the form `{pillar:02d}[.{sub:02d}[.{specialty:02d}]].{seq:04d}` validated against `^\d{2}(\.\d{2}){0,2}\.\d{4}$`. The pillar prefix must match the file's directory. File naming: `{node_id}_{slug}.md` (e.g., `03.01.01.0101_metastability.md`).

### 3.2 Pillar Taxonomy

Files are organized into five pillars based on OECD academic structure:

1. `01_formal_sciences` — mathematics, logic, computer science theory
2. `02_natural_sciences` — physics, chemistry, materials
3. `03_applied_sciences` — engineering disciplines (FPGA, ASIC, mechanical, aerospace)
4. `04_social_sciences` — organizational behavior, economics, decision-making
5. `99_cross_cutting` — concepts that genuinely span multiple pillars

The pillar structure serves the bridge-edge architecture (Section 6.5). Cross-pillar relations are first-class citizens with stricter validation than within-pillar relations.

### 3.3 Storage Layer

**SQLite (`data/knowledge_graph.db`)** in WAL mode is the primary graph store. Tables: `nodes`, `edges`, `files` (for incremental ingestion tracking).

**Qdrant (`./qdrant_data/`)** stores `mxbai-embed-large` embeddings of node descriptions for semantic retrieval.

**LLM Cache (`data/llm_cache.db`)** (Phase 1.5) caches LLM responses and embeddings, keyed on SHA-256 of `(model, prompt, params, prompts_version)` where `prompts_version` is the hash of `domain_prompts.json`. Edits to prompts auto-invalidate stale entries.

Index parity assertion: `sqlite_node_count == qdrant_vector_count` runs after every ingestion batch.

### 3.4 Provenance Tracking

Every node and edge carries:
- `dataset_name` — which corpus the entry originated from
- `source_files` — array of files supporting the edge
- `citation_count` — number of supporting sources
- `created_at` / `updated_at` — temporal provenance

`merge_util.py` uses dynamic column discovery via `PRAGMA table_info` so provenance fields survive deduplication passes regardless of schema evolution.

## 4. The Ingestion Pipeline

### 4.1 File Routing

Ingestion uses a Protocol-based dispatcher (`FileLoader` interface) that evaluates each file against registered loaders in priority order:

1. `_meta/` paths are skipped before routing.
2. `AtomicMarkdownLoader` — files starting with `---` YAML frontmatter
3. `JSONBatchLoader` — pre-extracted KIR batches
4. `ProseMarkdownLoader` — free-form `.md` files
5. `PDFLoader` — PDF files via IBM Docling

Dispatcher iterates loaders in order; first matching loader handles the file. Adding new file types means adding a new loader to the registry, no changes to the dispatcher.

### 4.2 Atomic Path

For files with YAML frontmatter:
1. Parse and validate frontmatter against `atomic_node.schema.json`
2. Build a single node (Concept/Pattern/Failure) with the Markdown body as description
3. Build RelationEdge objects from the declared `relations` array
4. Embed the node description via cached embeddings
5. Upsert into SQLite and Qdrant in a single batch
6. Run alias-based canonicalization (Section 4.4)

No LLM calls. Fully deterministic. ~50ms per file on warm cache.

### 4.3 Prose Path

For free-form Markdown and PDF:
1. **Semantic chunking**: `SemanticChunker` uses numpy-vectorized cosine similarity against a rolling centroid. New chunks form when a sentence's similarity to the centroid drops below 0.70. Negative-lookbehind regex prevents abbreviation fragmentation (`e.g.`, `i.e.`, `vs.`).
2. **LLM extraction**: `phi4:14b` produces an IRBatch from each chunk, guided by `domain_prompts.json` few-shot examples and the causal_laws schema.
3. **Pydantic repair**: `ir/schema.py` uses `BeforeValidator` and `model_validator(mode='before')` to coerce LLM output errors (null sentinels, malformed enums, attribute name mistakes) without aborting the batch.
4. **Commit**: Same SQLite + Qdrant batch upsert path as atomic.

### 4.4 Canonicalization

Two layers of deduplication:

**Deterministic (alias-based)**: When two atomic files declare overlapping `aliases`, they merge if and only if their `pillar` matches. Cross-pillar alias overlaps are logged to `data/alias_conflicts.log` and left unmerged — this prevents "CDC means clock_domain_crossing in hardware but centers_for_disease_control in epidemiology" type collisions.

**Vector-soft (cosine-based)**: Post-ingestion, nodes with cosine similarity ≥ 0.95 hard-merge; 0.85–0.94 get `similar_to` edges drawn between them.

### 4.5 Consensus Math

Edge weight is computed using the source-type weighted Additive Bonus formula:

```
weight = min(1.0, (confidence × source_multiplier) + 0.05 × (n_sources − 1))

source_multiplier = {primary: 1.0, secondary: 0.85, tertiary: 0.70}
```

With confidence 0.85, secondary source, single citation: weight = 0.85 × 0.85 = 0.7225 (Medium band).
With confidence 0.85, primary source, three citations: weight = min(1.0, 0.85 + 0.10) = 0.95 (Strong consensus).

This formula replaced the v6.8 Bayesian formula (`1 - (1-c)^n`) which collapsed all edges into the top weight band and made threshold pruning inoperable.

### 4.6 Edge Identity

Every edge has a 12-character MD5 hash ID derived from `source_relation_target`. This means:
- Identical extractions across multiple chunks naturally aggregate (citation_count increments)
- No `UNIQUE constraint failed` SQLite errors
- Vector node IDs in Qdrant use `uuid.uuid5(NAMESPACE_DNS, node_id)` for stability across rebuilds

## 5. The Reasoning Engine

### 5.1 Split-LLM Architecture

Three model roles, sequential VRAM allocation (12GB envelope):

| Role | Model | Purpose |
|---|---|---|
| Extraction | `phi4:14b` | Chunk → IRBatch (prose path only) |
| Analysis | `phi4:14b` | Entity + functional_role extraction (v7.12: intent extraction removed per `logs/v7.12/phase1_decision.md`) |
| Synthesis | `deepseek-r1:14b` | Final answer generation from evidence matrix |
| Embedding | `mxbai-embed-large` | Vector generation for retrieval |

The fast model handles entity + functional_role extraction (~2s) so the deep model only runs once per query (~30s). Phase 1.5 caching reduces repeat-query latency to sub-second.

### 5.2 Bidirectional Traversal (v7.12)

BFS direction is always `"both"` (bidirectional union). v7.10/v7.11 selected direction per classified intent label, but phi4 collapsed every query on this corpus to `root_cause` → "both", and v7.12 Phase 0c confirmed forward direction never wins on correctness (forward ⊂ both for every trace; same numeric pass either way). The intent classifier and its direction map were removed in v7.12.

### 5.3 Decayed Subgraph

`get_decayed_subgraph` walks BFS from entry nodes with hop-based weight decay:
```
next_weight = edge.weight × accumulated_weight × decay_factor (0.85^depth)
```
Edges deduplicated by ID. Visited set prevents cycles.

### 5.4 Functional Role Bias

Candidate node scoring:
```
score = (vector_score × 0.4) + (consensus_metric × 0.6)
```
Nodes with mismatched `functional_role` (e.g., `reset` nodes during a `power` query) receive a 0.1× score multiplier. Prevents the "consensus gravity" failure where high-citation unrelated nodes dominate retrieval.

### 5.5 The Law Enforcer

`reasoning/law_enforcer.py` evaluates the `_schema/domain_schema.json` cascade rules:

**Hierarchy laws**: Higher-rank layers cannot cause lower-rank layers. The seven layers (`axiomatic` 0 → `applied` 6) span all sciences: an applied FPGA failure cannot be the source of an axiomatic theorem.

**Phoenix law**: Failure nodes cannot be the source of curative relations (`fixes`, `mitigates`, `prevents`).

**Behavioral causality law**: Behavioral-layer nodes cannot emit `causality_type: hard` relations.

**Functional isolation**: Power-role nodes cannot directly fix reset-role failures.

**FPGA supremacy**: In FPGA-context queries, ASIC curative edges are suppressed when a `contradicts` edge exists for the source node.

**Physical laws** (Phase 2): Required mediator nodes in causal chains. If `concept_force` → `concept_acceleration` skips `concept_mass`, log a structural warning.

`contradicts` edges are never pruned — they carry arbitration signal.

### 5.6 The Evidence Matrix

The synthesis prompt receives a structured Markdown evidence table with two sections:

**⚠️ DOMAIN CONFLICTS DETECTED** (shown first): All `contradicts` edges with their context scopes and weights. Synthesis must arbitrate before forming the answer.

**CAUSAL EVIDENCE**: Top traversed edges sorted by citation_count, with source/target nodes, relation types, weights, citation counts, and context.

Synthesis instructions in `domain_prompts.json` enforce:
- Authority language (`DO NOT`, `MUST NOT`) for weight ≥ 0.85
- Arbitration hierarchy: FPGA Fabric > ASIC Design > Digital Logic
- Mandatory `### Provenance Trace` Markdown table appending exact edges used per claim

## 6. The Cross-Pillar Bridge Architecture (Phase 4)

> **Status: Bridge edges authored and validated end-to-end (v7.6, BRG-Q1 = 49.0 N). Bridge-aware decay, `is_bridge` tagging, and dedicated Evidence Matrix section remain Phase 4 targets.**

### 6.1 Bridge Edges as First-Class Citizens

A bridge edge is an edge whose source and target nodes belong to different pillars. Bridge edges are tagged at compile time (`is_bridge = true`) and validated against `schemas/bridge_schema.json`.

### 6.2 Causality Types

Every bridge edge declares a `causality_type`:
- `hard` — physics/mechanics → failure (strict)
- `soft` — process/behavior → outcome (probabilistic)
- `correlative` — statistical association without direct mechanism

The synthesis prompt surfaces causality_type so the answer expresses calibrated confidence.

### 6.3 Bridge Promotion Rule

A bridge edge becomes traversable in synthesis when it satisfies:
- 2 secondary sources, OR
- 1 primary source + 1 secondary source, OR
- 1 primary source with citation_count ≥ 3

Single-source bridge edges are stored but not traversed. This catches the "consensus starvation" failure mode for genuinely novel cross-domain insights.

### 6.4 Bridge-Aware Decay

Bridge traversal applies a depth penalty rather than a hard hop cap:
```
bridge_decay = 0.7 ^ max(0, bridge_hops − 1)
total_weight = base_weight × (0.85^depth) × bridge_decay
```
First bridge hop is free. Subsequent bridge hops compound penalty. A 3-bridge-hop chain at depth 4 yields weight 0.255 — visible as weak evidence rather than silently truncated.

### 6.5 Bridge Display Priority

Independent of traversal multiplier, bridge edges are tagged `[BRIDGE: pillar_A → pillar_B]` in the Evidence Matrix and given dedicated section placement.

The traversal multiplier (`BRIDGE_EDGE_TRAVERSAL_MULTIPLIER`) is configurable. Phase 5 will tune empirically — set to 1.0 if bridge boost drags FPGA queries off-topic, retain at 1.15 if needed for cross-domain surfacing.

## 7. The Caching Layer (Phase 1.5)

### 7.1 Response Cache

`graph/llm_cache.py` provides `CachedLLMClient` wrapping any `LLMClient` implementation. Cache key:
```
sha256({model, prompt, params, prompts_version})
```
where `prompts_version` is the SHA-256 of `domain_prompts.json` content. Edits to prompts invalidate dependent entries automatically.

Storage in `data/llm_cache.db` SQLite WAL mode, tables: `llm_cache`, `embedding_cache`. Hit counts and last-accessed timestamps tracked per entry.

### 7.2 Embedding Cache

`mxbai-embed-large` outputs cached as float32 BLOBs via `struct.pack`. Embedding cache hit rate typically 90%+ on rebuild.

### 7.3 Performance Profile

| Workload | Cold | Warm |
|---|---|---|
| Full rebuild dataset_mini | ~10 min | ~5 sec |
| Single benchmark question | ~60s | ~0.4s |
| 19-question benchmark suite | ~1245s | ~8s |

### 7.4 Cache Administration

`tools/cache_admin.py` provides:
- `--stats` — hit rates, entry counts, DB size
- `--clear` — wipe all entries
- `--invalidate-model MODEL` — model-specific invalidation
- `--invalidate-older-than DAYS` — temporal cleanup
- `--inspect KEY` — view full prompt/response for a cache key

## 8. Testing & Regression

### 8.1 The Regression Contract

`dataset_mini/` is the immutable regression contract. Its 19-question benchmark in `_meta/questions.md` must produce semantically equivalent answers across every architectural change. Any change that regresses an answer must be reverted or accompanied by an explicit, justified update to the expected-answer ground truth.

### 8.2 Test Matrix

`dataset_mini/_meta/test_matrix.json` maps each question to:
- `feature_under_test` — which compiler capability is exercised
- `expected_intent` — historical field; the intent classifier was removed in v7.12 and the field is no longer read by any code path, but it remains in test_matrix files as documentation of v7.10/v7.11-era classification expectations
- `expected_nodes` — node IDs that should appear in traversal
- `must_contain` / `must_not_contain` — substring assertions on the answer
- `must_compute` (Phase 2) — numeric value validation with tolerance for physics/math questions

### 8.3 Mechanics Module (Phase 2)

`dataset_mechanics_mini/` tests numeric reasoning that the FPGA benchmark cannot:
- 10 hand-authored atomic files (Newton's second law, friction, free body diagrams)
- 5 questions with numeric ground truth
- `must_compute` validation: regex-extracted numeric answers compared to expected values within tolerance

### 8.4 Diagnostic Harness

`python main.py --diagnose` produces `data/diagnostic_report.json` with:
- Edge weight distribution histogram
- Edge confidence distribution histogram (raw LLM-emitted, before consensus)
- Edge counts by relation type
- Isolated node count by node type
- Top nodes by citation count
- Threshold analysis (edges surviving at 0.65, 0.70, 0.72, 0.75, 0.80)

Used to detect calibration drift, ingestion regressions, and isolated node anomalies.

### 8.5 Determinism

Phase 1.5 confirmed full extractor determinism: three consecutive `--rebuild` runs on `dataset_mini` produced identical edge counts (65/65/65). Three sources of non-determinism were eliminated:
- `as_completed()` arrival order in traversal
- Missing secondary sort keys in scored_ids
- `set → list` conversion of entry_node_ids
- Edge sort tiebreakers in evidence formatting

## 9. The Web UI (Streamlit)

### 9.1 Layout

Three adaptive layouts (Balanced, Wide Graph, Wide Chat) plus Fullscreen Graph mode. Built on Streamlit + PyVis (vis.js DOM rendering).

### 9.2 Graph Tab

Interactive PyVis network. Sidebar physics controls (gravity, spring length). Node/edge inspector overlay shows underlying YAML metadata, functional roles, citation counts. Path Isolation Mode dims the graph and highlights only the last reasoning chain's traversed nodes.

### 9.3 Chat Tab

Conversational query interface. Intent badges color-code responses (red `Root Cause`, green `Fix`). Conflict banners flash when `contradicts` edges trigger arbitration. Every response includes a collapsible Provenance Trace mapping claims to specific edges and source files.

### 9.4 Stats Tab

Real-time graph health metrics: total nodes, total edges, graph density, saturation. Isolated node list surfaces extraction failures or taxonomy misalignments.

## 10. Operational Workflow

### 10.1 Day-to-Day Development

```bash
# After modifying schemas, prompts, or code:
python main.py --path ./dataset_mini --rebuild --densify

# Run the regression benchmark:
python benchmark/run_benchmark.py \
  --dataset ./dataset_mini \
  --questions ./dataset_mini/_meta/questions.md

# Check cache hit rates:
python tools/cache_admin.py --stats

# Investigate calibration:
python main.py --path ./dataset_mini --diagnose
```

### 10.2 Adding a New Concept

1. Choose the appropriate pillar directory in `dataset_v7/`
2. Create `NNNN_slug.md` with YAML frontmatter
3. Validate: `python tools/yaml_linter.py --file <path>`
4. Ingest: `python main.py --path ./dataset_v7 --rebuild --densify`
5. Test: run any benchmark touching the new concept

### 10.3 Modifying Extraction Prompts

Edit `domain_prompts.json`. Prompts version SHA changes automatically. All cached extraction calls invalidate; first benchmark run after the change is cold (slow); subsequent runs warm.

### 10.4 Investigating an Answer

1. Run the question with `--query`
2. Check the Provenance Trace for the edges supporting each claim
3. Inspect specific edges via the Web UI's edge inspector
4. If an edge looks wrong, find its source files in the `source_files` column and verify against the original document

## 11. Extensibility

### 11.1 Swapping the LLM Backend

`LLMClient` is a Protocol. `OllamaClient` and `OpenAIClient` are reference implementations; `OpenAICompatClient` (LM Studio and other OpenAI-compatible servers) and `AnthropicClient` were added in December 2026. Adding a new backend (Anthropic API, vLLM, etc.) requires implementing `generate(prompt, **params) → str` and adding it to the `get_llm()` factory.

### 11.2 Adding a New Domain

1. Add the domain string to `domain_schema.json` `domains` list
2. Add it to `pillar_taxonomy.json` under the appropriate pillar's `valid_domains`
3. Author atomic files using the new domain
4. No code changes required

### 11.3 Adding a New Validation Law

Add a structured law object to `domain_schema.json` `structured_laws` array with `condition` and `action` fields. Re-ingest. No code changes required.

## 12. Versioning & Phase History

| Version | Date | Major Change |
|---|---|---|
| v6.8 | Apr 2026 | Bayesian consensus, contradicts edges, split-LLM |
| v7.0.0-alpha.0 | May 2026 | Phase 0 — benchmark lockdown, dataset_name provenance, diagnostic harness |
| v7.1.0-alpha.1 | May 2026 | Phase 1 — atomic schemas, _meta/ skip, additive consensus, merge_util hardening |
| v7.1.5 | May 2026 | Phase 1.5 — LLM cache, embedding cache, determinism fixes |
| v7.2.0 | May 2026 | Phase 2 — atomic ingestion path, mechanics module, must_compute validation |
| v7.2.5 | May 2026 | Phase 2.5 — incremental compilation via `.kir.json` artifacts |
| v7.3.0 | May 2026 | Phase 3 — FPGA atomic corpus (42 files), relation-type validation |
| v7.5.0 | May 2026 | Migration M.1–M.6 — deep taxonomy, seven-layer hierarchy, hierarchical string IDs, schema cascade, linter overhaul |
| v7.6.0 | May 2026 | Phase 3.5 — mathematics corpus (43 files), cross-pillar bridges authored, BRG-Q1 numeric validation |
| v7.7.0 | (planned) | Phase 4 — bridge-aware traversal, `is_bridge` tagging, bridge-decay, Bridge section in Evidence Matrix |
| v7.8.0 | (planned) | Calculus, probability, electromagnetism corpus expansion |
| v8.0.0 | (planned) | Full polymath corpus, Web UI bridge explorer, multi-document conflict scoring |

See [`docs/ROADMAP.md`](ROADMAP.md) for the detailed phase plan.
