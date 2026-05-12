"""
SQLite persistence layer for Knowledge Compiler v6.7.

Stores the knowledge graph as two tables: nodes (with layer, domain, and
functional_role columns for law enforcement) and edges (with consensus weight,
citation_count, and source_files for provenance tracking). WAL journal mode
enables concurrent reads during write-heavy ingestion runs.

# TODO(v6.8): Add covering indexes on edges(source) and edges(target) to
# speed up the subgraph BFS query, which currently does a full table scan
# per hop for large graphs (> 5 000 edges).
"""
import sqlite3
import json
import logging
from typing import Dict, List, Any, Optional, Tuple, Set

class SQLiteGraphStore:
    def __init__(self, db_path: str = "data/knowledge_graph.db"):
        self.db_path = db_path
        self.logger = logging.getLogger("SQLiteGraphStore")
        self._initialize_db()

    def _initialize_db(self) -> None:
        """Initializes tables for nodes, edges, and file-tracking telemetry."""
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            cursor.execute("PRAGMA journal_mode=WAL")
            cursor.execute("PRAGMA synchronous=NORMAL")
            # v6.6 Update: Added name, layer, functional_role, and domain
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS nodes (
                    id TEXT PRIMARY KEY,
                    name TEXT,
                    type TEXT,
                    layer TEXT,
                    functional_role TEXT,
                    domain TEXT,
                    data TEXT
                )
            """)
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS edges (
                    id TEXT PRIMARY KEY, source TEXT, target TEXT, relation TEXT, weight REAL,
                    citation_count INTEGER, source_files TEXT, data TEXT
                )
            """)
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS processed_files (
                    file_path TEXT PRIMARY KEY, file_hash TEXT,
                    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP
                )
            """)
            # v7.0.0-alpha.0: Self-healing provenance migration.
            # Guard makes this idempotent — safe to run on every startup.
            existing_node_cols = [row[1] for row in cursor.execute("PRAGMA table_info(nodes)")]
            if "dataset_name" not in existing_node_cols:
                cursor.execute("ALTER TABLE nodes ADD COLUMN dataset_name TEXT DEFAULT 'unknown'")
            existing_edge_cols = [row[1] for row in cursor.execute("PRAGMA table_info(edges)")]
            if "dataset_name" not in existing_edge_cols:
                cursor.execute("ALTER TABLE edges ADD COLUMN dataset_name TEXT DEFAULT 'unknown'")
            # v7.6.2: bridge_tier column for tiered traversal decay (Phase 4).
            if "bridge_tier" not in existing_edge_cols:
                cursor.execute(
                    "ALTER TABLE edges ADD COLUMN bridge_tier TEXT DEFAULT 'same_subdomain'"
                )
            # v7.6.2: si_unit column on nodes for physical-quantity metadata.
            if "si_unit" not in existing_node_cols:
                cursor.execute("ALTER TABLE nodes ADD COLUMN si_unit TEXT")
            conn.commit()

    def get_file_hash(self, file_path: str) -> Optional[str]:
        """Retrieves the last known hash of a file to prevent redundant ingestion."""
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT file_hash FROM processed_files WHERE file_path = ?", (file_path,))
            res = cursor.fetchone()
            return res[0] if res else None

    def update_file_record(self, file_path: str, file_hash: str) -> None:
        """Updates the record for a processed file with its current hash."""
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            cursor.execute("""
                INSERT OR REPLACE INTO processed_files (file_path, file_hash, updated_at) 
                VALUES (?, ?, CURRENT_TIMESTAMP)
            """, (file_path, file_hash))
            conn.commit()

    def upsert_nodes_batch(
        self,
        nodes: List[Tuple[str, Dict[str, Any], str]],
        dataset_name: str = "unknown",
    ) -> None:
        """Bulk inserts/updates nodes in a single transaction."""
        if not nodes:
            return
        rows = [
            (
                node_id,
                data.get("name", node_id),
                node_type,
                data.get("layer", "rtl"),
                data.get("functional_role"),
                data.get("domain", "digital_logic"),
                json.dumps(data),
                dataset_name,
                data.get("si_unit"),
            )
            for node_id, data, node_type in nodes
        ]
        try:
            with sqlite3.connect(self.db_path) as conn:
                conn.executemany(
                    "INSERT OR REPLACE INTO nodes "
                    "(id, name, type, layer, functional_role, domain, data, dataset_name, si_unit) "
                    "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                    rows,
                )
        except sqlite3.Error as e:
            self.logger.error(f"Failed to batch upsert nodes: {e}")

    def upsert_node(self, node_id: str, data: Dict[str, Any], node_type: str) -> None:
        """Inserts or updates a single node. Prefer upsert_nodes_batch for bulk writes."""
        self.upsert_nodes_batch([(node_id, data, node_type)])

    def insert_edge(self, edge_data: Dict[str, Any]) -> None:
        """Performs initial insertion of a relation edge.

        Reads dataset_name from edge_data if present; defaults to 'unknown'.
        """
        try:
            with sqlite3.connect(self.db_path) as conn:
                cursor = conn.cursor()
                cursor.execute(
                    "INSERT INTO edges "
                    "(id, source, target, relation, weight, citation_count, source_files, data, "
                    "dataset_name, bridge_tier) "
                    "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                    (
                        edge_data["id"], edge_data["source"], edge_data["target"],
                        edge_data["relation"], edge_data.get("weight", 1.0),
                        edge_data.get("citation_count", 1),
                        edge_data.get("source_files", "[]"),
                        json.dumps(edge_data),
                        edge_data.get("dataset_name", "unknown"),
                        edge_data.get("bridge_tier", "same_subdomain"),
                    ),
                )
                conn.commit()
        except sqlite3.Error as e:
            self.logger.error(f"Database error during edge insertion: {e}")

    def update_edge_consensus(self, edge_id: str, weight: float, citation_count: int, source_files: str, confidence: float = 0.0) -> None:
        """Updates an edge with aggregated consensus weights and source lists."""
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            cursor.execute("""
                UPDATE edges SET weight = ?, citation_count = ?, source_files = ?,
                data = json_set(data, '$.confidence', MAX(CAST(json_extract(data, '$.confidence') AS REAL), ?))
                WHERE id = ?
            """, (weight, citation_count, source_files, confidence, edge_id))
            conn.commit()

    def get_edge(self, edge_id: str) -> Optional[Dict[str, Any]]:
        with sqlite3.connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row
            cursor = conn.cursor()
            cursor.execute("SELECT * FROM edges WHERE id = ?", (edge_id,))
            row = cursor.fetchone()
            return dict(row) if row else None

    def get_concept_context(self, node_id: str) -> Optional[Dict[str, Any]]:
        """Returns {'node': data_dict, 'type': node_type} for the given node_id, or None."""
        with sqlite3.connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row
            cursor = conn.cursor()
            cursor.execute("SELECT * FROM nodes WHERE id = ?", (node_id,))
            row = cursor.fetchone()
            if not row:
                return None
            data = json.loads(row["data"]) if row["data"] else {}
            return {"node": data, "type": row["type"]}

    def get_all_nodes(self) -> List[Dict[str, Any]]:
        with sqlite3.connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row
            cursor = conn.cursor()
            cursor.execute("SELECT * FROM nodes")
            return [dict(row) for row in cursor.fetchall()]

    def get_all_edges(self) -> List[Dict[str, Any]]:
        with sqlite3.connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row
            cursor = conn.cursor()
            cursor.execute("SELECT * FROM edges")
            return [dict(row) for row in cursor.fetchall()]

    def delete_edge(self, edge_id: str) -> None:
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            cursor.execute("DELETE FROM edges WHERE id = ?", (edge_id,))
            conn.commit()

    def get_decayed_subgraph(
        self,
        start_node_ids: List[str],
        max_depth: int,
        decay_factor: float,
        direction: str = "both",
        decay_by_tier: Optional[Dict[str, float]] = None,
    ) -> Dict[str, Any]:
        """Traverses the graph to retrieve a weighted causal neighborhood.

        When `decay_by_tier` is supplied (v7.9 Phase 3+), per-edge decay is
        looked up by the edge's `bridge_tier` column: same-subdomain hops
        propagate further than cross-pillar hops. Tiers not present in the
        dict fall back to the scalar `decay_factor`. When `decay_by_tier`
        is None, the legacy uniform-decay behaviour is preserved.
        """
        nodes, edges, visited = {}, [], set()
        seen_edge_ids: Set[str] = set()
        queue = [(nid, 0, 1.0) for nid in start_node_ids]
        with sqlite3.connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row
            cursor = conn.cursor()
            while queue:
                curr_id, depth, weight = queue.pop(0)
                if curr_id in visited or depth > max_depth: continue
                visited.add(curr_id)
                cursor.execute("SELECT * FROM nodes WHERE id = ?", (curr_id,))
                n_row = cursor.fetchone()
                if n_row:
                    node_data = json.loads(n_row["data"])
                    node_data["_node_type"] = n_row["type"]
                    nodes[curr_id] = node_data
                q = "SELECT * FROM edges WHERE source = ?" if direction == "forward" else \
                    "SELECT * FROM edges WHERE target = ?" if direction == "backward" else \
                    "SELECT * FROM edges WHERE source = ? OR target = ?"
                cursor.execute(q, (curr_id,) if direction != "both" else (curr_id, curr_id))
                for e_row in cursor.fetchall():
                    edge = dict(e_row)
                    edge["decayed_weight"] = edge["weight"] * weight
                    if edge["id"] not in seen_edge_ids:
                        seen_edge_ids.add(edge["id"])
                        edges.append(edge)
                    nxt = edge["target"] if edge["source"] == curr_id else edge["source"]
                    edge_decay = (
                        decay_by_tier.get(edge.get("bridge_tier", "same_subdomain"),
                                          decay_factor)
                        if decay_by_tier is not None else decay_factor
                    )
                    queue.append((nxt, depth + 1, edge["weight"] * weight * edge_decay))
        return {"nodes": list(nodes.values()), "edges": edges}

    def get_connectivity_stats(self) -> Dict[str, Any]:
        """Calculates detailed graph integrity and island metrics."""
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT id FROM nodes")
            all_node_ids = {row[0] for row in cursor.fetchall()}
            cursor.execute("SELECT DISTINCT source FROM edges UNION SELECT DISTINCT target FROM edges")
            connected_ids = {row[0] for row in cursor.fetchall()}
            cursor.execute("SELECT COUNT(*) FROM edges")
            total_edges = cursor.fetchone()[0]
            node_count = len(all_node_ids)
            isolated_ids = list(all_node_ids - connected_ids)
            density = (2 * total_edges) / (node_count * (node_count - 1)) if node_count > 1 else 0
            return {
                "total_nodes": node_count,
                "total_edges": total_edges,
                "connected_count": len(connected_ids),
                "isolated_count": len(isolated_ids),
                "isolated_node_ids": isolated_ids,
                "density": density
            }