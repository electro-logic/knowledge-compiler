"""
Main entry point for the Knowledge Compiler.
Wires dependencies, processes CLI arguments, and orchestrates the ingestion and reasoning phases.
"""

import argparse
import os
import shutil

from llm_client import get_llm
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
from pipeline.self_healing import SelfHealingEngine
from glossary_loader import GlossaryLoader

import cli_runner


def main() -> None:
    parser = argparse.ArgumentParser(description="Knowledge Compiler CLI - Modular Mode")
    parser.add_argument("--path", type=str, required=True, help="Path to folder containing input documents")
    parser.add_argument("--db", type=str, default="./data", help="Directory to store databases and reports")
    parser.add_argument("--model", type=str, default="phi4:14b", help="Extraction LLM (Strict JSON)")
    parser.add_argument("--reasoner", type=str, default=None, help="Reasoning LLM (e.g., deepseek-r1:14b)") # <-- ADD THIS
    parser.add_argument("--embedding", type=str, default="mxbai-embed-large", help="Embedding model")
    parser.add_argument("--threshold", type=float, default=0.70, help="Semantic resolver threshold")
    parser.add_argument("--workers", type=int, default=1, help="Parallel extraction workers")
    parser.add_argument("--ctx", type=int, default=6144, help="LLM Context Window size")
    parser.add_argument("--rebuild", action="store_true", help="Delete and rebuild databases")
    parser.add_argument("--self-heal", action="store_true", help="Attempt to bridge isolated knowledge islands")
    
    args = parser.parse_args()    

    # 1. Setup Isolated Data Directory
    os.makedirs(args.db, exist_ok=True)
    sqlite_path = os.path.join(args.db, "knowledge_compiler.db")
    qdrant_path = os.path.join(args.db, "qdrant_data")
    report_path = os.path.join(args.db, "report.json")
    llm_log_path = os.path.join(args.db, "llm_logs")

    if args.rebuild:
        if os.path.exists(sqlite_path): 
            os.remove(sqlite_path)
        if os.path.exists(qdrant_path): 
            shutil.rmtree(qdrant_path)
        if os.path.exists(llm_log_path):
            shutil.rmtree(llm_log_path)            
        print("[INFO] Databases reset.")

    # 2. Initialize Core Components (DUAL BRAIN SETUP)
    # The primary LLM is strictly for JSON extraction and self-healing
    extraction_llm = get_llm(provider="ollama", model=args.model, context_window=args.ctx, log_dir=llm_log_path)
    
    # If a reasoning model is provided, initialize it. Otherwise, fallback to the extraction model.
    if args.reasoner:
        reasoner_llm = get_llm(provider="ollama", model=args.reasoner, context_window=args.ctx, log_dir=llm_log_path)
    else:
        reasoner_llm = extraction_llm

    embedding_model = OllamaEmbeddingModel(model_name=args.embedding)
    graph_store = SQLiteGraphStore(database_path=sqlite_path)
    vector_store = QdrantVectorStore(embedding_model=embedding_model, storage_path=qdrant_path)
    resolver = ConceptResolver(vector_store=vector_store, semantic_threshold=args.threshold)
    extractor = KnowledgeExtractor(extraction_llm)
    compiler = KnowledgeCompiler(extractor, graph_store, vector_store, resolver)
    reasoner = ReasoningEngine(llm_client=reasoner_llm, compiler=compiler)
    
    loader_pdf = PDFLoader()
    loader_md = MarkdownLoader()
    chunker = SemanticChunker(max_chars=1500)

    # 3. Source File Resolution
    files = [os.path.join(args.path, f) for f in os.listdir(args.path) if os.path.isfile(os.path.join(args.path, f))]
    glossary_path = next((f for f in files if f.lower().endswith("glossary.md")), None)
    questions_path = next((f for f in files if f.lower().endswith("questions.md")), None)
    dataset_paths = [f for f in files if f not in [glossary_path, questions_path] and f.lower().endswith((".md", ".pdf"))]

    lexicon_string = ""
    if glossary_path:
        loader = GlossaryLoader(glossary_path)
        # Flip terms_only=True later if you want to save tokens
        lexicon_string = loader.load_lexicon(strip_comments=True, terms_only=False)
        print(f"[INFO] Loaded User Glossary ({len(lexicon_string)} characters)")

    # 4. Ingestion Phases
    if glossary_path:
        print("\n--- Phase 1: Glossary Ingestion ---")
        cli_runner.process_ingestion_queue(
            [glossary_path], loader_pdf, loader_md, chunker, compiler, graph_store, args.workers, 
            source="glossary",
            lexicon=lexicon_string 
        )

    if dataset_paths:
        print("\n--- Phase 2: Dataset Ingestion ---")
        cli_runner.process_ingestion_queue(
            dataset_paths, loader_pdf, loader_md, chunker, compiler, graph_store, args.workers, 
            source="dataset",
            lexicon=lexicon_string
        )

    cli_runner.print_graph_stats(graph_store)
    
    stats = graph_store.get_connectivity_stats()
    cli_runner.export_integrity_report(stats, report_path)

    # 5. Graph Operations
    if args.self_heal:
        # <-- Pass the EXTRACTION LLM here (it requires strict JSON output)
        healer = SelfHealingEngine(extraction_llm, compiler, graph_store) 
        healer.heal()
        cli_runner.print_graph_stats(graph_store)

    if questions_path:
        cli_runner.run_batch_queries(reasoner, questions_path, lexicon=lexicon_string)
    else:
        cli_runner.run_interactive_loop(reasoner, lexicon=lexicon_string)


if __name__ == "__main__":
    main()