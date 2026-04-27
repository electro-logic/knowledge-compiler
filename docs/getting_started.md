# 🧠 Knowledge Compiler: Getting Started Guide (v4.6)

## 📋 Prerequisites
- **Hardware**: NVIDIA RTX 3060 12GB (Baseline) or Mac M-Series (16GB RAM Unified Minimum).
- **Software**: Python 3.10+. IBM Docling requires `libmagic` and `Tesseract` for layout-aware OCR.
- **Runtime**: [Ollama](https://ollama.com/) must be running locally to serve the extraction, reasoning, and embedding models.

---

## ⚙️ Installation
```bash
# 1. Setup virtual environment
python3 -m venv .venv
source .venv/bin/activate
pip install --upgrade pip
pip install -r requirements.txt

# 2. Pull Required Models
ollama pull phi4:14b            # Recommended for Extraction
ollama pull deepseek-r1:14b     # Recommended for Reasoning
ollama pull nomic-embed-text    # Recommended for Semantic Chunking
```

---

## 🚀 Execution Pipeline

### 1. The Initial Compilation (Pass 1)
Point the compiler at your document folder. This phase builds the initial graph topology and persists the high-dimensional vectors.
```bash
python main.py --path ./dataset --model phi4:14b --reasoner deepseek-r1:14b --ctx 8192 --rebuild
```
* **Persistent Storage**: Databases are saved to `./data/knowledge_compiler.db` and `./data/qdrant_data`.
* **Asset Extraction**: Any schematics or diagrams found in PDFs are automatically saved to `./data/assets`.

### 2. Multi-Hop Densification (Pass 2)
Run a secondary pass to discover hidden causal links and calculate mathematical consensus across independent documents.
```bash
python main.py --path ./dataset --densify
```

---

## 📊 Monitoring the Ingestion
The Version 4.6 CLI includes a real-time **Telemetry Dashboard** inside the progress bar:

`[COMPILE] DATASET: 45%|████▍ | 22/49 [01:12<00:54, 2.0s/chunk, Ctx: 82%]`

* **Ctx: X%**: This shows the current saturation of the LLM's context window.
* **The Danger Zone (>95%)**: If the percentage turns yellow or you receive a "Context Critical" warning, the text chunk is too dense for the current `--ctx` setting. You should increase the context window or reduce the chunk character limit.

---

## ⚓ Understanding Consensus
After ingestion, the CLI will display your **Top Consensus Anchors**. These are the "Strongest Truths" in your graph—relationships that have been verified multiple times across your dataset.

* **Weight (Wt)**: Represents the mathematical strength of the relationship.
* **Citations (Cites)**: Shows how many independent document chunks support this logic.