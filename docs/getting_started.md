# Knowledge Compiler: Getting Started Guide (v6.7)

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
ollama pull phi4:14b           # Extraction + intent analysis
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
├── domain_schema.json      # Layer hierarchy + structured ontology laws
├── domain_prompts.json     # Extraction few-shots + synthesis rules
├── dataset_local/          # Your source documents (.md, .pdf, .json)
├── data/
│   ├── knowledge_graph.db  # SQLite graph store
│   └── qdrant_data/        # Qdrant vector store (persistent)
└── docs/                   # This documentation
```

---

## Build the Knowledge Graph

### Full rebuild (recommended first run)

```bash
python main.py --path ./dataset_local --rebuild --densify
```

- `--rebuild` drops and recreates both databases from scratch.
- `--densify` runs the graph pruning pass after ingestion to remove low-consensus noise.

### Incremental update (skip already-processed files)

```bash
python main.py --path ./dataset_local --densify
```

The compiler tracks file hashes in SQLite; unchanged files are skipped automatically.

### Parallel ingestion (multiple workers)

```bash
python main.py --path ./dataset_local --rebuild --densify --workers 4
```

Use `--workers N` with caution: each worker occupies a slice of GPU VRAM. On an RTX 3060 12GB, `--workers 2` is a safe maximum with `phi4:14b`.

---

## Run a Query

```bash
# Single query
python main.py --path ./dataset_local --query "Should I use Clock Gating in an FPGA?"

# Batch queries from a file (one question per line)
python main.py --path ./dataset_local --batch ./dataset_local/questions.md
```

---

## Launch the Web UI

```bash
streamlit run web_ui.py
```

The dashboard opens at `http://localhost:8501` and provides:

- **Chat tab** — conversational query interface with intent badges and provenance traces.
- **Graph tab** — interactive PyVis network visualization with node/edge inspector overlays.
- **Statistics tab** — node type distribution, domain breakdown, relation type counts, top consensus edges, and isolated node list.

---

## CLI Reference

```
python main.py [OPTIONS]

Required:
  --path PATH          Directory containing .md, .pdf, or .json dataset files

Build options:
  --rebuild            Delete and rebuild databases from scratch
  --densify            Run the graph densification (pruning) pass after ingestion
  --workers N          Parallel ingestion workers (default: 1)
  --ctx N              LLM context window size in tokens (default: 6144)

Model options:
  --model MODEL        Extraction + analysis model (default: phi4:14b)
  --reasoner MODEL     Deep synthesis model (default: deepseek-r1:14b)
  --embedding MODEL    Embedding model (default: mxbai-embed-large)

Query options:
  --query "QUESTION"   Run a single query and exit
  --batch FILE         Path to a .md file with one question per line
```

---

## Dataset Format

Place source documents in your dataset directory:

| File | Purpose |
|---|---|
| `glossary.md` | Canonical vocabulary — nodes extracted here are glossary-protected and take precedence over dataset extractions |
| `*.md` | Primary source documents |
| `*.pdf` | PDF documents (requires Docling / Tesseract) |
| `*.json` | Pre-extracted KIR batches — bypass LLM and inject directly into the graph |
| `questions.md` | One question per line — auto-runs as batch queries after build |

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

## Troubleshooting

| Symptom | Cause | Fix |
|---|---|---|
| `Connection refused` on startup | Ollama not running | Run `ollama serve` in a separate terminal |
| `Context Critical (>95%)` warning | Chunk too dense for `--ctx` | Increase `--ctx` (e.g., `--ctx 8192`) or reduce chunk size |
| All queries return "Insufficient verified knowledge" | Empty or failed build | Run with `--rebuild` and check extraction logs in `./llm_logs/` |
| Graph shows only isolated nodes | Build ran without `--densify` | Re-run with `--densify` flag |
| Web UI cannot connect to graph | Wrong Qdrant path | Ensure Qdrant data is at `./qdrant_data/` (not `./vector_store/`) |
