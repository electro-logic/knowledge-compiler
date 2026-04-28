"""
SQLite-based persistent storage for the Knowledge Intermediate Representation (KIR).
v6.3: Added source-normalized consensus tracking and deterministic edge updates.
"""
import sqlite3
import json
import logging
from typing import Dict, Any, List, Optional

class SQLiteGraphStore:
    def __init__(self, db_path: str = "data/knowledge_graph.db"):
        self.db_path = db_path
        self.logger = logging.getLogger("SQLiteGraphStore")
        self._initialize_db()

    def _initialize_db(self) -> None:
        """Initializes tables for nodes and edges with consensus metadata."""
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            # Node storage
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS nodes (
                    id TEXT PRIMARY KEY,
                    type TEXT,
                    data TEXT
                )
            """)
            # Edge storage with source_files for consensus tracking
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS edges (
                    id TEXT PRIMARY KEY,
                    source TEXT,
                    target TEXT,
                    relation TEXT,
                    weight REAL,
                    citation_count INTEGER,
                    source_files TEXT,
                    data TEXT
                )
            """)
            conn.commit()

    def upsert_node(self, node_id: str, data: Dict[str, Any], node_type: str) -> None:
        """Inserts or updates a node in the graph."""
        try:
            with sqlite3.connect(self.db_path) as conn:
                cursor = conn.cursor()
                cursor.execute(
                    "INSERT OR REPLACE INTO nodes (id, type, data) VALUES (?, ?, ?)",
                    (node_id, node_type, json.dumps(data))
                )
                conn.commit()
        except sqlite3.Error as e:
            self.logger.error(f"Failed to upsert node {node_id}: {e}")

    def insert_edge(self, edge_data: Dict[str, Any]) -> None:
        """Performs the initial insertion of a relation edge."""
        try:
            with sqlite3.connect(self.db_path) as conn:
                cursor = conn.cursor()
                cursor.execute("""
                    INSERT INTO edges (id, source, target, relation, weight, citation_count, source_files, data)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """, (
                    edge_data["id"], edge_data["source"], edge_data["target"],
                    edge_data["relation"], edge_data.get("weight", 1.0),
                    edge_data.get("citation_count", 1),
                    edge_data.get("source_files", "[]"),
                    json.dumps(edge_data)
                ))
                conn.commit()
        except sqlite3.IntegrityError:
            self.logger.warning(f"Edge {edge_data['id']} already exists. Use update_edge_consensus.")
        except sqlite3.Error as e:
            self.logger.error(f"Database error during edge insertion: {e}")

    def update_edge_consensus(self, edge_id: str, weight: float, citation_count: int, source_files: str) -> None:
        """Updates an edge with new consensus weights and aggregated source lists."""
        try:
            with sqlite3.connect(self.db_path) as conn:
                cursor = conn.cursor()
                cursor.execute("""
                    UPDATE edges 
                    SET weight = ?, citation_count = ?, source_files = ?
                    WHERE id = ?
                """, (weight, citation_count, source_files, edge_id))
                conn.commit()
        except sqlite3.Error as e:
            self.logger.error(f"Failed to update consensus for edge {edge_id}: {e}")

    def get_edge(self, edge_id: str) -> Optional[Dict[str, Any]]:
        """Retrieves a single edge and its consensus metadata."""
        with sqlite3.connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row
            cursor = conn.cursor()
            cursor.execute("SELECT * FROM edges WHERE id = ?", (edge_id,))
            row = cursor.fetchone()
            return dict(row) if row else None

    def get_all_edges(self) -> List[Dict[str, Any]]:
        """Returns all edges in the graph for densification/pruning."""
        with sqlite3.connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row
            cursor = conn.cursor()
            cursor.execute("SELECT * FROM edges")
            return [dict(row) for row in cursor.fetchall()]

    def delete_edge(self, edge_id: str) -> None:
        """Removes an edge from the store (used during pruning)."""
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            cursor.execute("DELETE FROM edges WHERE id = ?", (edge_id,))
            conn.commit()

    def get_decayed_subgraph(self, start_node_ids: List[str], max_depth: int, decay_factor: float, direction: str = "both") -> Dict[str, Any]:
        """Traverses the graph to retrieve a localized neighborhood for reasoning."""
        nodes, edges = {}, []
        visited = set()
        queue = [(nid, 0, 1.0) for nid in start_node_ids]

        with sqlite3.connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row
            cursor = conn.cursor()

            while queue:
                curr_id, depth, weight = queue.pop(0)
                if curr_id in visited or depth > max_depth: continue
                visited.add(curr_id)

                # Fetch node details
                cursor.execute("SELECT * FROM nodes WHERE id = ?", (curr_id,))
                n_row = cursor.fetchone()
                if n_row: nodes[curr_id] = json.loads(n_row["data"])

                # Fetch neighbor edges
                query = "SELECT * FROM edges WHERE source = ?" if direction == "forward" else \
                        "SELECT * FROM edges WHERE target = ?" if direction == "backward" else \
                        "SELECT * FROM edges WHERE source = ? OR target = ?"
                
                cursor.execute(query, (curr_id,) if direction != "both" else (curr_id, curr_id))
                for e_row in cursor.fetchall():
                    edge = dict(e_row)
                    edge["decayed_weight"] = edge["weight"] * weight
                    edges.append(edge)
                    
                    next_id = edge["target"] if edge["source"] == curr_id else edge["source"]
                    queue.append((next_id, depth + 1, edge["decayed_weight"] * decay_factor))

        return {"nodes": list(nodes.values()), "edges": edges}

    def get_connectivity_stats(self) -> Dict[str, Any]:
        """Calculates graph integrity metrics including density and island counts."""
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT COUNT(*) FROM nodes")
            total_nodes = cursor.fetchone()[0]
            cursor.execute("SELECT COUNT(*) FROM edges")
            total_edges = cursor.fetchone()[0]
            
            cursor.execute("SELECT DISTINCT source FROM edges UNION SELECT DISTINCT target FROM edges")
            connected_nodes = len(cursor.fetchall())
            
            density = (2 * total_edges) / (total_nodes * (total_nodes - 1)) if total_nodes > 1 else 0
            
            return {
                "total_nodes": total_nodes,
                "total_edges": total_edges,
                "connected_count": connected_nodes,
                "isolated_count": total_nodes - connected_nodes,
                "density": density
            }