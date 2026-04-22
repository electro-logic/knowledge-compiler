# Contributing to Knowledge Compiler

Thank you for your interest in improving the Knowledge Compiler! This document outlines the guidelines and workflows for contributing code, documentation, datasets, and evaluation benchmarks.

## 🌟 Project Philosophy

The Knowledge Compiler is:
- **Local‑first**: All dependencies should run on consumer hardware (e.g., RTX 3060 12GB).
- **Modular**: Components (loaders, extractors, stores, reasoners) are pluggable.
- **Research‑aligned**: Changes should reference academic literature where applicable.
- **Strictly non‑commercial**: This project is for research and educational use only.

## 🛠️ Development Environment

### Prerequisites
- Python 3.10+
- Ollama installed and running locally
- Git

### Setup
```bash
git clone https://github.com/your-org/knowledge-compiler.git
cd knowledge-compiler
python -m venv .venv
source .venv/bin/activate  # or .venv\Scripts\activate on Windows
pip install -r requirements.txt
```

### Running Tests (If Available)
```bash
pytest tests/
```

## 📂 Project Structure Overview

| Directory | Purpose |
|-----------|---------|
| `ingestion/` | Document loaders and chunkers |
| `extraction/` | LLM prompts and IR extraction logic |
| `ir/` | Pydantic schemas for Knowledge IR |
| `graph/` | SQLite graph store, resolver, canonicalizer |
| `vector/` | Qdrant vector store and embedding clients |
| `pipeline/` | Orchestration (compiler, self‑healing) |
| `reasoner.py` | Multi‑hop reasoning and answer synthesis |
| `viewer.py` | PyVis graph visualization |
| `export.py` | JSON export utility |

## 🧩 How to Contribute

### 1. Reporting Bugs
Open an issue with:
- A clear description of the problem.
- Steps to reproduce.
- The command you ran (e.g., `python main.py --path ...`).
- Any relevant error logs.

### 2. Suggesting Enhancements
We welcome ideas for:
- New document loaders (e.g., `.docx`, web crawlers).
- Additional relation types (`increases`, `prevents`, etc.).
- Alternative embedding models or vector stores.
- Evaluation metrics and benchmarks.

Please reference related research papers if applicable.

### 3. Submitting Code Changes

#### Branching Strategy
- `main` is the stable branch.
- Create feature branches from `main`: `feature/add-docx-loader`, `fix/resolver-threshold`.

#### Commit Message Style
Use clear, imperative messages:
```
Add MarkdownLoader for .md files
Fix vector sync in Canonicalizer.merge_nodes()
Bump semantic threshold default to 0.75
```

#### Pull Request Checklist
- [ ] Code follows existing style (4 spaces, type hints, docstrings).
- [ ] New dependencies are lightweight and justified.
- [ ] Changes are tested on a small dataset (`fpga.md` works well).
- [ ] Documentation is updated (docstrings, `README.md`, or relevant `.md` files).
- [ ] PR description explains **what** and **why**.

### 4. Adding a New Document Loader

1. Create a new class in `ingestion/` (e.g., `docx_loader.py`).
2. Implement a `load(self, path: str) -> List[Dict[str, Any]]` method that returns `[{"page": int, "text": str}, ...]`.
3. Update `main.py` to detect the new file extension and use the loader.
4. Add a brief note to `README.md` under "Ingestion Layer."

### 5. Adding a New Relation Type

1. Add the new verb to `RelationType` in `ir/schema.py`.
2. Update `valid_relations` in `extraction/extractor.py::_normalize_ir()`.
3. Add a mapping if needed (e.g., `"boosts" → "increases"`).
4. Update `IRPrompts.extract_ir_chunk()` to include the new type in the allowed list and few‑shot examples.
5. Update the causal gatekeeper in `pipeline/compile.py::_is_logical_relation()` to enforce directionality if applicable.

### 6. Adding a New Storage Backend

**Graph Store:**
- Implement a class with methods: `add_concept`, `add_relation`, `get_concept_context`, `find_paths`, `stats`.
- Place it in `graph/` and follow the `SQLiteGraphStore` interface.

**Vector Store:**
- Implement a class with methods: `add_concept`, `search`, `semantic_expand`.
- Place it in `vector/` and follow the `QdrantVectorStore` interface.

### 7. Improving Extraction Prompts

The core prompt is in `extraction/prompt_templates.py`. When modifying:
- Keep the output **strict JSON**.
- Provide clear few‑shot examples.
- Test with `fpga.md` to ensure validation success rate remains high.

## 🧪 Evaluation & Benchmarking

We encourage contributions that measure system performance. A good starting point:
- Create a `gold_answers.json` file mapping questions to expected concepts/relations.
- Implement an `Evaluator` class that computes precision/recall of retrieved nodes.
- Add a `--eval` flag to `main.py`.

## 📚 Documentation

- Update docstrings for any new public methods.
- If you add a major feature, update `README.md` and `docs/` as appropriate.
- Keep the `bibliography.md` updated with relevant citations.

## 🤝 Code of Conduct

- Be respectful and constructive.
- This is a research‑focused project; prioritize evidence and clarity over opinion.
- Assume good faith in all interactions.

## ❓ Questions?

Open a discussion issue or reach out to the maintainers. We're happy to help you get started.

Thank you for helping build a better knowledge compiler!
```

This file provides clear entry points for different types of contributions while reinforcing the project's research-oriented, local-first identity. Let me know if you'd like to add specific sections like a code style guide or a more detailed testing protocol.