"""
Orchestrates knowledge extraction and incremental learning via canonicalization.
"""

import time
from typing import List, Dict, Any
from extraction.extractor import KnowledgeExtractor
from graph.canonicalizer import Canonicalizer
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
        self.canonicalizer = Canonicalizer(graph_store, vector_store)

    def compile_chunk(self, chunk_text: str) -> IRBatch:
        try:
            # 1. Extraction
            extract_start = time.perf_counter()
            extracted_batch: IRBatch = self.extractor.extract(chunk_text)
            extract_time = time.perf_counter() - extract_start

            # 2. Resolution & Incremental Storage
            process_start = time.perf_counter()
            
            for concept in extracted_batch.concepts:
                existing_id = self.resolver.resolve(concept)
                if existing_id:
                    # Enrich instead of skip
                    self.canonicalizer.merge_nodes(existing_id, concept)
                else:
                    self.graph_store.add_concept(concept)
                    self.vector_store.add_concept(concept)

            # Standard addition for other node types
            for pattern in extracted_batch.patterns:
                self.graph_store.add_pattern(pattern)
                self.vector_store.add_pattern(pattern)

            for failure in extracted_batch.failures:
                # Failures like 'Unintended Latch Inference' [cite: 512, 527]
                # could also be canonicalized in the future.
                self.graph_store.add_failure(failure)
                self.vector_store.add_failure(failure)

            for evidence in extracted_batch.evidence:
                self.graph_store.add_evidence(evidence)

            for relation in extracted_batch.relations:
                self.graph_store.add_relation(relation)
            
            process_time = time.perf_counter() - process_start
            print(f"    [CHUNK INFO] Extracted: {len(extracted_batch.concepts)} concepts | LLM: {extract_time:.2f}s | Store: {process_time:.2f}s")

            return extracted_batch

        except Exception as error:
            raise RuntimeError(f"Compilation failed: {error}")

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