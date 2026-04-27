# 🧠 Knowledge Compiler: Getting Started Guide

## 📋 Prerequisites
- **Hardware**: NVIDIA RTX 3060 12GB (or Mac M-Series equivalent). 16GB RAM Minimum.
- **Software**: Ubuntu 24.04+ (Tested) or macOS. Python 3.10+.
- **Runtime**: Ollama running locally.

---

## ⚙️ Installation
```bash
# 1. Setup virtual environment
python3 -m venv .venv
source .venv/bin/activate
pip install --upgrade pip
pip install -r requirements.txt

# 2. Install Ollama and pull required models
curl -fsSL [https://ollama.com/install.sh](https://ollama.com/install.sh) | sh
ollama pull phi4:14b
ollama pull deepseek-r1:14b
ollama pull mxbai-embed-large
```

---

## 🚀 Execution Pipeline

### 1. Compile the Knowledge Graph (Pass 1)
Run the main orchestrator to ingest your data. This performs the initial extraction and builds the graph topology.
```bash
python main.py --path ./dataset1 --model phi4:14b --reasoner deepseek-r1:14b --embedding mxbai-embed-large --threshold 0.70 --workers 1 --db ./data --ctx 6144 --rebuild
```

### 2. Densify and Calculate Consensus (Pass 2)
Run the densification pass to calculate neural weights, resolve contradictions, and increment citation counts across the graph.
```bash
python main.py --path ./dataset1 --densify
```

### 3. Launch the Enterprise Dashboard
Explore the Probabilistic Graph visually and interact with the Reasoning Engine.
```bash
streamlit run web_ui.py
```
*Note: High-consensus paths (heavily cited edges) will render as thicker lines in the visualizer.*