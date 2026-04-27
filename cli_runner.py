# FILE: cli_runner.py
"""
Minimalist CLI Runner for Knowledge Compiler.
v4.5: Implemented Weighted Integration Stats and Consensus Anchor reporting.
"""
import hashlib
import json
import os
import time
import sqlite3
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime
from pathlib import Path
from typing import List, Dict, Any, Tuple

from tqdm import tqdm

from pipeline.compile import KnowledgeCompiler
from reasoner import ReasoningEngine
from graph.sqlite_store import SQLiteGraphStore
from ingestion.chunker import SemanticChunker
from ingestion.pdf_loader import PDFLoader
from ingestion.md_loader import MarkdownLoader


def export_integrity_report(stats: Dict[str, Any], output_path: str) -> None:
    """Saves a weighted integrity snapshot for historical tracking."""
    report_entry = {
        "timestamp": datetime.now().isoformat(),
        "metrics": {
            "total_nodes": stats["total_nodes"],
            "total_edges": stats["total_edges"],
            "avg_consensus_weight": round(stats.get("avg_weight", 1.0), 4),
            "graph_density": round(stats["density"], 6),
            "connectivity_ratio": round(stats["connected_count"] / stats["total_nodes"], 4) if stats["total_nodes"] > 0 else 0
        }
    }
    
    history = []
    if os.path.exists(output_path):
        try:
            with open(output_path, "r", encoding="utf-8") as f:
                history = json.load(f)
                if not isinstance(history, list): history = []
        except (json.JSONDecodeError, OSError): pass
            
    history.append(report_entry)
    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(history, f, indent=2)
        
    print(f"[REPORT] Weighted integrity snapshot saved to {output_path}")


def calculate_file_hash(file_path: str) -> str:
    """Generates MD5 hash for incremental ingestion tracking."""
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
    is_densify: bool = False
) -> None:
    """Manages Phase-level ingestion with real-time context telemetry."""
    all_chunks = []
    for doc_path in paths:
        f_hash = calculate_file_hash(doc_path)
        if not is_densify and graph_store.get_file_hash(doc_path) == f_hash:
            continue
            
        pages = loader_pdf.load(doc_path) if doc_path.lower().endswith(".pdf") else loader_md.load(doc_path)
        chunks = chunker.chunk_pages(pages)
        for c in chunks:
            c.update({'doc_name': Path(doc_path).name, 'doc_path': doc_path, 'doc_hash': f_hash})
        all_chunks.extend(chunks)

    if not all_chunks:
        print(f"[INFO] Phase {source.upper()}: No changes detected.")
        return

    compiler.reset_stats()
    desc = f"  [COMPILE] {source.upper()}"
    processed_files = set()
    
    with tqdm(total=len(all_chunks), desc=desc, unit="chunk", leave=True) as pbar:
        with ThreadPoolExecutor(max_workers=workers) as executor:
            futures = {
                executor.submit(compiler.compile_chunk, c['text'], source, lexicon, is_densify): c 
                for c in all_chunks
            }
            
            for future in as_completed(futures):
                try:
                    batch = future.result() 
                    pbar.update(1)
                    
                    usage = batch.metadata.get("usage_pct", 0) if hasattr(batch, 'metadata') else 0
                    color = "\033[93m" if usage > 90 else "" 
                    pbar.set_postfix_str(f"Ctx: {color}{usage:.0f}% \033[0m")

                    if usage > 95:
                        tqdm.write(f"\n  [WARNING] Context Critical ({usage:.1f}%) in {futures[future]['doc_name']}.")
                    
                    processed_files.add((futures[future]['doc_path'], futures[future]['doc_hash']))
                except Exception as e:
                    tqdm.write(f"  [ERROR] Chunk failed: {e}")

    if not is_densify:
        for path, f_hash in processed_files:
            graph_store.update_file_record(path, f_hash)

    stats = compiler.stats
    rate = (stats["edges_dropped"] / stats["edges_processed"] * 100) if stats["edges_processed"] > 0 else 0
    print(f"  [ONTOLOGY] Cleaned {stats['edges_dropped']} relations ({rate:.1f}% drop rate).")


def print_graph_stats(graph_store: SQLiteGraphStore) -> None:
    """Displays weighted consensus metrics and high-trust anchors."""
    stats = graph_store.get_connectivity_stats()
    
    # --- CALCULATE WEIGHTED METRICS ---
    with sqlite3.connect(graph_store.db_path) as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT AVG(weight), COUNT(*) FROM edges WHERE weight > 1.2")
        avg_weight, high_trust_count = cursor.fetchone()
        
        cursor.execute("""
            SELECT source, relation, target, weight, citation_count 
            FROM edges ORDER BY weight DESC LIMIT 5
        """)
        anchors = cursor.fetchall()

    print("\n" + "="*40 + "\n       WEIGHTED INTEGRATION STATS\n" + "="*40)
    print(f"Total Nodes:      {stats['total_nodes']}")
    print(f"Total Edges:      {stats['total_edges']}")
    print(f"Graph Density:    {stats['density']:.4f}")
    print("-" * 40)
    print(f"Avg Consensus:    {avg_weight:.2f}" if avg_weight else "Avg Consensus:    1.00")
    print(f"High-Trust Edges: {high_trust_count or 0}")
    print(f"Connected Nodes:  {stats['connected_count']}")
    print(f"Isolated Nodes:   {stats['isolated_count']}")
    
    if anchors:
        print("\n[⚓] TOP CONSENSUS ANCHORS (High Truth):")
        for src, rel, tgt, w, c in anchors:
            print(f"  - [{src}] --{rel}--> [{tgt}] (Wt: {w:.2f}, Cites: {c})")
            
    print("="*40 + "\n")


def run_batch_queries(reasoner: ReasoningEngine, query_file: str, lexicon: str = "") -> None:
    """Executes a suite of questions against the Reasoner."""
    if not os.path.exists(query_file): return
    with open(query_file, "r", encoding="utf-8") as f:
        queries = [l.strip() for l in f if l.strip() and not l.startswith("#")]
        
    print("\n" + "="*40 + "\n BATCH REASONING MODE \n" + "="*40)
    for i, q in enumerate(queries, start=1):
        print(f"\n[?] Question {i}/{len(queries)}: {q}")
        start = time.perf_counter()
        answer = reasoner.ask(q, lexicon=lexicon, strict_mode=True)
        print(f"\n[!] ANSWER ({time.perf_counter() - start:.2f}s):\n{answer.get('answer')}")


def run_interactive_loop(reasoner: ReasoningEngine, lexicon: str = "") -> None:
    """Interactive CLI loop for on-demand engineering reasoning."""
    print("\n" + "="*40 + "\n INTERACTIVE REASONING MODE \n" + "="*40)
    while True:
        try:
            q = input("\n[?] Ask a question (or 'quit'): ").strip()
            if q.lower() in ["exit", "quit", "q"]: break
            if not q: continue
            start = time.perf_counter()
            answer = reasoner.ask(q, lexicon=lexicon, strict_mode=True)
            print(f"\n[!] ANSWER ({time.perf_counter() - start:.2f}s):\n{answer.get('answer')}")
        except KeyboardInterrupt: break