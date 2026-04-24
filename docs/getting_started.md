# 🧠 Knowledge Compiler: Getting Started Guide

The **Knowledge Compiler** is a modular, local-first system that transforms raw engineering documents into structured, queryable knowledge graphs. It moves beyond traditional RAG by compiling text into a **Knowledge Intermediate Representation (KIR)** that captures concepts, causal relationships, and design patterns.

## 📋 Prerequisites

### 🛠️ Hardware Requirements
- **GPU**: NVIDIA RTX 3060 12GB (Recommended Baseline) or equivalent.
- **RAM**: 16GB Minimum.
- **Storage**: ~10GB for local LLM and embedding models.

### 💻 Software Requirements
- **OS**: Ubuntu 24.04+ (Tested)
- **Runtime**: [Ollama](https://ollama.ai/) must be running locally.
- **Python**: v3.10 or higher.

---

## ⚙️ Installation

Execute the following commands to prepare your Ubuntu environment and local runtime:

```bash
# 1. Update system and install Python tools
sudo apt update
sudo apt install python3-venv python3-pip curl -y

# 2. Setup virtual environment
python3 -m venv .venv
source .venv/bin/activate
pip install --upgrade pip
pip install -r requirements.txt

# 3. Install Ollama (Local LLM Runtime)
curl -fsSL [https://ollama.com/install.sh](https://ollama.com/install.sh) | sh
```

---

## 📂 Data Preparation (Unified Structure)

The compiler now supports a **Unified Folder Structure**. For optimal results, place your files in a single directory using the following naming conventions:

1.  **`glossary.md`**: Fixed filename. Used for "Phase 1" ingestion to establish anchor nodes in the graph.
2.  **`questions.md`**: Fixed filename. Contains the batch queries for the Reasoning Engine.
3.  **Dataset Files**: All other `.md` or `.pdf` files (e.g., `fpga.md`, `specs.pdf`) will be processed as the primary dataset during "Phase 2".

---

## 🚀 Execution Pipeline

### 1. Compile Knowledge
Run the main orchestrator to ingest your data. This command uses the **Expert Stack** (`qwen2.5-coder:7b` + `nomic-embed-text`) which is optimized for 12GB VRAM logic and structural integrity.

```bash
# python main.py --path ./dataset1 --model phi4:14b --embedding mxbai-embed-large --threshold 0.70 --workers 1 --db ./data --ctx 6144 --rebuild

python main.py --path ./dataset1 --model phi4:14b --reasoner deepseek-r1:14b --embedding mxbai-embed-large --threshold 0.70 --workers 1 --db ./data --ctx 6144 --rebuild

streamlit run web_ui.py
```

**Key Flags Explained:**
- `--threshold 0.70`: Calibrates the semantic resolver to identify equivalent concepts.
- `--rebuild`: Wipes the existing SQLite and Qdrant databases for a fresh ingestion.
- `--workers 1`: Ensures deterministic extraction on single-GPU setups.

### 2. Visualize & Analyze
After ingestion, the system automatically prints **Knowledge Integration Stats**, including isolated vs. connected node counts. To explore the graph visually:

```bash
# Generate and open the interactive HTML map
python viewer.py --db ./data

# Export graph to JSON for debugging or sharing
python export.py --db ./data
```

---

## 🔍 Reasoning Engine Instructions

Once the graph is compiled, you can engage in **Interactive Reasoning Mode**:
- The engine performs **Multi-Hop Graph Traversal** to answer complex queries.
- It utilizes **BFS-based pathfinding** to provide a logical "trace" of its reasoning.
- Every answer is grounded strictly in the Knowledge Graph to prevent hallucinations.