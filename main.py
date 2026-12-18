"""
CLI entry point for Knowledge Compiler v7.6.2.

Wires together all components (LLM clients, graph/vector stores, loaders,
chunker, compiler, reasoner) and dispatches to the appropriate run mode:
build, densify, single query, batch query file, or interactive REPL.

# TODO(v6.8): Replace the argparse CLI with a Typer-based interface so
# --help output is richer and sub-commands (build / query / export) can
# share common options without repetition.
"""
import argparse
import os
import re
import sys
import shutil
import logging
from pathlib import Path
from typing import Any, List, Optional, Tuple

from llm_client import (
    get_llm, check_ollama_gpu_residency,
    DEFAULT_EXTRACTION_MODEL, DEFAULT_REASONER_MODEL, DEFAULT_EMBEDDING_MODEL,
)
from extraction.prompt_templates import IRPrompts
from extraction.extractor import KnowledgeExtractor
from pipeline.compile import KnowledgeCompiler
from reasoner import ReasoningEngine
from graph.sqlite_store import SQLiteGraphStore
from graph.compilation_cache import CompilationCache
from vector.qdrant_store import QdrantVectorStore
from vector.embeddings import get_embedding_model
from ingestion.chunker import SemanticChunker
from ingestion.pdf_loader import PDFLoader
from ingestion.md_loader import MarkdownLoader
from glossary_loader import GlossaryLoader
import cli_runner
from graph.merge_util import merge_duplicate_nodes, print_merge_summary, remove_null_edges

def _glossary_scope_prefix(glossary_path: Path, dataset_root: Path) -> str:
    """Returns the dotted node_id prefix this glossary protects.

    Root glossary returns "" (matches any node as fallback).
    Subdomain glossaries return their dotted hierarchical prefix.

    Example: dataset_v7/01_formal_sciences/01_mathematics/02_linear_algebra/glossary.md
             → "01.01.02"
    """
    rel = glossary_path.parent.resolve().relative_to(dataset_root.resolve())
    if rel == Path("."):
        return ""
    parts: List[str] = []
    for component in rel.parts:
        m = re.match(r"^(\d+)_", component)
        if m is None:
            logging.getLogger("main").warning(
                "Glossary path '%s' has non-numbered component '%s' — treating as root scope.",
                glossary_path, component,
            )
            return ""
        parts.append(m.group(1))
    return ".".join(parts)


def find_protecting_glossary(
    node_id: str,
    glossaries: list,
):
    """Returns the most-specific glossary entries dict covering this node.

    *glossaries* is a list of (scope, entries) tuples sorted by scope length
    descending. Returns the first (longest-prefix) match, or the root entry
    (scope="") as fallback.
    """
    for scope, entries in glossaries:
        if scope == "" or node_id.startswith(scope + "."):
            return entries
    return None


def _purge_orphaned_vectors(graph_store: Any, vector_store: Any) -> None:
    """Deletes Qdrant vectors for nodes that no longer exist in SQLite.

    Called after merge_duplicate_nodes to keep the two stores in sync.
    """
    import logging
    logger = logging.getLogger("main")
    try:
        from qdrant_client.http import models as qdrant_models
        sqlite_ids = {n["id"] for n in graph_store.get_all_nodes()}
        # Scroll through all Qdrant points to find orphans.
        orphan_uuids = []
        offset = None
        while True:
            result, next_offset = vector_store.client.scroll(
                collection_name=vector_store.collection_name,
                limit=100,
                offset=offset,
                with_payload=True,
                with_vectors=False,
            )
            for point in result:
                node_id = (point.payload or {}).get("id") or (point.payload or {}).get("metadata", {}).get("id")
                if node_id and node_id not in sqlite_ids:
                    orphan_uuids.append(point.id)
            if next_offset is None:
                break
            offset = next_offset

        if orphan_uuids:
            vector_store.client.delete(
                collection_name=vector_store.collection_name,
                points_selector=qdrant_models.PointIdsList(points=orphan_uuids),
            )
            print(f"[SYNC] Purged {len(orphan_uuids)} orphaned Qdrant vectors.")
    except Exception as exc:
        logger.warning("Could not purge orphaned vectors: %s", exc)


def main() -> None:
    parser = argparse.ArgumentParser(description="Knowledge Compiler CLI v7.6.2")
    parser.add_argument("--path", type=str, required=True, help="Path to input documents")
    parser.add_argument("--db", type=str, default="./data", help="Directory for databases")
    parser.add_argument("--schema", type=str, default="./domain_schema.json", help="Ontology schema")
    parser.add_argument("--prompts", type=str, default="./domain_prompts.json", help="Prompt config")
    parser.add_argument("--model", type=str, default=DEFAULT_EXTRACTION_MODEL, help="Extraction LLM (env: KC_EXTRACTION_MODEL)")
    parser.add_argument("--reasoner", type=str, default=DEFAULT_REASONER_MODEL, help="Reasoning LLM (env: KC_REASONER_MODEL)")
    parser.add_argument("--embedding", type=str, default=DEFAULT_EMBEDDING_MODEL, help="Embedding model (env: KC_EMBEDDING_MODEL)")
    parser.add_argument("--workers", type=int, default=1, help="Parallel workers")
    parser.add_argument("--ctx", type=int, default=6144, help="LLM context window for extraction and synthesis")
    parser.add_argument("--analysis-ctx", type=int, default=512, help="LLM context window for intent/entity analysis (small prompts only)")
    # TODO(v7.7): when --keep-graph is used, source files deleted between runs
    # leave orphaned nodes and edges in SQLite. Add a prune_orphaned_nodes()
    # analog of prune_orphaned_artifacts keyed on the source_files column.
    parser.add_argument("--keep-graph", action="store_true",
                        help="Skip the SQLite/Qdrant wipe before linking. Useful for fast iteration when "
                             "you have not removed any files from the dataset. Note: orphaned nodes from "
                             "deleted source files will not be cleaned up.")
    parser.add_argument("--rebuild", action="store_true",
                        help="[DEPRECATED] Now the default behaviour. Pass --keep-graph to opt out of the "
                             "SQLite/Qdrant wipe. Slated for removal in v8.0.")
    parser.add_argument("--recompile", action="store_true", help="Force recompile all artifacts before re-linking")
    parser.add_argument("--clean", action="store_true", help="Delete compiled artifacts before rebuild, triggering full recompile")
    parser.add_argument("--densify", action="store_true", help="Run densification pass")
    parser.add_argument("--cleanup", action="store_true", help="Merge duplicate nodes and remove self-loops")
    parser.add_argument("--resolve-synonyms", action="store_true", help="Merge near-duplicate nodes via vector similarity")
    parser.add_argument("--query", type=str, help="Run a single reasoning query")
    parser.add_argument("--batch", type=str, help="Path to a specific file containing batch queries")
    parser.add_argument("--report-json", type=str, default=None,
                        help="When set with --batch, write a structured per-question JSON report to this path "
                             "(intent, entry nodes, traversed edges with bridge_tier, numeric pass/fail).")
    parser.add_argument("--diagnose", action="store_true", help="Run calibration and structural diagnostic after build")
    args = parser.parse_args()

    if args.rebuild:
        print(
            "[DEPRECATED] --rebuild is now the default. Use --keep-graph to skip the SQLite/Qdrant wipe.",
            file=sys.stderr,
        )

    os.makedirs(args.db, exist_ok=True)
    sqlite_path = os.path.join(args.db, "knowledge_compiler.db")
    qdrant_path = os.path.join(args.db, "qdrant_data")
    report_path = os.path.join(args.db, "report.json")
    llm_log_path = os.path.join(args.db, "llm_logs")
    assets_path = os.path.join(args.db, "assets")
    dataset_name = os.path.basename(os.path.normpath(args.path))

    # Compilation cache is always active (v7.6.2); the modern artifact path is
    # the only ingestion path remaining.
    compilation_cache = CompilationCache(data_dir=Path(args.db))

    # --clean: wipe compiled artifacts → forces full recompile.
    if args.clean:
        compilation_cache.clean_dataset(dataset_name)
        print(f"[INFO] Compiled artifacts for '{dataset_name}' cleared.")

    # By default, wipe SQLite + Qdrant so the link phase starts from a fresh
    # graph. --keep-graph opts out for fast incremental iteration.
    if not args.keep_graph:
        for p in [sqlite_path, qdrant_path, llm_log_path, assets_path]:
            if os.path.exists(p):
                if os.path.isdir(p): shutil.rmtree(p)
                else: os.remove(p)
        print("[INFO] Databases reset.")

    # Component Initialization
    prompt_manager = IRPrompts(config_path=args.prompts)
    embedding_model = get_embedding_model(args.embedding)
    graph_store = SQLiteGraphStore(db_path=sqlite_path)
    vector_store = QdrantVectorStore(embedding_model=embedding_model, storage_path=qdrant_path)
    
    extraction_llm = get_llm(provider="ollama", model=args.model, context_window=args.ctx, log_dir=llm_log_path)
    # Separate small-context client for the intent/entity analysis prompt (~100 tokens in, ~30 out).
    # Using full ctx here wastes Ollama KV-cache allocation and adds ~15s per query.
    analysis_llm = get_llm(provider="ollama", model=args.model, context_window=args.analysis_ctx, log_dir=llm_log_path)
    extractor = KnowledgeExtractor(
        llm_client=extraction_llm,
        prompt_manager=prompt_manager,
        context_limit=args.ctx
    )

    compiler = KnowledgeCompiler(extractor=extractor, graph_store=graph_store, vector_store=vector_store)

    reasoning_llm = get_llm(provider="ollama", model=args.reasoner or args.model, context_window=args.ctx, log_dir=llm_log_path)
    reasoner = ReasoningEngine(
        llm_client=reasoning_llm,
        analysis_llm_client=analysis_llm,
        compiler=compiler,
        prompt_manager=prompt_manager,
        schema_path=args.schema
    )

    # Ingestion Pipeline
    loader_pdf = PDFLoader(assets_dir=assets_path)
    loader_md = MarkdownLoader()
    chunker = SemanticChunker(embedding_model=embedding_model, max_chars=1500)

    # Walk subdirectories so the 16-domain folder hierarchy is fully traversed.
    files: list[str] = []
    for root, _dirs, filenames in os.walk(args.path):
        for fname in filenames:
            files.append(os.path.join(root, fname))

    dataset_dir = Path(args.path).resolve()

    # Multi-glossary support (v7.6.2). Walk every glossary.md in the dataset
    # and treat each as glossary-protected within its subtree. The most-specific
    # scope wins for any term that appears in multiple glossaries.
    glossary_paths: List[str] = sorted(
        f for f in files if os.path.basename(f).lower() == "glossary.md"
    )
    glossaries: List[Tuple[str, str]] = [
        (_glossary_scope_prefix(Path(gp), dataset_dir), gp) for gp in glossary_paths
    ]
    # Sort by scope-prefix length descending so longest-match-wins lookup is
    # a simple linear scan (root glossary, scope="", lands last).
    glossaries.sort(key=lambda pair: len(pair[0]), reverse=True)

    dataset_paths = [
        f for f in files
        if f.lower().endswith((".md", ".pdf", ".json"))
        and os.path.basename(f).lower() not in {"glossary.md", "questions.md"}
    ]

    # Combined lexicon string: every glossary contributes its terms to the
    # extraction-time vocabulary hint. Most-specific entries appear first so
    # the prompt-truncation behaviour in the LLM still favours subdomain
    # canonical terms over generic ones.
    lexicon_parts: List[str] = []
    for scope, gp in glossaries:
        scope_label = scope or "<root>"
        loader = GlossaryLoader(gp)
        chunk = loader.load_lexicon(strip_comments=True, terms_only=False)
        if chunk:
            lexicon_parts.append(f"# Scope: {scope_label}\n{chunk}")
    lexicon_string = "\n\n".join(lexicon_parts)
    if lexicon_string:
        print(
            f"[INFO] Loaded {len(glossaries)} glossar{'y' if len(glossaries) == 1 else 'ies'} "
            f"({len(lexicon_string)} characters total)."
        )

    # Compilation cache is always active in v7.6.2.
    active_cache = compilation_cache
    force_recompile = args.recompile or args.clean

    # Pre-flight GPU residency check. Warm-loads the extraction + reasoner
    # models and warns prominently if Ollama placed them partially on CPU
    # (typical cause: another GPU app holding VRAM). Embedding model is
    # excluded because it's small (~0.7 GB) and almost always fits.
    # Only relevant when ingestion or query work will follow; skip if the
    # caller is doing a no-op invocation.
    will_run_llm = (
        bool(dataset_paths) or bool(glossary_paths)
        or bool(getattr(args, "query", None)) or bool(getattr(args, "batch", None))
    )
    # The residency probe is Ollama-specific (/api/ps); skip it for other providers.
    if will_run_llm and os.environ.get("KC_LLM_PROVIDER", "ollama").lower() == "ollama":
        gpu_check_models = [args.model]
        if args.reasoner and args.reasoner != args.model:
            gpu_check_models.append(args.reasoner)
        check_ollama_gpu_residency(gpu_check_models, force_load=True)

    # Phase 1: Glossary Ingestion (one ingestion call per glossary so each
    # produces its own .kir.json artifact; Change 1's path encoding makes the
    # filenames unique).
    for scope, gp in glossaries:
        cli_runner.process_ingestion_queue(
            paths=[gp], loader_pdf=loader_pdf, loader_md=loader_md,
            chunker=chunker, compiler=compiler, graph_store=graph_store,
            workers=args.workers, source="glossary", lexicon=lexicon_string,
            dataset_name=dataset_name, dataset_path=dataset_dir,
            compilation_cache=active_cache, force_recompile=force_recompile,
            glossary_scope=scope,
        )

    # Phase 2: Dataset Ingestion (--densify alone skips this if no files changed)
    if dataset_paths:
        cli_runner.process_ingestion_queue(
            paths=dataset_paths, loader_pdf=loader_pdf, loader_md=loader_md,
            chunker=chunker, compiler=compiler, graph_store=graph_store,
            workers=args.workers, source="dataset", lexicon=lexicon_string,
            dataset_name=dataset_name, dataset_path=dataset_dir,
            compilation_cache=active_cache, force_recompile=force_recompile,
        )

    # Prune orphaned artifacts once, with the full combined file list.
    # Must run after both phases so glossary artifacts are not pruned by the
    # dataset phase (which only knows its own file subset).
    all_ingested_paths = (
        [Path(p) for p in glossary_paths]
        + [Path(p) for p in dataset_paths]
    )
    pruned = active_cache.prune_orphaned_artifacts(
        dataset_name, all_ingested_paths, dataset_path=dataset_dir
    )
    if pruned:
        print(f"[CACHE] Pruned {pruned} orphaned artifact(s).")

    # Phase 3: Densification (Pruning) — runs regardless of whether ingestion ran
    if args.densify:
        compiler.densify_graph()

    # Phase 4: Graph cleanup — null edges first, then merge duplicate nodes.
    # Always runs after a graph wipe (entity fragmentation is guaranteed on fresh builds).
    full_build = not args.keep_graph
    if args.cleanup or full_build:
        n_null = remove_null_edges(sqlite_path)
        if n_null:
            print(f"[CLEANUP] Removed {n_null} null-endpoint edges.")
        summary = merge_duplicate_nodes(sqlite_path)
        print_merge_summary(summary)
        # After merging, purge orphaned Qdrant vectors so counts stay in sync.
        _purge_orphaned_vectors(graph_store, vector_store)

    # Post-cleanup: verify SQLite ↔ Qdrant sync.
    if full_build or dataset_paths:
        in_sync = compiler.verify_store_sync()
        if not in_sync:
            print("[WARNING] Store sync mismatch — see log for details.")

    # Phase 4b: Vector-similarity synonym resolution (optional, independent of --cleanup).
    if getattr(args, "resolve_synonyms", False):
        syn_summary = compiler.resolve_vector_synonyms()
        print(f"[SYNONYMS] Hard-merged: {syn_summary['merged']} nodes, "
              f"similar_to edges added: {syn_summary['similar_edges']}")

    # Telemetry: stats, diagnostics, export, integrity report
    cli_runner.print_graph_stats(graph_store)
    cli_runner.print_quality_diagnostics(graph_store)
    cli_runner.export_graph(graph_store.db_path, os.path.join(args.db, "graph_export.json"))
    cli_runner.export_integrity_report(graph_store.get_connectivity_stats(), report_path)

    if args.diagnose:
        cli_runner.run_diagnostic(
            db_path=sqlite_path,
            output_path=os.path.join(args.db, "diagnostic_report.json"),
        )

    if args.query:
        print(f"\n[?] Query: {args.query}")
        result = reasoner.ask(args.query, lexicon=lexicon_string)
        print(f"\n[!] ANSWER:\n{result['answer']}")
    elif args.batch:
        cli_runner.run_batch_queries(
            reasoner, args.batch,
            lexicon=lexicon_string,
            report_json_path=args.report_json,
            db_path=sqlite_path,
        )
    else:
        auto_questions_path = next((f for f in files if f.lower().endswith("questions.md")), None)
        if auto_questions_path:
            cli_runner.run_batch_queries(reasoner, auto_questions_path, lexicon=lexicon_string)
        else:
            cli_runner.run_interactive_loop(reasoner, lexicon=lexicon_string)

if __name__ == "__main__":
    main()