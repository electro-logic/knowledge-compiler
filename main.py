import os
import logging

# MUST come before importing anything from transformers or sentence_transformers
os.environ["TRANSFORMERS_VERBOSITY"] = "error"
os.environ["TOKENIZERS_PARALLELISM"] = "false"

# Specifically silence the modeling sharding warning
logging.getLogger("transformers.modeling_utils").setLevel(logging.ERROR)

import argparse
import hashlib
import shutil
import time
from typing import List, Optional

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

os.environ["TOKENIZERS_PARALLELISM"] = "false"
os.environ["TRANSFORMERS_VERBOSITY"] = "error"


def calculate_file_hash(file_path: str) -> str:
    hash_md5 = hashlib.md5()
    with open(file_path, "rb") as f:
        for chunk in iter(lambda: f.read(4096), b""):
            hash_md5.update(chunk)
    return hash_md5.hexdigest()


def clear_database_state(sqlite_path: str, qdrant_path: str) -> None:
    if os.path.exists(sqlite_path):
        os.remove(sqlite_path)
    if os.path.isdir(qdrant_path):
        shutil.rmtree(qdrant_path)
    print("\n[INFO] Cleaned previous database state (--rebuild).")


def get_pdf_files(input_path: str) -> List[str]:
    import glob
    if os.path.isfile(input_path):
        return [input_path]
    if os.path.isdir(input_path):
        return glob.glob(os.path.join(input_path, "*.pdf"))
    return []


def run_interactive_loop(reasoner: ReasoningEngine) -> None:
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
    parser.add_argument("--input", type=str, help="Path to input PDF or directory")
    parser.add_argument("--provider", type=str, default="ollama", help="LLM provider")
    parser.add_argument("--model", type=str, default="llama3.2:3b", help="Model name (default: llama3.2:3b)")
    parser.add_argument("--rebuild", action="store_true", help="Force database rebuild")
    args = parser.parse_args()

    sqlite_db_path = "knowledge_compiler.db"
    qdrant_db_path = "./qdrant_data"

    if args.rebuild:
        clear_database_state(sqlite_db_path, qdrant_db_path)

    # Service Initialization Profiling
    init_start = time.perf_counter()
    llm = get_llm(provider=args.provider, model=args.model)
    extractor = KnowledgeExtractor(llm)
    embedding_model = BGEEmbeddingModel()
    graph_store = SQLiteGraphStore(database_path=sqlite_db_path)
    vector_store = QdrantVectorStore(embedding_model=embedding_model, storage_path=qdrant_db_path)
    resolver = ConceptResolver(vector_store=vector_store, semantic_threshold=0.93)

    compiler = KnowledgeCompiler(extractor, graph_store, vector_store, resolver)
    reasoner = ReasoningEngine(llm_client=llm, compiler=compiler)
    print(f"[PROFILE] Services initialized in {time.perf_counter() - init_start:.2f}s")

    if args.input:
        pdf_files = get_pdf_files(args.input)
        if not pdf_files:
            print(f"\n[ERROR] No PDF files found in {args.input}")
            return

        loader = PDFLoader()
        chunker = SemanticChunker(max_chars=1500)

        total_ingest_start = time.perf_counter()
        for pdf_path in pdf_files:
            hash_start = time.perf_counter()
            current_hash = calculate_file_hash(pdf_path)
            stored_hash = graph_store.get_file_hash(pdf_path)
            
            if current_hash == stored_hash:
                print(f"[SKIP] {pdf_path} (Hash check: {time.perf_counter() - hash_start:.4f}s)")
                continue

            print(f"\n[INFO] Compiling {pdf_path}...")
            try:
                # Load Profile
                load_start = time.perf_counter()
                pages = loader.load(pdf_path)
                load_time = time.perf_counter() - load_start
                
                # Chunk Profile
                chunk_start = time.perf_counter()
                chunks = chunker.chunk_pages(pages)
                chunk_time = time.perf_counter() - chunk_start
                
                print(f"[PROFILE] Load: {load_time:.2f}s | Chunk: {chunk_time:.2f}s ({len(chunks)} chunks)")
                
                # Compilation Profile
                comp_start = time.perf_counter()
                compiler.compile_document(chunks)
                comp_time = time.perf_counter() - comp_start
                
                print(f"[PROFILE] Compilation: {comp_time:.2f}s (Avg: {comp_time/len(chunks):.2f}s/chunk)")
                
                graph_store.update_file_record(pdf_path, current_hash)
            except Exception as error:
                print(f"[ERROR] Failed to process {pdf_path}: {error}")
        
        print(f"\n===== INGESTION COMPLETE ({time.perf_counter() - total_ingest_start:.2f}s total) =====")
    else:
        if not os.path.exists(sqlite_db_path):
            print("\n[ERROR] No existing database found. Provide --input for initial ingestion.")
            return
        print("\n[INFO] No input provided. Using existing database.")

    print(f"Graph Status: {graph_store.stats()}")
    run_interactive_loop(reasoner)


if __name__ == "__main__":
    main()