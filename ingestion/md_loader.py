"""
Markdown document loader for the ingestion pipeline.

Treats each Markdown file as a single "page" so the SemanticChunker can
apply the same interface regardless of whether the source was a PDF or .md.
"""
import logging
from typing import Any, Dict, List


class MarkdownLoader:
    """Loads Markdown files and returns them in the standard page-dict format."""

    def __init__(self) -> None:
        self.logger = logging.getLogger("MarkdownLoader")

    def load(self, path: str) -> List[Dict[str, Any]]:
        """Reads a Markdown file and returns a single-page list.

        Returns an empty list on any read error rather than propagating the
        exception, so the ingestion queue can continue with the next file.
        """
        try:
            with open(path, "r", encoding="utf-8") as fh:
                text = fh.read()
            return [{"page": 1, "text": text}]
        except OSError as e:
            self.logger.error(f"Failed to load '{path}': {e}")
            return []
