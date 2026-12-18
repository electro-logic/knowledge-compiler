# Knowledge Compiler: Getting Started Guide (v7.13 code, December 2026 setup)

> The project is closed (see the [README](../README.MD#project-status-closed)). This guide covers running the v7.13 code as it stands. The original v7 setup used Ollama with `phi4:14b` and `deepseek-r1:14b`; the code still supports it, as described at the end of Installation.

## Prerequisites

- **Hardware:** tested on an NVIDIA RTX 3060 12 GB with 60 GB of RAM. Any GPU that fits a ~7 GB chat model works; extraction can also run on a hosted API.
- **Software:** tested on Ubuntu 26.04 with Python 3.14. IBM Docling, used only for PDFs, needs `libmagic` and `Tesseract`.
- **Runtime:** an OpenAI-compatible LLM server, by default [LM Studio](https://lmstudio.ai/) on `localhost:1234`, running before any `main.py` invocation.

---

## Installation

```bash
# 1. Create a virtual environment
uv venv --python 3.14 .venv && source .venv/bin/activate
uv pip install -r requirements.txt

# 2. Download and load the models in LM Studio
lms get google/gemma-4-12b-qat
lms get mixedbread-ai/mxbai-embed-large-v1
lms server start --port 1234
lms load google/gemma-4-12b-qat --identifier gemma-4-12b-qat --context-length 24576 --parallel 2 -y
lms load text-embedding-mxbai-embed-large-v1 -y

# 3. Point the pipeline at LM Studio (run in every new shell)
source lmstudio.env
```

`lmstudio.env` sets the provider, the server URL, the model names, `KC_LLM_REASONING_EFFORT=none` and `KC_TERM_WORKERS=2`. The [README Quick Start](../README.MD#-quick-start) explains each setting:
- how to size the context per slot;
- how to select a CUDA engine;
- why Gemma 4's thinking must be off.

**Other models and servers.** Every model name comes from an environment variable, and `--model` / `--reasoner` / `--embedding` override them per run:

| variable | default (if unset) | what it selects |
|---|---|---|
| `KC_LLM_PROVIDER` | `ollama` | `lmstudio`, `openai-compat`, `ollama`, `openai` or `anthropic` |
| `KC_LLM_BASE_URL` | per provider | server URL; also accepts a hosted API such as `https://api.deepseek.com` |
| `KC_LLM_API_KEY_FILE` | – | a file holding a bearer key for a hosted API; the key never goes in the environment |
| `KC_EXTRACTION_MODEL` | `phi4:14b` | extraction and query analysis |
| `KC_REASONER_MODEL` | `deepseek-r1:14b` | answer synthesis |
| `KC_EMBEDDING_MODEL` | `mxbai-embed-large` | embeddings |
| `KC_EMBED_PROVIDER`, `KC_EMBED_BASE_URL` | the LLM's | keep embeddings local while the LLM is hosted |
| `KC_TERM_WORKERS` | `1` | glossary terms extracted in parallel; match the server's slots |
| `KC_LLM_REASONING_EFFORT` | – | sent as `reasoning_effort` (Gemma 4 needs `none`) |
| `KC_LLM_MAX_TOKENS` | – | output cap per call |

The defaults are the original v7 Ollama models, so with `KC_LLM_PROVIDER` unset the v7 setup still works: run `ollama serve` and pull `phi4:14b`, `deepseek-r1:14b` and `mxbai-embed-large`.

**Which extraction model?** A December 2026 comparison on one glossary is in [`logs/extractor-eval-2026-12/`](../logs/extractor-eval-2026-12/round1-5sets/README.md). DeepSeek-V4.1-Flash-1214 (API id `deepseek-flash`) rated 90% correct for $0.03, against 62% for local Gemma 4 12B. Claude models can extract at half price through Message Batches with [`tools/claude_batch.py`](../tools/claude_batch.py).

---

## Directory Layout

```
knowledge-compiler/
├── main.py                 # CLI entry point
├── web_ui.py               # Streamlit dashboard
├── domain_schema.json      # Global layer hierarchy + structured ontology laws (root)
├── domain_prompts.json     # Extraction few-shots + synthesis rules
├── dataset_v7/             # Active polymath corpus (formal/natural/applied/social pillars)
│   ├── _schema/domain_schema.json   # Global root schema
│   ├── 01_formal_sciences/
│   │   └── 01_mathematics/
│   │       ├── _schema/domain_schema.json
│   │       └── 01_geometry_and_topology/{...}.md
│   ├── 02_natural_sciences/01_classical_mechanics/{...}.md
│   ├── 03_applied_sciences/01_computer_engineering/01_digital_logic/{...}.md
│   └── 04_social_sciences/01_cognitive_psychology/{...}.md
├── data/
│   ├── knowledge_compiler.db  # SQLite graph store
│   ├── qdrant_data/           # Qdrant vector store (persistent)
│   └── compiled/              # .kir.json incremental compilation artifacts
│       └── {dataset_name}/
│           ├── {slug}.kir.json
│           └── _manifest.json
└── docs/                   # This documentation
```

---

## Build the Knowledge Graph

### First build (canonical invocation, v7.6.2+)

```bash
python main.py --path ./dataset_v7 --densify
```

- The compilation cache is always active; only stale files are recompiled.
- SQLite + Qdrant are wiped before the link phase (the default), so consensus weights are reproducible from a clean slate.
- `--densify` runs the graph pruning pass after ingestion to remove low-consensus noise.

### Subsequent builds (incremental)

```bash
python main.py --path ./dataset_v7 --densify --keep-graph
```

`--keep-graph` skips the SQLite/Qdrant wipe and links new artifacts on top of the existing graph. Useful for fast iteration when no source files were deleted. (Note: orphaned nodes from deleted source files are not yet cleaned up; that's a v7.7 follow-up.)

### Warm builds (only recompile changed files)

```bash
python main.py --path ./dataset_v7 --densify
```

After the first cold build, subsequent calls skip files whose `.kir.json` artifact is still fresh. Only files with changed content (or a changed prompt/schema version) are re-extracted by the LLM. Unchanged files link in seconds from cached artifacts.

### Force recompile everything

```bash
python main.py --path ./dataset_v7 --recompile --densify
```

`--recompile` forces the LLM extraction phase to run for all files regardless of artifact freshness. Use this after modifying `domain_prompts.json` or `ir/schema.py` when you want to regenerate all KIR artifacts.

### Wipe compiled artifacts and rebuild from scratch

```bash
python main.py --path ./dataset_v7 --clean --densify
```

`--clean` deletes `data/compiled/{dataset}/` before the build, triggering a full cold recompile.

### `--rebuild` (deprecated)

`--rebuild` is now the default behaviour and is no longer needed. Passing it still works but prints a deprecation notice on stderr. Slated for removal in v8.0 (the original v7.8.0 removal target slipped when the v7.8 tag was used for the Structured Final Answer Block release — see `docs/ROADMAP.md`).

### Parallel ingestion (multiple workers)

```bash
python main.py --path ./dataset_v7 --densify --workers 4
```

`--workers N` processes several source files at once. Glossary extraction has its own setting, `KC_TERM_WORKERS`, which sends that many glossary terms to the server at once. Either only helps if the server has as many parallel slots (`lms load --parallel N`) and enough context for all of them. With LM Studio, 2 slots made glossary extraction about 1.65× faster on an RTX 3060.

---

## Run a Query

```bash
# Single query
python main.py --path ./dataset_v7 --query "Should I use Clock Gating in an FPGA?"

# Batch queries — questions in a structured file with `# --- ID: Topic ---`
# headers and optional `> expected_value:` annotation blocks (numeric or keyword)
python main.py --path ./dataset_v7 --batch ./dataset_v7/_meta/questions_mechanics.md

# Same batch, but capture a structured per-question JSON report
# (entry nodes, edges with bridge_tier, numeric/keyword pass)
python main.py --path ./dataset_v7 \
    --batch ./dataset_v7/_meta/questions_mechanics.md \
    --report-json ./logs/eval/mechanics.json
```

See [docs/development.md §9](development.md#9-evaluation-tooling-v77-baseline) for the question file format, analyzer/rescore scripts, and the v7.7 baseline reference run.

---

## Launch the Web UI

```bash
streamlit run web_ui.py
```

The dashboard opens at `http://localhost:8501` and provides:

- **Chat tab** — conversational query interface with provenance traces (intent badges remain for historical v7.10/v7.11 traces but are not emitted for v7.12+).
- **Graph tab** — interactive PyVis network visualization with node/edge inspector overlays.
- **Statistics tab** — node type distribution, domain breakdown, relation type counts, top consensus edges, and isolated node list.

---

## CLI Reference

```
python main.py [OPTIONS]

Required:
  --path PATH          Directory containing .md, .pdf, or .json dataset files

Build options:
  (default)            Use the compilation cache, recompile stale files, wipe SQLite+Qdrant before linking
  --keep-graph         Skip the SQLite/Qdrant wipe (incremental linking on top of existing graph)
  --recompile          Force recompile all files before linking
  --clean              Delete compiled artifacts before rebuild, forcing full recompile
  --rebuild            [DEPRECATED] Now the default; emits a stderr notice. Slated for removal in v8.0.
  --densify            Run the graph densification (pruning) pass after ingestion
  --cleanup            Merge duplicate nodes and remove self-loops
  --resolve-synonyms   Merge near-duplicate nodes via vector similarity
  --workers N          Parallel ingestion workers (default: 1)
  --ctx N              LLM context window size in tokens for extraction/synthesis (default: 6144).
                       Ollama only; LM Studio uses `lms load --context-length`
  --analysis-ctx N     LLM context window for entity/role analysis only (default: 512, Ollama only)

Model options (defaults come from the KC_* variables above):
  --model MODEL        Extraction + analysis model (default: $KC_EXTRACTION_MODEL, else phi4:14b)
  --reasoner MODEL     Deep synthesis model (default: $KC_REASONER_MODEL, else deepseek-r1:14b)
  --embedding MODEL    Embedding model (default: $KC_EMBEDDING_MODEL, else mxbai-embed-large)
  --db DIR             Data directory for the graph, vectors, artifacts and logs (default: ./data)

Query options:
  --query "QUESTION"   Run a single query and exit
  --batch FILE         Path to a .md file with `# --- ID: Topic ---` headers and
                       optional `> expected_value:` annotation blocks. Multi-line
                       question text is joined; `> ...` lines attach to the
                       preceding question. Use --report-json to capture structured
                       per-question output.
  --report-json PATH   With --batch: write a structured JSON report (entry
                       nodes, traversed edges with bridge_tier, numeric pass/fail).
  --diagnose           Run calibration and structural diagnostic after build
```

---

## Dataset Format

Place source documents in your dataset directory:

| File | Purpose |
|---|---|
| `glossary.md` | Canonical vocabulary — nodes extracted here are glossary-protected and take precedence over dataset extractions |
| `*.md` (prose) | Primary source documents — chunked and sent to the LLM for extraction |
| `*.md` (atomic) | YAML-frontmatter structured files — parsed directly into KIR without LLM, deterministic and fast |
| `*.pdf` | PDF documents (requires Docling / Tesseract) |
| `*.json` | Pre-extracted KIR batches — bypass LLM and inject directly into the graph |
| `questions.md` | One question per line — auto-runs as batch queries after build |

### Atomic Markdown Format

Atomic `.md` files with YAML frontmatter bypass the LLM entirely and produce deterministic, repeatable output:

```yaml
---
node_id: "03.01.01.0101"
name: Setup Time Violation
node_type: failure
pillar: 03_applied_sciences
layer: applied
functional_role: timing
domain: digital_logic
context_scope: Digital Logic
aliases: ["setup violation"]
sources:
  - type: primary
    citation: "Digital Systems Engineering, Dally & Poulton"
schema_version: "7.0"
relations:
  - target_node_id: "03.01.01.0102"
    relation: causes
    confidence: 0.97
    causality_type: hard
    context_scope: Digital Logic
    reasoning: "Setup violation propagates an indeterminate voltage into the next stage."
---

Body text (180–250 words, used as description for embedding).
```

`node_id` is a hierarchical string (`pillar.subdomain[.specialty].sequence`) and must match the directory pillar prefix; the linter enforces this. `layer` is one of seven values (`axiomatic`/`empirical`/`mechanistic`/`computational`/`systemic`/`behavioral`/`applied`). Atomic files are immune to `compilation_version` changes (prompt/schema updates do not trigger recompilation), making them ideal for curated, high-confidence knowledge.

See [`docs/dataset.md`](dataset.md) for the full authoring guide, taxonomy, and AI authoring prompt.

---

## Understanding CLI Output

After a build, the CLI prints a telemetry summary:

```
[STATS] Nodes: 312 | Edges: 847 | Isolated: 4
[TOP CONSENSUS ANCHORS]
  setup_time_violation → causes → metastability  Wt: 0.97  Cites: 8
  clock_gating [asic] → contradicts → clock_enable [fpga]  Wt: 0.90  Cites: 3
```

- **Wt (Weight):** Bounded Bayesian consensus score in `[0, 1]`. Values above `0.85` are treated as high-authority facts.
- **Cites:** Number of independent document chunks that support this edge.
- **Isolated:** Nodes with no edges — usually extraction artifacts from very short chunks. Run `--densify` to prune them.

---

## Compilation Cache Administration

Use `tools/cache_admin.py` to inspect or manage compiled artifacts and the LLM response cache:

```bash
# Show .kir.json artifact counts, sizes, and stale counts per dataset
python tools/cache_admin.py --compilation-stats

# Delete compiled artifacts for a dataset (forces full recompile on next build)
python tools/cache_admin.py --recompile dataset_v7

# Show LLM cache hit rates and DB size
python tools/cache_admin.py --stats

# Invalidate cached responses for a specific model
python tools/cache_admin.py --invalidate-model gemma-4-12b-qat
```

---

## Troubleshooting

| Symptom | Cause | Fix |
|---|---|---|
| `Connection refused` on startup | LLM server not running (LM Studio updates can stop it) | `lms server start --port 1234`, then `lms ps` to check the models are loaded |
| Extraction returns empty answers, `finish_reason=length` | Gemma 4 is thinking and spends the whole budget | `source lmstudio.env` (sets `KC_LLM_REASONING_EFFORT=none`) |
| `RuntimeError` naming two different embedding models | LM Studio answered with another embedder than `KC_EMBEDDING_MODEL` | Load the requested embedder; `lms ps` shows what is loaded |
| `lms load` fails with `failed to allocate` / out of memory | Model plus context does not fit next to other GPU programs | Lower `--context-length` or `--parallel`, or load with `--gpu 0.85` to put some layers on the CPU |
| Extraction much slower than expected | LM Studio is using a Vulkan or CPU engine | `lms runtime ls`, then `lms runtime select` a CUDA engine |
| `Context Critical (>95%)` warning | Chunk too dense for `--ctx` | Increase `--ctx` (e.g., `--ctx 8192`) or reduce chunk size |
| All queries return "Insufficient verified knowledge" | Empty or failed build | Run `python main.py --path ./dataset_v7 --densify` and check extraction logs in `./data/llm_logs/` |
| Graph shows only isolated nodes | Build ran without `--densify` | Re-run with `--densify` flag |
| Web UI cannot connect to graph | Wrong Qdrant path | Ensure Qdrant data is at `./data/qdrant_data/` |
| Warm rebuild still re-extracting all files | Prompt/schema changed | Run `python main.py --path ./dataset_v7 --recompile` once; subsequent builds will be warm again |
| Store sync mismatch warning after rebuild | Orphaned vectors in Qdrant | Run `python main.py --path ./dataset_v7 --cleanup --densify` to merge duplicates and purge orphaned vectors |
