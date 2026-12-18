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
import re
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple

# Make repo root importable regardless of CWD.
_REPO_ROOT = Path(__file__).resolve().parent.parent
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from llm_client import get_llm, DEFAULT_EXTRACTION_MODEL, DEFAULT_REASONER_MODEL, DEFAULT_EMBEDDING_MODEL
from extraction.prompt_templates import IRPrompts
from extraction.extractor import KnowledgeExtractor
from pipeline.compile import KnowledgeCompiler
from reasoner import ReasoningEngine
from graph.sqlite_store import SQLiteGraphStore
from vector.qdrant_store import QdrantVectorStore
from vector.embeddings import get_embedding_model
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


def _load_test_matrix(dataset_path: Path) -> Dict[str, Any]:
    """Loads _meta/test_matrix.json from the dataset directory.

    Returns a dict keyed by normalised question text → matrix entry.
    Returns an empty dict if the file is absent or malformed.
    """
    matrix_path = dataset_path / "_meta" / "test_matrix.json"
    if not matrix_path.exists():
        return {}
    try:
        with matrix_path.open("r", encoding="utf-8") as fh:
            raw = json.load(fh)
        result: Dict[str, Any] = {}
        for entry in raw.get("questions", []):
            key = _normalise_question(entry.get("question", ""))
            result[key] = entry
        return result
    except Exception as exc:
        logger.warning("Could not load test_matrix.json: %s", exc)
        return {}


def _normalise_question(text: str) -> str:
    """Strips punctuation and collapses whitespace for fuzzy question matching."""
    return re.sub(r"\s+", " ", re.sub(r"[^\w\s]", " ", text.lower())).strip()


def _validate_numeric(
    answer_text: str,
    must_compute: Dict[str, Any],
) -> Tuple[bool, Optional[float], str]:
    """Applies the must_compute spec to an answer string.

    Returns (passed, extracted_value, detail_message).
    """
    pattern = must_compute.get("extraction_pattern", "")
    expected = float(must_compute.get("expected_value", 0.0))
    tolerance = float(must_compute.get("tolerance", 0.01))
    unit = must_compute.get("expected_unit", "")

    if not pattern:
        return False, None, "No extraction_pattern defined"

    matches = re.findall(pattern, answer_text, re.IGNORECASE)
    if not matches:
        return False, None, f"No numeric match for pattern '{pattern}'"

    # Take the first match; try each if first fails tolerance check.
    for m in matches:
        try:
            value = float(m)
        except ValueError:
            continue
        if abs(value - expected) <= tolerance:
            return True, value, f"extracted={value} expected={expected} unit={unit} ✓"

    # Report the first extracted value on failure.
    try:
        first_val = float(matches[0])
    except (ValueError, IndexError):
        first_val = None
    return (
        False,
        first_val,
        f"extracted={first_val} expected={expected}±{tolerance} unit={unit} ✗",
    )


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
    embedding_model = get_embedding_model(DEFAULT_EMBEDDING_MODEL)
    graph_store = SQLiteGraphStore(db_path=sqlite_path)
    vector_store = QdrantVectorStore(
        embedding_model=embedding_model, storage_path=qdrant_path
    )

    extraction_llm = get_llm(
        provider="ollama", model=DEFAULT_EXTRACTION_MODEL, context_window=6144,
        log_dir=llm_log_path, cache_name="extraction",
    )
    analysis_llm = get_llm(
        provider="ollama", model=DEFAULT_EXTRACTION_MODEL, context_window=512,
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
        model=DEFAULT_REASONER_MODEL,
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

    test_matrix = _load_test_matrix(dataset_path)
    if test_matrix:
        print(f"[BENCHMARK] Loaded test_matrix.json ({len(test_matrix)} entries with numeric specs)")

    reasoner, lexicon = _build_reasoner(dataset_path)

    results: List[Dict[str, Any]] = []
    succeeded = 0
    failed = 0
    numeric_passed = 0
    numeric_failed = 0
    run_start = time.perf_counter()

    for idx, question in enumerate(questions, start=1):
        print(f"  [{idx:02d}/{len(questions):02d}] {question[:70]}{'...' if len(question) > 70 else ''}")
        trace_cb, trace_data = _make_trace_collector()
        q_start = time.perf_counter()
        try:
            result = reasoner.ask(question, lexicon=lexicon, trace_callback=trace_cb)
            elapsed = time.perf_counter() - q_start
            answer_text = result.get("answer", "")

            # Numeric validation against test_matrix.json must_compute spec.
            numeric_result: Optional[Dict[str, Any]] = None
            matrix_entry = test_matrix.get(_normalise_question(question))
            if matrix_entry and "must_compute" in matrix_entry:
                passed, value, detail = _validate_numeric(answer_text, matrix_entry["must_compute"])
                numeric_result = {"passed": passed, "value": value, "detail": detail}
                if passed:
                    numeric_passed += 1
                else:
                    numeric_failed += 1

            results.append({
                "question_number": idx,
                "question_text": question,
                "answer": answer_text,
                "response_time": elapsed,
                "intent": trace_data.get("intent", ""),
                "entry_nodes": trace_data.get("entry_node_ids", []),
                "traversed_node_ids": trace_data.get("traversed_node_ids", []),
                "traversed_edge_ids": trace_data.get("traversed_edge_ids", []),
                "numeric_validation": numeric_result,
                "error": None,
            })
            succeeded += 1
            numeric_tag = ""
            if numeric_result is not None:
                numeric_tag = f", numeric={'PASS' if numeric_result['passed'] else 'FAIL'}"
            print(f"         -> OK ({elapsed:.1f}s, intent={trace_data.get('intent','?')}, nodes={len(trace_data.get('traversed_node_ids',[]))}{numeric_tag})")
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
                "numeric_validation": None,
                "error": str(exc),
            })
            failed += 1
            print(f"         -> FAILED ({elapsed:.1f}s): {exc}")

    total_time = time.perf_counter() - run_start

    _write_results_md(
        results, dataset_path, questions_file, output_dir,
        succeeded, failed, total_time, numeric_passed, numeric_failed,
    )
    _append_history_csv(output_dir, dataset_path.name, total_time, len(questions), succeeded, failed)

    numeric_summary = ""
    if numeric_passed + numeric_failed > 0:
        numeric_summary = f", numeric {numeric_passed}/{numeric_passed + numeric_failed} passed"
    print(f"\n[BENCHMARK] Complete: {succeeded} succeeded, {failed} failed{numeric_summary}, {total_time:.1f}s total")


# ── Output writers ────────────────────────────────────────────────────────────

def _write_results_md(
    results: List[Dict[str, Any]],
    dataset_path: Path,
    questions_file: Path,
    output_dir: Path,
    succeeded: int,
    failed: int,
    total_time: float,
    numeric_passed: int = 0,
    numeric_failed: int = 0,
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

    numeric_total = numeric_passed + numeric_failed
    if numeric_total > 0:
        lines.append("## Numeric Validation Summary\n")
        lines.append(f"**must_compute checks:** {numeric_passed} passed / {numeric_failed} failed / {numeric_total} total  \n")
        lines.append("| Q# | Question | Result | Detail |")
        lines.append("| :--- | :--- | :--- | :--- |")
        for r in results:
            nv = r.get("numeric_validation")
            if nv is not None:
                status = "✓ PASS" if nv["passed"] else "✗ FAIL"
                lines.append(
                    f"| Q{r['question_number']} | {r['question_text'][:60]} | {status} | {nv['detail']} |"
                )
        lines.append("\n---\n")
    else:
        lines.append("---\n")

    for r in results:
        lines.append(f"## Q{r['question_number']}: {r['question_text']}\n")
        lines.append(f"**Response time:** {r['response_time']:.2f}s  ")
        lines.append(f"**Intent:** {r['intent']}  ")
        lines.append(f"**Entry nodes:** {', '.join(r['entry_nodes']) if r['entry_nodes'] else '(none)'}  ")
        lines.append(f"**Traversed nodes ({len(r['traversed_node_ids'])}):** {', '.join(r['traversed_node_ids'][:10])}{'...' if len(r['traversed_node_ids']) > 10 else ''}  ")
        lines.append(f"**Traversed edges ({len(r['traversed_edge_ids'])}):** {', '.join(r['traversed_edge_ids'][:10])}{'...' if len(r['traversed_edge_ids']) > 10 else ''}  \n")

        nv = r.get("numeric_validation")
        if nv is not None:
            status = "PASS" if nv["passed"] else "FAIL"
            lines.append(f"**Numeric validation:** {status} — {nv['detail']}  \n")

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
