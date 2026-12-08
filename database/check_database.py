import sqlite3

connection = sqlite3.connect("database/medicines.db")
cursor = connection.cursor()

total = cursor.execute(
    "SELECT COUNT(*) FROM medicines"
).fetchone()[0]

sources = cursor.execute(
    "SELECT source, COUNT(*) FROM medicines GROUP BY source"
).fetchall()

missing_composition = cursor.execute(
    """
    SELECT COUNT(*) FROM medicines
    WHERE active_ingredients IS NULL
    OR active_ingredients = ''
    """
).fetchone()[0]

missing_manufacturer = cursor.execute(
    """
    SELECT COUNT(*) FROM medicines
    WHERE manufacturer IS NULL
    OR manufacturer = ''
    """
).fetchone()[0]

print("\n========== DATABASE AUDIT ==========")

print("TOTAL MEDICINES:", total)

print("\nDATA SOURCES:")
for source, count in sources:
    print(source, ":", count)

print("\nMISSING COMPOSITION:", missing_composition)

print("MISSING MANUFACTURER:", missing_manufacturer)

print("====================================")

connection.close()