# Knowledge Compiler: Getting Started Guide (v7.13)

## Prerequisites

- **Hardware:** NVIDIA RTX 3060 12GB (baseline) or equivalent. Embedding and extraction run on GPU via Ollama.
- **Software:** Python 3.10+. IBM Docling requires `libmagic` and `Tesseract` for layout-aware PDF OCR.
- **Runtime:** [Ollama](https://ollama.com/) must be running locally before any `main.py` invocation.

---

## Installation

```bash
# 1. Create virtual environment
python3 -m venv .venv && source .venv/bin/activate
pip install --upgrade pip
pip install -r requirements.txt

# 2. Pull models
ollama pull phi4:14b           # Extraction + entity/role analysis
ollama pull deepseek-r1:14b    # Deep synthesis reasoning
ollama pull mxbai-embed-large  # Semantic embeddings
```

> **Note:** `nomic-embed-text` is no longer used. The embedding model is `mxbai-embed-large`.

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

Use `--workers N` with caution: each worker occupies a slice of GPU VRAM. On an RTX 3060 12GB, `--workers 2` is a safe maximum with `phi4:14b`.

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
  --ctx N              LLM context window size in tokens for extraction/synthesis (default: 6144)
  --analysis-ctx N     LLM context window for entity/role analysis only (default: 512)

Model options:
  --model MODEL        Extraction + analysis model (default: phi4:14b)
  --reasoner MODEL     Deep synthesis model (default: deepseek-r1:14b)
  --embedding MODEL    Embedding model (default: mxbai-embed-large)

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
python tools/cache_admin.py --invalidate-model phi4:14b
```

---

## Troubleshooting

| Symptom | Cause | Fix |
|---|---|---|
| `Connection refused` on startup | Ollama not running | Run `ollama serve` in a separate terminal |
| `Context Critical (>95%)` warning | Chunk too dense for `--ctx` | Increase `--ctx` (e.g., `--ctx 8192`) or reduce chunk size |
| All queries return "Insufficient verified knowledge" | Empty or failed build | Run `python main.py --path ./dataset_v7 --densify` and check extraction logs in `./data/llm_logs/` |
| Graph shows only isolated nodes | Build ran without `--densify` | Re-run with `--densify` flag |
| Web UI cannot connect to graph | Wrong Qdrant path | Ensure Qdrant data is at `./data/qdrant_data/` |
| Warm rebuild still re-extracting all files | Prompt/schema changed | Run `python main.py --path ./dataset_v7 --recompile` once; subsequent builds will be warm again |
| Store sync mismatch warning after rebuild | Orphaned vectors in Qdrant | Run `python main.py --path ./dataset_v7 --cleanup --densify` to merge duplicates and purge orphaned vectors |
