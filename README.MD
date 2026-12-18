# 🧠 Knowledge Compiler

A local-first system that compiles engineering documents into a structured, queryable knowledge graph: a Knowledge Intermediate Representation (KIR) with typed layers, weighted causal relations, machine-readable domain laws and explicit cross-source conflict arbitration. It was built to test whether that structure beats plain vector RAG.

## Project status: closed

**This project is closed and archived.** Development stopped on 2026-07-31. The code runs (see Quick Start) but is not maintained. What it found:

- **v7.13-validation: graph ties RAG.** On the 82-question benchmark, graph mode and a naive-RAG baseline (same corpus, embedder, synthesis model and scorer) matched within scoring noise. Numeric scoring hit the 32/32 ceiling for both. RAG won 2 keyword questions that the graph lost and was 44% faster per query. See [`logs/v7.13_validation/COMPARISON.md`](logs/v7.13_validation/COMPARISON.md).
- **v7.14: cross-pillar test, RAG won 3 of 4.** A composite question was designed so that only the v7.13 cross-pillar bridge edges should connect the answer. RAG won 3 of the 4 sub-questions and both modes failed the fourth. The mechanism: graph mode's entry-node selection never reached the bridge atomics, so 0 of 4 expected bridges fired, while embedding retrieval surfaced the same atomics directly. See [`logs/v7.14/REPORT.md`](logs/v7.14/REPORT.md).
- **v8: extractor bench missed its pre-registered bar by 1.3 points; the decisive experiment never ran.** The best local extractor cut extraction error by 18.7% against a 20% kill bar that was fixed in advance. Only 2 of 7 candidates were run. The failure was relations, not entities: on noisy PDFs the anchor model produced 0.36 relations per node, against 0.83 on authored prose. The conflict-corpus experiment that would have tested the graph on its home ground was designed, with thresholds committed, but never run. **The central question, whether the graph beats RAG where conflicting sources actually matter, is still open.** See [`docs/v8/CLOSING.md`](docs/v8/CLOSING.md). The v8 work lives on the unmerged `v8-experiment` branch.

- **December 2026 revisit: newer extractors fix the relation problem on clean text.** The code was ported to Ubuntu 26.04 / Python 3.14 / LM Studio. Seven extractors were then compared on one glossary (geometry and topology, 28 terms), against the relations hand-written in the folder's atomic files and in a blind per-relation review by Claude Fable 5.2:

  | extractor | relations | rated correct | extraction cost |
  |---|---|---|---|
  | Claude Fable 5.2 | 48 | 94% | $0.45 (batch) |
  | DeepSeek Flash | 81 | 90% | $0.03 |
  | Claude Sonnet 5.5 | 102 | 89% | $0.19 (batch) |
  | Qwen4-35B-A3B (local) | 67 | 70% | – |
  | Gemma 4 12B (local) | 29 | 62% | – |
  | phi-4, the v7 extractor | 6 | not reviewed; 0 matches against the hand-written relations | – |

  One clean glossary, one reviewer, and the reviewer shares lineage with two of the sets, so treat this as a direction, not a verdict. The graph-vs-RAG question above was not re-run. See [`logs/extractor-eval-2026-12/`](logs/extractor-eval-2026-12/round1-5sets/README.md).

For the development history, see [`docs/case_study.md`](docs/case_study.md), a retrospective on building this under AI direction.

> **Read the rest of this README as a description of what was built, not as current claims.** The sections below describe the architecture as designed and shipped through v7.13. The validation results above show that, on the benchmarks run, it did not outperform naive RAG.

---

## 💡 The "Aha!" Moment: Standard RAG vs. Knowledge Compiler

Imagine you feed your AI an ASIC manual from 2004 and a modern Xilinx FPGA manual from 2024, then ask: *"Should I use Clock Gating to save power?"*

❌ **Standard RAG (Vector Search):**
> *"Clock gating is an effective way to reduce dynamic power consumption. However, it can also introduce clock skew. You should use it carefully."*
> *(Result: Conflicting, non-committal text snippets that mix architectural domains.)*

✅ **The Knowledge Compiler (v7.12, the design target):**
> *"DOMAIN CONFLICT: Clock Gating is standard practice in ASIC design [asic_design] but **CONTRADICTS** Clock Enable (CE) in FPGA fabric [fpga_fabric]. **DO NOT** use Clock Gating in an FPGA. The FPGA routing interconnect cannot guarantee balanced timing for gated clock signals, causing clock skew and metastability (confidence: 0.90, FPGA Fabric context). Use the dedicated Clock Enable (CE) pin instead, which suppresses register updates without altering the clock network."*
> *(Result: Context-aware arbitration with explicit conflict detection, backed by a weighted causal path and enforceable domain laws.)*

---

## 🚀 Core Architecture (as built, v7.12–v7.13)

### 1. Seven-Layer Scientific Hierarchy
The engine enforces "Laws of the Land" via per-pillar `_schema/domain_schema.json` files that inherit from a global root via the `extends` field.
- **Layer Ranks:** A rigid causality chain spanning all sciences: **axiomatic (0) ➔ empirical (1) ➔ mechanistic (2) ➔ computational (3) ➔ systemic (4) ➔ behavioral (5) ➔ applied (6)**.
- **Causal Enforcement:** Higher layers cannot "cause" lower-rank phenomena. An applied FPGA failure can never be the source of an axiomatic theorem; an empirical force cannot be caused by an organizational decision.
- **Schema Cascade:** Every pillar, subdomain, and specialty owns a `_schema/domain_schema.json`. Children override parents (`extends` resolution), so axiomatic-only enforcement in mathematics coexists with applied-engineering rules in FPGA design.

### 2. Structured Law Enforcement
Domain laws are machine-readable objects in `domain_schema.json`, not text strings.
- **`ontology_law_no_phoenix`:** Failure nodes cannot be the source of curative relations (`fixes`, `mitigates`, `prevents`).
- **`functional_law_power_reset_isolation`:** Power-role nodes cannot directly fix reset-role failures.
- **`arbitration_law_fpga_supremacy`:** In FPGA-context queries, ASIC curative edges are suppressed when a `contradicts` edge exists for that node.

### 3. Domain Conflict Detection & Arbitration
The extraction and reasoning pipeline is built around the `contradicts` relation.
- **Extraction:** Three few-shot examples teach the LLM to detect cross-domain contradictions (e.g., "Clock Gating is an ASIC pattern but an FPGA anti-pattern") and emit a `contradicts` edge.
- **Evidence Matrix:** Conflicting edges appear in a dedicated **DOMAIN CONFLICTS DETECTED** section, shown before causal evidence so the synthesis LLM reads the conflict first.
- **Synthesis Rules:** Seven explicit arbitration rules instruct the model to use authority language (`DO NOT`, `MUST NOT`) and follow a hierarchy: FPGA Fabric > ASIC Design > Digital Logic.

### 4. Source-Normalized Consensus (v7.2)
The graph survives hallucination through multi-source agreement with source-authority weighting.
- **Source-Type Weighted Formula:** `weight = min(1.0, confidence * multiplier + 0.05 * (n_sources - 1))`
  - `multiplier = {primary: 1.0, secondary: 0.85, tertiary: 0.70}` — glossary nodes carry full authority; prose extractions are scaled.
  - Each additional corroborating chunk adds +0.05, preserving the extractor's calibrated confidence distribution.
- **Deterministic Hashing:** Relations use full 32-char MD5 hashes of `source_relation_target` to merge overlapping extractions without key collisions.

### 5. Incremental Compilation (v7.2.5, term-level cache v7.13)
Each source file compiles to a `.kir.json` artifact whose filename encodes the full dataset-relative path (`pillar__subdomain__file.md.kir.json`). On every build, only stale files are re-extracted by the LLM; all artifacts link in seconds. The compilation cache is always active in v7.6.2+.
- **Cold rebuild** (no artifacts): ~10 min.
- **Warm rebuild** (all fresh): < 30 s.
- **Single-file change**: ≈ LLM extraction time for that file only.
- **Single-term glossary edit** (v7.13): ≈ ~3-5 sec via the per-term cache that hashes each `**Term**: ...` line independently. Adding one entry to a 30-term glossary no longer triggers re-extraction of all 30 terms. See [`docs/performances.md`](docs/performances.md#1-glossary-cache-is-whole-file-not-per-term---fixed-in-v713).

### 6. Atomic Markdown Ingestion (v7.2+)
YAML-frontmatter `.md` files bypass the LLM entirely for deterministic, curated knowledge injection — no GPU required, no prompt sensitivity, recompile-immune. As of v7.5 every node carries a hierarchical string `node_id` (`{pillar}.{sub}[.{specialty}].{seq}`, e.g. `01.01.02.0413`) that encodes its taxonomic position and is validated by the linter against the directory layout.

### 7. Cross-Pillar Bridge Edges (v7.6)
Bridge edges connect nodes across the formal/natural/applied/social pillars and let the reasoner walk a multi-discipline causal chain in one traversal. Example: `concept_sine_function` (axiomatic, math) → `pattern_inclined_plane_analysis` (mechanistic, physics) lets the engine answer numeric questions like "What is the parallel gravity component on a 30° incline?" by composing the trigonometric identity with Newton's second law.

### 8. Functional-Role Filtering (v7.12)
- A fast, lightweight model (`phi4:14b`) extracts entities and a functional-role tag from each query.
- The deep reasoning model (`deepseek-r1:14b`) is reserved only for final synthesis.
- Functional roles (`power`, `reset`, `cdc`, etc.) bias retrieval to prevent semantic cross-contamination.
- v7.12 note: an earlier intent-classification step (root_cause / fix / alternative / explanation) drove per-query traversal direction. Phase 0c diagnostics ([`logs/v7.12/phase0c_direction_value.md`](logs/v7.12/phase0c_direction_value.md)) showed `forward ⊂ both` for every query's trace and no correctness benefit from forward-only — the intent machinery was removed. Direction is now hardcoded `both`; the functional-role bias is retained.

### 9. White-Box Traceability (The Provenance Matrix)
Every answer is fully auditable.
- **Evidence Matrix:** A Markdown table with Source/Target nodes, Consensus Weights, Citation counts, and Context Scope is injected into the synthesis prompt.
- **Conflict Section:** `contradicts` edges appear in a separate arbitration table before causal evidence.
- **Provenance Trace:** The synthesis LLM is required to append the exact edges used to support each claim.

### 10. Structured Answer Contract (v7.8)
Numeric answers ride on a deterministic contract instead of regex-parsing prose. For any question with a numeric `expected_value`, the synthesis LLM is contractually required (rule 6 of `domain_prompts.json`) to end its response with a `### Final Answer` section containing a fenced YAML block: `value: <bare float>` and `unit: "<SymPy-parseable string>"`. The analyzer (`tools/_score_helpers.extract_from_yaml_block`) reads the block directly. Both the live `--report-json` scoring path and the post-hoc rescore tool import from a single shared module so the two paths can never drift. This eliminated ~21 of 32 pre-v7.8 numeric "FAILs" that were actually extraction artifacts — the legacy whole-answer regex was grabbing the first signed number in coordinate echoes (e.g. "1" from "(1, 2)") instead of the prose conclusion.

### 11. Bridge-Aware Traversal (v7.9)
Entry-node selection and BFS decay both honour the graph's tier structure.
- **Adaptive entry-node selection** (`reasoning/traversal.py:_select_entry_nodes`): keep every candidate whose score is within `gap_threshold=0.25` of the top score, bounded by `min_keep=3` / `max_keep=15`. Replaces the legacy fixed `[:10]` cap. Math hub queries with tight score clusters keep up to 15 anchors; FPGA queries with sharp drop-offs narrow to 3-7.
- **Per-tier BFS decay** (`TIER_DECAY = {same_subdomain: 0.95, cross_subdomain: 0.80, cross_pillar: 0.65}`): a deeper-into-same-domain hop is semantically close to the query and propagates well; a math→physics cross-pillar hop is a large semantic jump and attenuates fast. At depth 4 the cross-pillar weight drops from 0.66 (legacy uniform 0.9) to 0.18 — strong suppression of contamination without killing legitimate bridges (BRG-Q1's sine→inclined-plane composition survives at depth 1-2).
- **Bidirectional traversal** (v7.12): the BFS walk runs `direction="both"` for every query. The v7.10 per-intent direction selector (`"both" if intent == "root_cause" else "forward"`) was removed after Phase 0c showed `forward ⊂ both` for every query's trace edge set, with no correctness benefit from forward-only walks.
- **Measured effect:** math edges/query down 17-28%, FPGA edges/query down 74%, cross-pillar fire rate down 0.6-0.9 pp in 5 of 6 folders (mechanics rises +0.56 pp — legitimately needs trig→physics composition, exactly the design target).

---

## ⚙️ The Pipeline Flow

1. **Ingestion:** `PDFLoader` (via IBM Docling) and `MarkdownLoader` extract text and complex layouts. `AtomicMarkdownLoader` parses YAML-frontmatter `.md` files directly to KIR — no LLM call.
2. **Compile Phase:** Each file is compiled to a `.kir.json` artifact. Only stale files are re-extracted. Artifacts are stored in `data/compiled/{dataset_name}/`.
3. **Semantic Chunking:** `SemanticChunker` groups sentences by numpy-accelerated centroid drift, protecting hardware-specific regex (e.g., `1.2V`).
4. **Extraction:** LLM generates a structured `IRBatch` (JSON) with `layer`, `domain`, `functional_role`, and `context_scope` on every node and relation. Three few-shot examples cover basic physics, cross-domain contradictions, and failure-fix patterns.
5. **Link Phase:** All `.kir.json` artifacts are loaded and bulk-committed to SQLite + Qdrant from a cleared graph. Consensus weights and citation counts are always reproducible from artifacts.
6. **Ontology Gatekeeper:** Relations are validated against `domain_schema.json` structured laws before storage.
7. **Densification:** A pruner pass removes low-consensus, single-source noise from the graph.
8. **Reasoning:** A bidirectional graph walk under per-tier weight decay synthesizes a physics-compliant, arbitrated response using a split fast/deep model architecture.

---

## 🛠️ Tech Stack

| Component | Tool |
|---|---|
| LLM runtime | [LM Studio](https://lmstudio.ai/) OpenAI-compatible server (`KC_LLM_PROVIDER=lmstudio`). The original Ollama path is still in the code and is the default when the env var is unset. |
| Extraction / analysis / reasoning LLM | Any LM Studio chat model. Tested with `google/gemma-4-12b-qat` (one model for all roles, ~7 GB). The archived v7 results used Ollama `phi4:14b` + `deepseek-r1:14b`. |
| Embeddings | `text-embedding-mxbai-embed-large-v1` via `/v1/embeddings` (the same model as the archived results) |
| Vector Store | Qdrant (local persistent, `data/qdrant_data/`) |
| Graph Store | SQLite 3 with WAL journal mode (`data/knowledge_compiler.db`) |
| Artifact Cache | `.kir.json` files in `data/compiled/` with SHA-256 compilation versioning |
| Validation | Pydantic v2 with `BeforeValidator` defensive coercion |
| PDF ingestion | IBM Docling (pulls in PyTorch) |
| UI | Streamlit + PyVis |

Tested on Ubuntu 26.04, Python 3.14, RTX 3060 12 GB.

---

## 🚦 Quick Start

### 1. Install dependencies
```bash
uv venv --python 3.14 .venv && source .venv/bin/activate
uv pip install -r requirements.txt
```
Plain `python3 -m venv` + `pip install -r requirements.txt` works too.

### 2. Start LM Studio and load the models
Install [LM Studio](https://lmstudio.ai/), then:
```bash
lms get google/gemma-4-12b-qat
lms get mixedbread-ai/mxbai-embed-large-v1
lms server start --port 1234
lms load google/gemma-4-12b-qat --identifier gemma-4-12b-qat --context-length 24576 --parallel 2 -y
lms load text-embedding-mxbai-embed-large-v1 -y
```
`--context-length` is one pool **shared** by all `--parallel` slots. An extraction prompt carries the vocabulary of every glossary in the build: about 4k tokens for one folder, about 11.3k for the whole of `dataset_v7`. So allow about 12k per slot. (KC's own `--ctx` flag does not size anything on this path; it only labels the logs.) With 2 slots and `KC_TERM_WORKERS=2` (set in `lmstudio.env`), glossary extraction runs about 1.65× faster than serial. On an NVIDIA card, select a CUDA engine (`lms runtime ls`, then `lms runtime select <llama.cpp …cuda… engine>`); on an RTX 3060 it extracted about 15% faster than the default Vulkan engine. LM Studio updates can reset that choice and stop the server. With Vulkan on a 12 GB card, 4 slots ran out of VRAM next to Gemma 12B; with CUDA they loaded but weren't benchmarked. To use another chat model, load it with a different `--identifier` and set `KC_EXTRACTION_MODEL` / `KC_REASONER_MODEL` to match.

### 3. Point the pipeline at LM Studio
```bash
source lmstudio.env
```
This sets `KC_LLM_PROVIDER`, `KC_LLM_BASE_URL` and the `KC_*_MODEL` defaults that `main.py`, the web UI, the benchmark and the RAG baseline all read.
It also sets `KC_LLM_REASONING_EFFORT=none`. Gemma 4 thinks by default, and on extraction prompts it spends the whole token budget reasoning and returns nothing.

> **Check model ids carefully.** If `KC_EMBEDDING_MODEL` names a model that isn't loaded as an embedding model, LM Studio silently answers with whichever embedder *is* loaded. The embedding client checks the model name in each response and raises an error when they differ; `lms ps` shows what is loaded.

### 4. Build the knowledge graph
```bash
# First build (compiles all files + links)
python main.py --path ./dataset_v7 --densify

# Subsequent builds: incremental, keep existing graph
python main.py --path ./dataset_v7 --densify --keep-graph
```

A cold build of `dataset_v7` takes ~42 min with Gemma 4 12B on an RTX 3060, mostly glossary extraction at ~10 s per term. Warm rebuilds reuse the compiled artifacts.

### Hosted models (optional)

The same pipeline can extract with a hosted model:

- **DeepSeek, or any OpenAI-compatible API:** set `KC_LLM_BASE_URL=https://api.deepseek.com`, `KC_LLM_API_KEY_FILE=<file holding the key>` and `KC_EMBED_BASE_URL=http://localhost:1234`, which keeps embeddings local. Set `KC_EXTRACTION_MODEL` / `KC_REASONER_MODEL` to `deepseek-flash`, and `KC_TERM_WORKERS=4`. The geometry glossary cost $0.03.
- **Claude** (`KC_LLM_PROVIDER=anthropic`, official SDK): [`tools/claude_batch.py`](tools/claude_batch.py) records the extraction prompts, sends them as one Message Batch at half price after a worst-case budget check, and loads the answers into KC's cache. The build then runs from the cache.

### 5. Query (CLI)
```bash
python main.py --path ./dataset_v7 --query "Should I use Clock Gating in an FPGA?"
```

### 6. Launch the dashboard (Web UI)
```bash
streamlit run web_ui.py
```

---

## ⚙️ CLI Reference

```
python main.py [OPTIONS]

Required:
  --path PATH          Directory containing .md, .pdf, or .json dataset files

Build options:
  (default)            Use the compilation cache, recompile stale files, wipe SQLite+Qdrant before linking
  --keep-graph         Skip the SQLite/Qdrant wipe (incremental linking on top of existing graph)
  --recompile          Force recompile all files before linking
  --clean              Delete compiled artifacts before rebuild, forcing full recompile
  --rebuild            [DEPRECATED] Now the default; emits a stderr notice. Removed in v7.8.0.
  --densify            Run the graph densification (pruning) pass after ingestion
  --cleanup            Merge duplicate nodes and remove self-loops
  --resolve-synonyms   Merge near-duplicate nodes via vector similarity
  --workers N          Parallel ingestion workers (default: 1)
  --ctx N              LLM context window for extraction/synthesis (default: 6144). Ollama only;
                       with LM Studio the window is set by `lms load --context-length`
  --analysis-ctx N     LLM context window for entity / functional-role analysis only (default: 512)

Model options:
  --model MODEL        Extraction + analysis model (default: $KC_EXTRACTION_MODEL, else phi4:14b)
  --reasoner MODEL     Deep synthesis model (default: $KC_REASONER_MODEL, else deepseek-r1:14b)
  --embedding MODEL    Embedding model (default: $KC_EMBEDDING_MODEL, else mxbai-embed-large)

Query options:
  --query "QUESTION"   Run a single query and exit
  --batch FILE         Path to a .md file with `# --- ID: Topic ---` headers and
                       optional `> expected_value:` annotation blocks. Multi-line
                       question text is joined; `> ...` lines attach to the
                       preceding question.
  --report-json PATH   With --batch: write a structured JSON report (entry nodes,
                       traversed edges with bridge_tier, numeric pass/fail).
                       See docs/development.md §9 for analyzer/rescore tooling.
  --diagnose           Run calibration and structural diagnostic after build
```

---

## 📂 Dataset Format

Place documents in your dataset directory. Supported formats:

| File | Purpose |
|---|---|
| `glossary.md` | Canonical vocabulary — nodes extracted here are "glossary-protected" and override dataset extractions |
| `*.md` (prose) | Primary source documents — chunked and sent to the LLM for extraction |
| `*.md` (atomic) | YAML-frontmatter structured files — parsed directly to KIR without LLM, deterministic |
| `*.pdf` | PDF documents (requires Docling / Tesseract) |
| `*.json` | Pre-extracted KIR batches (bypass LLM, inject directly) |
| `questions.md` | One question per line — auto-runs as batch queries after build |

---

## 📚 Documentation

| Document | Contents |
|---|---|
| [`docs/getting_started.md`](docs/getting_started.md) | Installation, build workflow, CLI reference, dataset format |
| [`docs/development.md`](docs/development.md) | Architecture deep-dive, KIR schema, pipeline phases, developer invariants |
| [`docs/architecture_glossary.md`](docs/architecture_glossary.md) | Consensus math, query pipeline concepts, ingestion and cache concepts |
| [`docs/dataset.md`](docs/dataset.md) | Atomic file authoring guide, taxonomy, AI authoring prompt |
| [`docs/release notes.md`](docs/release%20notes.md) | Per-version changelog with rationale |
| [`docs/ROADMAP.md`](docs/ROADMAP.md) | Phases that were planned when development stopped (historical) |
| [`docs/v8/CLOSING.md`](docs/v8/CLOSING.md) | Why the project closed, and the one experiment worth running first |
| [`docs/CHANGELOG.md`](docs/CHANGELOG.md) | Technical changelog (developer-facing) |
