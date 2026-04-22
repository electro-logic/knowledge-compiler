"""
Orchestrates the extraction and storage of knowledge representations.
Includes granular performance profiling for extraction, resolution, and persistence.
"""

import time
from typing import List, Any, Dict, Optional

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

    def compile_chunk(self, chunk_text: str) -> IRBatch:
        try:
            # 1. Extraction Phase
            extract_start = time.perf_counter()
            extracted_batch: IRBatch = self.extractor.extract(chunk_text)
            extract_time = time.perf_counter() - extract_start

            # 2. Resolution and Storage Phase
            process_start = time.perf_counter()
            
            for concept in extracted_batch.concepts:
                existing_id = self.resolver.resolve(concept)
                if existing_id:
                    continue
                self.graph_store.add_concept(concept)
                self.vector_store.add_concept(concept)

            for pattern in extracted_batch.patterns:
                self.graph_store.add_pattern(pattern)
                self.vector_store.add_pattern(pattern)

            for failure in extracted_batch.failures:
                self.graph_store.add_failure(failure)
                self.vector_store.add_failure(failure)

            for evidence in extracted_batch.evidence:
                self.graph_store.add_evidence(evidence)

            for relation in extracted_batch.relations:
                self.graph_store.add_relation(relation)
            
            process_time = time.perf_counter() - process_start
            print(f"  [CHUNK PROFILE] Extraction: {extract_time:.2f}s | Resolve/Store: {process_time:.2f}s")

            return extracted_batch

        except Exception as error:
            raise RuntimeError(f"Compilation step failed: {error}") from error

    def compile_document(self, chunks: List[Dict[str, Any]]) -> List[IRBatch]:
        compiled_results: List[IRBatch] = []
        doc_start = time.perf_counter()
        
        for index, chunk in enumerate(chunks):
            print(f"[KnowledgeCompiler] Processing chunk {index + 1}/{len(chunks)}")
            try:
                chunk_text = chunk.get("text", "")
                if not chunk_text:
                    continue
                    
                batch_result = self.compile_chunk(chunk_text)
                compiled_results.append(batch_result)
            except Exception as error:
                print(f"  [ERROR] Chunk {index + 1} failed: {error}")
                
        total_time = time.perf_counter() - doc_start
        print(f"[KnowledgeCompiler] Document complete. Total compilation time: {total_time:.2f}s")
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
            
            if expanded_results:
                return expanded_results
                
            return {"message": "No structured results found in the knowledge graph."}
        except Exception as error:
            raise RuntimeError(f"Query execution failed: {error}") from error