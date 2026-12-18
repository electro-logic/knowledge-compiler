"""
SQLite-backed LLM response cache for Knowledge Compiler v7.1.5.

Two tables:
  response_cache — text generation calls (extraction, synthesis, intent, …)
  embedding_cache — embedding vectors (keyed by model + text sha256)

Cache keys are sha256 of canonicalized {model, prompt, params, prompts_version}.
prompts_version is the sha256 of domain_prompts.json content, so any prompt edit
automatically invalidates all stale extraction entries without a manual flush.
"""

import hashlib
import json
import logging
import functools
import sqlite3
import struct
import threading
import time
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any, Dict, List, Optional

logger = logging.getLogger("llm_cache")

_SCHEMA = """
CREATE TABLE IF NOT EXISTS response_cache (
    cache_key        TEXT PRIMARY KEY,
    model            TEXT NOT NULL,
    prompt_preview   TEXT,
    response_text    TEXT NOT NULL,
    response_metadata TEXT,
    created_at       TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    hit_count        INTEGER DEFAULT 0,
    last_accessed    TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    call_type        TEXT DEFAULT 'default'
);

CREATE TABLE IF NOT EXISTS embedding_cache (
    cache_key    TEXT PRIMARY KEY,
    model        TEXT NOT NULL,
    text_preview TEXT,
    vector       BLOB NOT NULL,
    created_at   TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
"""



def _locked(method):
    """Serialise access to the shared SQLite connection. Glossary terms are
    extracted from several threads at once (KC_TERM_WORKERS), and they all
    share one cache connection."""
    @functools.wraps(method)
    def wrapper(self, *args, **kwargs):
        with self._lock:
            return method(self, *args, **kwargs)
    return wrapper


class LLMCache:
    def __init__(self, db_path: Path) -> None:
        self.db_path = db_path
        db_path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.RLock()
        self._conn = sqlite3.connect(str(db_path), check_same_thread=False)
        self._conn.execute("PRAGMA journal_mode=WAL")
        self._conn.execute("PRAGMA synchronous=NORMAL")
        self._conn.executescript(_SCHEMA)
        self._conn.commit()
        self._hits = 0
        self._misses = 0

    # ── key derivation ────────────────────────────────────────────────────────

    @staticmethod
    def make_key(
        model: str,
        prompt: str,
        params: Optional[Dict[str, Any]] = None,
        prompts_version: str = "",
    ) -> str:
        payload = json.dumps(
            {"model": model, "prompt": prompt,
             "params": params or {}, "prompts_version": prompts_version},
            sort_keys=True, ensure_ascii=False,
        )
        return hashlib.sha256(payload.encode()).hexdigest()

    @staticmethod
    def make_embedding_key(model: str, text: str) -> str:
        return hashlib.sha256(f"{model}\x00{text}".encode()).hexdigest()

    # ── response cache ────────────────────────────────────────────────────────

    @_locked
    def lookup(self, key: str) -> Optional[str]:
        row = self._conn.execute(
            "SELECT response_text FROM response_cache WHERE cache_key = ?", (key,)
        ).fetchone()
        if row:
            self._hits += 1
            return row[0]
        self._misses += 1
        return None

    @_locked
    def store(
        self,
        key: str,
        model: str,
        prompt: str,
        response: str,
        metadata: Optional[Dict[str, Any]] = None,
        call_type: str = "default",
    ) -> None:
        now = datetime.utcnow().isoformat()
        self._conn.execute(
            """INSERT OR REPLACE INTO response_cache
               (cache_key, model, prompt_preview, response_text,
                response_metadata, created_at, hit_count, last_accessed, call_type)
               VALUES (?, ?, ?, ?, ?, ?, 0, ?, ?)""",
            (
                key, model, prompt[:200],
                response,
                json.dumps(metadata) if metadata else None,
                now, now, call_type,
            ),
        )
        self._conn.commit()

    @_locked
    def record_hit(self, key: str) -> None:
        now = datetime.utcnow().isoformat()
        self._conn.execute(
            "UPDATE response_cache SET hit_count = hit_count + 1, last_accessed = ? WHERE cache_key = ?",
            (now, key),
        )
        self._conn.commit()

    # ── embedding cache ───────────────────────────────────────────────────────

    @_locked
    def lookup_embedding(self, key: str) -> Optional[List[float]]:
        row = self._conn.execute(
            "SELECT vector FROM embedding_cache WHERE cache_key = ?", (key,)
        ).fetchone()
        if row is None:
            return None
        blob: bytes = row[0]
        n = len(blob) // 4
        return list(struct.unpack(f"{n}f", blob))

    @_locked
    def store_embedding(self, key: str, model: str, text: str, vector: List[float]) -> None:
        blob = struct.pack(f"{len(vector)}f", *vector)
        now = datetime.utcnow().isoformat()
        self._conn.execute(
            """INSERT OR REPLACE INTO embedding_cache
               (cache_key, model, text_preview, vector, created_at)
               VALUES (?, ?, ?, ?, ?)""",
            (key, model, text[:200], blob, now),
        )
        self._conn.commit()

    # ── admin ─────────────────────────────────────────────────────────────────

    def stats(self) -> Dict[str, Any]:
        rc = self._conn.execute(
            "SELECT COUNT(*), SUM(hit_count) FROM response_cache"
        ).fetchone()
        ec = self._conn.execute(
            "SELECT COUNT(*) FROM embedding_cache"
        ).fetchone()
        by_type = self._conn.execute(
            "SELECT call_type, COUNT(*), SUM(hit_count) FROM response_cache GROUP BY call_type"
        ).fetchall()
        size_bytes = self.db_path.stat().st_size if self.db_path.exists() else 0
        return {
            "response_entries": rc[0] or 0,
            "response_total_hits": rc[1] or 0,
            "embedding_entries": ec[0] or 0,
            "size_mb": round(size_bytes / 1024 / 1024, 2),
            "session_hits": self._hits,
            "session_misses": self._misses,
            "session_hit_rate": (
                round(self._hits / (self._hits + self._misses) * 100, 1)
                if (self._hits + self._misses) > 0 else 0.0
            ),
            "by_call_type": [
                {"call_type": r[0], "entries": r[1], "total_hits": r[2] or 0}
                for r in by_type
            ],
        }

    def invalidate_model(self, model_name: str) -> int:
        c1 = self._conn.execute(
            "DELETE FROM response_cache WHERE model = ?", (model_name,)
        ).rowcount
        c2 = self._conn.execute(
            "DELETE FROM embedding_cache WHERE model = ?", (model_name,)
        ).rowcount
        self._conn.commit()
        return c1 + c2

    def invalidate_older_than(self, days: int) -> int:
        cutoff = (datetime.utcnow() - timedelta(days=days)).isoformat()
        c1 = self._conn.execute(
            "DELETE FROM response_cache WHERE created_at < ?", (cutoff,)
        ).rowcount
        c2 = self._conn.execute(
            "DELETE FROM embedding_cache WHERE created_at < ?", (cutoff,)
        ).rowcount
        self._conn.commit()
        return c1 + c2

    def clear(self) -> None:
        self._conn.execute("DELETE FROM response_cache")
        self._conn.execute("DELETE FROM embedding_cache")
        self._conn.commit()

    def inspect(self, key: str) -> Optional[Dict[str, Any]]:
        row = self._conn.execute(
            """SELECT cache_key, model, prompt_preview, response_text,
                      response_metadata, created_at, hit_count, last_accessed, call_type
               FROM response_cache WHERE cache_key = ?""",
            (key,),
        ).fetchone()
        if row is None:
            return None
        cols = ["cache_key", "model", "prompt_preview", "response_text",
                "response_metadata", "created_at", "hit_count", "last_accessed", "call_type"]
        return dict(zip(cols, row))

    def close(self) -> None:
        self._conn.close()


def prompts_version(prompts_path: Path) -> str:
    """sha256 of domain_prompts.json content — changes whenever prompts are edited."""
    try:
        return hashlib.sha256(prompts_path.read_bytes()).hexdigest()
    except OSError:
        return ""
