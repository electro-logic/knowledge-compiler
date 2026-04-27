"""
SQLite persistence layer for the Probabilistic Knowledge Graph.
v5.1: Implemented Directional BFS (Forward/Backward) for Intent-Aware Traversal.
"""
import sqlite3
import json
import logging
from typing import Dict, List, Any, Optional, Tuple, Set

class SQLiteGraphStore:
    def __init__(self, database_path: str = "knowledge_compiler.db") -> None:
        self.db_path = database_path
        self.logger = logging.getLogger("SQLiteGraphStore")
        self._initialize_db()

    def _initialize_db(self) -> None:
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
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS processed_files (
                    file_path TEXT PRIMARY KEY, file_hash TEXT, 
                    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP
                )
            """)
            conn.commit()

    def get_decayed_subgraph(
        self, 
        start_node_ids: List[str], 
        max_depth: int = 3, 
        decay_factor: float = 0.85,
        direction: str = "both"
    ) -> Dict[str, List[Dict[str, Any]]]:
        """Performs an Intent-Aware, cycle-safe BFS to extract a weighted causal neighborhood."""
        visited_nodes: Set[str] = set()
        collected_nodes: Dict[str, Dict[str, Any]] = {}
        collected_edges: List[Dict[str, Any]] = []
        
        # Queue format: (node_id, current_depth, current_decay)
        queue: List[Tuple[str, int, float]] = [(nid, 0, 1.0) for nid in start_node_ids]

        with sqlite3.connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row
            cursor = conn.cursor()

            while queue:
                curr_id, depth, weight_multiplier = queue.pop(0)
                
                if curr_id in visited_nodes or depth > max_depth:
                    continue
                
                visited_nodes.add(curr_id)

                # 1. Fetch Node Metadata
                cursor.execute("SELECT type, data FROM nodes WHERE id = ?", (curr_id,))
                node_row = cursor.fetchone()
                if node_row:
                    node_data = json.loads(node_row["data"])
                    node_data["id"] = curr_id
                    collected_nodes[curr_id] = node_data

                # 2. Fetch Neighbors based on Traversal Intent
                if depth < max_depth:
                    if direction == "forward":
                        query = "SELECT source, target, relation, weight, citation_count, data FROM edges WHERE source = ?"
                        params = (curr_id,)
                    elif direction == "backward":
                        query = "SELECT source, target, relation, weight, citation_count, data FROM edges WHERE target = ?"
                        params = (curr_id,)
                    else:
                        query = "SELECT source, target, relation, weight, citation_count, data FROM edges WHERE source = ? OR target = ?"
                        params = (curr_id, curr_id)

                    cursor.execute(query, params)
                    
                    for row in cursor.fetchall():
                        src_id = row["source"]
                        tgt_id = row["target"]
                        next_id = tgt_id if src_id == curr_id else src_id
                        
                        decayed_wt = row["weight"] * weight_multiplier
                        
                        edge_entry = {
                            "source": src_id,
                            "target": tgt_id,
                            "relation": row["relation"],
                            "weight": row["weight"],
                            "decayed_weight": decayed_wt,
                            "citation_count": row["citation_count"],
                            "metadata": json.loads(row["data"])
                        }
                        
                        # Prevent duplicate edges in the output
                        if edge_entry not in collected_edges:
                            collected_edges.append(edge_entry)
                        
                        if next_id not in visited_nodes:
                            queue.append((next_id, depth + 1, decayed_wt * decay_factor))

        return {
            "nodes": list(collected_nodes.values()),
            "edges": collected_edges
        }

    def get_file_hash(self, file_path: str) -> Optional[str]:
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT file_hash FROM processed_files WHERE file_path = ?", (file_path,))
            res = cursor.fetchone()
            return res[0] if res else None

    def update_file_record(self, file_path: str, file_hash: str) -> None:
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            cursor.execute("""
                INSERT OR REPLACE INTO processed_files (file_path, file_hash, updated_at) 
                VALUES (?, ?, CURRENT_TIMESTAMP)
            """, (file_path, file_hash))
            conn.commit()

    def add_nodes_batch(self, nodes_data: List[Tuple[str, str, Dict[str, Any]]]) -> None:
        if not nodes_data: return
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            for n_id, n_type, metadata in nodes_data:
                cursor.execute("SELECT data FROM nodes WHERE id = ?", (n_id,))
                existing = cursor.fetchone()
                if existing:
                    existing_meta = json.loads(existing[0])
                    if existing_meta.get("source") == "glossary" and metadata.get("source") != "glossary":
                        continue
                cursor.execute("INSERT OR REPLACE INTO nodes (id, type, data) VALUES (?, ?, ?)", 
                             (n_id, n_type, json.dumps(metadata)))
            conn.commit()

    def add_relations_batch(self, relations: List[Any]) -> None:
        if not relations: return
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            batch = [(r.id, r.source, r.target, r.relation, r.model_dump_json(), getattr(r, "confidence", 1.0)) 
                     for r in relations]
            cursor.executemany("""
                INSERT INTO edges (id, source, target, relation, data, weight, citation_count)
                VALUES (?, ?, ?, ?, ?, ?, 1)
                ON CONFLICT(source, target, relation) DO UPDATE SET
                    citation_count = edges.citation_count + 1,
                    weight = edges.weight + (excluded.weight * 0.2),
                    data = excluded.data
            """, batch)
            conn.commit()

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
            node_count = len(all_nodes)
            edge_count = len(edges)
            density = (edge_count / (node_count * (node_count - 1))) if node_count > 1 else 0
            return {
                "total_nodes": node_count, "total_edges": edge_count,
                "connected_count": len(connected_nodes), "isolated_count": len(all_nodes - connected_nodes),
                "isolated_node_ids": list(all_nodes - connected_nodes), "node_types": type_counts,
                "density": density
            }
    
    def get_concept_context(self, node_id: str) -> Optional[Dict[str, Any]]:
        """Retrieves raw metadata for a specific node for attribute merging."""
        try:
            with sqlite3.connect(self.db_path) as conn:
                conn.row_factory = sqlite3.Row
                cursor = conn.cursor()
                cursor.execute("SELECT type, data FROM nodes WHERE id = ?", (node_id,))
                row = cursor.fetchone()
                if row:
                    return {"type": row["type"], "node": json.loads(row["data"])}
        except Exception as e:
            self.logger.error(f"Failed to retrieve node context for {node_id}: {e}")
        return None