"""
Standalone ETL pipeline to asynchronously convert raw PDFs into high-fidelity Markdown.
Utilizes Docling for state-of-the-art layout, table, reading-order, and OCR extraction.
"""

import logging
import json
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor, as_completed
from typing import List, Optional

from docling.document_converter import DocumentConverter


class DocumentProcessor:
    def __init__(self, output_directory: Path) -> None:
        self.output_directory = output_directory
        self.converter = DocumentConverter()

    def process_file(self, pdf_path: Path) -> Optional[Path]:
        try:
            conversion_result = self.converter.convert(str(pdf_path))
            markdown_content = conversion_result.document.export_to_markdown()
            
            return self._save_artifacts(pdf_path, markdown_content)
        except Exception as error:
            logging.error(f"Failed to process {pdf_path.name}: {error}")
            return None

    def _save_artifacts(self, original_path: Path, markdown_content: str) -> Path:
        document_name = original_path.stem
        document_dir = self.output_directory / document_name
        document_dir.mkdir(parents=True, exist_ok=True)

        markdown_path = document_dir / "content.md"
        markdown_path.write_text(markdown_content, encoding="utf-8")

        metadata_path = document_dir / "metadata.json"
        metadata = {
            "original_file": original_path.name,
            "file_size_bytes": original_path.stat().st_size,
            "status": "processed"
        }
        metadata_path.write_text(json.dumps(metadata, indent=2), encoding="utf-8")

        return markdown_path


class BatchHarvester:
    def __init__(self, source_directory: str, staging_directory: str, max_workers: int = 4) -> None:
        self.source_dir = Path(source_directory)
        self.staging_dir = Path(staging_directory)
        self.max_workers = max_workers
        
        self.staging_dir.mkdir(parents=True, exist_ok=True)
        logging.basicConfig(level=logging.INFO, format="[%(levelname)s] %(message)s")

    def run(self) -> None:
        pdf_files = self._get_target_files()
        if not pdf_files:
            logging.info("No PDF files found in the source directory.")
            return

        logging.info(f"Starting batch harvest of {len(pdf_files)} files using {self.max_workers} workers...")
        
        processor = DocumentProcessor(self.staging_dir)
        successful_conversions = 0

        with ProcessPoolExecutor(max_workers=self.max_workers) as executor:
            futures = {executor.submit(processor.process_file, pdf): pdf for pdf in pdf_files}
            
            for future in as_completed(futures):
                result_path = future.result()
                if result_path:
                    successful_conversions += 1
                    logging.info(f"Successfully staged: {result_path.parent.name}")

        logging.info(f"Harvest complete. Successfully processed {successful_conversions}/{len(pdf_files)} files.")

    def _get_target_files(self) -> List[Path]:
        return [file for file in self.source_dir.rglob("*.pdf") if file.is_file()]


if __name__ == "__main__":
    harvester = BatchHarvester(
        source_directory="./dataset_pdf",
        staging_directory="./dataset_md",
        max_workers=4
    )
    harvester.run()