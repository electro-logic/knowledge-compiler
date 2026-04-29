"""
CLI query execution: batch file processing and interactive REPL.

Both modes delegate to ReasoningEngine.ask() and measure wall-clock latency
so users can tune model and context-window settings for their hardware.
"""
import os
import time
from typing import Any


def run_batch_queries(reasoner: Any, query_file: str, lexicon: str = "") -> None:
    """Runs every non-comment line in query_file through the reasoning engine.

    Lines starting with '#' and blank lines are skipped. Results include
    wall-clock latency so performance regressions are immediately visible.
    """
    if not os.path.exists(query_file):
        print(f"[ERROR] Query file '{query_file}' not found.")
        return

    with open(query_file, "r", encoding="utf-8") as fh:
        queries = [
            line.strip()
            for line in fh
            if line.strip() and not line.startswith("#")
        ]

    if not queries:
        print(f"[INFO] No queries found in '{query_file}'.")
        return

    print("\n" + "=" * 40 + "\n BATCH REASONING MODE \n" + "=" * 40)

    for index, question in enumerate(queries, start=1):
        print(f"\n[?] Question {index}/{len(queries)}: {question}")
        start = time.perf_counter()
        try:
            result = reasoner.ask(question, lexicon=lexicon)
            elapsed = time.perf_counter() - start
            print(f"\n[!] ANSWER ({elapsed:.2f}s):\n{result.get('answer', 'No answer generated.')}")
        except Exception as e:
            elapsed = time.perf_counter() - start
            print(f"\n[ERROR] Query failed after {elapsed:.2f}s: {e}")


def run_interactive_loop(reasoner: Any, lexicon: str = "") -> None:
    """Starts a blocking REPL that queries the reasoning engine until the user exits."""
    print("\n" + "=" * 40 + "\n INTERACTIVE REASONING MODE \n" + "=" * 40)
    print("Type 'quit', 'exit', or 'q' to stop.\n")

    while True:
        try:
            question = input("[?] Ask a question: ").strip()
        except (KeyboardInterrupt, EOFError):
            print("\n[INFO] Session ended.")
            break

        if not question:
            continue
        if question.lower() in {"exit", "quit", "q"}:
            break

        start = time.perf_counter()
        try:
            result = reasoner.ask(question, lexicon=lexicon)
            elapsed = time.perf_counter() - start
            print(f"\n[!] ANSWER ({elapsed:.2f}s):\n{result.get('answer', 'No answer generated.')}\n")
        except Exception as e:
            elapsed = time.perf_counter() - start
            print(f"\n[ERROR] Query failed after {elapsed:.2f}s: {e}\n")
