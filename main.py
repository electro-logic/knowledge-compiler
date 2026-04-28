"""
Main orchestration entry point for Knowledge Compiler v6.3.2.
Added explicit --query and --batch CLI support for targeted reasoning.
"""
import argparse
import os
import sys
import shutil
import logging

from llm_client import get_llm
from extraction.prompt_templates import IRPrompts
from extraction.extractor import KnowledgeExtractor
from pipeline.compile import KnowledgeCompiler
from reasoner import ReasoningEngine
from graph.sqlite_store import SQLiteGraphStore
from vector.qdrant_store import QdrantVectorStore
from vector.embeddings import OllamaEmbeddingModel
from ingestion.chunker import SemanticChunker
from ingestion.pdf_loader import PDFLoader
from ingestion.md_loader import MarkdownLoader
from glossary_loader import GlossaryLoader
import cli_runner

def main() -> None:
    parser = argparse.ArgumentParser(description="Knowledge Compiler CLI v6.3.2")
    parser.add_argument("--path", type=str, required=True, help="Path to input documents")
    parser.add_argument("--db", type=str, default="./data", help="Directory for databases")
    parser.add_argument("--schema", type=str, default="./domain_schema.json", help="Ontology schema")
    parser.add_argument("--prompts", type=str, default="./domain_prompts.json", help="Prompt config")
    parser.add_argument("--model", type=str, default="phi4:14b", help="Extraction LLM")
    parser.add_argument("--reasoner", type=str, default="deepseek-r1:14b", help="Reasoning LLM")
    parser.add_argument("--embedding", type=str, default="mxbai-embed-large", help="Embedding model")
    parser.add_argument("--workers", type=int, default=1, help="Parallel workers")
    parser.add_argument("--ctx", type=int, default=6144, help="LLM Context size")
    parser.add_argument("--rebuild", action="store_true", help="Delete and rebuild databases")
    parser.add_argument("--densify", action="store_true", help="Run densification pass")
    # Added Reasoning Flags
    parser.add_argument("--query", type=str, help="Run a single reasoning query")
    parser.add_argument("--batch", type=str, help="Path to a specific file containing batch queries")
    args = parser.parse_args()

    os.makedirs(args.db, exist_ok=True)
    sqlite_path = os.path.join(args.db, "knowledge_compiler.db")
    qdrant_path = os.path.join(args.db, "qdrant_data")
    report_path = os.path.join(args.db, "report.json")
    llm_log_path = os.path.join(args.db, "llm_logs")
    assets_path = os.path.join(args.db, "assets")

    if args.rebuild:
        for p in [sqlite_path, qdrant_path, llm_log_path, assets_path]:
            if os.path.exists(p):
                if os.path.isdir(p): shutil.rmtree(p)
                else: os.remove(p)
        print("[INFO] Databases reset.")

    # v6.3 Component Initialization
    prompt_manager = IRPrompts(config_path=args.prompts)
    embedding_model = OllamaEmbeddingModel(model_name=args.embedding)
    graph_store = SQLiteGraphStore(db_path=sqlite_path)
    vector_store = QdrantVectorStore(embedding_model=embedding_model, storage_path=qdrant_path)
    
    extractor = KnowledgeExtractor(
        llm_client=get_llm(provider="ollama", model=args.model, context_window=args.ctx, log_dir=llm_log_path),
        prompt_manager=prompt_manager,
        context_limit=args.ctx
    )
    
    compiler = KnowledgeCompiler(extractor=extractor, graph_store=graph_store, vector_store=vector_store)

    reasoner = ReasoningEngine(
        llm_client=get_llm(provider="ollama", model=args.reasoner or args.model, context_window=args.ctx, log_dir=llm_log_path),
        compiler=compiler,
        prompt_manager=prompt_manager,
        schema_path=args.schema
    )

    # Ingestion Pipeline logic
    loader_pdf = PDFLoader(assets_dir=assets_path)
    loader_md = MarkdownLoader()
    chunker = SemanticChunker(embedding_model=embedding_model, max_chars=1500)

    files = [os.path.join(args.path, f) for f in os.listdir(args.path) if os.path.isfile(os.path.join(args.path, f))]
    glossary_path = next((f for f in files if f.lower().endswith("glossary.md")), None)
    dataset_paths = [f for f in files if f.lower().endswith((".md", ".pdf", ".json")) and not f.lower().endswith("glossary.md") and not f.lower().endswith("questions.md")]

    lexicon_string = ""
    if glossary_path:
        loader = GlossaryLoader(glossary_path)
        lexicon_string = loader.load_lexicon(strip_comments=True, terms_only=False)
        print(f"[INFO] Loaded Lexicon ({len(lexicon_string)} characters)")

    if args.rebuild:
        if glossary_path and not args.densify:
            print("\n--- Phase 1: Glossary Ingestion ---")
            cli_runner.process_ingestion_queue(
                paths=[glossary_path], loader_pdf=loader_pdf, loader_md=loader_md, 
                chunker=chunker, compiler=compiler, graph_store=graph_store, 
                workers=args.workers, source="glossary", lexicon=lexicon_string, is_densify=False
            )

        if dataset_paths:
            print("\n--- Phase 2: Dataset Ingestion ---")
            cli_runner.process_ingestion_queue(
                paths=dataset_paths, loader_pdf=loader_pdf, loader_md=loader_md, 
                chunker=chunker, compiler=compiler, graph_store=graph_store, 
                workers=args.workers, source="dataset", lexicon=lexicon_string, is_densify=args.densify
            )

    if args.densify:
        compiler.densify_graph()

    # Final Telemetry and Execution
    cli_runner.print_graph_stats(graph_store)
    cli_runner.export_integrity_report(graph_store.get_connectivity_stats(), report_path)

    # Execution Priority: 1. Explicit Query, 2. Explicit Batch, 3. Auto questions.md, 4. Interactive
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