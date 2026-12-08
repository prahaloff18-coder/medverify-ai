"""Import pharmacy and expanded data into the database."""

from __future__ import annotations

import csv
from pathlib import Path

from config import settings
from database.db import get_session
from database import models

DATA_DIR = settings.data_dir


def import_pharmacies(csv_path: Path) -> int:
    session = get_session()
    count = 0
    try:
        with csv_path.open("r", encoding="utf-8") as f:
            reader = csv.DictReader(f)
            for row in reader:
                # Check if already exists
                existing = session.query(models.Pharmacy).filter(
                    models.Pharmacy.pharmacy_id == row["pharmacy_id"]
                ).first()
                if existing:
                    continue

                pharmacy = models.Pharmacy(
                    pharmacy_id=row["pharmacy_id"],
                    name=row["name"],
                    chain=row["chain"] or None,
                    address=row["address"] or None,
                    city=row["city"] or None,
                    state=row["state"] or None,
                    pincode=row["pincode"] or None,
                    latitude=float(row["latitude"]) if row["latitude"] else None,
                    longitude=float(row["longitude"]) if row["longitude"] else None,
                    phone=row["phone"] or None,
                    email=row["email"] or None,
                    is_24h=row["is_24h"].lower() == "true",
                    has_delivery=row["has_delivery"].lower() == "true",
                    jan_aushadhi=row["jan_aushadhi"].lower() == "true",
                    license_number=row["license_number"] or None,
                )
                session.add(pharmacy)
                count += 1

        session.commit()
        print(f"Imported {count} pharmacies")
        return count
    except Exception as e:
        session.rollback()
        print(f"Error importing pharmacies: {e}")
        return 0
    finally:
        session.close()


def import_pharmacy_prices(csv_path: Path) -> int:
    session = get_session()
    count = 0
    try:
        # Build pharmacy_id to id mapping
        pharmacy_map = {
            p.pharmacy_id: p.id
            for p in session.query(models.Pharmacy).all()
        }

        with csv_path.open("r", encoding="utf-8") as f:
            reader = csv.DictReader(f)
            for row in reader:
                pharmacy_db_id = pharmacy_map.get(row["pharmacy_id"])
                if not pharmacy_db_id:
                    continue

                price = models.PharmacyPrice(
                    pharmacy_id=pharmacy_db_id,
                    medicine_name=row["medicine_name"],
                    form=row["form"] or None,
                    price_inr=float(row["price_inr"]) if row["price_inr"] else None,
                    mrp_inr=float(row["mrp_inr"]) if row["mrp_inr"] else None,
                    discount_percent=float(row["discount_percent"]) if row["discount_percent"] else None,
                    in_stock=row["in_stock"].lower() == "true",
                    quantity_available=int(row["quantity_available"]) if row["quantity_available"] else None,
                    last_updated=row["last_updated"] or None,
                )
                session.add(price)
                count += 1

        session.commit()
        print(f"Imported {count} pharmacy prices")
        return count
    except Exception as e:
        session.rollback()
        print(f"Error importing pharmacy prices: {e}")
        return 0
    finally:
        session.close()


def import_openfda_labels(csv_path: Path) -> int:
    session = get_session()
    count = 0
    try:
        with csv_path.open("r", encoding="utf-8") as f:
            reader = csv.DictReader(f)
            for row in reader:
                # Store as evidence records
                evidence = models.EvidenceRecord(
                    ingredient=row["substance_name"] or row["generic_name"],
                    evidence_type="openfda_label",
                    source_name="openFDA",
                    source_url=None,
                    extracted_text=row["indications"] or row["dosage"] or row["warnings"],
                    status="retrieved",
                    payload={
                        "product_name": row["product_name"],
                        "generic_name": row["generic_name"],
                        "manufacturer": row["manufacturer"],
                        "route": row["route"],
                        "substance_name": row["substance_name"],
                        "boxed_warning": row["boxed_warning"],
                        "adverse_reactions": row["adverse_reactions"],
                        "indications": row["indications"],
                        "dosage": row["dosage"],
                        "warnings": row["warnings"],
                        "effective_time": row["effective_time"],
                    },
                )
                session.add(evidence)
                count += 1

        session.commit()
        print(f"Imported {count} openFDA labels")
        return count
    except Exception as e:
        session.rollback()
        print(f"Error importing openFDA labels: {e}")
        return 0
    finally:
        session.close()


if __name__ == "__main__":
    import_pharmacies(DATA_DIR / "indian_pharmacies.csv")
    import_pharmacy_prices(DATA_DIR / "pharmacy_medicine_prices.csv")
    import_openfda_labels(DATA_DIR / "openfda_drug_labels.csv")
    print("All imports complete.")
