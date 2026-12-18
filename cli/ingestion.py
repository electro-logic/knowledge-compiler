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
from concurrent.futures import ThreadPoolExecutor
import re
from pathlib import Path
from typing import Dict, List, Optional, Protocol, Tuple, runtime_checkable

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
    glossary_scope: str = "",
) -> None:
    """Builds and dispatches an ingestion task queue for the given file list.

    Three task types (v7.2 Protocol dispatch):
    - Atomic MD: YAML-frontmatter .md files — IRBatch built without LLM.
    - JSON: pre-extracted KIR batches injected directly (no LLM call).
    - Text (prose MD/PDF): split into semantic chunks and extracted via LLM.

    Compile phase: for each stale/missing file, extract → write .kir.json.
    Link phase:    load all artifacts for paths → commit to SQLite + Qdrant.

    The compilation_cache argument is required as of v7.6.2; the legacy
    SQLite-hash-skip path was removed.
    """
    if compilation_cache is None:
        raise ValueError(
            "process_ingestion_queue requires a CompilationCache as of v7.6.2; "
            "the legacy SQLite-hash-skip path was removed."
        )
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
        glossary_scope=glossary_scope,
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


# ── Per-term glossary cache (v7.13) ─────────────────────────────────────────
#
# The whole-file cache invalidates on any byte change in a glossary, forcing
# the LLM to re-extract every term even when only one line was added. The
# term cache hashes each `**Term**: definition` line independently and
# extracts only the changed/new terms via single-term LLM calls. Unchanged
# terms reuse their cached IRBatch directly.
#
# Common case (one term added to a 30-term glossary): 1 LLM call instead
# of 30. See docs/performances.md §1 for context.

_GLOSSARY_TERM_RE = re.compile(r"^\*\*(.+?)\*\*\s*:")


def parse_glossary_terms(text: str) -> List[Tuple[str, str]]:
    """Parses a glossary.md body into [(term_label, full_term_line), ...].

    Recognises the canonical `**Term Label**: definition` format used by every
    glossary in dataset_v7. Lines that don't start with `**...**:` are skipped
    (file headers, comments, blank lines). Returns an empty list when no
    terms are found, signalling the caller to fall back to whole-file
    extraction.
    """
    terms: List[Tuple[str, str]] = []
    for raw_line in text.splitlines():
        stripped = raw_line.strip()
        if not stripped or stripped.startswith("#") or stripped.startswith("<!--"):
            continue
        m = _GLOSSARY_TERM_RE.match(stripped)
        if not m:
            continue
        label = m.group(1).strip()
        terms.append((label, stripped))
    return terms


def _hash_term_line(line: str) -> str:
    """Stable per-line hash; whitespace-sensitive on purpose so a definition
    edit (even a single character) invalidates that term's cache entry."""
    return hashlib.md5(line.encode("utf-8")).hexdigest()


def _compile_glossary_with_term_cache(
    path: Path,
    cache: CompilationCache,
    dataset_name: str,
    dataset_path: Optional[Path],
    compiler: KnowledgeCompiler,
    lexicon: str,
    force_recompile: bool,
) -> Optional[Tuple[IRBatch, int, int]]:
    """Compiles a glossary using the per-term cache.

    Returns (merged_batch, n_extracted, n_reused) on success.
    Returns None when the file isn't a parseable glossary (caller should
    fall back to whole-file extraction) or every per-term extraction fails.
    """
    try:
        text = path.read_text(encoding="utf-8")
    except OSError as exc:
        logger.error("Cannot read glossary %s: %s", path.name, exc)
        return None

    current_terms = parse_glossary_terms(text)
    if not current_terms:
        return None  # not a recognisable glossary; let the prose path handle it

    cached_terms: Dict[str, Dict] = (
        {} if force_recompile
        else (cache.load_term_cache(path, dataset_name, dataset_path) or {})
    )

    new_term_cache: Dict[str, Dict] = {}
    slots: List[Optional[IRBatch]] = []  # one per term, in glossary order
    pending: List[Tuple[int, str, str, str]] = []  # (slot, label, hash, chunk)
    extracted = 0
    reused = 0

    for label, line_text in current_terms:
        line_hash = _hash_term_line(line_text)
        prior = cached_terms.get(label)
        if prior and prior.get("hash") == line_hash and prior.get("batch") is not None:
            try:
                batch = IRBatch.from_json(prior["batch"])
                slots.append(batch)
                # Carry forward unchanged so deletions of OTHER terms naturally
                # drop out of the persisted cache.
                new_term_cache[label] = prior
                reused += 1
                continue
            except Exception as exc:
                logger.warning(
                    "Cached term '%s' for %s failed to load (%s); re-extracting.",
                    label, path.name, exc,
                )

        # Re-extract: send a single-term chunk so the term→IRBatch mapping
        # is unambiguous. Lexicon is preserved so the LLM sees full vocab.
        # Collected here and run below, possibly in parallel.
        slots.append(None)
        pending.append((len(slots) - 1, label, line_hash, f"# Glossary term\n\n{line_text}\n"))

    def _extract(job):
        _, label, _, chunk_text = job
        try:
            return compiler.extractor.extract(chunk_text, lexicon=lexicon)
        except Exception as exc:
            logger.error("Term extraction failed for '%s' in %s: %s", label, path.name, exc)
            return None

    # KC_TERM_WORKERS > 1 sends that many term extractions to the LLM server at
    # once. Pair it with a server that serves parallel requests (LM Studio
    # `lms load --parallel N`); against a single-slot server it only queues.
    n_workers = max(1, int(os.environ.get("KC_TERM_WORKERS", "1")))
    if n_workers > 1 and len(pending) > 1:
        with ThreadPoolExecutor(max_workers=n_workers) as pool:
            results = list(pool.map(_extract, pending))
    else:
        results = [_extract(job) for job in pending]

    # Fill slots in glossary order so the merge is identical to a serial run.
    for (slot, label, line_hash, _), batch in zip(pending, results):
        if batch is None:
            continue
        slots[slot] = batch
        new_term_cache[label] = {"hash": line_hash, "batch": batch.to_json()}
        extracted += 1
    batches = [b for b in slots if b is not None]

    if not batches:
        return None

    merged = IRBatch.merge(batches)
    if merged.metadata is None:
        merged.metadata = {}
    merged.metadata.setdefault("source_type", "secondary")
    merged.metadata.setdefault("source_file", str(path))

    cache.write_term_cache(
        path, dataset_name, new_term_cache,
        source_type=merged.metadata.get("source_type", "secondary"),
        ingestion_source="glossary",
        dataset_path=dataset_path,
    )
    return merged, extracted, reused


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
    glossary_scope: str = "",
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

    if source == "glossary" and glossary_scope is not None:
        scope_label = glossary_scope or "<root>"
        print(f"[INFO] Glossary scope: {scope_label}")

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

            batch: Optional[IRBatch] = None

            # Glossary fast-path: term-level cache. Only re-extracts terms
            # whose individual lines changed, so adding one entry to a
            # 30-term glossary costs one LLM call instead of thirty.
            if source == "glossary":
                term_result = _compile_glossary_with_term_cache(
                    p, cache, dataset_name, dataset_path,
                    compiler, lexicon, force_recompile,
                )
                if term_result is not None:
                    batch, term_extracted, term_reused = term_result
                    tqdm.write(
                        f"  [TERM CACHE] {p.name}: "
                        f"{term_reused} reused, {term_extracted} re-extracted"
                    )
                # term_result is None → fall through to whole-file extraction

            if batch is None:
                batch = _compile_single_file(
                    p, loaders, compiler, loader_pdf, loader_md, chunker, lexicon,
                )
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
