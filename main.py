"""
Main orchestration entry point for Knowledge Compiler v6.0.
Wires externalized prompts and modular schemas into the extraction and reasoning pipeline.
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
from graph.resolver import ConceptResolver
from ingestion.chunker import SemanticChunker
from ingestion.pdf_loader import PDFLoader
from ingestion.md_loader import MarkdownLoader
from glossary_loader import GlossaryLoader
import cli_runner

def main() -> None:
    parser = argparse.ArgumentParser(description="Knowledge Compiler CLI v6.0 - Domain Modular Mode")
    parser.add_argument("--path", type=str, required=True, help="Path to folder containing input documents")
    parser.add_argument("--db", type=str, default="./data", help="Directory to store databases and reports")
    parser.add_argument("--schema", type=str, default="./domain_schema.json", help="Path to domain ontology rules")
    parser.add_argument("--prompts", type=str, default="./domain_prompts.json", help="Path to prompt templates configuration")
    parser.add_argument("--model", type=str, default="phi4:14b", help="Extraction LLM (Strict JSON)")
    parser.add_argument("--reasoner", type=str, default="deepseek-r1:14b", help="Reasoning LLM")
    parser.add_argument("--embedding", type=str, default="mxbai-embed-large", help="Embedding model")
    parser.add_argument("--threshold", type=float, default=0.90, help="Semantic resolver threshold")
    parser.add_argument("--workers", type=int, default=1, help="Parallel extraction workers")
    parser.add_argument("--ctx", type=int, default=6144, help="LLM Context Window size")
    parser.add_argument("--rebuild", action="store_true", help="Delete and rebuild databases")
    parser.add_argument("--densify", action="store_true", help="Run a densification pass")
    args = parser.parse_args()

    os.makedirs(args.db, exist_ok=True)
    sqlite_path = os.path.join(args.db, "knowledge_compiler.db")
    qdrant_path = os.path.join(args.db, "qdrant_data")
    report_path = os.path.join(args.db, "report.json")
    llm_log_path = os.path.join(args.db, "llm_logs")
    assets_path = os.path.join(args.db, "assets")

    if args.rebuild:
        for path in [sqlite_path, qdrant_path, llm_log_path, assets_path]:
            if os.path.exists(path):
                if os.path.isdir(path): shutil.rmtree(path)
                else: os.remove(path)
        print("[INFO] Databases reset.")

    try:
        extraction_llm = get_llm(provider="ollama", model=args.model, context_window=args.ctx, log_dir=llm_log_path)
        reasoner_llm = get_llm(provider="ollama", model=args.reasoner or args.model, context_window=args.ctx, log_dir=llm_log_path)
    except Exception as error:
        print(f"[ERROR] Failed to initialize LLMs: {error}")
        sys.exit(1)

    # v6.0 Initialization: Externalized Prompts & Infrastructure
    prompt_manager = IRPrompts(config_path=args.prompts)
    embedding_model = OllamaEmbeddingModel(model_name=args.embedding)
    graph_store = SQLiteGraphStore(database_path=sqlite_path)
    vector_store = QdrantVectorStore(embedding_model=embedding_model, storage_path=qdrant_path)
    resolver = ConceptResolver(vector_store=vector_store, semantic_threshold=args.threshold)
    
    # Inject prompt manager into the extractor
    extractor = KnowledgeExtractor(llm_client=extraction_llm, prompt_manager=prompt_manager, context_limit=args.ctx)
    
    compiler = KnowledgeCompiler(
        extractor=extractor, 
        graph_store=graph_store, 
        vector_store=vector_store, 
        resolver=resolver,
        schema_path=args.schema
    )
    
    reasoner = ReasoningEngine(
        llm_client=reasoner_llm, 
        compiler=compiler, 
        prompt_manager=prompt_manager # New dependency
    )

    loader_pdf = PDFLoader(assets_dir=assets_path)
    loader_md = MarkdownLoader()
    chunker = SemanticChunker(embedding_model=embedding_model, max_chars=1500)

    # File Routing Logic
    files = [os.path.join(args.path, f) for f in os.listdir(args.path) if os.path.isfile(os.path.join(args.path, f))]
    glossary_path = next((f for f in files if f.lower().endswith("glossary.md")), None)
    questions_path = next((f for f in files if f.lower().endswith("questions.md")), None)
    dataset_paths = [f for f in files if f not in [glossary_path, questions_path] and f.lower().endswith((".md", ".pdf", ".json"))]

    lexicon_string = ""
    if glossary_path:
        loader = GlossaryLoader(glossary_path)
        lexicon_string = loader.load_lexicon(strip_comments=True, terms_only=False)
        print(f"[INFO] Loaded Lexicon ({len(lexicon_string)} characters)")

    if glossary_path and not args.densify:
        print("\n--- Phase 1: Glossary Ingestion ---")
        cli_runner.process_ingestion_queue(
            paths=[glossary_path], loader_pdf=loader_pdf, loader_md=loader_md, 
            chunker=chunker, compiler=compiler, graph_store=graph_store, 
            workers=args.workers, source="glossary", lexicon=lexicon_string, is_densify=False
        )

    if dataset_paths:
        phase_title = "Phase 3: Densification" if args.densify else "Phase 2: Dataset Ingestion"
        print(f"\n--- {phase_title} ---")
        cli_runner.process_ingestion_queue(
            paths=dataset_paths, loader_pdf=loader_pdf, loader_md=loader_md, 
            chunker=chunker, compiler=compiler, graph_store=graph_store, 
            workers=args.workers, source="dataset", lexicon=lexicon_string, is_densify=args.densify
        )

    if args.densify:
        compiler.densify_graph()

    cli_runner.print_graph_stats(graph_store)
    stats = graph_store.get_connectivity_stats()
    cli_runner.export_integrity_report(stats, report_path)

    if questions_path:
        cli_runner.run_batch_queries(reasoner, questions_path, lexicon=lexicon_string)
    else:
        cli_runner.run_interactive_loop(reasoner, lexicon=lexicon_string)

if __name__ == "__main__":
    main()