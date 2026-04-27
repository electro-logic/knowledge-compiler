# FILE: ingestion/chunker.py
"""
Embedding-based semantic chunking.
Groups sentences based on cosine similarity of their embeddings to preserve contextual boundaries.
"""
import re
import math
import logging
from typing import List, Dict, Any, Tuple

from vector.embeddings import OllamaEmbeddingModel


class SemanticChunker:
    def __init__(self, embedding_model: OllamaEmbeddingModel, similarity_threshold: float = 0.70, max_chars: int = 2000):
        self.embedding_model = embedding_model
        self.similarity_threshold = similarity_threshold
        self.max_chars = max_chars
        self.logger = logging.getLogger(__name__)

    def chunk_pages(self, pages: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        if not pages:
            return []

        sentences_with_meta = self._extract_and_split(pages)
        if not sentences_with_meta:
            return []

        texts = [s[0] for s in sentences_with_meta]
        
        try:
            embeddings = self.embedding_model.encode_batch(texts)
        except Exception as error:
            self.logger.error(f"Failed to encode sentences for chunking: {error}. Falling back to length-based chunking.")
            return self._fallback_chunking(sentences_with_meta)

        return self._group_sentences(sentences_with_meta, embeddings)

    def _extract_and_split(self, pages: List[Dict[str, Any]]) -> List[Tuple[str, int]]:
        sentences_with_meta: List[Tuple[str, int]] = []
        
        for page in pages:
            page_num = page.get("page", 1)
            text = page.get("text", "").strip()
            if not text:
                continue
                
            raw_sentences = re.split(r'(?<=[.!?])\s+', text)
            for sentence in raw_sentences:
                clean_sentence = sentence.strip()
                if clean_sentence:
                    sentences_with_meta.append((clean_sentence, page_num))
                    
        return sentences_with_meta

    def _group_sentences(self, sentences_meta: List[Tuple[str, int]], embeddings: List[List[float]]) -> List[Dict[str, Any]]:
        chunks: List[Dict[str, Any]] = []
        if not sentences_meta:
            return chunks

        current_chunk_text = sentences_meta[0][0]
        start_page = sentences_meta[0][1]
        current_page = start_page
        
        for i in range(1, len(sentences_meta)):
            sentence, page_num = sentences_meta[i]
            prev_emb = embeddings[i - 1]
            curr_emb = embeddings[i]
            
            similarity = self._cosine_similarity(prev_emb, curr_emb)
            length_exceeded = len(current_chunk_text) + len(sentence) > self.max_chars
            
            if similarity < self.similarity_threshold or length_exceeded:
                chunks.append({
                    "page_start": start_page,
                    "page_end": current_page,
                    "text": current_chunk_text.strip()
                })
                current_chunk_text = sentence
                start_page = page_num
            else:
                current_chunk_text += f" {sentence}"
                
            current_page = page_num

        if current_chunk_text:
            chunks.append({
                "page_start": start_page,
                "page_end": current_page,
                "text": current_chunk_text.strip()
            })

        return chunks

    def _fallback_chunking(self, sentences_meta: List[Tuple[str, int]]) -> List[Dict[str, Any]]:
        chunks: List[Dict[str, Any]] = []
        current_chunk_text = ""
        start_page = sentences_meta[0][1] if sentences_meta else 1
        current_page = start_page

        for sentence, page_num in sentences_meta:
            if len(current_chunk_text) + len(sentence) > self.max_chars and current_chunk_text:
                chunks.append({
                    "page_start": start_page,
                    "page_end": current_page,
                    "text": current_chunk_text.strip()
                })
                current_chunk_text = sentence
                start_page = page_num
            else:
                current_chunk_text = f"{current_chunk_text} {sentence}" if current_chunk_text else sentence
            current_page = page_num

        if current_chunk_text:
            chunks.append({
                "page_start": start_page,
                "page_end": current_page,
                "text": current_chunk_text.strip()
            })

        return chunks

    def _cosine_similarity(self, vector_a: List[float], vector_b: List[float]) -> float:
        try:
            dot_product = sum(a * b for a, b in zip(vector_a, vector_b))
            norm_a = math.sqrt(sum(a * a for a in vector_a))
            norm_b = math.sqrt(sum(b * b for b in vector_b))
            if norm_a == 0.0 or norm_b == 0.0:
                return 0.0
            return dot_product / (norm_a * norm_b)
        except Exception:
            return 0.0