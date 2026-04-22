"""
Orchestrates knowledge extraction and incremental learning via canonicalization.
Includes active cycle detection and causal hierarchy enforcement to prevent LLM dyslexia.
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

    def _is_logical_relation(self, relation: Any) -> bool:
        src = relation.source.lower()
        tgt = relation.target.lower()
        rel_type = relation.relation.lower()

        # Enforce Hardware Causal Hierarchy
        if rel_type == "causes":
            if "metastability" in src and any(term in tgt for term in ["cdc", "clock", "setup", "hold"]):
                print(f"    [DEBUG] Dropping inverted causal relation: [{src}] --causes--> [{tgt}]")
                return False

        # Cycle and Paradox Detection
        existing_paths = self.graph_store.find_paths(relation.target, max_depth=2)
        for path in existing_paths:
            for edge in path:
                if edge["target"] == relation.source:
                    print(f"    [DEBUG] Dropping cyclical paradox: [{relation.source}] -> [{relation.target}]")
                    return False

        return True

    def compile_chunk(self, chunk_text: str) -> IRBatch:
        try:
            extract_start = time.perf_counter()
            extracted_batch: IRBatch = self.extractor.extract(chunk_text)
            extract_time = time.perf_counter() - extract_start

            process_start = time.perf_counter()

            for concept in extracted_batch.concepts:
                existing_id = self.resolver.resolve(concept)
                if existing_id:
                    self.canonicalizer.merge_nodes(existing_id, concept)
                else:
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
                if self._is_logical_relation(relation):
                    self.graph_store.add_relation(relation)

            process_time = time.perf_counter() - process_start
            print(f"    [CHUNK INFO] Extracted: {len(extracted_batch.concepts)} concepts | LLM: {extract_time:.2f}s | Store: {process_time:.2f}s")
            
            return extracted_batch

        except Exception as error:
            raise RuntimeError(f"Compilation failed: {error}")

    def compile_document(self, chunks: List[Dict[str, Any]]) -> List[IRBatch]:
        compiled_results: List[IRBatch] = []
        for index, chunk in enumerate(chunks):
            text = chunk.get("text", "")
            if text:
                result = self.compile_chunk(text)
                compiled_results.append(result)
        return compiled_results

    def query(self, search_text: str) -> Dict[str, Any]:
        try:
            expanded_results = self.vector_store.semantic_expand(
                query=search_text,
                graph_store=self.graph_store,
                top_k=5
            )
            return expanded_results or {"message": "No structured results found."}
        except Exception as error:
            print(f"[ERROR] Query execution failed: {error}")
            raise