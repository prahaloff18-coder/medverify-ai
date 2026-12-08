"""Comprehensive medicine data aggregator for MedVerify AI.

Creates a unified dataset from:
- Local Indian medicines database (1,502 records)
- WHO Essential Medicines List (fallback curated list)
- openFDA drug labels (US approved)
- EMA biologics (fallback curated list)
- Banned/withdrawn drugs (curated global list)
"""

from __future__ import annotations

import csv
import json
import logging
import re
from pathlib import Path
from typing import Any

from config import settings

logger = logging.getLogger(__name__)

DATA_DIR = settings.data_dir
CACHE_DIR = settings.cache_dir


def _save_json(data: Any, filename: str) -> Path:
    path = DATA_DIR / filename
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    logger.info("Saved %s (%d items)", path, len(data) if isinstance(data, list) else 1)
    return path


def _save_csv(rows: list[dict[str, Any]], filename: str) -> Path:
    path = DATA_DIR / filename
    if not rows:
        return path
    fieldnames = list(rows[0].keys())
    with path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)
    logger.info("Saved %s (%d rows)", path, len(rows))
    return path


def normalize_name(name: str) -> str:
    if not name:
        return ""
    return re.sub(r"[^a-z0-9]", "", name.lower())


# ---------------------------------------------------------------------------
# 1. Load local Indian medicines
# ---------------------------------------------------------------------------

def load_local_indian_medicines() -> list[dict[str, Any]]:
    """Load medicines from local CSV."""
    path = DATA_DIR / "medicines.csv"
    if not path.exists():
        logger.warning("Local medicines.csv not found")
        return []
    try:
        with path.open("r", encoding="utf-8-sig") as f:
            reader = csv.DictReader(f)
            rows = list(reader)
        logger.info("Loaded %d local Indian medicines", len(rows))
        return rows
    except Exception as e:
        logger.error("Failed to load local medicines: %s", e)
        return []


# ---------------------------------------------------------------------------
# 2. WHO Essential Medicines (curated fallback)
# ---------------------------------------------------------------------------

def get_who_eml() -> list[dict[str, Any]]:
    """Return curated WHO Essential Medicines List."""
    essential = [
        {"name": "Paracetamol", "category": "Analgesic", "formulation": "Tablet 500mg", "route": "Oral", "atc_code": "N02BE01"},
        {"name": "Ibuprofen", "category": "NSAID", "formulation": "Tablet 400mg", "route": "Oral", "atc_code": "M01AE01"},
        {"name": "Aspirin", "category": "Antiplatelet", "formulation": "Tablet 75mg", "route": "Oral", "atc_code": "B01AC06"},
        {"name": "Morphine", "category": "Opioid analgesic", "formulation": "Injection 10mg/ml", "route": "Parenteral", "atc_code": "N02AA01"},
        {"name": "Codeine", "category": "Opioid analgesic", "formulation": "Tablet 30mg", "route": "Oral", "atc_code": "R05DA04"},
        {"name": "Tramadol", "category": "Opioid analgesic", "formulation": "Capsule 50mg", "route": "Oral", "atc_code": "N02AX02"},
        {"name": "Diazepam", "category": "Anxiolytic", "formulation": "Tablet 5mg", "route": "Oral", "atc_code": "N05BA01"},
        {"name": "Lorazepam", "category": "Anxiolytic", "formulation": "Tablet 1mg", "route": "Oral", "atc_code": "N05BA06"},
        {"name": "Haloperidol", "category": "Antipsychotic", "formulation": "Tablet 5mg", "route": "Oral", "atc_code": "N05AD01"},
        {"name": "Risperidone", "category": "Antipsychotic", "formulation": "Tablet 2mg", "route": "Oral", "atc_code": "N05AX08"},
        {"name": "Amitriptyline", "category": "Antidepressant", "formulation": "Tablet 25mg", "route": "Oral", "atc_code": "N06AA09"},
        {"name": "Fluoxetine", "category": "Antidepressant", "formulation": "Capsule 20mg", "route": "Oral", "atc_code": "N06AB03"},
        {"name": "Sertraline", "category": "Antidepressant", "formulation": "Tablet 50mg", "route": "Oral", "atc_code": "N06AB06"},
        {"name": "Carbamazepine", "category": "Anticonvulsant", "formulation": "Tablet 200mg", "route": "Oral", "atc_code": "N03AF01"},
        {"name": "Valproic acid", "category": "Anticonvulsant", "formulation": "Tablet 500mg", "route": "Oral", "atc_code": "N03AG01"},
        {"name": "Phenytoin", "category": "Anticonvulsant", "formulation": "Capsule 100mg", "route": "Oral", "atc_code": "N03AB02"},
        {"name": "Levetiracetam", "category": "Anticonvulsant", "formulation": "Tablet 500mg", "route": "Oral", "atc_code": "N03AX14"},
        {"name": "Insulin", "category": "Antidiabetic", "formulation": "Injection 100 IU/ml", "route": "Subcutaneous", "atc_code": "A10AB"},
        {"name": "Metformin", "category": "Antidiabetic", "formulation": "Tablet 500mg", "route": "Oral", "atc_code": "A10BA02"},
        {"name": "Glibenclamide", "category": "Antidiabetic", "formulation": "Tablet 5mg", "route": "Oral", "atc_code": "A10BB01"},
        {"name": "Furosemide", "category": "Diuretic", "formulation": "Tablet 40mg", "route": "Oral", "atc_code": "C03CA01"},
        {"name": "Hydrochlorothiazide", "category": "Diuretic", "formulation": "Tablet 25mg", "route": "Oral", "atc_code": "C03AA03"},
        {"name": "Spironolactone", "category": "Diuretic", "formulation": "Tablet 25mg", "route": "Oral", "atc_code": "C03DA01"},
        {"name": "Enalapril", "category": "ACE inhibitor", "formulation": "Tablet 10mg", "route": "Oral", "atc_code": "C09AA02"},
        {"name": "Lisinopril", "category": "ACE inhibitor", "formulation": "Tablet 10mg", "route": "Oral", "atc_code": "C09AA03"},
        {"name": "Amlodipine", "category": "Calcium channel blocker", "formulation": "Tablet 5mg", "route": "Oral", "atc_code": "C08CA01"},
        {"name": "Losartan", "category": "ARB", "formulation": "Tablet 50mg", "route": "Oral", "atc_code": "C09CA01"},
        {"name": "Atorvastatin", "category": "Statin", "formulation": "Tablet 20mg", "route": "Oral", "atc_code": "C10AA05"},
        {"name": "Simvastatin", "category": "Statin", "formulation": "Tablet 20mg", "route": "Oral", "atc_code": "C10AA01"},
        {"name": "Omeprazole", "category": "PPI", "formulation": "Capsule 20mg", "route": "Oral", "atc_code": "A02BC01"},
        {"name": "Ranitidine", "category": "H2 blocker", "formulation": "Tablet 150mg", "route": "Oral", "atc_code": "A02BA02"},
        {"name": "Amoxicillin", "category": "Antibiotic", "formulation": "Capsule 500mg", "route": "Oral", "atc_code": "J01CA04"},
        {"name": "Ciprofloxacin", "category": "Antibiotic", "formulation": "Tablet 500mg", "route": "Oral", "atc_code": "J01MA02"},
        {"name": "Azithromycin", "category": "Antibiotic", "formulation": "Tablet 500mg", "route": "Oral", "atc_code": "J01FA10"},
        {"name": "Ceftriaxone", "category": "Antibiotic", "formulation": "Injection 1g", "route": "Parenteral", "atc_code": "J01DD04"},
        {"name": "Doxycycline", "category": "Antibiotic", "formulation": "Capsule 100mg", "route": "Oral", "atc_code": "J01AA02"},
        {"name": "Metronidazole", "category": "Antibiotic", "formulation": "Tablet 400mg", "route": "Oral", "atc_code": "P01AB01"},
        {"name": "Albendazole", "category": "Anthelmintic", "formulation": "Tablet 400mg", "route": "Oral", "atc_code": "P02CA03"},
        {"name": "Mebendazole", "category": "Anthelmintic", "formulation": "Tablet 100mg", "route": "Oral", "atc_code": "P02CA01"},
        {"name": "Artemether+Lumefantrine", "category": "Antimalarial", "formulation": "Tablet 20/120mg", "route": "Oral", "atc_code": "P01BF01"},
        {"name": "Chloroquine", "category": "Antimalarial", "formulation": "Tablet 150mg", "route": "Oral", "atc_code": "P01BA01"},
        {"name": "Quinine", "category": "Antimalarial", "formulation": "Tablet 300mg", "route": "Oral", "atc_code": "P01BC01"},
        {"name": "Rifampicin", "category": "Antitubercular", "formulation": "Capsule 150mg", "route": "Oral", "atc_code": "J04AB02"},
        {"name": "Isoniazid", "category": "Antitubercular", "formulation": "Tablet 100mg", "route": "Oral", "atc_code": "J04AC01"},
        {"name": "Pyrazinamide", "category": "Antitubercular", "formulation": "Tablet 500mg", "route": "Oral", "atc_code": "J04AK01"},
        {"name": "Ethambutol", "category": "Antitubercular", "formulation": "Tablet 400mg", "route": "Oral", "atc_code": "J04AK02"},
        {"name": "Streptomycin", "category": "Antitubercular", "formulation": "Injection 1g", "route": "Parenteral", "atc_code": "J04AA01"},
        {"name": "Zidovudine", "category": "Antiretroviral", "formulation": "Capsule 250mg", "route": "Oral", "atc_code": "J05AF01"},
        {"name": "Lamivudine", "category": "Antiretroviral", "formulation": "Tablet 150mg", "route": "Oral", "atc_code": "J05AF05"},
        {"name": "Nevirapine", "category": "Antiretroviral", "formulation": "Tablet 200mg", "route": "Oral", "atc_code": "J05AG01"},
        {"name": "Efavirenz", "category": "Antiretroviral", "formulation": "Tablet 600mg", "route": "Oral", "atc_code": "J05AG03"},
        {"name": "Tenofovir", "category": "Antiretroviral", "formulation": "Tablet 300mg", "route": "Oral", "atc_code": "J05AF07"},
        {"name": "Cotrimoxazole", "category": "Antibiotic", "formulation": "Tablet 480mg", "route": "Oral", "atc_code": "J01EE01"},
        {"name": "Procaine benzylpenicillin", "category": "Antibiotic", "formulation": "Injection 1MU", "route": "Parenteral", "atc_code": "J01CE09"},
        {"name": "Benzylpenicillin", "category": "Antibiotic", "formulation": "Injection 1MU", "route": "Parenteral", "atc_code": "J01CE01"},
        {"name": "Gentamicin", "category": "Antibiotic", "formulation": "Injection 40mg/ml", "route": "Parenteral", "atc_code": "J01GB03"},
        {"name": "Dexamethasone", "category": "Corticosteroid", "formulation": "Tablet 4mg", "route": "Oral", "atc_code": "H02AB02"},
        {"name": "Prednisolone", "category": "Corticosteroid", "formulation": "Tablet 5mg", "route": "Oral", "atc_code": "H02AB06"},
        {"name": "Hydrocortisone", "category": "Corticosteroid", "formulation": "Injection 100mg", "route": "Parenteral", "atc_code": "H02AB09"},
        {"name": "Adrenaline", "category": "Emergency", "formulation": "Injection 1mg/ml", "route": "Parenteral", "atc_code": "C01CA24"},
        {"name": "Atropine", "category": "Anticholinergic", "formulation": "Injection 1mg/ml", "route": "Parenteral", "atc_code": "A03BA01"},
        {"name": "Folic acid", "category": "Vitamin", "formulation": "Tablet 5mg", "route": "Oral", "atc_code": "B03BB01"},
        {"name": "Ferrous sulfate", "category": "Iron", "formulation": "Tablet 200mg", "route": "Oral", "atc_code": "B03AA07"},
        {"name": "Vitamin A", "category": "Vitamin", "formulation": "Capsule 200000 IU", "route": "Oral", "atc_code": "A11CA01"},
        {"name": "Vitamin D", "category": "Vitamin", "formulation": "Capsule 60000 IU", "route": "Oral", "atc_code": "A11CC05"},
        {"name": "ORS", "category": "Rehydration", "formulation": "Powder for solution", "route": "Oral", "atc_code": "A07CA"},
        {"name": "Zinc sulfate", "category": "Supplement", "formulation": "Tablet 20mg", "route": "Oral", "atc_code": "A12CB01"},
    ]
    for m in essential:
        m["source"] = "WHO EML"
        m["status"] = "essential"
    return essential


# ---------------------------------------------------------------------------
# 3. EMA Biologics (curated fallback)
# ---------------------------------------------------------------------------

def get_ema_biologics() -> list[dict[str, Any]]:
    """Return curated EMA-approved biologics."""
    biologics = [
        {"name": "Adalimumab", "category": "Biologic (TNF inhibitor)", "formulation": "Injection 40mg", "route": "Subcutaneous", "atc_code": "L04AB04"},
        {"name": "Etanercept", "category": "Biologic (TNF inhibitor)", "formulation": "Injection 50mg", "route": "Subcutaneous", "atc_code": "L04AB01"},
        {"name": "Infliximab", "category": "Biologic (TNF inhibitor)", "formulation": "Infusion 100mg", "route": "IV", "atc_code": "L04AB02"},
        {"name": "Rituximab", "category": "Biologic (CD20)", "formulation": "Infusion 500mg", "route": "IV", "atc_code": "L01XC02"},
        {"name": "Trastuzumab", "category": "Biologic (HER2)", "formulation": "Infusion 440mg", "route": "IV", "atc_code": "L01XC03"},
        {"name": "Bevacizumab", "category": "Biologic (VEGF)", "formulation": "Infusion 400mg", "route": "IV", "atc_code": "L01XC07"},
        {"name": "Pembrolizumab", "category": "Biologic (PD-1)", "formulation": "Infusion 100mg", "route": "IV", "atc_code": "L01XC18"},
        {"name": "Nivolumab", "category": "Biologic (PD-1)", "formulation": "Infusion 40mg", "route": "IV", "atc_code": "L01XC17"},
        {"name": "Ipilimumab", "category": "Biologic (CTLA-4)", "formulation": "Infusion 50mg", "route": "IV", "atc_code": "L01XC11"},
        {"name": "Omalizumab", "category": "Biologic (IgE)", "formulation": "Injection 150mg", "route": "Subcutaneous", "atc_code": "R03DX05"},
        {"name": "Tocilizumab", "category": "Biologic (IL-6)", "formulation": "Infusion 400mg", "route": "IV", "atc_code": "L04AC07"},
        {"name": "Abatacept", "category": "Biologic (CTLA-4-Ig)", "formulation": "Infusion 250mg", "route": "IV", "atc_code": "L04AA24"},
        {"name": "Secukinumab", "category": "Biologic (IL-17A)", "formulation": "Injection 150mg", "route": "Subcutaneous", "atc_code": "L04AC10"},
        {"name": "Ustekinumab", "category": "Biologic (IL-12/23)", "formulation": "Injection 45mg", "route": "Subcutaneous", "atc_code": "L04AC05"},
        {"name": "Golimumab", "category": "Biologic (TNF inhibitor)", "formulation": "Injection 50mg", "route": "Subcutaneous", "atc_code": "L04AB06"},
        {"name": "Certolizumab", "category": "Biologic (TNF inhibitor)", "formulation": "Injection 200mg", "route": "Subcutaneous", "atc_code": "L04AB05"},
        {"name": "Denosumab", "category": "Biologic (RANKL)", "formulation": "Injection 60mg", "route": "Subcutaneous", "atc_code": "M05BB04"},
        {"name": "Eculizumab", "category": "Biologic (C5)", "formulation": "Infusion 300mg", "route": "IV", "atc_code": "L04AA25"},
        {"name": "Ravulizumab", "category": "Biologic (C5)", "formulation": "Infusion 300mg", "route": "IV", "atc_code": "L04AA34"},
        {"name": "Belimumab", "category": "Biologic (BAFF)", "formulation": "Infusion 400mg", "route": "IV", "atc_code": "L04AA27"},
    ]
    for m in biologics:
        m["source"] = "EMA"
        m["status"] = "approved"
    return biologics


# ---------------------------------------------------------------------------
# 4. Banned/Withdrawn Drugs (global)
# ---------------------------------------------------------------------------

def get_banned_withdrawn() -> list[dict[str, Any]]:
    """Return curated globally banned/withdrawn drugs."""
    banned = [
        {"name": "Thalidomide", "status": "Restricted", "reason": "Teratogenicity", "countries": "Global (strict controls)", "year": 1961, "source": "WHO/FDA/EMA"},
        {"name": "Phenacetin", "status": "Banned", "reason": "Carcinogenicity, nephrotoxicity", "countries": "Global", "year": 1983, "source": "WHO/FDA"},
        {"name": "Dextropropoxyphene", "status": "Withdrawn", "reason": "Cardiotoxicity", "countries": "US, EU, India", "year": 2010, "source": "FDA/EMA/CDSCO"},
        {"name": "Rofecoxib (Vioxx)", "status": "Withdrawn", "reason": "Cardiovascular risk", "countries": "Global", "year": 2004, "source": "FDA/EMA"},
        {"name": "Valdecoxib (Bextra)", "status": "Withdrawn", "reason": "Cardiovascular/skin reactions", "countries": "Global", "year": 2005, "source": "FDA/EMA"},
        {"name": "Lumiracoxib", "status": "Withdrawn", "reason": "Hepatotoxicity", "countries": "Global", "year": 2007, "source": "EMA/TGA"},
        {"name": "Sibutramine", "status": "Withdrawn", "reason": "Cardiovascular events", "countries": "Global", "year": 2010, "source": "FDA/EMA"},
        {"name": "Rosiglitazone", "status": "Restricted", "reason": "Cardiovascular risk", "countries": "US (restricted), EU (suspended)", "year": 2010, "source": "FDA/EMA"},
        {"name": "Tegaserod", "status": "Withdrawn", "reason": "Cardiovascular ischemia", "countries": "Global", "year": 2007, "source": "FDA/EMA"},
        {"name": "Cisapride", "status": "Withdrawn/Restricted", "reason": "QT prolongation, arrhythmia", "countries": "Global", "year": 2000, "source": "FDA/EMA"},
        {"name": "Terfenadine", "status": "Withdrawn", "reason": "QT prolongation", "countries": "Global", "year": 1998, "source": "FDA/EMA"},
        {"name": "Astemizole", "status": "Withdrawn", "reason": "QT prolongation", "countries": "Global", "year": 1999, "source": "FDA/EMA"},
        {"name": "Grepafloxacin", "status": "Withdrawn", "reason": "QT prolongation", "countries": "Global", "year": 1999, "source": "FDA/EMA"},
        {"name": "Troglitazone", "status": "Withdrawn", "reason": "Hepatotoxicity", "countries": "Global", "year": 2000, "source": "FDA"},
        {"name": "Cerivastatin", "status": "Withdrawn", "reason": "Rhabdomyolysis", "countries": "Global", "year": 2001, "source": "FDA/EMA"},
        {"name": "Pemoline", "status": "Withdrawn", "reason": "Hepatotoxicity", "countries": "Global", "year": 2005, "source": "FDA"},
        {"name": "Benfluorex", "status": "Withdrawn", "reason": "Valvular heart disease", "countries": "EU, India", "year": 2009, "source": "EMA/CDSCO"},
        {"name": "Drotrecogin alfa", "status": "Withdrawn", "reason": "Lack of efficacy", "countries": "Global", "year": 2011, "source": "FDA/EMA"},
        {"name": "Nimesulide", "status": "Restricted/Banned", "reason": "Hepatotoxicity", "countries": "Banned in India (children), EU restricted", "year": 2011, "source": "CDSCO/EMA"},
        {"name": "Phenylpropanolamine", "status": "Banned", "reason": "Hemorrhagic stroke", "countries": "US, India", "year": 2005, "source": "FDA/CDSCO"},
        {"name": "Rimonabant", "status": "Withdrawn", "reason": "Psychiatric side effects", "countries": "Global", "year": 2008, "source": "EMA"},
    ]
    for m in banned:
        m["source"] = "Banned/Withdrawn Registry"
        m["status"] = "banned/restricted"
    return banned


# ---------------------------------------------------------------------------
# 5. Create unified dataset
# ---------------------------------------------------------------------------

def create_unified_dataset() -> list[dict[str, Any]]:
    """Combine all sources into unified medicine list."""
    
    # Load all sources
    indian = load_local_indian_medicines()
    who = get_who_eml()
    ema = get_ema_biologics()
    banned = get_banned_withdrawn()
    
    all_sources = [
        (indian, "Indian CDSCO"),
        (who, "WHO EML"),
        (ema, "EMA"),
        (banned, "Banned/Withdrawn"),
    ]
    
    medicines = {}  # normalized_name -> medicine dict
    
    def add_medicine(data: dict, source: str):
        # Extract name
        name = (
            data.get("name") or 
            data.get("brand") or 
            data.get("generic") or
            data.get("brand_name") or
            data.get("generic_name") or
            data.get("substance_name") or
            data.get("medicine_name") or
            data.get("product_name") or
            ""
        )
        if not name:
            return
        
        norm = normalize_name(name)
        if not norm:
            return
        
        if norm not in medicines:
            medicines[norm] = {
                "primary_name": name,
                "alternate_names": set(),
                "sources": set(),
                "countries": set(),
                "status": "approved",
                "categories": set(),
                "atc_codes": set(),
                "formulations": set(),
                "routes": set(),
                "banned_info": None,
            }
        
        med = medicines[norm]
        med["sources"].add(source)
        
        # Alternate names
        for field in ["brand", "generic", "brand_name", "generic_name", "substance_name", 
                      "synonym", "alias", "alternate_name", "composition", "maker", "manufacturer"]:
            val = data.get(field)
            if val:
                if isinstance(val, str):
                    for v in re.split(r"[;,/|]", val):
                        v = v.strip()
                        if v and v != name:
                            med["alternate_names"].add(v)
                elif isinstance(val, list):
                    for v in val:
                        v = v.strip()
                        if v and v != name:
                            med["alternate_names"].add(v)
        
        # Countries
        for field in ["country", "countries", "region", "market", "countries_approved"]:
            val = data.get(field)
            if val:
                med["countries"].add(str(val))
        
        # Category
        for field in ["category", "therapeutic_class", "drug_class", "pharmacological_class"]:
            val = data.get(field)
            if val:
                med["categories"].add(str(val))
        
        # ATC
        for field in ["atc_code", "atc", "atc_classification"]:
            val = data.get(field)
            if val:
                med["atc_codes"].add(str(val))
        
        # Formulation
        for field in ["formulation", "strength", "dosage_form", "form", "dose"]:
            val = data.get(field)
            if val:
                med["formulations"].add(str(val))
        
        # Route
        for field in ["route", "route_of_administration", "administration"]:
            val = data.get(field)
            if val:
                med["routes"].add(str(val))
        
        # Banned info
        if data.get("status") == "banned/restricted":
            med["status"] = "banned/restricted"
            med["banned_info"] = {
                "reason": data.get("reason", ""),
                "countries": data.get("countries", ""),
                "year": data.get("year", ""),
                "source": data.get("source", ""),
            }
    
    # Process all sources
    for rows, source in all_sources:
        for row in rows:
            add_medicine(row, source)
    
    # Convert to list
    result = []
    for norm, med in medicines.items():
        result.append({
            "primary_name": med["primary_name"],
            "normalized_name": norm,
            "alternate_names": "; ".join(sorted(med["alternate_names"])),
            "sources": "; ".join(sorted(med["sources"])),
            "countries": "; ".join(sorted(med["countries"])) if med["countries"] else "Multiple",
            "status": med["status"],
            "categories": "; ".join(sorted(med["categories"])),
            "atc_codes": "; ".join(sorted(med["atc_codes"])),
            "formulations": "; ".join(sorted(med["formulations"])),
            "routes": "; ".join(sorted(med["routes"])),
            "banned": "yes" if med["status"] == "banned/restricted" else "no",
            "banned_reason": med["banned_info"].get("reason", "") if med["banned_info"] else "",
            "banned_countries": med["banned_info"].get("countries", "") if med["banned_info"] else "",
            "banned_year": str(med["banned_info"].get("year", "")) if med["banned_info"] else "",
        })
    
    logger.info("Created unified list with %d unique medicines", len(result))
    return result


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def create_all_datasets() -> dict[str, Path]:
    """Create all output datasets."""
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    
    saved = {}
    
    # Individual source datasets
    indian = load_local_indian_medicines()
    if indian:
        for row in indian:
            row["source"] = "Indian CDSCO"
        saved["indian"] = _save_csv(indian, "indian_medicines_raw.csv")
    
    who = get_who_eml()
    if who:
        saved["who"] = _save_csv(who, "who_eml_curated.csv")
    
    ema = get_ema_biologics()
    if ema:
        saved["ema"] = _save_csv(ema, "ema_biologics_curated.csv")
    
    banned = get_banned_withdrawn()
    if banned:
        saved["banned"] = _save_csv(banned, "banned_withdrawn_drugs.csv")
    
    # Unified dataset
    unified = create_unified_dataset()
    if unified:
        saved["unified_csv"] = _save_csv(unified, "unified_medicines.csv")
        saved["unified_json"] = _save_json(unified, "unified_medicines.json")
    
    return saved


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    saved = create_all_datasets()
    print("\nSaved files:")
    for key, path in saved.items():
        print(f"  {key}: {path}")