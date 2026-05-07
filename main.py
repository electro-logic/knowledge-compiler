"""
CLI entry point for Knowledge Compiler v6.7.

Wires together all components (LLM clients, graph/vector stores, loaders,
chunker, compiler, reasoner) and dispatches to the appropriate run mode:
build, densify, single query, batch query file, or interactive REPL.

# TODO(v6.8): Replace the argparse CLI with a Typer-based interface so
# --help output is richer and sub-commands (build / query / export) can
# share common options without repetition.
"""
import argparse
import os
import sys
import shutil
import logging
from pathlib import Path
from typing import Any

from llm_client import get_llm
from extraction.prompt_templates import IRPrompts
from extraction.extractor import KnowledgeExtractor
from pipeline.compile import KnowledgeCompiler
from reasoner import ReasoningEngine
from graph.sqlite_store import SQLiteGraphStore
from graph.compilation_cache import CompilationCache
from vector.qdrant_store import QdrantVectorStore
from vector.embeddings import OllamaEmbeddingModel
from ingestion.chunker import SemanticChunker
from ingestion.pdf_loader import PDFLoader
from ingestion.md_loader import MarkdownLoader
from glossary_loader import GlossaryLoader
import cli_runner
from graph.merge_util import merge_duplicate_nodes, print_merge_summary, remove_null_edges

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
    parser = argparse.ArgumentParser(description="Knowledge Compiler CLI v6.7")
    parser.add_argument("--path", type=str, required=True, help="Path to input documents")
    parser.add_argument("--db", type=str, default="./data", help="Directory for databases")
    parser.add_argument("--schema", type=str, default="./domain_schema.json", help="Ontology schema")
    parser.add_argument("--prompts", type=str, default="./domain_prompts.json", help="Prompt config")
    parser.add_argument("--model", type=str, default="phi4:14b", help="Extraction LLM")
    parser.add_argument("--reasoner", type=str, default="deepseek-r1:14b", help="Reasoning LLM")
    parser.add_argument("--embedding", type=str, default="mxbai-embed-large", help="Embedding model")
    parser.add_argument("--workers", type=int, default=1, help="Parallel workers")
    parser.add_argument("--ctx", type=int, default=6144, help="LLM context window for extraction and synthesis")
    parser.add_argument("--analysis-ctx", type=int, default=512, help="LLM context window for intent/entity analysis (small prompts only)")
    parser.add_argument("--rebuild", action="store_true", help="Clear databases and re-link from compiled artifacts (compile stale files only)")
    parser.add_argument("--recompile", action="store_true", help="Force recompile all artifacts before re-linking (use with --rebuild)")
    parser.add_argument("--clean", action="store_true", help="Delete compiled artifacts before rebuild, triggering full recompile (use with --rebuild)")
    parser.add_argument("--densify", action="store_true", help="Run densification pass")
    parser.add_argument("--cleanup", action="store_true", help="Merge duplicate nodes and remove self-loops")
    parser.add_argument("--resolve-synonyms", action="store_true", help="Merge near-duplicate nodes via vector similarity")
    parser.add_argument("--query", type=str, help="Run a single reasoning query")
    parser.add_argument("--batch", type=str, help="Path to a specific file containing batch queries")
    parser.add_argument("--diagnose", action="store_true", help="Run calibration and structural diagnostic after build")
    args = parser.parse_args()

    os.makedirs(args.db, exist_ok=True)
    sqlite_path = os.path.join(args.db, "knowledge_compiler.db")
    qdrant_path = os.path.join(args.db, "qdrant_data")
    report_path = os.path.join(args.db, "report.json")
    llm_log_path = os.path.join(args.db, "llm_logs")
    assets_path = os.path.join(args.db, "assets")
    dataset_name = os.path.basename(os.path.normpath(args.path))

    # Compilation cache — always created; only used when --rebuild is passed.
    compilation_cache = CompilationCache(data_dir=Path(args.db))

    if args.rebuild:
        # --rebuild --clean: wipe compiled artifacts → forces full recompile.
        if getattr(args, "clean", False):
            compilation_cache.clean_dataset(dataset_name)
            print(f"[INFO] Compiled artifacts for '{dataset_name}' cleared.")
        # Clear SQLite + Qdrant so the link phase starts from a fresh graph.
        for p in [sqlite_path, qdrant_path, llm_log_path, assets_path]:
            if os.path.exists(p):
                if os.path.isdir(p): shutil.rmtree(p)
                else: os.remove(p)
        print("[INFO] Databases reset.")

    # Component Initialization
    prompt_manager = IRPrompts(config_path=args.prompts)
    embedding_model = OllamaEmbeddingModel(model_name=args.embedding)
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
    # TODO(v7.6.1): Multi-glossary support. Walk all glossary.md files in the dataset
    # and treat each as glossary-protected within its subtree. See sprint prompt.
    glossary_path = next((f for f in files if os.path.basename(f).lower() == "glossary.md"), None)
    dataset_paths = [
        f for f in files
        if f.lower().endswith((".md", ".pdf", ".json"))
        and os.path.basename(f).lower() not in {"glossary.md", "questions.md"}
    ]

    lexicon_string = ""
    if glossary_path:
        loader = GlossaryLoader(glossary_path)
        lexicon_string = loader.load_lexicon(strip_comments=True, terms_only=False)
        print(f"[INFO] Loaded Lexicon ({len(lexicon_string)} characters)")

    dataset_dir = Path(args.path).resolve()

    # Use compilation cache when rebuilding; fall back to legacy hash-skip otherwise.
    active_cache = compilation_cache if args.rebuild else None
    force_recompile = getattr(args, "recompile", False) or getattr(args, "clean", False)

    # Phase 1: Glossary Ingestion
    if glossary_path:
        cli_runner.process_ingestion_queue(
            paths=[glossary_path], loader_pdf=loader_pdf, loader_md=loader_md,
            chunker=chunker, compiler=compiler, graph_store=graph_store,
            workers=args.workers, source="glossary", lexicon=lexicon_string,
            dataset_name=dataset_name, dataset_path=dataset_dir,
            compilation_cache=active_cache, force_recompile=force_recompile,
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
    if active_cache is not None:
        all_ingested_paths = (
            ([Path(glossary_path)] if glossary_path else [])
            + [Path(p) for p in dataset_paths]
        )
        pruned = active_cache.prune_orphaned_artifacts(dataset_name, all_ingested_paths)
        if pruned:
            print(f"[CACHE] Pruned {pruned} orphaned artifact(s).")

    # Phase 3: Densification (Pruning) — runs regardless of whether ingestion ran
    if args.densify:
        compiler.densify_graph()

    # Phase 4: Graph cleanup — null edges first, then merge duplicate nodes.
    # Always runs after a rebuild (entity fragmentation is guaranteed on fresh builds).
    if args.cleanup or args.rebuild:
        n_null = remove_null_edges(sqlite_path)
        if n_null:
            print(f"[CLEANUP] Removed {n_null} null-endpoint edges.")
        summary = merge_duplicate_nodes(sqlite_path)
        print_merge_summary(summary)
        # After merging, purge orphaned Qdrant vectors so counts stay in sync.
        _purge_orphaned_vectors(graph_store, vector_store)

    # Post-cleanup: verify SQLite ↔ Qdrant sync.
    if args.rebuild or dataset_paths:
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
        cli_runner.run_batch_queries(reasoner, args.batch, lexicon=lexicon_string)
    else:
        auto_questions_path = next((f for f in files if f.lower().endswith("questions.md")), None)
        if auto_questions_path:
            cli_runner.run_batch_queries(reasoner, auto_questions_path, lexicon=lexicon_string)
        else:
            cli_runner.run_interactive_loop(reasoner, lexicon=lexicon_string)

if __name__ == "__main__":
    main()