# FILE: graph/sqlite_store.py
"""
SQLite persistence layer for the Probabilistic Knowledge Graph.
v4.5: Implemented Dynamic Weight Accumulation and Consensus-Prioritized Pathfinding.
"""
import sqlite3
import json
from typing import Dict, List, Any, Optional, Tuple

class SQLiteGraphStore:
    def __init__(self, database_path: str = "knowledge_compiler.db") -> None:
        self.db_path = database_path
        self._initialize_db()

    def _initialize_db(self) -> None:
        """Initializes the PKG schema with support for weighted consensus."""
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            cursor.execute("CREATE TABLE IF NOT EXISTS nodes (id TEXT PRIMARY KEY, type TEXT, data TEXT)")
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS edges (
                    id TEXT PRIMARY KEY, source TEXT, target TEXT, relation TEXT, data TEXT,
                    weight REAL DEFAULT 1.0, citation_count INTEGER DEFAULT 1,
                    FOREIGN KEY(source) REFERENCES nodes(id), FOREIGN KEY(target) REFERENCES nodes(id),
                    UNIQUE(source, target, relation)
                )
            """)
            cursor.execute("CREATE TABLE IF NOT EXISTS processed_files (file_path TEXT PRIMARY KEY, file_hash TEXT, updated_at DATETIME DEFAULT CURRENT_TIMESTAMP)")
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
            cursor.execute("INSERT OR REPLACE INTO processed_files (file_path, file_hash, updated_at) VALUES (?, ?, CURRENT_TIMESTAMP)", (file_path, file_hash))
            conn.commit()

    def add_nodes_batch(self, nodes_data: List[Tuple[str, str, Dict[str, Any]]]) -> None:
        """Batch upserts nodes while protecting human-verified glossary entries."""
        if not nodes_data: return
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            ids = [n[0] for n in nodes_data]
            placeholders = ','.join(['?'] * len(ids))
            cursor.execute(f"SELECT id, data FROM nodes WHERE id IN ({placeholders})", ids)
            existing_nodes = {row[0]: json.loads(row[1]) for row in cursor.fetchall()}
            
            batch_insert = []
            for n_id, n_type, metadata in nodes_data:
                existing = existing_nodes.get(n_id)
                if existing and existing.get("source") == "glossary" and metadata.get("source") != "glossary":
                    continue 
                batch_insert.append((n_id, n_type, json.dumps(metadata)))
            
            if batch_insert:
                cursor.executemany("INSERT OR REPLACE INTO nodes (id, type, data) VALUES (?, ?, ?)", batch_insert)
            conn.commit()

    def add_relations_batch(self, relations: List[Any]) -> None:
        """
        Dynamic Weight Accumulation.
        Update = Current Weight + (LLM Confidence * 0.2 Damping Factor).
        """
        if not relations: return
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            batch_data = [
                (r.id, r.source, r.target, r.relation, r.model_dump_json(), getattr(r, "confidence", 1.0))
                for r in relations
            ]
            cursor.executemany("""
                INSERT INTO edges (id, source, target, relation, data, weight, citation_count)
                VALUES (?, ?, ?, ?, ?, ?, 1)
                ON CONFLICT(source, target, relation) DO UPDATE SET
                    citation_count = edges.citation_count + 1,
                    weight = edges.weight + (excluded.weight * 0.2),
                    data = excluded.data
            """, batch_data)
            conn.commit()

    def find_paths(self, start_node_id: str, max_depth: int = 3, min_weight: float = 0.5) -> List[List[Dict[str, Any]]]:
        """Best-First Search prioritizing high-weight consensus paths."""
        all_paths = []
        queue = [(-1.0, start_node_id, [])]
        visited = {} 

        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            while queue:
                neg_weight, current_node, path = queue.pop(0)
                if len(path) >= max_depth: continue

                cursor.execute("SELECT target, relation, weight, citation_count FROM edges WHERE source = ?", (current_node,))
                neighbors = sorted(cursor.fetchall(), key=lambda x: x[2], reverse=True)

                for target, relation, weight, citation_count in neighbors:
                    if weight < min_weight: continue
                    new_path = path + [{
                        "source": current_node, "target": target, "relation": relation,
                        "weight": weight, "citation_count": citation_count
                    }]
                    all_paths.append(new_path)
                    if target not in visited or weight > visited[target]:
                        visited[target] = weight
                        queue.append((-weight, target, new_path))
                        
        return sorted(all_paths, key=lambda p: p[-1]['weight'], reverse=True)

    def get_concept_context(self, node_id: str) -> Dict[str, Any]:
        """Retrieves node metadata and top-weighted relationships."""
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT type, data FROM nodes WHERE id = ?", (node_id,))
            node_row = cursor.fetchone()
            if not node_row: return {}
            cursor.execute("SELECT target, relation, data, weight, citation_count FROM edges WHERE source = ?", (node_id,))
            neighbors = sorted(
                [{"target": r[0], "relation": r[1], "data": json.loads(r[2]), "weight": r[3], "citation_count": r[4]} for r in cursor.fetchall()],
                key=lambda x: x.get("weight", 0), reverse=True
            )
            return {"node": json.loads(node_row[1]), "type": node_row[0], "relationships": neighbors[:15]}

    def get_connectivity_stats(self) -> Dict[str, Any]:
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT id FROM nodes")
            all_nodes = {row[0] for row in cursor.fetchall()}
            cursor.execute("SELECT source, target FROM edges")
            edges = cursor.fetchall()
            connected_nodes = {node for edge in edges for node in edge}
            cursor.execute("SELECT type, COUNT(*) FROM nodes GROUP BY type")
            type_counts = {row[0]: row[1] for row in cursor.fetchall()}
            return {
                "total_nodes": len(all_nodes), "total_edges": len(edges),
                "connected_count": len(connected_nodes), "isolated_count": len(all_nodes - connected_nodes),
                "isolated_node_ids": list(all_nodes - connected_nodes), "node_types": type_counts,
                "density": (len(edges) / (len(all_nodes) * (len(all_nodes) - 1))) if len(all_nodes) > 1 else 0
            }