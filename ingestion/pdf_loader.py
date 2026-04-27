# FILE: ingestion/pdf_loader.py
"""
Advanced ETL pipeline for PDF Knowledge Harvesting using IBM Docling.
Replaces legacy pdfplumber logic with state-of-the-art vision and layout parsing.
Maintains compatibility with the Semantic Chunker interface.
"""
import logging
from pathlib import Path
from typing import List, Dict, Any

from docling.document_converter import DocumentConverter, PdfFormatOption
from docling.datamodel.pipeline_options import PdfPipelineOptions
from docling.datamodel.document import PictureItem

class PDFLoader:
    """
    Extracts structured text from PDFs.
    Capable of understanding complex layouts, tables, and extracting embedded images.
    """
    def __init__(self, extract_images: bool = True, assets_dir: str = "./data/assets") -> None:
        self.extract_images = extract_images
        self.assets_dir = Path(assets_dir)
        self.logger = logging.getLogger(__name__)

        # Configure Docling to extract images if requested
        pipeline_options = PdfPipelineOptions()
        pipeline_options.generate_picture_images = self.extract_images
        
        self.converter = DocumentConverter(
            format_options={
                "pdf": PdfFormatOption(pipeline_options=pipeline_options)
            }
        )

    def load(self, path: str) -> List[Dict[str, Any]]:
        """
        Returns list of:
        {
            "page": int,
            "text": str
        }
        """
        pdf_path = Path(path)
        self.logger.info(f"  [DOCLING] Analyzing layout and extracting text from {pdf_path.name}...")
        
        try:
            conversion_result = self.converter.convert(str(pdf_path))
            doc = conversion_result.document
            
            if self.extract_images:
                self._extract_images(doc, pdf_path.stem)

            # Group elements by page to maintain the pipeline interface
            page_texts: Dict[int, List[str]] = {}
            
            for element, level in doc.iterate_items():
                # Ignore PictureItems for the pure text extraction
                if isinstance(element, PictureItem):
                    continue
                    
                # Safely get the physical page number from Docling's provenance data
                page_num = 1
                if hasattr(element, 'prov') and element.prov:
                    page_num = element.prov[0].page_no

                # Extract text or markdown representation
                text = getattr(element, 'text', '')
                if text:
                    if page_num not in page_texts:
                        page_texts[page_num] = []
                    page_texts[page_num].append(text)

            # Format back into the expected List[Dict] structure for the chunker
            pages = []
            for page_num in sorted(page_texts.keys()):
                pages.append({
                    "page": page_num,
                    "text": "\n\n".join(page_texts[page_num])
                })

            return pages

        except Exception as error:
            self.logger.error(f"  [ERROR] Docling failed to process {pdf_path.name}: {error}")
            return []

    def _extract_images(self, doc: Any, document_name: str) -> None:
        """Saves extracted figures and schematics to the local assets directory."""
        doc_assets_dir = self.assets_dir / document_name
        doc_assets_dir.mkdir(parents=True, exist_ok=True)
        
        pic_count = 0
        for element, level in doc.iterate_items():
            if isinstance(element, PictureItem):
                pic_count += 1
                try:
                    image_pil = element.get_image(doc)
                    if image_pil:
                        img_filename = f"fig_{pic_count}.png"
                        img_path = doc_assets_dir / img_filename
                        image_pil.save(img_path)
                except Exception as e:
                    self.logger.warning(f"  [WARNING] Failed to save image {pic_count} in {document_name}: {e}")
        
        if pic_count > 0:
            self.logger.info(f"    [ASSETS] Saved {pic_count} schematic/diagram images to {doc_assets_dir}")