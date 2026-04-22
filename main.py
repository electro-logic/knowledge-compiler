"""
Main orchestrator for the Knowledge Compiler.
Handles CLI arguments, multi-phase ingestion, and reasoning execution with dynamic embedding support.
"""

import argparse
import hashlib
import json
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

os.environ["TOKENIZERS_PARALLELISM"] = "false"


def check_and_pull_model(model_name: str) -> None:
    """Verifies if the model exists in Ollama and pulls it with streaming progress if missing."""
    base_url = "http://localhost:11434"
    try:
        tags_response = requests.get(f"{base_url}/api/tags", timeout=10)
        tags_response.raise_for_status()
        local_models = [m["name"] for m in tags_response.json().get("models", [])]

        if model_name in local_models or f"{model_name}:latest" in local_models:
            return

        print(f"[INFO] Model '{model_name}' not found. Pulling from Ollama...")
        with requests.post(f"{base_url}/api/pull", json={"name": model_name}, stream=True) as response:
            response.raise_for_status()
            for line in response.iter_lines():
                if line:
                    status = json.loads(line)
                    if "completed" in status and "total" in status:
                        pct = (status["completed"] / status["total"]) * 100
                        print(f"\r[DOWNLOAD] {model_name}: {pct:.2f}%", end="")
                    elif "status" in status:
                        print(f"\r[STATUS] {status['status']}...", end="")
        print("\n[OK] Model ready.")
    except Exception as e:
        print(f"\n[WARNING] Model verification failed for '{model_name}': {e}")


def calculate_file_hash(file_path: str) -> str:
    """Computes MD5 hash to detect file changes for incremental ingestion."""
    hash_md5 = hashlib.md5()
    with open(file_path, "rb") as f:
        for chunk in iter(lambda: f.read(4096), b""):
            hash_md5.update(chunk)
    return hash_md5.hexdigest()


def get_document_paths(path: str) -> List[str]:
    """Resolves a directory or file path into a list of supported document paths."""
    import glob
    if not path:
        return []
    if os.path.isfile(path):
        return [path]
    if os.path.isdir(path):
        pdfs = glob.glob(os.path.join(path, "*.pdf"))
        mds = glob.glob(os.path.join(path, "*.md"))
        return sorted(pdfs + mds)
    return []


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
                futures = {executor.submit(compiler.compile_chunk, c['text']): i for i, c in enumerate(chunks)}
                for future in as_completed(futures):
                    idx = futures[future]
                    future.result()
                    print(f"    [OK] Segment {idx + 1}/{len(chunks)} merged.")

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


def main() -> None:
    parser = argparse.ArgumentParser(description="Knowledge Compiler CLI")
    parser.add_argument("--input", type=str, help="Primary dataset folder or file")
    parser.add_argument("--glossary", type=str, help="Glossary folder or file (processed first)")
    parser.add_argument("--queries", type=str, help="Path to batch questions text file")
    parser.add_argument("--model", type=str, default="mistral-nemo:12b", help="LLM for knowledge extraction")
    parser.add_argument("--embedding", type=str, default="fervent_mcclintock/Qwen3-VL-Embedding-2B:Q8_0", help="Ollama model for text embeddings")
    parser.add_argument("--workers", type=int, default=1, help="Parallel extraction workers")
    parser.add_argument("--rebuild", action="store_true", help="Delete and rebuild databases")
    args = parser.parse_args()

    sqlite_path, qdrant_path = "knowledge_compiler.db", "./qdrant_data"

    if args.rebuild:
        if os.path.exists(sqlite_path): os.remove(sqlite_path)
        if os.path.isdir(qdrant_path): shutil.rmtree(qdrant_path)
        print("[INFO] Database reset.")

    check_and_pull_model(args.model)
    check_and_pull_model(args.embedding)

    llm = get_llm(provider="ollama", model=args.model)
    embedding_model = OllamaEmbeddingModel(model_name=args.embedding)
    graph_store = SQLiteGraphStore(database_path=sqlite_path)
    vector_store = QdrantVectorStore(embedding_model=embedding_model, storage_path=qdrant_path)
    resolver = ConceptResolver(vector_store=vector_store, semantic_threshold=0.80)
    
    compiler = KnowledgeCompiler(KnowledgeExtractor(llm), graph_store, vector_store, resolver)
    reasoner = ReasoningEngine(llm_client=llm, compiler=compiler)
    
    loader_pdf, loader_md, chunker = PDFLoader(), MarkdownLoader(), SemanticChunker(max_chars=1500)

    if args.glossary:
        print("\n--- Phase 1: Glossary Ingestion (Anchors) ---")
        process_ingestion_queue(get_document_paths(args.glossary), loader_pdf, loader_md, chunker, compiler, graph_store, args.workers)

    if args.input:
        print("\n--- Phase 2: Dataset Ingestion ---")
        process_ingestion_queue(get_document_paths(args.input), loader_pdf, loader_md, chunker, compiler, graph_store, args.workers)

    if args.queries:
        run_batch_queries(reasoner, args.queries)
    else:
        run_interactive_loop(reasoner)


if __name__ == "__main__":
    main()