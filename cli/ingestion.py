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

Incremental compilation (v7.2.5):

    When a CompilationCache is provided, process_ingestion_queue runs in two
    phases:
      Compile phase — for each file, check the manifest; recompile only stale
                      or missing artifacts and write them to .kir.json.
      Link phase    — load all artifacts for the given paths and commit them to
                      SQLite + Qdrant.

    Changing a single source file recompiles only that file's artifact; the
    link phase still replays all artifacts (because the graph was cleared by
    --rebuild).  The full extraction pipeline (LLM calls) is bypassed for
    unchanged files on warm rebuilds, so the link phase completes in seconds.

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
from graph.compilation_cache import CompilationCache, _file_hash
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
    compilation_cache: Optional[CompilationCache] = None,
    force_recompile: bool = False,
) -> None:
    """Builds and dispatches an ingestion task queue for the given file list.

    Three task types (v7.2 Protocol dispatch):
    - Atomic MD: YAML-frontmatter .md files — IRBatch built without LLM.
    - JSON: pre-extracted KIR batches injected directly (no LLM call).
    - Text (prose MD/PDF): split into semantic chunks and extracted via LLM.

    When compilation_cache is provided (v7.2.5):
      Compile phase: for each stale/missing file, extract → write .kir.json.
      Link phase: load all artifacts for paths → commit to SQLite + Qdrant.

    When compilation_cache is None:
      Unchanged files (matched by MD5 hash stored in SQLite) are skipped.
      Callers that need a full reprocess should delete the database first.
    """
    if compilation_cache is not None:
        _process_with_cache(
            paths=paths,
            loader_pdf=loader_pdf,
            loader_md=loader_md,
            chunker=chunker,
            compiler=compiler,
            graph_store=graph_store,
            workers=workers,
            source=source,
            lexicon=lexicon,
            dataset_name=dataset_name,
            dataset_path=dataset_path,
            cache=compilation_cache,
            force_recompile=force_recompile,
        )
        return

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


# ── Compilation-cache path (v7.2.5) ──────────────────────────────────────────

def _compile_single_file(
    path: Path,
    loaders: List,
    compiler: KnowledgeCompiler,
    loader_pdf: PDFLoader,
    loader_md: MarkdownLoader,
    chunker: SemanticChunker,
    lexicon: str = "",
) -> Optional[IRBatch]:
    """Extracts an IRBatch from a source file WITHOUT committing to stores.

    - Atomic/JSON files: routed directly → single IRBatch.
    - Prose/PDF files: chunked → per-chunk LLM extraction → merged IRBatch.

    Returns None if the file cannot be processed.
    """
    try:
        ir_batch = route(path, loaders)
    except UnsupportedFileTypeError:
        logger.debug("No loader for '%s' — skipping", path.name)
        return None

    if ir_batch is not None:
        return ir_batch

    # Prose/PDF: chunk + LLM extraction
    try:
        pages = (
            loader_pdf.load(str(path))
            if path.suffix.lower() == ".pdf"
            else loader_md.load(str(path))
        )
        chunks = chunker.chunk_pages(pages)
    except Exception as exc:
        logger.error("Failed to load/chunk '%s': %s", path.name, exc)
        return None

    batches: List[IRBatch] = []
    for chunk in chunks:
        try:
            batch = compiler.extractor.extract(chunk["text"], lexicon=lexicon)
            batches.append(batch)
        except Exception as exc:
            logger.warning("Extraction failed for chunk of '%s': %s", path.name, exc)

    if not batches:
        return None
    return IRBatch.merge(batches)


def _is_deterministic_path(path: Path, loaders: List) -> bool:
    """Returns True if the file is loaded by AtomicMarkdownLoader (no LLM call)."""
    try:
        ir_batch = route(path, loaders)
        return ir_batch is not None
    except UnsupportedFileTypeError:
        return False


def _process_with_cache(
    paths: List[str],
    loader_pdf: PDFLoader,
    loader_md: MarkdownLoader,
    chunker: SemanticChunker,
    compiler: KnowledgeCompiler,
    graph_store: SQLiteGraphStore,
    workers: int,
    source: str,
    lexicon: str,
    dataset_name: str,
    dataset_path: Optional[Path],
    cache: CompilationCache,
    force_recompile: bool,
) -> None:
    """Two-phase ingestion using .kir.json artifact cache.

    Compile phase: for each stale/missing file, extract → write .kir.json.
    Link phase:    for each path (in order), load artifact → commit to stores.
    """
    loaders = _make_loader_registry(dataset_path)
    live_paths = []
    for doc_path in paths:
        p = Path(doc_path)
        if _is_meta_path(p):
            continue
        live_paths.append(p)

    if not live_paths:
        print(f"[INFO] Phase {source.upper()}: No files to process.")
        return

    # ── Compile phase ─────────────────────────────────────────────────────────
    stale_count = 0
    cached_count = 0
    compile_errors = 0

    desc_compile = f"  [COMPILE] {source.upper()}"
    with tqdm(total=len(live_paths), desc=desc_compile, unit="file", leave=True) as pbar:
        for p in live_paths:
            pbar.set_postfix_str(p.name[:30])
            if not force_recompile:
                cached = cache.get_artifact(p, dataset_name, dataset_path)
                if cached is not None:
                    cached_count += 1
                    pbar.update(1)
                    continue

            # Need to (re)compile this file.
            try:
                file_hash = _file_hash(p)
            except OSError as exc:
                logger.error("Cannot hash '%s': %s", p.name, exc)
                compile_errors += 1
                pbar.update(1)
                continue

            batch = _compile_single_file(p, loaders, compiler, loader_pdf, loader_md, chunker, lexicon)
            if batch is None:
                compile_errors += 1
                pbar.update(1)
                continue

            is_det = _is_deterministic_path(p, _make_loader_registry(dataset_path))
            src_type = (
                batch.metadata.get("source_type", "secondary")
                if batch.metadata else "secondary"
            )
            cache.write_artifact(
                source_path=p,
                dataset_name=dataset_name,
                batch=batch,
                file_hash=file_hash,
                is_deterministic=is_det,
                source_type=src_type,
                ingestion_source=source,
                dataset_path=dataset_path,
            )
            stale_count += 1
            pbar.update(1)

    recompiled_label = f"{stale_count} recompiled" if stale_count else "0 recompiled"
    cached_label = f"{cached_count} from cache"
    if compile_errors:
        recompiled_label += f", {compile_errors} errors"
    tqdm.write(f"  [CACHE] {source.upper()}: {recompiled_label}, {cached_label}")

    # ── Link phase ────────────────────────────────────────────────────────────
    compiler.dataset_name = dataset_name
    compiler.reset_stats()

    desc_link = f"  [LINK]    {source.upper()}"
    with tqdm(total=len(live_paths), desc=desc_link, unit="file", leave=True) as pbar:
        for p in live_paths:
            pbar.set_postfix_str(p.name[:30])
            result = cache.load_artifact_with_meta(p, dataset_name, dataset_path)
            if result is None:
                logger.warning("No artifact available for '%s' — skipping link.", p.name)
                pbar.update(1)
                continue

            batch, meta = result
            compiler.link_artifact(
                batch=batch,
                ingestion_source=meta["ingestion_source"],
                source_type=meta["source_type"],
                is_atomic=meta["is_deterministic"],
            )
            graph_store.update_file_record(str(p), _file_hash(p))
            pbar.update(1)

    stats = compiler.stats
    drop_rate = (
        stats["edges_dropped"] / stats["edges_processed"] * 100
        if stats["edges_processed"] > 0
        else 0
    )
    print(f"  [ONTOLOGY] Cleaned {stats['edges_dropped']} relations ({drop_rate:.1f}% drop rate).")
