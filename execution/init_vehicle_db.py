"""
Initialize the vehicle_information SQLite database.
Creates the database file and applies the schema.
"""

import sqlite3
import os

DB_DIR = os.path.join(os.path.dirname(__file__), '..', 'db')
DB_PATH = os.path.join(DB_DIR, 'vehicle_information.db')
SCHEMA_PATH = os.path.join(DB_DIR, 'schema.sql')


def init_db():
    """Create the database and apply schema."""
    os.makedirs(DB_DIR, exist_ok=True)

    with open(SCHEMA_PATH, 'r') as f:
        schema_sql = f.read()

    conn = sqlite3.connect(DB_PATH)
    conn.executescript(schema_sql)
    conn.commit()
    conn.close()

    print(f"Database initialized at: {DB_PATH}")
    return DB_PATH


def get_db_path():
    """Return the path to the database file."""
    return DB_PATH


if __name__ == '__main__':
    init_db()
