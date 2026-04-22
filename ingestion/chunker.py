"""
Semantic text chunking for document ingestion.
Preserves Markdown structural boundaries like headings and code blocks to prevent context loss.
"""

import re
from typing import List, Dict, Any


class SemanticChunker:
    def __init__(self, max_chars: int = 1500):
        self.max_chars = max_chars

    def chunk_pages(self, pages: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        chunks: List[Dict[str, Any]] = []
        
        for page in pages:
            page_num = page.get("page", 1)
            text = page.get("text", "").strip()
            
            if not text:
                continue
                
            blocks = self._tokenize_into_blocks(text)
            page_chunks = self._pack_blocks(blocks, page_num)
            chunks.extend(page_chunks)
            
        return chunks

    def _tokenize_into_blocks(self, text: str) -> List[str]:
        code_blocks: List[str] = []
        
        def replace_code(match: re.Match) -> str:
            code_blocks.append(match.group(0))
            return f"__CODE_BLOCK_{len(code_blocks)-1}__"

        text_no_code = re.sub(r"```.*?```", replace_code, text, flags=re.DOTALL)
        raw_blocks = re.split(r"(?=\n#|\n\n)", text_no_code)
        
        restored_blocks: List[str] = []
        
        for block in raw_blocks:
            clean_block = block.strip()
            if not clean_block:
                continue
                
            for i, code in enumerate(code_blocks):
                clean_block = clean_block.replace(f"__CODE_BLOCK_{i}__", code)
                
            restored_blocks.append(clean_block)
            
        return restored_blocks

    def _pack_blocks(self, blocks: List[str], page_num: int) -> List[Dict[str, Any]]:
        chunks: List[Dict[str, Any]] = []
        current_chunk_text = ""
        
        for block in blocks:
            if len(current_chunk_text) + len(block) > self.max_chars and current_chunk_text:
                chunks.append({
                    "page_start": page_num,
                    "page_end": page_num,
                    "text": current_chunk_text.strip()
                })
                current_chunk_text = block
            else:
                current_chunk_text = f"{current_chunk_text}\n\n{block}" if current_chunk_text else block

        if current_chunk_text:
            chunks.append({
                "page_start": page_num,
                "page_end": page_num,
                "text": current_chunk_text.strip()
            })
            
        return chunks