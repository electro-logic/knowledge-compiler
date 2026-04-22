"""
Handles persistent storage for the knowledge graph using SQLite.
Includes tracking for processed file hashes to support incremental ingestion.
"""

import sqlite3
import json
from typing import Dict, List, Any, Optional


class SQLiteGraphStore:
    def __init__(self, database_path: str = "knowledge_compiler.db") -> None:
        self.db_path = database_path
        self._initialize_db()

    def _initialize_db(self) -> None:
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS nodes (
                    id TEXT PRIMARY KEY,
                    type TEXT,
                    data TEXT
                )
            """)
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS edges (
                    id TEXT PRIMARY KEY,
                    source TEXT,
                    target TEXT,
                    relation TEXT,
                    data TEXT,
                    FOREIGN KEY(source) REFERENCES nodes(id),
                    FOREIGN KEY(target) REFERENCES nodes(id)
                )
            """)
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS processed_files (
                    file_path TEXT PRIMARY KEY,
                    file_hash TEXT,
                    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP
                )
            """)
            conn.commit()

    def get_file_hash(self, file_path: str) -> Optional[str]:
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT file_hash FROM processed_files WHERE file_path = ?", (file_path,))
            result = cursor.fetchone()
            return result[0] if result else None

    def update_file_record(self, file_path: str, file_hash: str) -> None:
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            cursor.execute("""
                INSERT OR REPLACE INTO processed_files (file_path, file_hash, updated_at)
                VALUES (?, ?, CURRENT_TIMESTAMP)
            """, (file_path, file_hash))
            conn.commit()

    def add_concept(self, node: Any) -> None:
        self._upsert_node(node.id, "concept", node.model_dump_json())

    def add_pattern(self, node: Any) -> None:
        self._upsert_node(node.id, "pattern", node.model_dump_json())

    def add_failure(self, node: Any) -> None:
        self._upsert_node(node.id, "failure", node.model_dump_json())

    def add_evidence(self, node: Any) -> None:
        self._upsert_node(node.id, "evidence", node.model_dump_json())

    def add_relation(self, relation: Any) -> None:
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            cursor.execute("""
                INSERT OR REPLACE INTO edges (id, source, target, relation, data)
                VALUES (?, ?, ?, ?, ?)
            """, (
                relation.id,
                relation.source,
                relation.target,
                relation.relation,
                relation.model_dump_json()
            ))
            conn.commit()

    def _upsert_node(self, node_id: str, node_type: str, data_json: str) -> None:
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            cursor.execute("""
                INSERT OR REPLACE INTO nodes (id, type, data)
                VALUES (?, ?, ?)
            """, (node_id, node_type, data_json))
            conn.commit()

    def get_concept_context(self, node_id: str) -> Dict[str, Any]:
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT type, data FROM nodes WHERE id = ?", (node_id,))
            node_row = cursor.fetchone()
            if not node_row:
                return {}

            cursor.execute("""
                SELECT target, relation, data FROM edges WHERE source = ?
            """, (node_id,))
            neighbors = [
                {"target": r[0], "relation": r[1], "data": json.loads(r[2])}
                for r in cursor.fetchall()
            ]

            return {
                "node": json.loads(node_row[1]),
                "type": node_row[0],
                "relationships": neighbors
            }

    def stats(self) -> Dict[str, int]:
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT type, COUNT(*) FROM nodes GROUP BY type")
            node_counts = {row[0]: row[1] for row in cursor.fetchall()}
            cursor.execute("SELECT COUNT(*) FROM edges")
            node_counts["edges"] = cursor.fetchone()[0]
            return node_counts