"""
Orchestrates the extraction and storage of knowledge representations.
Integrates the extractor, deduplication resolver, and persistent storage backends.
"""

from typing import List, Any, Dict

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
            extracted_batch: IRBatch = self.extractor.extract(chunk_text)
        except Exception as error:
            raise RuntimeError(f"Extraction pipeline failed: {error}") from error

        for concept in extracted_batch.concepts:
            existing_concept_id = self.resolver.resolve(concept)
            
            if existing_concept_id:
                print(f"[DEDUP] Merging {concept.id} into {existing_concept_id}")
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

        return extracted_batch

    def compile_document(self, chunks: List[Dict[str, Any]]) -> List[IRBatch]:
        compiled_results: List[IRBatch] = []
        
        for index, chunk in enumerate(chunks):
            print(f"[KnowledgeCompiler] Processing chunk {index + 1}/{len(chunks)}")
            try:
                chunk_text = chunk.get("text", "")
                if not chunk_text:
                    continue
                    
                batch_result = self.compile_chunk(chunk_text)
                compiled_results.append(batch_result)
            except Exception as error:
                print(f"[ERROR] Chunk {index + 1} failed during compilation: {error}")
                
        return compiled_results

    def query(self, search_text: str) -> Dict[str, Any]:
        try:
            expanded_results = self.vector_store.semantic_expand(
                query=search_text,
                graph_store=self.graph_store,
                top_k=5
            )
            
            if expanded_results:
                return expanded_results
                
            return self._fallback_evidence_search(search_text)
        except Exception as error:
            raise RuntimeError(f"Query execution failed: {error}") from error

    def _fallback_evidence_search(self, search_text: str) -> Dict[str, Any]:
        return {"message": "No structured results found. Evidence fallback not yet implemented."}