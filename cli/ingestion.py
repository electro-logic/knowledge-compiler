"""
Ingestion queue orchestration: file hashing, chunk dispatch, and worker pooling.

Handles both raw text documents (chunked via SemanticChunker) and pre-extracted
JSON datasets (bypasses LLM, injected directly into the graph).  Tracks file
hashes in SQLite so unchanged files are skipped on incremental runs.

# TODO(v6.8): Replace ThreadPoolExecutor with asyncio + httpx so Ollama API
# calls are truly non-blocking. Current threading still holds the GIL during
# JSON parsing and SQLite writes, limiting multi-worker throughput.
"""
import hashlib
import json
import logging
import os
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from typing import List

from tqdm import tqdm

from pipeline.compile import KnowledgeCompiler
from graph.sqlite_store import SQLiteGraphStore
from ingestion.chunker import SemanticChunker
from ingestion.pdf_loader import PDFLoader
from ingestion.md_loader import MarkdownLoader

logger = logging.getLogger("cli.ingestion")


def _is_meta_path(path: Path) -> bool:
    """Skip _meta/, _archive/, _drafts/, any underscore-prefixed dir."""
    return any(part.startswith('_') for part in path.parts)


def calculate_file_hash(file_path: str) -> str:
    """Returns the MD5 hex digest of a file for incremental-build tracking."""
    if _is_meta_path(Path(file_path)):
        raise ValueError(f"Refusing to hash meta path: {file_path}")
    hash_md5 = hashlib.md5()
    with open(file_path, "rb") as fh:
        for chunk in iter(lambda: fh.read(4096), b""):
            hash_md5.update(chunk)
    return hash_md5.hexdigest()


def process_ingestion_queue(
    paths: List[str],
    loader_pdf: PDFLoader,
    loader_md: MarkdownLoader,
    chunker: SemanticChunker,
    compiler: KnowledgeCompiler,
    graph_store: SQLiteGraphStore,
    workers: int,
    source: str = "dataset",
    lexicon: str = "",
    dataset_name: str = "unknown",
) -> None:
    """Builds and dispatches an ingestion task queue for the given file list.

    Two task types:
    - JSON: pre-extracted KIR batches injected directly (no LLM call).
    - Text (MD/PDF): split into semantic chunks and extracted via LLM.

    Unchanged files (matched by MD5 hash stored in SQLite) are always skipped.
    Callers that need a full reprocess should delete the database first (--rebuild).

    Note: the old is_densify parameter that bypassed the hash check has been
    removed. It caused every file to re-queue when --densify was passed alone.
    """
    all_tasks: List[dict] = []

    for doc_path in paths:
        if _is_meta_path(Path(doc_path)):
            logger.debug(f"Skipping meta path: {doc_path}")
            continue
        try:
            current_hash = calculate_file_hash(doc_path)
        except OSError as e:
            logger.error(f"Cannot hash '{Path(doc_path).name}': {e}")
            continue

        # Always skip files whose content hasn't changed since last run.
        # --rebuild clears the DB so no hashes exist and all files are processed.
        if graph_store.get_file_hash(doc_path) == current_hash:
            continue

        if doc_path.lower().endswith(".json"):
            all_tasks.extend(
                _build_json_tasks(doc_path, current_hash)
            )
        else:
            all_tasks.extend(
                _build_text_tasks(doc_path, current_hash, loader_pdf, loader_md, chunker)
            )

    if not all_tasks:
        print(f"[INFO] Phase {source.upper()}: No changes detected.")
        return

    compiler.dataset_name = dataset_name
    compiler.reset_stats()
    processed_files: set = set()

    desc = f"  [COMPILE] {source.upper()}"
    with tqdm(total=len(all_tasks), desc=desc, unit="task", leave=True) as pbar:
        with ThreadPoolExecutor(max_workers=workers) as pool:
            futures = {}
            for task in all_tasks:
                if task.get("is_json"):
                    fut = pool.submit(
                        compiler.compile_pre_extracted_batch,
                        task["data"],
                        "cloud_dataset",
                    )
                else:
                    fut = pool.submit(
                        compiler.compile_chunk,
                        task["text"],
                        source,
                        lexicon,
                    )
                futures[fut] = task

            for future in as_completed(futures):
                task_meta = futures[future]
                try:
                    batch = future.result()
                    pbar.update(1)
                    _update_progress(pbar, batch, task_meta["doc_name"])
                    processed_files.add((task_meta["doc_path"], task_meta["doc_hash"]))
                except Exception as e:
                    pbar.update(1)
                    tqdm.write(f"  [ERROR] Task failed for {task_meta['doc_name']}: {e}")

    for path, f_hash in processed_files:
        graph_store.update_file_record(path, f_hash)

    stats = compiler.stats
    drop_rate = (
        stats["edges_dropped"] / stats["edges_processed"] * 100
        if stats["edges_processed"] > 0
        else 0
    )
    print(f"  [ONTOLOGY] Cleaned {stats['edges_dropped']} relations ({drop_rate:.1f}% drop rate).")


# ── Private helpers ───────────────────────────────────────────────────────────

def _build_json_tasks(doc_path: str, current_hash: str) -> List[dict]:
    """Loads a pre-extracted JSON file and returns a single injection task."""
    try:
        with open(doc_path, "r", encoding="utf-8") as fh:
            data = json.load(fh)
        return [{
            "is_json": True,
            "data": data,
            "doc_name": Path(doc_path).name,
            "doc_path": doc_path,
            "doc_hash": current_hash,
        }]
    except Exception as e:
        logger.error(f"Failed to load JSON '{Path(doc_path).name}': {e}")
        return []


def _build_text_tasks(
    doc_path: str,
    current_hash: str,
    loader_pdf: PDFLoader,
    loader_md: MarkdownLoader,
    chunker: SemanticChunker,
) -> List[dict]:
    """Loads and chunks a text document; returns one task dict per chunk."""
    try:
        pages = (
            loader_pdf.load(doc_path)
            if doc_path.lower().endswith(".pdf")
            else loader_md.load(doc_path)
        )
        chunks = chunker.chunk_pages(pages)
    except Exception as e:
        logger.error(f"Failed to load/chunk '{Path(doc_path).name}': {e}")
        return []

    tasks = []
    for chunk in chunks:
        tasks.append({
            "is_json": False,
            "text": chunk["text"],
            "doc_name": Path(doc_path).name,
            "doc_path": doc_path,
            "doc_hash": current_hash,
        })
    return tasks


def _update_progress(pbar: tqdm, batch: object, doc_name: str) -> None:
    """Updates the tqdm postfix with context-window saturation."""
    usage = 0.0
    if hasattr(batch, "metadata") and isinstance(batch.metadata, dict):
        usage = batch.metadata.get("usage_pct", 0.0)
    color = "\033[93m" if usage > 90 else ""
    pbar.set_postfix_str(f"Ctx: {color}{usage:.0f}%\033[0m")
    if usage > 95:
        tqdm.write(
            f"\n  [WARNING] Context Critical ({usage:.1f}%) in {doc_name}. "
            "Data loss likely — increase --ctx."
        )
