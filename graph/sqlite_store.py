"""
Handles persistent storage for the knowledge graph using SQLite.
Includes metrics for node connectivity, isolated node detection, and incremental hashing.
"""

import sqlite3
import json
from typing import Dict, List, Any, Optional, Set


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

    def _upsert_node(self, node_id: str, node_type: str, data_json: str) -> None:
        # FIXED: Replaced missing self._get_connection() with sqlite3.connect
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            
            # Parse the incoming JSON string so we can check its source tag
            incoming_data = json.loads(data_json)
            
            # --- ABSOLUTE GLOSSARY PRIORITY CHECK ---
            cursor.execute("SELECT data FROM nodes WHERE id = ?", (node_id,))
            row = cursor.fetchone()
            if row:
                existing_data = json.loads(row[0])
                if existing_data.get("source") == "glossary" and incoming_data.get("source") != "glossary":
                    # Silently drop the update to protect the glossary definition
                    return
            # ----------------------------------------
            
            # Use the original data_json string for the insert
            cursor.execute(
                "INSERT OR REPLACE INTO nodes (id, type, data) VALUES (?, ?, ?)",
                (node_id, node_type, data_json)
            )
            conn.commit()

    # NEW: Added add_node so compile.py can pass dictionaries directly
    def add_node(self, node_id: str, node_type: str, data: Dict[str, Any]) -> None:
        self._upsert_node(node_id, node_type, json.dumps(data))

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
            """, (relation.id, relation.source, relation.target, relation.relation, relation.model_dump_json()))
            conn.commit()

    def find_paths(self, start_node_id: str, max_depth: int = 3) -> List[List[Dict[str, Any]]]:
        paths = []
        queue = [(start_node_id, [])]
        visited = set()
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            while queue:
                current_node, path = queue.pop(0)
                if len(path) >= max_depth:
                    continue
                cursor.execute("SELECT target, relation FROM edges WHERE source = ?", (current_node,))
                for target, relation in cursor.fetchall():
                    new_path = path + [{"source": current_node, "target": target, "relation": relation}]
                    paths.append(new_path)
                    state = (target, tuple(sorted([e['relation'] for e in new_path])))
                    if state not in visited:
                        visited.add(state)
                        queue.append((target, new_path))
        return paths

    def get_connectivity_stats(self) -> Dict[str, Any]:
        """Calculates graph topology metrics including isolated vs connected node sets."""
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT id FROM nodes")
            all_nodes = {row[0] for row in cursor.fetchall()}
            
            cursor.execute("SELECT source, target FROM edges")
            edges = cursor.fetchall()
            connected_nodes = {node for edge in edges for node in edge}
            isolated_nodes = all_nodes - connected_nodes

            cursor.execute("SELECT type, COUNT(*) FROM nodes GROUP BY type")
            type_counts = {row[0]: row[1] for row in cursor.fetchall()}

            return {
                "total_nodes": len(all_nodes),
                "total_edges": len(edges),
                "connected_count": len(connected_nodes),
                "isolated_count": len(isolated_nodes),
                "isolated_node_ids": list(isolated_nodes),
                "node_types": type_counts,
                "density": (len(edges) / (len(all_nodes) * (len(all_nodes) - 1))) if len(all_nodes) > 1 else 0
            }

    def get_concept_context(self, node_id: str) -> Dict[str, Any]:
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            
            cursor.execute("SELECT type, data FROM nodes WHERE id = ?", (node_id,))
            node_row = cursor.fetchone()
            if not node_row:
                return {}
                
            cursor.execute("SELECT target, relation, data FROM edges WHERE source = ?", (node_id,))
            neighbors = [{"target": r[0], "relation": r[1], "data": json.loads(r[2])} for r in cursor.fetchall()]
            
            # --- EDGE PRIORITIZATION & CONTEXT LIMITING ---
            # Give high weights to causal/actionable relations
            weights = {
                "fixes": 10, "prevents": 10, "causes": 10, 
                "mitigates": 9, "decreases": 8, "increases": 8, 
                "depends_on": 7, "used_in": 6, "part_of": 5, 
                "implements": 5, "contradicts": 4, "similar_to": 1
            }
            
            # Sort neighbors so the most critical edges are at the top of the context
            neighbors = sorted(neighbors, key=lambda x: weights.get(x["relation"], 0), reverse=True)
            
            # Cap the neighborhood size to protect the LLM Context Window (e.g., max 15 edges)
            neighbors = neighbors[:15]
            # ----------------------------------------------
            
            return {"node": json.loads(node_row[1]), "type": node_row[0], "relationships": neighbors}

    def relation_exists(self, source: str, target: str, relation: str) -> bool:
        """Checks if a semantic triple (A, B, relation) already exists."""
        cursor = self.conn.cursor()
        cursor.execute(
            "SELECT 1 FROM edges WHERE source = ? AND target = ? AND relation = ?",
            (source, target, relation)
        )
        return cursor.fetchone() is not None        