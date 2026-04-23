"""
Standalone ETL pipeline to asynchronously convert raw PDFs into high-fidelity Markdown.
Utilizes Docling for layout extraction and implements MD5 hashing for incremental processing.
"""

import argparse
import hashlib
import json
import logging
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path
from typing import List, Optional

from docling.document_converter import DocumentConverter


class DocumentProcessor:
    def __init__(self, output_directory: Path) -> None:
        self.output_directory = output_directory
        self.converter = DocumentConverter()

    def _calculate_hash(self, file_path: Path) -> str:
        hash_md5 = hashlib.md5()
        with open(file_path, "rb") as f:
            for chunk in iter(lambda: f.read(4096), b""):
                hash_md5.update(chunk)
        return hash_md5.hexdigest()

    def process_file(self, pdf_path: Path) -> Optional[Path]:
        try:
            document_name = pdf_path.stem
            document_dir = self.output_directory / document_name
            metadata_path = document_dir / "metadata.json"
            
            current_hash = self._calculate_hash(pdf_path)
            
            if metadata_path.exists():
                try:
                    existing_metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
                    if existing_metadata.get("file_hash") == current_hash:
                        return None
                except json.JSONDecodeError:
                    pass

            conversion_result = self.converter.convert(str(pdf_path))
            markdown_content = conversion_result.document.export_to_markdown()
            
            return self._save_artifacts(pdf_path, markdown_content, current_hash)
            
        except Exception as error:
            logging.error(f"Failed to process {pdf_path.name}: {error}")
            return None

    def _save_artifacts(self, original_path: Path, markdown_content: str, file_hash: str) -> Path:
        document_name = original_path.stem
        document_dir = self.output_directory / document_name
        document_dir.mkdir(parents=True, exist_ok=True)

        markdown_path = document_dir / "content.md"
        markdown_path.write_text(markdown_content, encoding="utf-8")

        metadata_path = document_dir / "metadata.json"
        metadata = {
            "original_file": original_path.name,
            "file_hash": file_hash,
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
            logging.info(f"No PDF files found in the source directory: {self.source_dir}")
            return

        logging.info(f"Starting batch harvest of {len(pdf_files)} files using {self.max_workers} workers...")
        
        processor = DocumentProcessor(self.staging_dir)
        successful_conversions = 0
        skipped_files = 0

        with ProcessPoolExecutor(max_workers=self.max_workers) as executor:
            futures = {executor.submit(processor.process_file, pdf): pdf for pdf in pdf_files}
            
            for future in as_completed(futures):
                result_path = future.result()
                if result_path:
                    successful_conversions += 1
                    logging.info(f"Successfully staged: {result_path.parent.name}")
                else:
                    skipped_files += 1

        logging.info(f"Harvest complete. Processed: {successful_conversions} | Skipped (Unchanged): {skipped_files}")

    def _get_target_files(self) -> List[Path]:
        return [file for file in self.source_dir.rglob("*.pdf") if file.is_file()]


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Standalone ETL pipeline to convert raw PDFs into high-fidelity Markdown.")
    parser.add_argument("--input", type=str, required=True, help="Path to the directory containing raw PDF files")
    parser.add_argument("--output", type=str, required=True, help="Path to the staging directory for output Markdown and metadata")
    parser.add_argument("--workers", type=int, default=4, help="Number of parallel workers")
    
    args = parser.parse_args()

    harvester = BatchHarvester(
        source_directory=args.input,
        staging_directory=args.output,
        max_workers=args.workers
    )
    harvester.run()