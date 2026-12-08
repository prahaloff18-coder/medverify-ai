"""Import unified medicines into the database."""

from __future__ import annotations

import csv
import re
from pathlib import Path

from config import settings
from database.db import get_session
from database import models

DATA_DIR = settings.data_dir


def normalize_name(name: str) -> str:
    if not name:
        return ""
    return re.sub(r"[^a-z0-9]", "", name.lower())


def import_unified_medicines(csv_path: Path) -> int:
    session = get_session()
    count = 0
    try:
        with csv_path.open("r", encoding="utf-8") as f:
            reader = csv.DictReader(f)
            for row in reader:
                # Check if already exists
                existing = session.query(models.Medicine).filter(
                    models.Medicine.normalized_brand == row["normalized_name"]
                ).first()
                if existing:
                    continue
                
                # Create/get source
                source_name = row["sources"].split("; ")[0] if row["sources"] else "Unified dataset"
                source = session.query(models.MedicineSource).filter(
                    models.MedicineSource.name == source_name
                ).first()
                if not source:
                    source = models.MedicineSource(
                        name=source_name,
                        source_type="unified_curated_dataset",
                        notes=f"Unified from: {row['sources']}",
                    )
                    session.add(source)
                    session.flush()
                
                medicine = models.Medicine(
                    legacy_id=None,
                    brand_name=row["primary_name"],
                    normalized_brand=row["normalized_name"],
                    generic_name=row["alternate_names"].split("; ")[0] if row["alternate_names"] else None,
                    dosage_form_id=None,
                    manufacturer_id=None,
                    strength_text=row["formulations"][:255] if row["formulations"] else None,
                    route=row["routes"][:64] if row["routes"] else None,
                    release_type=None,
                    source_id=source.id,
                    source_url=None,
                    verified=False,
                    verification_status=row["status"],
                )
                session.add(medicine)
                session.flush()
                
                # Add compositions from alternate names
                alt_names = [a.strip() for a in row["alternate_names"].split("; ") if a.strip()]
                for i, alt in enumerate(alt_names[:5]):  # Limit to 5
                    # Get or create ingredient
                    norm_alt = normalize_name(alt)
                    ingredient = session.query(models.ActiveIngredient).filter(
                        models.ActiveIngredient.normalized_name == norm_alt
                    ).first()
                    if not ingredient:
                        ingredient = models.ActiveIngredient(
                            name=alt,
                            normalized_name=norm_alt,
                            drug_class=row["categories"][:255] if row["categories"] else None,
                        )
                        session.add(ingredient)
                        session.flush()
                    
                    # Check if composition already exists
                    existing_comp = session.query(models.MedicineComposition).filter(
                        models.MedicineComposition.medicine_id == medicine.id,
                        models.MedicineComposition.ingredient_id == ingredient.id
                    ).first()
                    if not existing_comp:
                        composition = models.MedicineComposition(
                            medicine_id=medicine.id,
                            ingredient_id=ingredient.id,
                            ingredient_name=alt,
                            canonical_name=alt,
                            position=i,
                        )
                        session.add(composition)
                
                count += 1
        
        session.commit()
        print(f"Imported {count} unified medicines")
        return count
    except Exception as e:
        session.rollback()
        print(f"Error: {e}")
        import traceback
        traceback.print_exc()
        return 0
    finally:
        session.close()


if __name__ == "__main__":
    import_unified_medicines(settings.data_dir / "unified_medicines.csv")