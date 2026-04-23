"""
Dynamically loads and minifies the user-managed glossary.
Strips comments and excess whitespace to preserve token limits while maintaining readability.
"""

import re
from pathlib import Path

class GlossaryLoader:
    def __init__(self, filepath: str = "glossary.md"):
        self.filepath = Path(filepath)

    def load_lexicon(self, strip_comments: bool = True, terms_only: bool = False) -> str:
        """
        Reads the glossary and compresses it into a token-efficient string.
        """
        if not self.filepath.exists():
            return ""

        try:
            content = self.filepath.read_text(encoding="utf-8")

            # Remove HTML/Markdown comments
            if strip_comments:
                content = re.sub(r'<!--.*?-->', '', content, flags=re.DOTALL)
                
            compressed_lines = []
            for line in content.splitlines():
                clean_line = line.strip()
                
                # Skip empty lines
                if not clean_line:
                    continue

                if terms_only and clean_line.startswith('- **'):
                    # Extract just the bolded term: "- **Setup Time**: Description..." -> "Setup Time"
                    match = re.match(r'-\s*\*\*(.*?)\*\*', clean_line)
                    if match:
                        compressed_lines.append(match.group(1).strip())
                else:
                    # Keep the line but compress multiple internal spaces into one
                    compressed_lines.append(re.sub(r'\s+', ' ', clean_line))

            if terms_only:
                return "CANONICAL VOCABULARY: " + ", ".join(compressed_lines)

            return "\n".join(compressed_lines)

        except Exception as error:
            print(f"[WARNING] Failed to load glossary from {self.filepath}: {error}")
            return ""