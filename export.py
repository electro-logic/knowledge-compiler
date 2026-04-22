
"""
Exports the Knowledge Graph from SQLite into a readable JSON file 
for debugging and LLM context sharing.
"""

import sqlite3
import json
import os
import argparse

def export_graph(db_path: str, output_path: str) -> None:
    if not os.path.exists(db_path):
        print(f"[ERROR] Database '{db_path}' not found. Have you run ingestion yet?")
        return

    export_data = {
        "metadata": {
            "node_count": 0,
            "edge_count": 0
        },
        "nodes": [],
        "edges": []
    }

    try:
        with sqlite3.connect(db_path) as conn:
            cursor = conn.cursor()
            
            # 1. Extract Nodes
            cursor.execute("SELECT id, type, data FROM nodes")
            for row in cursor.fetchall():
                node_id, node_type, raw_data = row
                node_data = json.loads(raw_data)
                
                # Inject the high-level type for easier debugging
                node_data["_node_type"] = node_type 
                export_data["nodes"].append(node_data)
            
            # 2. Extract Edges
            cursor.execute("SELECT id, source, target, relation, data FROM edges")
            for row in cursor.fetchall():
                edge_id, source, target, relation, raw_data = row
                edge_data = json.loads(raw_data)
                
                export_data["edges"].append({
                    "id": edge_id,
                    "source": source,
                    "target": target,
                    "relation": relation,
                    "confidence": edge_data.get("confidence", 1.0),
                    "evidence_ids": edge_data.get("evidence_ids", [])
                })

        # 3. Update Metadata
        export_data["metadata"]["node_count"] = len(export_data["nodes"])
        export_data["metadata"]["edge_count"] = len(export_data["edges"])

        # 4. Write to Disk
        with open(output_path, "w", encoding="utf-8") as f:
            json.dump(export_data, f, indent=2)
            
        print(f"\n[SUCCESS] Exported {export_data['metadata']['node_count']} nodes "
              f"and {export_data['metadata']['edge_count']} edges.")
        print(f"[INFO] Saved to: {os.path.abspath(output_path)}")

    except Exception as error:
        print(f"\n[ERROR] Failed to export graph: {error}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Export Knowledge Graph to JSON")
    parser.add_argument("--db", type=str, default="knowledge_compiler.db", help="Path to SQLite database")
    parser.add_argument("--out", type=str, default="graph_export.json", help="Path for the output JSON file")
    
    args = parser.parse_args()
    export_graph(args.db, args.out)