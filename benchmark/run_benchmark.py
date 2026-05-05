"""
Benchmark wrapper for Knowledge Compiler Phase 0.

Runs every non-comment question in a questions file through the full reasoning
pipeline, captures per-question trace metadata, and writes:
  - A timestamped Markdown results file in the output directory.
  - A one-line summary appended to history.csv in the same output directory.

Usage:
    python benchmark/run_benchmark.py \
        --dataset ./dataset_mini \
        --questions ./dataset_mini/_meta/questions.md \
        --output-dir ./benchmark/results/
"""
import argparse
import csv
import json
import logging
import os
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional

# Make repo root importable regardless of CWD.
_REPO_ROOT = Path(__file__).resolve().parent.parent
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from llm_client import get_llm
from extraction.prompt_templates import IRPrompts
from extraction.extractor import KnowledgeExtractor
from pipeline.compile import KnowledgeCompiler
from reasoner import ReasoningEngine
from graph.sqlite_store import SQLiteGraphStore
from vector.qdrant_store import QdrantVectorStore
from vector.embeddings import OllamaEmbeddingModel
from glossary_loader import GlossaryLoader

logging.basicConfig(level=logging.WARNING, format="%(levelname)s %(name)s: %(message)s")
logger = logging.getLogger("benchmark")


# ── Helpers ───────────────────────────────────────────────────────────────────

def _load_questions(questions_file: Path) -> List[str]:
    """Returns non-blank, non-comment lines from the questions file."""
    with questions_file.open("r", encoding="utf-8") as fh:
        return [
            line.strip()
            for line in fh
            if line.strip() and not line.startswith("#")
        ]


def _build_reasoner(dataset_path: Path) -> tuple:
    """Constructs a ReasoningEngine wired to the dataset's existing databases.

    Returns (reasoner, lexicon_string).  No rebuild is performed — this wrapper
    reads the graph that was built by main.py beforehand.
    """
    db_dir = _REPO_ROOT / "data"
    sqlite_path = str(db_dir / "knowledge_compiler.db")
    qdrant_path = str(db_dir / "qdrant_data")
    llm_log_path = str(db_dir / "llm_logs")

    prompt_manager = IRPrompts(config_path=str(_REPO_ROOT / "domain_prompts.json"))
    embedding_model = OllamaEmbeddingModel(model_name="mxbai-embed-large")
    graph_store = SQLiteGraphStore(db_path=sqlite_path)
    vector_store = QdrantVectorStore(
        embedding_model=embedding_model, storage_path=qdrant_path
    )

    extraction_llm = get_llm(
        provider="ollama", model="phi4:14b", context_window=6144,
        log_dir=llm_log_path, cache_name="extraction",
    )
    analysis_llm = get_llm(
        provider="ollama", model="phi4:14b", context_window=512,
        log_dir=llm_log_path, cache_name="intent",
    )
    extractor = KnowledgeExtractor(
        llm_client=extraction_llm, prompt_manager=prompt_manager, context_limit=6144
    )
    compiler = KnowledgeCompiler(
        extractor=extractor, graph_store=graph_store, vector_store=vector_store
    )
    reasoning_llm = get_llm(
        provider="ollama",
        model="deepseek-r1:14b",
        context_window=6144,
        log_dir=llm_log_path,
        cache_name="synthesis",
    )
    reasoner = ReasoningEngine(
        llm_client=reasoning_llm,
        analysis_llm_client=analysis_llm,
        compiler=compiler,
        prompt_manager=prompt_manager,
        schema_path=str(_REPO_ROOT / "domain_schema.json"),
    )

    # Load lexicon if present.
    lexicon_string = ""
    glossary_path = dataset_path / "glossary.md"
    if glossary_path.exists():
        loader = GlossaryLoader(str(glossary_path))
        lexicon_string = loader.load_lexicon(strip_comments=True, terms_only=False)

    return reasoner, lexicon_string


def _make_trace_collector() -> tuple:
    """Returns (callback, storage_dict).  The callback populates storage_dict in-place."""
    storage: Dict[str, Any] = {}

    def callback(data: Dict[str, Any]) -> None:
        storage.update(data)

    return callback, storage


# ── Core runner ───────────────────────────────────────────────────────────────

def run_benchmark(
    dataset_path: Path,
    questions_file: Path,
    output_dir: Path,
) -> None:
    output_dir.mkdir(parents=True, exist_ok=True)

    questions = _load_questions(questions_file)
    if not questions:
        print(f"[ERROR] No questions found in {questions_file}")
        return

    print(f"[BENCHMARK] {len(questions)} questions from {questions_file.name}")
    print(f"[BENCHMARK] Dataset: {dataset_path}")

    reasoner, lexicon = _build_reasoner(dataset_path)

    results: List[Dict[str, Any]] = []
    succeeded = 0
    failed = 0
    run_start = time.perf_counter()

    for idx, question in enumerate(questions, start=1):
        print(f"  [{idx:02d}/{len(questions):02d}] {question[:70]}{'...' if len(question) > 70 else ''}")
        trace_cb, trace_data = _make_trace_collector()
        q_start = time.perf_counter()
        try:
            result = reasoner.ask(question, lexicon=lexicon, trace_callback=trace_cb)
            elapsed = time.perf_counter() - q_start
            results.append({
                "question_number": idx,
                "question_text": question,
                "answer": result.get("answer", ""),
                "response_time": elapsed,
                "intent": trace_data.get("intent", ""),
                "entry_nodes": trace_data.get("entry_node_ids", []),
                "traversed_node_ids": trace_data.get("traversed_node_ids", []),
                "traversed_edge_ids": trace_data.get("traversed_edge_ids", []),
                "error": None,
            })
            succeeded += 1
            print(f"         -> OK ({elapsed:.1f}s, intent={trace_data.get('intent','?')}, nodes={len(trace_data.get('traversed_node_ids',[]))})")
        except Exception as exc:
            elapsed = time.perf_counter() - q_start
            results.append({
                "question_number": idx,
                "question_text": question,
                "answer": None,
                "response_time": elapsed,
                "intent": "",
                "entry_nodes": [],
                "traversed_node_ids": [],
                "traversed_edge_ids": [],
                "error": str(exc),
            })
            failed += 1
            print(f"         -> FAILED ({elapsed:.1f}s): {exc}")

    total_time = time.perf_counter() - run_start

    _write_results_md(results, dataset_path, questions_file, output_dir, succeeded, failed, total_time)
    _append_history_csv(output_dir, dataset_path.name, total_time, len(questions), succeeded, failed)

    print(f"\n[BENCHMARK] Complete: {succeeded} succeeded, {failed} failed, {total_time:.1f}s total")


# ── Output writers ────────────────────────────────────────────────────────────

def _write_results_md(
    results: List[Dict[str, Any]],
    dataset_path: Path,
    questions_file: Path,
    output_dir: Path,
    succeeded: int,
    failed: int,
    total_time: float,
) -> None:
    ts = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    filename = f"{ts}_{dataset_path.name}.md"
    out_path = output_dir / filename

    lines: List[str] = []
    lines.append(f"# Benchmark Results — {dataset_path.name}")
    lines.append(f"\n**Timestamp:** {ts}  ")
    lines.append(f"**Questions file:** {questions_file}  ")
    lines.append(f"**Dataset:** {dataset_path}  ")
    lines.append(f"**Summary:** {succeeded} succeeded / {failed} failed / {len(results)} total  ")
    lines.append(f"**Total time:** {total_time:.2f}s  ")
    avg = total_time / len(results) if results else 0.0
    lines.append(f"**Avg time/question:** {avg:.2f}s  \n")
    lines.append("---\n")

    for r in results:
        lines.append(f"## Q{r['question_number']}: {r['question_text']}\n")
        lines.append(f"**Response time:** {r['response_time']:.2f}s  ")
        lines.append(f"**Intent:** {r['intent']}  ")
        lines.append(f"**Entry nodes:** {', '.join(r['entry_nodes']) if r['entry_nodes'] else '(none)'}  ")
        lines.append(f"**Traversed nodes ({len(r['traversed_node_ids'])}):** {', '.join(r['traversed_node_ids'][:10])}{'...' if len(r['traversed_node_ids']) > 10 else ''}  ")
        lines.append(f"**Traversed edges ({len(r['traversed_edge_ids'])}):** {', '.join(r['traversed_edge_ids'][:10])}{'...' if len(r['traversed_edge_ids']) > 10 else ''}  \n")

        if r["error"]:
            lines.append(f"**ERROR:** {r['error']}\n")
        else:
            lines.append("**Answer:**\n")
            lines.append(r["answer"])
            lines.append("\n")

        lines.append("---\n")

    out_path.write_text("\n".join(lines), encoding="utf-8")
    print(f"[BENCHMARK] Results written to {out_path}")


def _append_history_csv(
    output_dir: Path,
    dataset_name: str,
    total_time: float,
    question_count: int,
    succeeded: int,
    failed: int,
) -> None:
    csv_path = output_dir / "history.csv"
    write_header = not csv_path.exists()
    ts = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    avg_time = total_time / question_count if question_count > 0 else 0.0

    with csv_path.open("a", newline="", encoding="utf-8") as fh:
        writer = csv.writer(fh)
        if write_header:
            writer.writerow(
                ["timestamp", "dataset_name", "total_time", "question_count",
                 "avg_time_per_question", "succeeded", "failed"]
            )
        writer.writerow([ts, dataset_name, f"{total_time:.2f}", question_count,
                         f"{avg_time:.2f}", succeeded, failed])
    print(f"[BENCHMARK] History appended to {csv_path}")


# ── CLI ───────────────────────────────────────────────────────────────────────

def main() -> None:
    parser = argparse.ArgumentParser(description="Knowledge Compiler Benchmark Runner")
    parser.add_argument("--dataset", type=Path, required=True, help="Path to dataset directory")
    parser.add_argument("--questions", type=Path, required=True, help="Path to questions file")
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=Path("./benchmark/results/"),
        help="Directory for result files (default: ./benchmark/results/)",
    )
    args = parser.parse_args()

    run_benchmark(
        dataset_path=args.dataset.resolve(),
        questions_file=args.questions.resolve(),
        output_dir=args.output_dir.resolve(),
    )


if __name__ == "__main__":
    main()
