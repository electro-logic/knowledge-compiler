"""
Extracts raw text from Markdown files.
"""
from typing import List, Dict, Any

class MarkdownLoader:
    def load(self, path: str) -> List[Dict[str, Any]]:
        try:
            with open(path, 'r', encoding='utf-8') as f:
                text = f.read()
            # Markdown doesn't have pages, so we treat it as a single "page"
            return [{"page": 1, "text": text}]
        except Exception as e:
            print(f"[ERROR] Failed to load markdown file {path}: {e}")
            return []