"""
Generates interactive HTML visualizations of the Knowledge Graph.
Extracts nodes/edges from SQLite, handling missing nodes dynamically using PyVis.
"""
import sqlite3
import json
import webbrowser
import os
import argparse
from typing import Dict, Any, Tuple
from pyvis.network import Network

class GraphViewer:
    def __init__(self, db_path: str) -> None:
        self.db_path: str = db_path
        self.net: Network = Network(
            directed=True, 
            height="100vh", 
            width="100%", 
            bgcolor="#121212", 
            font_color="#e0e0e0", 
            select_menu=True,
            filter_menu=True
        )
        self.net.barnes_hut(gravity=-8000, central_gravity=0.3, spring_length=150)

    def _get_node_styling(self, node_type: str) -> Tuple[str, int]:
        styles: Dict[str, Tuple[str, int]] = {
            "concept": ("#3498db", 25),
            "pattern": ("#2ecc71", 30),
            "failure": ("#e74c3c", 30),
            "evidence": ("#f1c40f", 15)
        }
        return styles.get(node_type, ("#95a5a6", 20))

    def _ensure_node_exists(self, node_id: str) -> None:
        if node_id not in self.net.get_nodes():
            self.net.add_node(
                node_id,
                label=node_id,
                color="#e67e22",
                size=15,
                title=f"Type: inferred\nID: {node_id}\n\nNode was referenced in an edge but missing from extracted entities."
            )

    def load_data(self) -> None:
        if not os.path.exists(self.db_path):
            raise FileNotFoundError(f"Database not found at {self.db_path}")

        try:
            with sqlite3.connect(self.db_path) as connection:
                cursor: sqlite3.Cursor = connection.cursor()
                cursor.execute("SELECT id, type, data FROM nodes")
                for row in cursor.fetchall():
                    node_id, node_type, raw_data = row
                    data: Dict[str, Any] = json.loads(raw_data)
                    
                    label: str = data.get("name", node_id)
                    color, size = self._get_node_styling(node_type)
                    description: str = data.get("description", "") or data.get("problem", "")
                    
                    title_tooltip: str = f"Type: {node_type}\nID: {node_id}\n\n{description}"
                    
                    self.net.add_node(
                        node_id, 
                        label=label, 
                        color=color, 
                        size=size, 
                        title=title_tooltip.strip()
                    )
                    
                cursor.execute("SELECT source, target, relation FROM edges")
                for row in cursor.fetchall():
                    source, target, relation = row
                    self._ensure_node_exists(source)
                    self._ensure_node_exists(target)
                    self.net.add_edge(source, target, title=relation, label=relation, color="#7f8c8d")
                    
        except sqlite3.Error as error:
            raise RuntimeError(f"Database read failed: {error}") from error

    def render(self, output_file: str) -> None:
        self.load_data()
        self.net.write_html(output_file)
        absolute_path: str = f"file://{os.path.abspath(output_file)}"
        
        print(f"[INFO] Graph generated successfully. Opening: {absolute_path}")
        webbrowser.open(absolute_path)

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="View Knowledge Graph locally")
    # FIXED: Added CLI argument to match main.py
    parser.add_argument("--db", type=str, default="./data", help="Directory containing the database")
    args = parser.parse_args()

    db_file = os.path.join(args.db, "knowledge_compiler.db")
    out_file = os.path.join(args.db, "knowledge_graph.html")

    try:
        viewer = GraphViewer(db_path=db_file)
        viewer.render(output_file=out_file)
    except Exception as e:
        print(f"[ERROR] {e}")