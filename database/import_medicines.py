import sqlite3
import pandas as pd
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent

CSV_PATH = BASE_DIR / "data" / "medicines.csv"
DB_PATH = BASE_DIR / "database" / "medicines.db"


def import_medicines():

    if not CSV_PATH.exists():
        raise FileNotFoundError(f"Dataset not found: {CSV_PATH}")

    df = pd.read_csv(CSV_PATH)

    required_columns = {
        "brand", "form", "maker", "composition", "page"
    }

    if not required_columns.issubset(df.columns):
        raise ValueError("Dataset columns do not match expected structure")

    df = df.where(pd.notna(df), None)

    with sqlite3.connect(DB_PATH) as connection:

        connection.execute("""
            CREATE TABLE IF NOT EXISTS medicines (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                brand_name TEXT NOT NULL,
                generic_name TEXT,
                active_ingredients TEXT,
                strength TEXT,
                dosage_form TEXT,
                manufacturer TEXT,
                source TEXT,
                verified INTEGER DEFAULT 0,
                UNIQUE(brand_name, manufacturer)
            )
        """)

        records = [
            (
                row.brand,
                None,
                row.composition,
                None,
                row.form,
                row.maker,
                row.page,
                0
            )
            for row in df.itertuples(index=False)
        ]

        connection.executemany("""
            INSERT OR REPLACE INTO medicines (
                brand_name,
                generic_name,
                active_ingredients,
                strength,
                dosage_form,
                manufacturer,
                source,
                verified
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """, records)

    print(f"Successfully imported {len(records)} medicine records!")


if __name__ == "__main__":
    import_medicines()