# FILE: cli_runner.py
"""
Minimalist CLI Runner for Knowledge Compiler.
v4.7: Added seamless injection for pre-extracted Cloud JSON datasets.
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
    all_tasks = []
    
    # 1. Prepare unified queue (Raw Text Chunks + Pre-Extracted JSON)
    for doc_path in paths:
        current_hash = calculate_file_hash(doc_path)
        if not is_densify and graph_store.get_file_hash(doc_path) == current_hash:
            continue
            
        # v4.7: Bypass chunking for injected Cloud JSON datasets
        if doc_path.lower().endswith(".json"):
            try:
                with open(doc_path, "r", encoding="utf-8") as f:
                    cloud_data = json.load(f)
                all_tasks.append({
                    "is_json": True,
                    "data": cloud_data,
                    "doc_name": Path(doc_path).name,
                    "doc_path": doc_path,
                    "doc_hash": current_hash
                })
            except Exception as e:
                print(f"  [ERROR] Failed to load JSON {Path(doc_path).name}: {e}")
        else:
            pages = loader_pdf.load(doc_path) if doc_path.lower().endswith(".pdf") else loader_md.load(doc_path)
            chunks = chunker.chunk_pages(pages)
            for c in chunks:
                c['is_json'] = False
                c['doc_name'] = Path(doc_path).name
                c['doc_path'] = doc_path
                c['doc_hash'] = current_hash
            all_tasks.extend(chunks)

    if not all_tasks:
        print(f"[INFO] Phase {source.upper()}: No changes detected.")
        return

    compiler.reset_stats()
    desc = f"  [COMPILE] {source.upper()}"
    processed_files = set()
    
    # 2. Unified execution pool
    with tqdm(total=len(all_tasks), desc=desc, unit="task", leave=True) as pbar:
        with ThreadPoolExecutor(max_workers=workers) as executor:
            futures = {}
            for task in all_tasks:
                if task.get("is_json"):
                    future = executor.submit(compiler.compile_pre_extracted_batch, task["data"], "cloud_dataset")
                else:
                    future = executor.submit(compiler.compile_chunk, task['text'], source, lexicon, is_densify)
                futures[future] = task
            
            for future in as_completed(futures):
                try:
                    batch = future.result() 
                    pbar.update(1)
                    
                    usage = batch.metadata.get("usage_pct", 0) if hasattr(batch, 'metadata') else 0
                    status_color = "\033[93m" if usage > 90 else "" 
                    pbar.set_postfix_str(f"Ctx: {status_color}{usage:.0f}% \033[0m")

                    if usage > 95:
                        doc = futures[future]['doc_name']
                        tqdm.write(f"\n  [WARNING] Context Critical ({usage:.1f}%) in {doc}. Data loss likely!")
                    
                    chunk_meta = futures[future]
                    processed_files.add((chunk_meta['doc_path'], chunk_meta['doc_hash']))

                except Exception as e:
                    tqdm.write(f"  [ERROR] Task failed for {futures[future]['doc_name']}: {e}")

    if not is_densify:
        for path, f_hash in processed_files:
            graph_store.update_file_record(path, f_hash)

    stats = compiler.stats
    drop_rate = (stats["edges_dropped"] / stats["edges_processed"] * 100) if stats["edges_processed"] > 0 else 0
    print(f"  [ONTOLOGY] Cleaned {stats['edges_dropped']} relations ({drop_rate:.1f}% drop rate).")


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
        # v6.1 FIX: Removed obsolete strict_mode=True
        answer = reasoner.ask(question, lexicon=lexicon) 
        elapsed_time = time.perf_counter() - start_time
        print(f"\n[!] ANSWER ({elapsed_time:.2f}s):\n{answer.get('answer', 'No answer generated.')}")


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
            # v6.1 FIX: Removed obsolete strict_mode=True
            answer = reasoner.ask(question, lexicon=lexicon)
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