"""
Persistent SQLite-backed knowledge graph storage.
Provides ACID-compliant storage for IR nodes and edges with JSON serialization.
"""

import sqlite3
import json
from typing import Dict, List, Any, Optional

from ir.schema import ConceptNode, PatternNode, FailureNode, EvidenceNode, RelationEdge


class GraphStorageError(Exception):
    pass


class SQLiteGraphStore:
    def __init__(self, database_path: str = "knowledge_compiler.db") -> None:
        self.database_path = database_path
        self._initialize_schema()

    def _get_connection(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.database_path)
        connection.row_factory = sqlite3.Row
        return connection

    def _initialize_schema(self) -> None:
        schema_definition = """
        CREATE TABLE IF NOT EXISTS nodes (
            id TEXT PRIMARY KEY,
            type TEXT NOT NULL,
            data JSON NOT NULL
        );

        CREATE TABLE IF NOT EXISTS edges (
            id TEXT PRIMARY KEY,
            source TEXT NOT NULL,
            target TEXT NOT NULL,
            relation TEXT NOT NULL,
            data JSON NOT NULL,
            FOREIGN KEY(source) REFERENCES nodes(id),
            FOREIGN KEY(target) REFERENCES nodes(id)
        );

        CREATE INDEX IF NOT EXISTS idx_node_type ON nodes(type);
        CREATE INDEX IF NOT EXISTS idx_edge_source ON edges(source);
        CREATE INDEX IF NOT EXISTS idx_edge_target ON edges(target);
        CREATE INDEX IF NOT EXISTS idx_edge_relation ON edges(relation);
        """
        try:
            with self._get_connection() as connection:
                connection.executescript(schema_definition)
        except sqlite3.Error as error:
            raise GraphStorageError(f"Failed to initialize database schema: {error}") from error

    def _insert_node(self, node_id: str, node_type: str, node_data: dict) -> None:
        insert_query = """
        INSERT INTO nodes (id, type, data)
        VALUES (?, ?, ?)
        ON CONFLICT(id) DO UPDATE SET
            type=excluded.type,
            data=excluded.data;
        """
        try:
            with self._get_connection() as connection:
                connection.execute(insert_query, (node_id, node_type, json.dumps(node_data)))
        except sqlite3.Error as error:
            raise GraphStorageError(f"Failed to insert node {node_id}: {error}") from error

    def _insert_edge(self, edge: RelationEdge) -> None:
        insert_query = """
        INSERT INTO edges (id, source, target, relation, data)
        VALUES (?, ?, ?, ?, ?)
        ON CONFLICT(id) DO UPDATE SET
            source=excluded.source,
            target=excluded.target,
            relation=excluded.relation,
            data=excluded.data;
        """
        try:
            with self._get_connection() as connection:
                connection.execute(
                    insert_query, 
                    (edge.id, edge.source, edge.target, edge.relation, edge.model_dump_json())
                )
        except sqlite3.IntegrityError as error:
            pass
        except sqlite3.Error as error:
            raise GraphStorageError(f"Failed to insert edge {edge.id}: {error}") from error

    def add_concept(self, node: ConceptNode) -> None:
        self._insert_node(node.id, node.type, node.model_dump())

    def add_pattern(self, node: PatternNode) -> None:
        self._insert_node(node.id, node.type, node.model_dump())

    def add_failure(self, node: FailureNode) -> None:
        self._insert_node(node.id, node.type, node.model_dump())

    def add_evidence(self, node: EvidenceNode) -> None:
        self._insert_node(node.id, node.type, node.model_dump())

    def add_relation(self, edge: RelationEdge) -> None:
        self._insert_edge(edge)

    def get_node(self, node_id: str) -> Optional[Dict[str, Any]]:
        query = "SELECT data FROM nodes WHERE id = ?;"
        try:
            with self._get_connection() as connection:
                cursor = connection.execute(query, (node_id,))
                row = cursor.fetchone()
                if row:
                    return json.loads(row["data"])
                return None
        except sqlite3.Error as error:
            raise GraphStorageError(f"Failed to retrieve node {node_id}: {error}") from error

    def get_concept_context(self, node_id: str) -> Dict[str, Any]:
        outbound_query = "SELECT target, relation FROM edges WHERE source = ?;"
        inbound_query = "SELECT source, relation FROM edges WHERE target = ?;"
        
        context_data: Dict[str, Any] = {
            "node": self.get_node(node_id),
            "outbound_relations": [],
            "inbound_relations": []
        }
        
        try:
            with self._get_connection() as connection:
                outbound_cursor = connection.execute(outbound_query, (node_id,))
                for row in outbound_cursor.fetchall():
                    context_data["outbound_relations"].append({
                        "target": row["target"],
                        "relation": row["relation"]
                    })
                    
                inbound_cursor = connection.execute(inbound_query, (node_id,))
                for row in inbound_cursor.fetchall():
                    context_data["inbound_relations"].append({
                        "source": row["source"],
                        "relation": row["relation"]
                    })
                    
            return context_data
        except sqlite3.Error as error:
            raise GraphStorageError(f"Failed to retrieve context for node {node_id}: {error}") from error

    def stats(self) -> Dict[str, int]:
        stats_data = {}
        try:
            with self._get_connection() as connection:
                node_cursor = connection.execute("SELECT type, COUNT(*) as count FROM nodes GROUP BY type;")
                for row in node_cursor.fetchall():
                    stats_data[row["type"]] = row["count"]
                    
                edge_cursor = connection.execute("SELECT COUNT(*) as count FROM edges;")
                stats_data["edges"] = edge_cursor.fetchone()["count"]
                
            return stats_data
        except sqlite3.Error as error:
            raise GraphStorageError(f"Failed to retrieve graph statistics: {error}") from error