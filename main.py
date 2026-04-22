"""
CLI entry point for the Knowledge Compiler.
Wires up the ingestion, extraction, and persistent storage pipelines for execution.
"""

import argparse
import os

from llm_client import get_llm
from extraction.extractor import KnowledgeExtractor
from pipeline.compile import KnowledgeCompiler

from graph.sqlite_store import SQLiteGraphStore
from vector.qdrant_store import QdrantVectorStore
from vector.embeddings import BGEEmbeddingModel
from graph.resolver import ConceptResolver

from ingestion.chunker import SemanticChunker
from ingestion.pdf_loader import PDFLoader

os.environ["TOKENIZERS_PARALLELISM"] = "false"
os.environ["TRANSFORMERS_VERBOSITY"] = "error"


def main() -> None:
    parser = argparse.ArgumentParser(description="Knowledge Compiler Pipeline")
    parser.add_argument("--input", type=str, required=True, help="Path to input PDF")
    parser.add_argument("--provider", type=str, default="ollama", help="LLM provider (ollama, openai)")
    parser.add_argument("--model", type=str, default="qwen3.5:9b", help="Model name")
    args = parser.parse_args()

    llm = get_llm(provider=args.provider, model=args.model)
    extractor = KnowledgeExtractor(llm)

    embedding_model = BGEEmbeddingModel()
    
    graph_store = SQLiteGraphStore(database_path="knowledge_compiler.db")
    vector_store = QdrantVectorStore(embedding_model=embedding_model, storage_path="./qdrant_data")
    
    resolver = ConceptResolver(vector_store=vector_store, semantic_threshold=0.93)

    compiler = KnowledgeCompiler(
        extractor=extractor,
        graph_store=graph_store,
        vector_store=vector_store,
        resolver=resolver
    )

    print(f"\n[INFO] Loading and chunking {args.input}...")
    loader = PDFLoader()
    pages = loader.load(args.input)

    chunker = SemanticChunker(max_chars=1500)
    chunks = chunker.chunk_pages(pages)

    print(f"[INFO] Pages: {len(pages)} | Chunks: {len(chunks)}")

    compiler.compile_document(chunks)

    print("\n===== COMPILATION COMPLETE =====")
    print(graph_store.stats())

    print("\n===== TEST QUERY =====")
    query_text = "clock domain crossing issues"
    print(f"Query: '{query_text}'")
    
    results = compiler.query(query_text)
    
    if isinstance(results, dict):
        for node_id, data in results.items():
            print(f"\n--- MATCH: {node_id} ---")
            print(f"Semantic Score: {data.get('semantic_score', 0.0):.4f}")
            context = data.get("graph_context", {})
            if context and context.get("node"):
                node_data = context["node"]
                print(f"Name: {node_data.get('name')}")
                if "description" in node_data:
                    print(f"Desc: {node_data.get('description')}")
                if "problem" in node_data:
                    print(f"Problem: {node_data.get('problem')}")
    else:
        print(results)


if __name__ == "__main__":
    main()