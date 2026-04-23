"""
Command-line runner utilities and orchestrator functions.
Handles ingestion queues, interactive reasoning loops, and integrity reporting.
v4.0: Added Multi-Pass Densification support and Hash Override.
"""

import hashlib
import json
import os
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime
from typing import List, Dict, Any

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
            with open(output_path, "r", encoding="utf-8") as f:
                history = json.load(f)
                if not isinstance(history, list):
                    history = []
        except (json.JSONDecodeError, OSError):
            pass
            
    history.append(report_entry)
    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(history, f, indent=2)
        
    print(f"[REPORT] Integrity snapshot saved to {output_path}")


def calculate_file_hash(file_path: str) -> str:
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
    workers: int,
    source: str = "dataset",
    lexicon: str = "",
    is_densify: bool = False  # <-- NEW: Densification Flag
) -> None:
    for doc_path in paths:
        current_hash = calculate_file_hash(doc_path)
        
        # --- NEW: HASH OVERRIDE FOR DENSIFICATION ---
        # If we are densifying, we WANT to re-process files we've already seen.
        if not is_densify and graph_store.get_file_hash(doc_path) == current_hash:
            print(f"[SKIP] {doc_path} (No changes).")
            continue
        # --------------------------------------------
            
        print(f"\n[INFO] Processing {doc_path}...")
        try:
            pages = loader_pdf.load(doc_path) if doc_path.lower().endswith(".pdf") else loader_md.load(doc_path)
            chunks = chunker.chunk_pages(pages)
            print(f"  [CHUNK] Created {len(chunks)} segments.")
            
            with ThreadPoolExecutor(max_workers=workers) as executor:
                # --- NEW: PASS DENSIFY FLAG TO COMPILER ---
                futures = [
                    executor.submit(compiler.compile_chunk, c['text'], source, lexicon, is_densify) 
                    for c in chunks
                ]
                # ------------------------------------------
                
                for i, future in enumerate(as_completed(futures)):
                    future.result()
                    print(f"    [OK] Segment {i + 1}/{len(chunks)} merged.")
                    
            # Only update the hash if we are doing a standard pass (Pass 1).
            # We don't want a failed densification pass to corrupt the file state.
            if not is_densify:
                graph_store.update_file_record(doc_path, current_hash)
                
        except Exception as error:
            print(f"  [ERROR] Failed processing {doc_path}: {error}")


def run_batch_queries(reasoner: ReasoningEngine, query_file: str, lexicon: str = "") -> None:
    if not os.path.exists(query_file):
        print(f"[ERROR] Query file '{query_file}' not found.")
        return
        
    with open(query_file, "r", encoding="utf-8") as f:
        queries = [line.strip() for line in f if line.strip() and not line.startswith("#")]
        
    print("\n" + "="*40 + "\n BATCH REASONING MODE \n" + "="*40)
    for i, question in enumerate(queries):
        print(f"\n[?] Question {i+1}/{len(queries)}: {question}")
        start = time.perf_counter()
        answer = reasoner.ask(question, lexicon=lexicon, strict_mode=True)
        print(f"[!] ANSWER ({time.perf_counter() - start:.2f}s):\n{answer}")


def run_interactive_loop(reasoner: ReasoningEngine, lexicon: str = "") -> None:
    print("\n" + "="*40 + "\n INTERACTIVE REASONING MODE \n" + "="*40)
    while True:
        try:
            question = input("\n[?] Ask a question (or 'quit'): ").strip()
            if question.lower() in ["exit", "quit", "q"]: 
                break
            if not question: 
                continue
                
            start = time.perf_counter()
            answer = reasoner.ask(question, lexicon=lexicon, strict_mode=True)
            print(f"\n[!] ANSWER ({time.perf_counter() - start:.2f}s):\n{answer}")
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