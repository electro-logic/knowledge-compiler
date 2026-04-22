"""
Orchestrates the extraction, resolution, and storage of hardware knowledge.
Supports threaded execution and detailed profiling for the compilation pipeline.
"""

import time
import logging
from typing import List, Dict, Any, Optional

from extraction.extractor import KnowledgeExtractor
from ir.schema import IRBatch

class KnowledgeCompiler:
    def __init__(
        self,
        extractor: KnowledgeExtractor,
        graph_store: Any,
        vector_store: Any,
        resolver: Any
    ) -> None:
        self.extractor = extractor
        self.graph_store = graph_store
        self.vector_store = vector_store
        self.resolver = resolver
        self.logger = logging.getLogger(__name__)

    def compile_chunk(self, chunk_text: str) -> IRBatch:
        """
        Processes a single text chunk: extracts IR, resolves concepts, and persists data.
        Designed to be thread-safe for parallel execution in the main pipeline.
        """
        try:
            # Step 1: LLM Extraction
            # This handles mapping hardware concepts like "Two-Process" [cite: 73] 
            # and failures like "Latch Inference"[cite: 512].
            extract_start = time.perf_counter()
            extracted_batch: IRBatch = self.extractor.extract(chunk_text)
            extract_time = time.perf_counter() - extract_start

            # Step 2: Semantic Resolution & Persistence
            # Concepts are resolved via vector similarity[cite: 487].
            process_start = time.perf_counter()
            
            # Resolve and add Concepts
            for concept in extracted_batch.concepts:
                existing_id = self.resolver.resolve(concept)
                if not existing_id:
                    self.graph_store.add_concept(concept)
                    self.vector_store.add_concept(concept)

            # Add Patterns (e.g., Synchronizer Chains for Metastability [cite: 88, 562])
            for pattern in extracted_batch.patterns:
                self.graph_store.add_pattern(pattern)
                self.vector_store.add_pattern(pattern)

            # Add Failures (e.g., Incomplete Sensitivity Lists )
            for failure in extracted_batch.failures:
                self.graph_store.add_failure(failure)
                self.vector_store.add_failure(failure)

            # Add Evidence (Traceable text spans from source documents [cite: 1, 473])
            for evidence in extracted_batch.evidence:
                self.graph_store.add_evidence(evidence)

            # Add Relations (Causal and structural links in the KG)
            for relation in extracted_batch.relations:
                self.graph_store.add_relation(relation)
            
            process_time = time.perf_counter() - process_start
            
            # Per-chunk profiling feedback for the CLI
            print(f"    [CHUNK INFO] Extracted: {len(extracted_batch.concepts)} concepts, "
                  f"{len(extracted_batch.relations)} relations | "
                  f"LLM: {extract_time:.2f}s | Store: {process_time:.2f}s")

            return extracted_batch

        except Exception as error:
            self.logger.error(f"Failed to compile chunk: {error}")
            raise

    def compile_document(self, chunks: List[Dict[str, Any]]) -> List[IRBatch]:
        """
        Compiles a list of chunks sequentially. 
        Note: Parallelization is typically handled at the caller level (e.g., main.py).
        """
        compiled_results: List[IRBatch] = []
        for index, chunk in enumerate(chunks):
            text = chunk.get("text", "")
            if text:
                result = self.compile_chunk(text)
                compiled_results.append(result)
        return compiled_results

    def query(self, search_text: str) -> Dict[str, Any]:
        """
        Executes hybrid retrieval combining vector similarity and graph context.
        """
        try:
            expanded_results = self.vector_store.semantic_expand(
                query=search_text,
                graph_store=self.graph_store,
                top_k=5
            )
            return expanded_results or {"message": "No structured results found."}
        except Exception as error:
            self.logger.error(f"Query execution failed: {error}")
            raise