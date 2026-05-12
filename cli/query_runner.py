"""
CLI query execution: batch file processing and interactive REPL.

Both modes delegate to ReasoningEngine.ask() and measure wall-clock latency
so users can tune model and context-window settings for their hardware.

The batch path also supports `--report-json`: parse the question file into
a structured list and emit per-question JSON with intent, entry nodes,
traversed edges (with bridge_tier), citations, synthesis, compute time,
and numeric/keyword pass/fail. Scoring delegates to `tools._score_helpers`
(shared with the post-hoc rescore tool) so the live and offline paths
can never drift.
"""
from __future__ import annotations

import datetime as _dt
import json
import os
import re
import sqlite3
import subprocess
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from tools._score_helpers import score_keyword, score_numeric


# ──────────────────────────────────────────────────────────────────────────────
# Question file parser
# ──────────────────────────────────────────────────────────────────────────────

_HEADER_RE = re.compile(r"^#\s*-{2,}\s*(.+?)\s*-{2,}\s*$")
_ID_PREFIX_RE = re.compile(r"^([A-Z][A-Za-z]*-Q\d+)\s*:\s*(.+)$")
_TOPIC_NUM_RE = re.compile(r"^Topic\s+(\d+)\s*:\s*(.+)$", re.IGNORECASE)
_ANNOTATION_RE = re.compile(r"^>\s*([\w-]+)\s*:\s*(.+)$")


def parse_questions_md(text: str) -> List[Dict[str, Any]]:
    """Parse a benchmark questions markdown file into a list of records.

    Recognises two header conventions:
      - `# --- ID: Topic ---`     (e.g. "GEO-Q3", "BRG-Q1") — single question
      - `# --- Topic N: Title ---` (FPGA-style)             — N questions per topic

    Annotation lines (`> expected_value: ...`, `> tolerance: ...`, etc.) attach
    to the most recent question. Multi-line questions are joined when separated
    by a single line break (paragraph break = blank line = end of question).
    """
    questions: List[Dict[str, Any]] = []
    current_id: Optional[str] = None
    current_topic: str = ""
    current_topic_num: Optional[int] = None
    sub_idx_in_topic = 0
    accumulating: List[str] = []

    def flush() -> None:
        nonlocal accumulating, sub_idx_in_topic
        text_joined = " ".join(s.strip() for s in accumulating if s.strip()).strip()
        if not text_joined:
            accumulating = []
            return

        if current_id:
            qid = current_id
            current_id_used()
        else:
            sub_idx_in_topic += 1
            if current_topic_num is not None:
                qid = f"TOPIC{current_topic_num}-Q{sub_idx_in_topic}"
            else:
                qid = f"Q{len(questions) + 1}"

        category = qid.split("-Q")[0] if "-Q" in qid else "Q"
        rec: Dict[str, Any] = {
            "id": qid,
            "category": category,
            "topic": current_topic or "",
            "question_text": text_joined,
            "is_numeric": False,
        }
        questions.append(rec)
        accumulating = []

    def current_id_used() -> None:
        # Single-question headers carry their ID for exactly one question;
        # subsequent bare lines under the same header become TOPIC-style.
        nonlocal current_id
        current_id = None

    for line in text.splitlines():
        s = line.rstrip()
        m_hdr = _HEADER_RE.match(s)
        if m_hdr:
            flush()
            inner = m_hdr.group(1).strip()
            m_id = _ID_PREFIX_RE.match(inner)
            m_topic = _TOPIC_NUM_RE.match(inner)
            if m_id:
                current_id = m_id.group(1)
                current_topic = m_id.group(2).strip()
                current_topic_num = None
                sub_idx_in_topic = 0
            elif m_topic:
                current_id = None
                current_topic = m_topic.group(2).strip()
                current_topic_num = int(m_topic.group(1))
                sub_idx_in_topic = 0
            else:
                current_id = None
                current_topic = inner
                current_topic_num = None
                sub_idx_in_topic = 0
            continue

        if s.startswith(">"):
            # An annotation line marks the end of the preceding question — flush
            # any in-flight question text first, then attach the annotation.
            flush()
            m_ann = _ANNOTATION_RE.match(s)
            if m_ann and questions:
                key, raw_value = m_ann.group(1), m_ann.group(2).strip()
                if key in {"expected_value", "tolerance"}:
                    try:
                        questions[-1][key] = float(raw_value)
                    except ValueError:
                        questions[-1][key] = raw_value
                else:
                    questions[-1][key] = raw_value
                if "expected_value" in questions[-1]:
                    questions[-1]["is_numeric"] = True
            continue

        if s.startswith("#"):
            # File-level comments outside `# --- ... ---` blocks: ignore
            continue

        if not s.strip():
            flush()
            continue

        accumulating.append(s)

    flush()
    return questions


# ──────────────────────────────────────────────────────────────────────────────
# Per-edge bridge_tier lookup
# ──────────────────────────────────────────────────────────────────────────────

def _build_edge_tier_map(db_path: str) -> Dict[Tuple[str, str, str], str]:
    """Maps (source, target, relation) -> bridge_tier from the SQLite graph."""
    out: Dict[Tuple[str, str, str], str] = {}
    if not os.path.exists(db_path):
        return out
    try:
        conn = sqlite3.connect(db_path)
        cur = conn.cursor()
        for src, tgt, rel, tier in cur.execute(
            "SELECT source, target, relation, bridge_tier FROM edges"
        ).fetchall():
            out[(str(src), str(tgt), str(rel))] = str(tier or "same_subdomain")
        conn.close()
    except Exception:
        pass
    return out


# ──────────────────────────────────────────────────────────────────────────────
# Numeric / keyword extraction (delegates to tools._score_helpers)
# ──────────────────────────────────────────────────────────────────────────────

def _score_record(record: Dict[str, Any], answer: str) -> None:
    """Populate extracted_value, passes_numeric_check, scoring_method,
    extracted_unit (when YAML-block path was used), and unit_match on the record."""
    record["answer_text"] = answer  # score_numeric reads from the dict
    expected = record.get("expected_value")
    if expected is None:
        record["extracted_value"] = None
        record["passes_numeric_check"] = None
        record["scoring_method"] = "none"
        record["extracted_unit"] = None
        record["unit_match"] = None
        return

    if isinstance(expected, (int, float)) and not isinstance(expected, bool):
        extracted, passes, method, unit, unit_match = score_numeric(record)
        record["is_numeric"] = True
        record["extracted_value"] = extracted
        record["passes_numeric_check"] = passes
        record["scoring_method"] = method
        record["extracted_unit"] = unit
        record["unit_match"] = unit_match
        return

    # String expected_value → keyword (substring) match.
    matched, passes, method = score_keyword(record)
    record["is_numeric"] = False
    record["extracted_value"] = matched
    record["passes_numeric_check"] = passes
    record["scoring_method"] = method
    record["extracted_unit"] = None
    record["unit_match"] = None


# ──────────────────────────────────────────────────────────────────────────────
# Git / model metadata
# ──────────────────────────────────────────────────────────────────────────────

def _git_commit() -> str:
    try:
        out = subprocess.check_output(
            ["git", "rev-parse", "--short", "HEAD"],
            stderr=subprocess.DEVNULL,
        )
        return out.decode().strip()
    except Exception:
        return "unknown"


# ──────────────────────────────────────────────────────────────────────────────
# Public batch API
# ──────────────────────────────────────────────────────────────────────────────

def run_batch_queries(
    reasoner: Any,
    query_file: str,
    lexicon: str = "",
    report_json_path: Optional[str] = None,
    db_path: Optional[str] = None,
) -> None:
    """Runs every parsed question through the reasoning engine.

    Question-file format: `# --- ID: Topic ---` headers (one Q per header) or
    `# --- Topic N: Title ---` headers (N Qs per topic). Annotation lines
    (`> expected_value: ...`) attach to the preceding question. Comment lines
    starting with `#` outside a block header are ignored.

    When report_json_path is provided, emit a structured per-question JSON
    document with intent, entry nodes, edges (incl. bridge_tier from db_path),
    answer text, compute time, and numeric pass/fail.
    """
    if not os.path.exists(query_file):
        print(f"[ERROR] Query file '{query_file}' not found.")
        return

    questions = parse_questions_md(Path(query_file).read_text(encoding="utf-8"))
    if not questions:
        print(f"[INFO] No questions found in '{query_file}'.")
        return

    print("\n" + "=" * 40 + "\n BATCH REASONING MODE \n" + "=" * 40)
    print(f"[INFO] Parsed {len(questions)} questions from {query_file}")

    edge_tier_map = _build_edge_tier_map(db_path) if (report_json_path and db_path) else {}

    records: List[Dict[str, Any]] = []
    for index, q in enumerate(questions, start=1):
        question_text = q["question_text"]
        print(f"\n[?] Question {index}/{len(questions)} [{q['id']}]: {question_text}")
        start = time.perf_counter()
        answer_text = ""
        intent = ""
        entry_nodes: List[str] = []
        trace_edges: List[Dict[str, Any]] = []
        errors: List[str] = []
        try:
            result = reasoner.ask(question_text, lexicon=lexicon)
            elapsed = time.perf_counter() - start
            answer_text = result.get("answer", "No answer generated.")
            raw_intent = result.get("intent", "")
            # Reasoner sometimes returns intent as a dict (root_cause/fix/...);
            # coerce to a single string label for downstream analysis.
            if isinstance(raw_intent, dict):
                intent = next(iter(raw_intent.keys()), "explanation")
            else:
                intent = str(raw_intent or "")
            entry_nodes = list(result.get("mentions") or [])
            for e in (result.get("trace_edges") or []):
                src = str(e.get("source", ""))
                tgt = str(e.get("target", ""))
                rel = str(e.get("relation", ""))
                trace_edges.append({
                    "source": src,
                    "target": tgt,
                    "relation": rel,
                    "weight": float(e.get("weight", 1.0)),
                    "bridge_tier": edge_tier_map.get((src, tgt, rel), "unknown"),
                })
            print(f"\n[!] ANSWER ({elapsed:.2f}s):\n{answer_text}")
        except Exception as exc:
            elapsed = time.perf_counter() - start
            errors.append(f"{type(exc).__name__}: {exc}")
            print(f"\n[ERROR] Query failed after {elapsed:.2f}s: {exc}")

        record: Dict[str, Any] = dict(q)
        record.update({
            "answer_text": answer_text,
            "intent": intent,
            "entry_nodes": entry_nodes,
            "trace_edges": trace_edges,
            "edges_used_count": len(trace_edges),
            "compute_time_seconds": round(elapsed, 3),
            "errors": errors,
        })
        _score_record(record, answer_text)
        records.append(record)

    if report_json_path:
        report = {
            "question_file": query_file,
            "run_timestamp": _dt.datetime.utcnow().strftime("%Y-%m-%dT%H:%M:%SZ"),
            "git_commit": _git_commit(),
            "model_config": {
                "extraction_model": os.environ.get("KC_EXTRACTION_MODEL", "phi4:14b"),
                "reasoner_model": os.environ.get("KC_REASONER_MODEL", "deepseek-r1:14b"),
                "embedding_model": os.environ.get("KC_EMBEDDING_MODEL", "mxbai-embed-large"),
            },
            "questions": records,
        }
        Path(report_json_path).parent.mkdir(parents=True, exist_ok=True)
        Path(report_json_path).write_text(
            json.dumps(report, indent=2, ensure_ascii=False),
            encoding="utf-8",
        )
        print(f"\n[INFO] Wrote structured report to {report_json_path}")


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
