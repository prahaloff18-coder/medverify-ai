import sqlite3
from pathlib import Path

DB_PATH = Path(__file__).parent / "medicines.db"

with sqlite3.connect(DB_PATH) as connection:
    connection.execute("""
        CREATE UNIQUE INDEX IF NOT EXISTS
        idx_unique_brand_manufacturer
        ON medicines(brand_name, manufacturer)
    """)

print("Database migration successful!")
