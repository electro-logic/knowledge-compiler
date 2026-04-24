import sqlite3

# Path to your existing database
db_path = "./data/knowledge_compiler.db"
conn = sqlite3.connect(db_path)
cursor = conn.cursor()

# SQL to keep only one unique (source, target, relation) and delete the rest
cursor.execute("""
    DELETE FROM edges 
    WHERE id NOT IN (
        SELECT MIN(id) 
        FROM edges 
        GROUP BY source, target, relation
    )
""")

print(f"Cleaned {conn.total_changes} duplicate edges.")
conn.commit()
conn.close()