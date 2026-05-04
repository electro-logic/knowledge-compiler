"""
Backward-compatible facade for the CLI sub-modules.

All functionality lives in cli/ingestion.py, cli/reporting.py, and
cli/query_runner.py.  This module re-exports everything so existing callers
(main.py) do not need import path changes.
"""
from cli.ingestion import calculate_file_hash, process_ingestion_queue
from cli.query_runner import run_batch_queries, run_interactive_loop
from cli.reporting import export_graph, export_integrity_report, print_graph_stats, print_quality_diagnostics, run_diagnostic

__all__ = [
    "calculate_file_hash",
    "process_ingestion_queue",
    "run_batch_queries",
    "run_interactive_loop",
    "export_graph",
    "export_integrity_report",
    "print_graph_stats",
    "print_quality_diagnostics",
    "run_diagnostic",
]
