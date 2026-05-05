"""
Ingestion queue orchestration: file hashing, chunk dispatch, and worker pooling.

Handles atomic YAML-frontmatter Markdown files (direct IRBatch, no LLM),
pre-extracted JSON datasets (bypasses LLM), and prose Markdown/PDF documents
(chunked via SemanticChunker + LLM extraction).  Tracks file hashes in SQLite
so unchanged files are skipped on incremental runs.

File routing uses a Protocol-based dispatch (v7.2):

    LOADERS = [AtomicMarkdownLoader, JSONBatchLoader, ProseMarkdownLoader, PDFLoader]

    route(path) iterates LOADERS in order and returns the IRBatch from the
    first loader whose can_handle() returns True.  AtomicMarkdownLoader is
    listed first so .md files with YAML frontmatter are captured before the
    prose loader.  Loaders that need chunked LLM processing (prose/PDF) return
    None from load(); the dispatcher falls back to the chunked path for those.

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
from typing import List, Optional, Protocol, runtime_checkable

from tqdm import tqdm

from ir.schema import IRBatch
from pipeline.compile import KnowledgeCompiler
from graph.sqlite_store import SQLiteGraphStore
from ingestion.atomic_md_loader import AtomicMarkdownLoader
from ingestion.chunker import SemanticChunker
from ingestion.pdf_loader import PDFLoader
from ingestion.md_loader import MarkdownLoader

logger = logging.getLogger("cli.ingestion")


# ── FileLoader Protocol ───────────────────────────────────────────────────────

@runtime_checkable
class FileLoader(Protocol):
    """Minimal interface for all file-type loaders."""

    def can_handle(self, path: Path) -> bool:
        """Returns True if this loader knows how to process the given path."""
        ...

    def load(self, path: Path) -> Optional[IRBatch]:
        """Loads the file and returns an IRBatch, or None for the chunked path."""
        ...


class UnsupportedFileTypeError(Exception):
    def __init__(self, path: Path) -> None:
        super().__init__(f"No loader found for: {path}")
        self.path = path


class _JSONBatchLoader:
    """Loader for pre-extracted JSON KIR batches (bypasses LLM)."""

    def can_handle(self, path: Path) -> bool:
        return path.suffix.lower() == ".json"

    def load(self, path: Path) -> Optional[IRBatch]:
        try:
            with path.open("r", encoding="utf-8") as fh:
                data = json.load(fh)
            return IRBatch(**data)
        except Exception as exc:
            logger.error("Failed to load JSON batch '%s': %s", path.name, exc)
            return None


class _ProseMarkdownLoader:
    """Loader for prose .md files without YAML frontmatter (chunked LLM path)."""

    def can_handle(self, path: Path) -> bool:
        if path.suffix.lower() != ".md":
            return False
        try:
            with path.open("r", encoding="utf-8") as fh:
                return fh.read(3) != "---"
        except OSError:
            return False

    def load(self, path: Path) -> Optional[IRBatch]:
        # Signal to the dispatcher: use the chunked LLM extraction path.
        return None


class _PDFFileLoader:
    """Loader for PDF documents (chunked LLM path)."""

    def can_handle(self, path: Path) -> bool:
        return path.suffix.lower() == ".pdf"

    def load(self, path: Path) -> Optional[IRBatch]:
        return None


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


# ── Protocol-based loader dispatch (v7.2) ────────────────────────────────────

def _make_loader_registry(dataset_path: Optional[Path] = None) -> List[FileLoader]:
    """Returns the ordered loader list.  AtomicMarkdownLoader is first so .md
    files with YAML frontmatter are captured before the prose loader."""
    atomic = AtomicMarkdownLoader(dataset_path=dataset_path)
    return [
        atomic,
        _JSONBatchLoader(),
        _ProseMarkdownLoader(),
        _PDFFileLoader(),
    ]


def route(path: Path, loaders: List[FileLoader]) -> Optional[IRBatch]:
    """Returns the IRBatch from the first matching loader, or None for chunked path.

    Raises UnsupportedFileTypeError if no loader claims the file.
    """
    for loader in loaders:
        if loader.can_handle(path):
            return loader.load(path)
    raise UnsupportedFileTypeError(path)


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
    dataset_path: Optional[Path] = None,
) -> None:
    """Builds and dispatches an ingestion task queue for the given file list.

    Three task types (v7.2 Protocol dispatch):
    - Atomic MD: YAML-frontmatter .md files — IRBatch built without LLM.
    - JSON: pre-extracted KIR batches injected directly (no LLM call).
    - Text (prose MD/PDF): split into semantic chunks and extracted via LLM.

    Unchanged files (matched by MD5 hash stored in SQLite) are always skipped.
    Callers that need a full reprocess should delete the database first (--rebuild).
    """
    loaders = _make_loader_registry(dataset_path)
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

        p = Path(doc_path)
        try:
            ir_batch = route(p, loaders)
        except UnsupportedFileTypeError:
            logger.debug("No loader for '%s' — skipping", p.name)
            continue

        if ir_batch is not None:
            # Direct-injection path (atomic MD or JSON) — single task per file.
            source_type = (
                ir_batch.metadata.get("source_type", "secondary")
                if ir_batch.metadata else "secondary"
            )
            all_tasks.append({
                "is_direct": True,
                "batch": ir_batch,
                "source_type": source_type,
                "doc_name": p.name,
                "doc_path": doc_path,
                "doc_hash": current_hash,
            })
        else:
            # Chunked LLM path (prose MD or PDF).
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
                if task.get("is_direct"):
                    fut = pool.submit(
                        compiler.compile_atomic_batch,
                        task["batch"],
                        source,
                        task.get("source_type", "secondary"),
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
