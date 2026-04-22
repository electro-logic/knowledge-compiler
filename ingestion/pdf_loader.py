from typing import List
import pdfplumber


class PDFLoader:
    """
    Extracts structured text from PDFs.
    Keeps page boundaries for evidence tracking.
    """

    def load(self, path: str) -> List[dict]:
        """
        Returns list of:
        {
            "page": int,
            "text": str
        }
        """

        pages = []

        with pdfplumber.open(path) as pdf:
            for i, page in enumerate(pdf.pages):
                text = page.extract_text() or ""

                pages.append({
                    "page": i + 1,
                    "text": text
                })

        return pages