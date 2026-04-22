"""
CLI entry point for the Knowledge Compiler.
Orchestrates ingestion, compilation, and interactive reasoning with optional state resetting.
"""

import argparse
import os
import shutil

from llm_client import get_llm
from extraction.extractor import KnowledgeExtractor
from pipeline.compile import KnowledgeCompiler
from reasoner import ReasoningEngine

from graph.sqlite_store import SQLiteGraphStore
from vector.qdrant_store import QdrantVectorStore
from vector.embeddings import BGEEmbeddingModel
from graph.resolver import ConceptResolver

from ingestion.chunker import SemanticChunker
from ingestion.pdf_loader import PDFLoader

os.environ["TOKENIZERS_PARALLELISM"] = "false"
os.environ["TRANSFORMERS_VERBOSITY"] = "error"


def clear_database_state(sqlite_path: str, qdrant_path: str) -> None:
    if os.path.exists(sqlite_path):
        os.remove(sqlite_path)
    if os.path.exists(qdrant_path):
        shutil.rmtree(qdrant_path)
    print("\n[INFO] Cleaned previous database state (--rebuild).")


def run_interactive_loop(reasoner: ReasoningEngine) -> None:
    print("\n===== INTERACTIVE REASONING ENGINE =====")
    print("Type 'exit' or 'quit' to stop.")
    
    while True:
        try:
            user_question = input("\n[?] Ask a question: ").strip()
            
            if user_question.lower() in ["exit", "quit"]:
                break
                
            if not user_question:
                continue
                
            print("\n[Thinking...]")
            answer = reasoner.ask(user_question)
            print(f"\n[!] ANSWER:\n{answer}")
            
        except KeyboardInterrupt:
            break
        except Exception as error:
            print(f"\n[ERROR] Reasoning failed: {error}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Knowledge Compiler Pipeline")
    parser.add_argument("--input", type=str, required=True, help="Path to input PDF")
    parser.add_argument("--provider", type=str, default="ollama", help="LLM provider (ollama, openai)")
    parser.add_argument("--model", type=str, default="qwen3.5:9b", help="Model name")
    parser.add_argument("--rebuild", action="store_true", help="Delete existing databases before running")
    args = parser.parse_args()

    sqlite_db_path = "knowledge_compiler.db"
    qdrant_db_path = "./qdrant_data"

    if args.rebuild:
        clear_database_state(sqlite_db_path, qdrant_db_path)

    llm = get_llm(provider=args.provider, model=args.model)
    extractor = KnowledgeExtractor(llm)

    embedding_model = BGEEmbeddingModel()
    graph_store = SQLiteGraphStore(database_path=sqlite_db_path)
    vector_store = QdrantVectorStore(embedding_model=embedding_model, storage_path=qdrant_db_path)
    
    resolver = ConceptResolver(vector_store=vector_store, semantic_threshold=0.93)

    compiler = KnowledgeCompiler(
        extractor=extractor,
        graph_store=graph_store,
        vector_store=vector_store,
        resolver=resolver
    )

    reasoner = ReasoningEngine(llm_client=llm, compiler=compiler)

    print(f"\n[INFO] Loading and chunking {args.input}...")
    loader = PDFLoader()
    pages = loader.load(args.input)

    chunker = SemanticChunker(max_chars=1500)
    chunks = chunker.chunk_pages(pages)

    print(f"[INFO] Pages: {len(pages)} | Chunks: {len(chunks)}")

    compiler.compile_document(chunks)

    print("\n===== COMPILATION COMPLETE =====")
    print(f"Current Stats: {graph_store.stats()}")

    run_interactive_loop(reasoner)


if __name__ == "__main__":
    main()