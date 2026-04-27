"""
Command-line runner utilities and orchestrator functions.
Handles ingestion queues, interactive reasoning loops, integrity reporting, and progress tracking.
"""
import hashlib
import json
import os
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime
from pathlib import Path
from typing import List, Dict, Any

from tqdm import tqdm

from pipeline.compile import KnowledgeCompiler
from reasoner import ReasoningEngine
from graph.sqlite_store import SQLiteGraphStore
from ingestion.chunker import SemanticChunker
from ingestion.pdf_loader import PDFLoader
from ingestion.md_loader import MarkdownLoader


def export_integrity_report(stats: Dict[str, Any], output_path: str) -> None:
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
    
    history = []
    if os.path.exists(output_path):
        try:
            with open(output_path, "r", encoding="utf-8") as file_handle:
                history = json.load(file_handle)
                if not isinstance(history, list):
                    history = []
        except (json.JSONDecodeError, OSError):
            pass
            
    history.append(report_entry)
    
    with open(output_path, "w", encoding="utf-8") as file_handle:
        json.dump(history, file_handle, indent=2)
        
    print(f"[REPORT] Integrity snapshot saved to {output_path}")


def calculate_file_hash(file_path: str) -> str:
    hash_md5 = hashlib.md5()
    with open(file_path, "rb") as file_handle:
        for chunk in iter(lambda: file_handle.read(4096), b""):
            hash_md5.update(chunk)
    return hash_md5.hexdigest()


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
    is_densify: bool = False
) -> None:
    for doc_path in paths:
        current_hash = calculate_file_hash(doc_path)
        file_name = Path(doc_path).name
        
        if not is_densify and graph_store.get_file_hash(doc_path) == current_hash:
            print(f"[SKIP] {file_name} (No changes).")
            continue
            
        print(f"\n[INFO] Processing {file_name}...")
        
        try:
            pages = loader_pdf.load(doc_path) if doc_path.lower().endswith(".pdf") else loader_md.load(doc_path)
            chunks = chunker.chunk_pages(pages)
            
            print(f"  [CHUNK] Created {len(chunks)} semantic segments.")
            
            with ThreadPoolExecutor(max_workers=workers) as executor:
                futures = [
                    executor.submit(compiler.compile_chunk, chunk['text'], source, lexicon, is_densify) 
                    for chunk in chunks
                ]
                
                with tqdm(total=len(chunks), desc=f"  [COMPILE] {file_name}", unit="chunk", bar_format="{l_bar}{bar}| {n_fmt}/{total_fmt} [{elapsed}<{remaining}]") as progress_bar:
                    for future in as_completed(futures):
                        future.result()
                        progress_bar.update(1)
            
            if not is_densify:
                graph_store.update_file_record(doc_path, current_hash)
                
        except Exception as error:
            print(f"  [ERROR] Failed processing {file_name}: {error}")


def run_batch_queries(reasoner: ReasoningEngine, query_file: str, lexicon: str = "") -> None:
    if not os.path.exists(query_file):
        print(f"[ERROR] Query file '{query_file}' not found.")
        return
        
    with open(query_file, "r", encoding="utf-8") as file_handle:
        queries = [line.strip() for line in file_handle if line.strip() and not line.startswith("#")]
        
    print("\n" + "="*40 + "\n BATCH REASONING MODE \n" + "="*40)
    
    for index, question in enumerate(queries, start=1):
        print(f"\n[?] Question {index}/{len(queries)}: {question}")
        start_time = time.perf_counter()
        answer = reasoner.ask(question, lexicon=lexicon, strict_mode=True)
        elapsed_time = time.perf_counter() - start_time
        print(f"[!] ANSWER ({elapsed_time:.2f}s):\n{answer.get('answer', 'No answer generated.')}")


def run_interactive_loop(reasoner: ReasoningEngine, lexicon: str = "") -> None:
    print("\n" + "="*40 + "\n INTERACTIVE REASONING MODE \n" + "="*40)
    
    while True:
        try:
            question = input("\n[?] Ask a question (or 'quit'): ").strip()
            if question.lower() in ["exit", "quit", "q"]: 
                break
            if not question: 
                continue
                
            start_time = time.perf_counter()
            answer = reasoner.ask(question, lexicon=lexicon, strict_mode=True)
            elapsed_time = time.perf_counter() - start_time
            print(f"\n[!] ANSWER ({elapsed_time:.2f}s):\n{answer.get('answer', 'No answer generated.')}")
            
        except KeyboardInterrupt: 
            break


def print_graph_stats(graph_store: SQLiteGraphStore) -> None:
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