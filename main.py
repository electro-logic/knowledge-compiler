"""
Main orchestrator for the Knowledge Compiler.
Supports unified folder ingestion, incremental updates, and graph self-healing hooks.
"""

import argparse
import hashlib
import os
import shutil
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from typing import List, Dict, Any, Optional

import requests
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

import json
from datetime import datetime

def export_integrity_report(stats: Dict[str, Any], output_path: str = "report.json") -> None:
    """
    Saves a snapshot of graph health to a JSON file for longitudinal tracking.
    Point 3 of v3.2 Strategy.
    """
    report_entry = {
        "timestamp": datetime.now().isoformat(),
        "metrics": {
            "total_nodes": stats["total_nodes"],
            "total_edges": stats["total_edges"],
            "isolated_nodes": stats["isolated_count"],
            "graph_density": round(stats["density"], 6),
            "connectivity_ratio": round(stats["connected_count"] / stats["total_nodes"], 4) if stats["total_nodes"] > 0 else 0
        }
    }

    # Append to existing history or create new
    history = []
    if os.path.exists(output_path):
        try:
            with open(output_path, "r") as f:
                history = json.load(f)
                if not isinstance(history, list): history = []
        except: pass

    history.append(report_entry)
    with open(output_path, "w") as f:
        json.dump(history, f, indent=2)
    print(f"[REPORT] Integrity snapshot saved to {output_path}")

def calculate_file_hash(file_path: str) -> str:
    """Computes MD5 hash to detect file changes for incremental ingestion."""
    hash_md5 = hashlib.md5()
    with open(file_path, "rb") as f:
        for chunk in iter(lambda: f.read(4096), b""):
            hash_md5.update(chunk)
    return hash_md5.hexdigest()


def process_ingestion_queue(
    paths: List[str], 
    loader_pdf: PDFLoader, 
    loader_md: MarkdownLoader, 
    chunker: SemanticChunker, 
    compiler: KnowledgeCompiler, 
    graph_store: SQLiteGraphStore, 
    workers: int
) -> None:
    """Executes the ingestion pipeline: Load -> Chunk -> Extract -> Resolve -> Store."""
    for doc_path in paths:
        current_hash = calculate_file_hash(doc_path)
        if graph_store.get_file_hash(doc_path) == current_hash:
            print(f"[SKIP] {doc_path} (No changes).")
            continue

        print(f"\n[INFO] Processing {doc_path}...")
        try:
            pages = loader_pdf.load(doc_path) if doc_path.lower().endswith(".pdf") else loader_md.load(doc_path)
            chunks = chunker.chunk_pages(pages)
            print(f"  [CHUNK] Created {len(chunks)} segments.")
            
            with ThreadPoolExecutor(max_workers=workers) as executor:
                futures = [executor.submit(compiler.compile_chunk, c['text']) for c in chunks]
                for i, future in enumerate(as_completed(futures)):
                    future.result()
                    print(f"    [OK] Segment {i + 1}/{len(chunks)} merged.")
            
            graph_store.update_file_record(doc_path, current_hash)
        except Exception as e:
            print(f"  [ERROR] Failed processing {doc_path}: {e}")


def run_batch_queries(reasoner: ReasoningEngine, query_file: str) -> None:
    """Automated reasoning mode: runs questions from a file and outputs logical paths."""
    if not os.path.exists(query_file):
        print(f"[ERROR] Query file '{query_file}' not found.")
        return
    with open(query_file, "r", encoding="utf-8") as f:
        queries = [line.strip() for line in f if line.strip() and not line.startswith("#")]
    print("\n" + "="*40 + "\n BATCH REASONING MODE \n" + "="*40)
    for i, question in enumerate(queries):
        print(f"\n[?] Question {i+1}/{len(queries)}: {question}")
        start = time.perf_counter()
        answer = reasoner.ask(question)
        print(f"[!] ANSWER ({time.perf_counter() - start:.2f}s):\n{answer}")


def run_interactive_loop(reasoner: ReasoningEngine) -> None:
    """Interactive reasoning mode: real-time terminal interface for graph queries."""
    print("\n" + "="*40 + "\n INTERACTIVE REASONING MODE \n" + "="*40)
    while True:
        try:
            question = input("\n[?] Ask a question (or 'quit'): ").strip()
            if question.lower() in ["exit", "quit", "q"]: break
            if not question: continue
            start = time.perf_counter()
            answer = reasoner.ask(question)
            print(f"\n[!] ANSWER ({time.perf_counter() - start:.2f}s):\n{answer}")
        except KeyboardInterrupt: break


def print_graph_stats(graph_store: SQLiteGraphStore) -> None:
    """Displays knowledge integration metrics including isolated node detection."""
    stats = graph_store.get_connectivity_stats()
    print("\n" + "="*40 + "\n       KNOWLEDGE INTEGRATION STATS\n" + "="*40)
    print(f"Total Nodes:      {stats['total_nodes']}")
    print(f"Total Edges:      {stats['total_edges']}")
    print(f"Graph Density:    {stats['density']:.4f}")
    print("-" * 40)
    print(f"Connected Nodes:  {stats['connected_count']}")
    print(f"Isolated Nodes:   {stats['isolated_count']}")
    
    if stats['isolated_count'] > 0:
        print("\n[!] Isolated Concept IDs (Potential Islands):")
        for node_id in stats['isolated_node_ids'][:10]:
            print(f"  - {node_id}")
        if stats['isolated_count'] > 10:
            print(f"  ... and {stats['isolated_count'] - 10} more.")
    print("="*40 + "\n")

def main() -> None:
    parser = argparse.ArgumentParser(description="Knowledge Compiler CLI - Unified Mode")
    parser.add_argument("--path", type=str, required=True, help="Path to folder containing glossary.md, questions.md, and dataset")
    parser.add_argument("--model", type=str, default="qwen2.5-coder:7b", help="Extraction LLM")
    parser.add_argument("--embedding", type=str, default="nomic-embed-text", help="Embedding model")
    parser.add_argument("--threshold", type=float, default=0.70, help="Semantic resolver threshold")
    parser.add_argument("--workers", type=int, default=1, help="Parallel extraction workers")
    parser.add_argument("--rebuild", action="store_true", help="Delete and rebuild databases")
    parser.add_argument("--self-heal", action="store_true", help="Attempt to bridge isolated knowledge islands")
    args = parser.parse_args()

    sqlite_path, qdrant_path = "knowledge_compiler.db", "./qdrant_data"
    if args.rebuild:
        if os.path.exists(sqlite_path): os.remove(sqlite_path)
        if os.path.isdir(qdrant_path): shutil.rmtree(qdrant_path)
        print("[INFO] Databases reset.")

    llm = get_llm(provider="ollama", model=args.model)
    embedding_model = OllamaEmbeddingModel(model_name=args.embedding)
    graph_store = SQLiteGraphStore(database_path=sqlite_path)
    vector_store = QdrantVectorStore(embedding_model=embedding_model, storage_path=qdrant_path)
    resolver = ConceptResolver(vector_store=vector_store, semantic_threshold=args.threshold)
    compiler = KnowledgeCompiler(KnowledgeExtractor(llm), graph_store, vector_store, resolver)
    reasoner = ReasoningEngine(llm_client=llm, compiler=compiler)
    
    loader_pdf, loader_md, chunker = PDFLoader(), MarkdownLoader(), SemanticChunker(max_chars=1500)

    # Unified Path Resolution
    files = [os.path.join(args.path, f) for f in os.listdir(args.path) if os.path.isfile(os.path.join(args.path, f))]
    glossary_path = next((f for f in files if f.lower().endswith("glossary.md")), None)
    questions_path = next((f for f in files if f.lower().endswith("questions.md")), None)
    dataset_paths = [f for f in files if f not in [glossary_path, questions_path] and f.lower().endswith((".md", ".pdf"))]

    if glossary_path:
        print("\n--- Phase 1: Glossary Ingestion ---")
        process_ingestion_queue([glossary_path], loader_pdf, loader_md, chunker, compiler, graph_store, args.workers)

    if dataset_paths:
        print("\n--- Phase 2: Dataset Ingestion ---")
        process_ingestion_queue(dataset_paths, loader_pdf, loader_md, chunker, compiler, graph_store, args.workers)

    print_graph_stats(graph_store)
    stats = graph_store.get_connectivity_stats()
    export_integrity_report(stats)

    if args.self_heal:
        # Placeholder for Self-Healing Module implementation
        from pipeline.self_healing import SelfHealingEngine
        healer = SelfHealingEngine(llm, compiler, graph_store)
        healer.heal()
        print_graph_stats(graph_store)

    if questions_path:
        run_batch_queries(reasoner, questions_path)
    else:
        run_interactive_loop(reasoner)


if __name__ == "__main__":
    main()