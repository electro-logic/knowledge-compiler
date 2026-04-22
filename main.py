"""
CLI entry point for the Knowledge Compiler.
Implements parallel chunk extraction, file hashing, performance profiling,
and both interactive and batch reasoning modes.
"""

import argparse
import hashlib
import os
import shutil
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from typing import List, Dict, Any

from llm_client import get_llm
from extraction.extractor import KnowledgeExtractor
from pipeline.compile import KnowledgeCompiler
from reasoner import ReasoningEngine

from graph.sqlite_store import SQLiteGraphStore
from vector.qdrant_store import QdrantVectorStore
from vector.embeddings import BGEEmbeddingModel
from graph.resolver import ConceptResolver

from ingestion.chunker import SemanticChunker
from ingestion.pdf_loader import PDFLoader
from ingestion.md_loader import MarkdownLoader

os.environ["TOKENIZERS_PARALLELISM"] = "false"
os.environ["TRANSFORMERS_VERBOSITY"] = "error"


def calculate_file_hash(file_path: str) -> str:
    """Computes MD5 hash to detect file changes."""
    hash_md5 = hashlib.md5()
    with open(file_path, "rb") as f:
        for chunk in iter(lambda: f.read(4096), b""):
            hash_md5.update(chunk)
    return hash_md5.hexdigest()


def clear_database_state(sqlite_path: str, qdrant_path: str) -> None:
    """Removes existing DB files for a fresh build."""
    if os.path.exists(sqlite_path):
        os.remove(sqlite_path)
    if os.path.isdir(qdrant_path):
        shutil.rmtree(qdrant_path)
    print("\n[INFO] Cleaned previous database state (--rebuild).")


def get_documents(input_path: str) -> List[str]:
    """Retrieves PDF and Markdown paths from a file or directory."""
    import glob
    if os.path.isfile(input_path):
        return [input_path]
    if os.path.isdir(input_path):
        pdfs = glob.glob(os.path.join(input_path, "*.pdf"))
        mds = glob.glob(os.path.join(input_path, "*.md"))
        return pdfs + mds
    return []


def run_batch_queries(reasoner: ReasoningEngine, query_file: str) -> None:
    """Automated testing mode: reads questions from a file and runs them."""
    if not os.path.exists(query_file):
        print(f"\n[ERROR] Query file '{query_file}' not found.")
        return

    print("\n" + "="*40)
    print("      BATCH REASONING MODE      ")
    print("="*40)

    with open(query_file, "r", encoding="utf-8") as f:
        queries = [line.strip() for line in f if line.strip() and not line.startswith("#")]

    total_start = time.perf_counter()
    for i, question in enumerate(queries):
        print(f"\n[?] Question {i+1}/{len(queries)}: {question}")
        start_time = time.perf_counter()
        
        try:
            answer = reasoner.ask(question)
            latency = time.perf_counter() - start_time
            print(f"[!] ANSWER ({latency:.2f}s):\n{answer}")
        except Exception as error:
            print(f"[ERROR] Reasoning failed: {error}")
            
    print(f"\n===== BATCH COMPLETE ({time.perf_counter() - total_start:.2f}s) =====")


def run_interactive_loop(reasoner: ReasoningEngine) -> None:
    """Main terminal interface for querying the knowledge graph."""
    print("\n" + "="*40)
    print("      INTERACTIVE REASONING ENGINE      ")
    print("="*40)
    print("Type 'exit' or 'quit' to stop.")
    
    while True:
        try:
            user_question = input("\n[?] Ask a question: ").strip()
            if user_question.lower() in ["exit", "quit"]:
                break
            if not user_question:
                continue
                
            start_time = time.perf_counter()
            answer = reasoner.ask(user_question)
            latency = time.perf_counter() - start_time
            
            print(f"\n[!] ANSWER ({latency:.2f}s):\n{answer}")
        except KeyboardInterrupt:
            break
        except Exception as error:
            print(f"\n[ERROR] Reasoning failed: {error}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Knowledge Compiler Pipeline")
    parser.add_argument("--input", type=str, help="Path to input PDF/MD or directory")
    parser.add_argument("--provider", type=str, default="ollama", help="LLM provider")
    parser.add_argument("--model", type=str, default="mistral-nemo:12b", help="Model name")
    parser.add_argument("--workers", type=int, default=3, help="Parallel extraction workers")
    parser.add_argument("--rebuild", action="store_true", help="Force database rebuild")
    parser.add_argument("--queries", type=str, help="Path to a text file with questions for batch testing")
    args = parser.parse_args()

    sqlite_db_path = "knowledge_compiler.db"
    qdrant_db_path = "./qdrant_data"

    if args.rebuild:
        clear_database_state(sqlite_db_path, qdrant_db_path)

    # Profiling: Service Initialization
    init_start = time.perf_counter()
    llm = get_llm(provider=args.provider, model=args.model)
    extractor = KnowledgeExtractor(llm)
    embedding_model = BGEEmbeddingModel()
    graph_store = SQLiteGraphStore(database_path=sqlite_db_path)
    vector_store = QdrantVectorStore(embedding_model=embedding_model, storage_path=qdrant_db_path)
    
    # THRESHOLD LOWERED TO 0.80 TO FIX THE 'ISLAND' PROBLEM
    resolver = ConceptResolver(vector_store=vector_store, semantic_threshold=0.80)

    compiler = KnowledgeCompiler(extractor, graph_store, vector_store, resolver)
    reasoner = ReasoningEngine(llm_client=llm, compiler=compiler)
    print(f"[PROFILE] Services initialized in {time.perf_counter() - init_start:.2f}s")

    if args.input:
        documents = get_documents(args.input)
        if not documents:
            print(f"\n[ERROR] No documents found in {args.input}")
            return

        pdf_loader = PDFLoader()
        md_loader = MarkdownLoader()
        chunker = SemanticChunker(max_chars=1500)
        total_ingest_start = time.perf_counter()

        for doc_path in documents:
            hash_start = time.perf_counter()
            current_hash = calculate_file_hash(doc_path)
            stored_hash = graph_store.get_file_hash(doc_path)
            
            if current_hash == stored_hash:
                print(f"[SKIP] {doc_path} (Hash check: {time.perf_counter() - hash_start:.4f}s)")
                continue

            print(f"\n[INFO] Processing {doc_path}...")
            try:
                load_start = time.perf_counter()
                
                if doc_path.lower().endswith(".pdf"):
                    pages = pdf_loader.load(doc_path)
                elif doc_path.lower().endswith(".md"):
                    pages = md_loader.load(doc_path)
                else:
                    continue

                load_time = time.perf_counter() - load_start
                
                chunk_start = time.perf_counter()
                chunks = chunker.chunk_pages(pages)
                chunk_time = time.perf_counter() - chunk_start
                
                print(f"[PROFILE] Load: {load_time:.2f}s | Chunk: {chunk_time:.2f}s ({len(chunks)} chunks)")
                
                # Parallel Extraction Phase
                comp_start = time.perf_counter()
                with ThreadPoolExecutor(max_workers=args.workers) as executor:
                    futures = {executor.submit(compiler.compile_chunk, c['text']): i for i, c in enumerate(chunks)}
                    for future in as_completed(futures):
                        idx = futures[future]
                        try:
                            future.result()
                            print(f"  [OK] Chunk {idx + 1}/{len(chunks)} complete.")
                        except Exception as e:
                            print(f"  [ERROR] Chunk {idx + 1} failed: {e}")
                
                comp_time = time.perf_counter() - comp_start
                print(f"[PROFILE] Total Compilation: {comp_time:.2f}s")
                
                graph_store.update_file_record(doc_path, current_hash)
            except Exception as error:
                print(f"[ERROR] Failed to process {doc_path}: {error}")
        
        print(f"\n===== INGESTION COMPLETE ({time.perf_counter() - total_ingest_start:.2f}s) =====")
    else:
        if not os.path.exists(sqlite_db_path):
            print("\n[ERROR] No database found. Run with --input first.")
            return
        print("\n[INFO] No input provided. Using existing database.")

    print(f"Graph Status: {graph_store.stats()}")
    
    # Switch between batch and interactive mode
    if args.queries:
        run_batch_queries(reasoner, args.queries)
    else:
        run_interactive_loop(reasoner)


if __name__ == "__main__":
    main()