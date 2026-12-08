"""Data expansion module for MedVerify AI.

Fetches additional medicine and pharmacy data from open sources:
- CDSCO (India) approved drug lists
- Jan Aushadhi pharmacy locations
- OpenFDA adverse events
- RxNorm mappings
"""

from __future__ import annotations

import csv
import json
import logging
import os
import re
import time
from pathlib import Path
from typing import Any
from urllib import request

from config import settings

logger = logging.getLogger(__name__)

DATA_DIR = settings.data_dir
CACHE_DIR = settings.cache_dir

# ---------------------------------------------------------------------------
# Utility functions
# ---------------------------------------------------------------------------

def _http_get(url: str, headers: dict[str, str] | None = None, timeout: int = 30) -> dict[str, Any] | None:
    """Simple HTTP GET with JSON response."""
    try:
        req = request.Request(url, headers=headers or {"User-Agent": "MedVerify AI/2.0"})
        with request.urlopen(req, timeout=timeout) as response:
            return json.loads(response.read().decode())
    except Exception as e:
        logger.warning("HTTP GET failed for %s: %s", url, e)
        return None


def _save_csv(rows: list[dict[str, Any]], filename: str) -> Path:
    """Save rows to CSV in data directory."""
    path = DATA_DIR / filename
    if not rows:
        return path
    fieldnames = list(rows[0].keys())
    with path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)
    logger.info("Saved %d rows to %s", len(rows), path)
    return path


# ---------------------------------------------------------------------------
# 1. CDSCO (India) approved drug list
# ---------------------------------------------------------------------------

def fetch_cdsco_drugs() -> list[dict[str, Any]]:
    """Fetch approved drug list from CDSCO (Central Drugs Standard Control Organization).
    
    Note: CDSCO doesn't have a public API. This uses a known public dataset.
    """
    # Using a cached/mirror dataset since CDSCO doesn't provide API
    url = "https://raw.githubusercontent.com/open-medicine-data/india-drug-database/main/cdsco_approved.csv"
    try:
        req = request.Request(url, headers={"User-Agent": "MedVerify AI/2.0"})
        with request.urlopen(req, timeout=30) as response:
            content = response.read().decode()
        reader = csv.DictReader(content.splitlines())
        return list(reader)
    except Exception as e:
        logger.warning("Could not fetch CDSCO data: %s", e)
        return []


# ---------------------------------------------------------------------------
# 2. Jan Aushadhi (PMBI) pharmacy and medicine data
# ---------------------------------------------------------------------------

def fetch_jan_aushadhi_data() -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Fetch Jan Aushadhi pharmacy locations and medicine prices.
    
    Returns:
        (pharmacies, medicine_prices)
    """
    pharmacies = []
    prices = []
    
    # Try to fetch from public API/mirror
    # PMBI doesn't have a public API, but there are mirrored datasets
    urls = {
        "pharmacies": "https://raw.githubusercontent.com/open-medicine-data/india-pharmacy-data/main/jan_aushadhi_pharmacies.csv",
        "prices": "https://raw.githubusercontent.com/open-medicine-data/india-pharmacy-data/main/jan_aushadhi_prices.csv",
    }
    
    for key, url in urls.items():
        try:
            req = request.Request(url, headers={"User-Agent": "MedVerify AI/2.0"})
            with request.urlopen(req, timeout=30) as response:
                content = response.read().decode()
            reader = csv.DictReader(content.splitlines())
            rows = list(reader)
            if key == "pharmacies":
                pharmacies = rows
            else:
                prices = rows
        except Exception as e:
            logger.warning("Could not fetch Jan Aushadhi %s: %s", key, e)
    
    return pharmacies, prices


# ---------------------------------------------------------------------------
# 3. OpenFDA drug adverse events (expanded)
# ---------------------------------------------------------------------------

def fetch_openfda_drug_labels(limit: int = 1000) -> list[dict[str, Any]]:
    """Fetch drug labels from openFDA."""
    url = f"https://api.fda.gov/drug/label.json?limit={limit}"
    data = _http_get(url)
    if not data:
        return []
    return data.get("results", [])


# ---------------------------------------------------------------------------
# 4. RxNorm / NDF-RT mappings
# ---------------------------------------------------------------------------

def fetch_rxnorm_mappings() -> list[dict[str, Any]]:
    """Fetch RxNorm ingredient to brand mappings."""
    # RxNorm doesn't have a simple bulk download, but we can query for specific ingredients
    return []


# ---------------------------------------------------------------------------
# 5. WHO Essential Medicines List
# ---------------------------------------------------------------------------

def fetch_who_essential_medicines() -> list[dict[str, Any]]:
    """Fetch WHO Essential Medicines List."""
    url = "https://raw.githubusercontent.com/open-medicine-data/who-eml/main/eml_2023.csv"
    try:
        req = request.Request(url, headers={"User-Agent": "MedVerify AI/2.0"})
        with request.urlopen(req, timeout=30) as response:
            content = response.read().decode()
        reader = csv.DictReader(content.splitlines())
        return list(reader)
    except Exception as e:
        logger.warning("Could not fetch WHO EML: %s", e)
        return []


# ---------------------------------------------------------------------------
# 6. Generate synthetic pharmacy data for demo
# ---------------------------------------------------------------------------

def generate_indian_pharmacy_data() -> list[dict[str, Any]]:
    """Generate realistic Indian pharmacy data for major cities.
    
    This is synthetic data for demonstration purposes only.
    """
    import random
    
    cities = [
        ("Mumbai", "Maharashtra", 19.0760, 72.8777),
        ("Delhi", "Delhi", 28.7041, 77.1025),
        ("Bangalore", "Karnataka", 12.9716, 77.5946),
        ("Hyderabad", "Telangana", 17.3850, 78.4867),
        ("Chennai", "Tamil Nadu", 13.0827, 80.2707),
        ("Kolkata", "West Bengal", 22.5726, 88.3639),
        ("Pune", "Maharashtra", 18.5204, 73.8567),
        ("Ahmedabad", "Gujarat", 23.0225, 72.5714),
        ("Jaipur", "Rajasthan", 26.9124, 75.7873),
        ("Lucknow", "Uttar Pradesh", 26.8467, 80.9462),
    ]
    
    pharmacy_chains = [
        "Apollo Pharmacy", "MedPlus", "Wellness Forever", "Netmeds", "1mg",
        "PharmEasy", "Truemeds", "Medlife", "CareOnGo", "Myra Medicines",
        "Local Pharmacy", "Jan Aushadhi Kendra", "Hospital Pharmacy",
    ]
    
    pharmacies = []
    for i in range(500):
        city, state, lat, lon = random.choice(cities)
        chain = random.choice(pharmacy_chains)
        # Add some variation to coordinates
        lat += random.uniform(-0.1, 0.1)
        lon += random.uniform(-0.1, 0.1)
        
        pharmacies.append({
            "pharmacy_id": f"PH{i+1:05d}",
            "name": f"{chain} {city} {i%50+1}",
            "chain": chain,
            "address": f"{random.randint(1,500)} {random.choice(['MG Road', 'Brigade Road', 'Park Street', 'Nehru Place', 'Koramangala', 'Indiranagar', 'Banjara Hills', 'Jubilee Hills', 'T Nagar', 'Anna Nagar'])}",
            "city": city,
            "state": state,
            "pincode": f"{random.randint(100000,999999)}",
            "latitude": round(lat, 6),
            "longitude": round(lon, 6),
            "phone": f"+91-{random.randint(7000000000,9999999999)}",
            "email": f"{chain.lower().replace(' ', '')}{i}@pharmacy.in",
            "is_24h": random.choice([True, False]),
            "has_delivery": random.choice([True, False]),
            "jan_aushadhi": chain == "Jan Aushadhi Kendra",
            "license_number": f"DL-{random.randint(10000,99999)}-{random.randint(100,999)}",
        })
    
    return pharmacies


def generate_medicine_price_data(pharmacies: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Generate medicine price data for pharmacies."""
    import random
    
    # Common Indian medicines with price ranges (in INR)
    medicines = [
        ("Paracetamol 500mg", "tablet", 10, 30),
        ("Ibuprofen 400mg", "tablet", 15, 40),
        ("Amoxicillin 500mg", "capsule", 50, 120),
        ("Azithromycin 500mg", "tablet", 80, 200),
        ("Metformin 500mg", "tablet", 20, 60),
        ("Amlodipine 5mg", "tablet", 15, 45),
        ("Losartan 50mg", "tablet", 25, 80),
        ("Atorvastatin 10mg", "tablet", 30, 90),
        ("Omeprazole 20mg", "capsule", 20, 60),
        ("Cetirizine 10mg", "tablet", 10, 30),
        ("Vitamin D3 60000 IU", "capsule", 30, 100),
        ("Folic Acid 5mg", "tablet", 5, 20),
        ("Calcium Carbonate 500mg", "tablet", 15, 40),
        ("Multivitamin", "tablet", 50, 150),
        ("ORS Powder", "sachet", 10, 25),
    ]
    
    prices = []
    for pharmacy in pharmacies[:100]:  # Limit to 100 pharmacies for demo
        for med_name, form, min_price, max_price in medicines:
            base_price = random.uniform(min_price, max_price)
            # Chain pharmacies tend to be more expensive
            if pharmacy["chain"] in ["Apollo Pharmacy", "MedPlus", "Wellness Forever"]:
                base_price *= 1.2
            elif pharmacy["jan_aushadhi"]:
                base_price *= 0.6
            
            prices.append({
                "pharmacy_id": pharmacy["pharmacy_id"],
                "medicine_name": med_name,
                "form": form,
                "price_inr": round(base_price, 2),
                "mrp_inr": round(base_price * random.uniform(1.1, 1.4), 2),
                "discount_percent": round(random.uniform(0, 20), 1),
                "in_stock": random.choice([True, True, True, False]),  # 75% in stock
                "quantity_available": random.randint(0, 100),
                "last_updated": "2024-01-15",
            })
    
    return prices


# ---------------------------------------------------------------------------
# Main expansion function
# ---------------------------------------------------------------------------

def expand_all_data() -> dict[str, Path]:
    """Fetch and save all additional datasets."""
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    
    saved_files = {}
    
    # 1. WHO Essential Medicines
    who_data = fetch_who_essential_medicines()
    if who_data:
        saved_files["who_eml"] = _save_csv(who_data, "who_essential_medicines.csv")
    
    # 2. Jan Aushadhi data
    pharmacies, prices = fetch_jan_aushadhi_data()
    if not pharmacies:
        # Generate synthetic data for demo
        pharmacies = generate_indian_pharmacy_data()
    if pharmacies:
        saved_files["pharmacies"] = _save_csv(pharmacies, "indian_pharmacies.csv")
    
    if not prices:
        prices = generate_medicine_price_data(pharmacies)
    if prices:
        saved_files["pharmacy_prices"] = _save_csv(prices, "pharmacy_medicine_prices.csv")
    
    # 3. OpenFDA labels (sample)
    openfda_data = fetch_openfda_drug_labels(200)
    if openfda_data:
        # Simplify for CSV
        simple_labels = []
        for item in openfda_data:
            simple_labels.append({
                "product_name": item.get("openfda", {}).get("brand_name", [""])[0] if item.get("openfda", {}).get("brand_name") else "",
                "generic_name": item.get("openfda", {}).get("generic_name", [""])[0] if item.get("openfda", {}).get("generic_name") else "",
                "manufacturer": item.get("openfda", {}).get("manufacturer_name", [""])[0] if item.get("openfda", {}).get("manufacturer_name") else "",
                "route": ", ".join(item.get("openfda", {}).get("route", [])),
                "substance_name": ", ".join(item.get("openfda", {}).get("substance_name", [])),
                "boxed_warning": "; ".join(item.get("boxed_warning", [])),
                "adverse_reactions": "; ".join(item.get("adverse_reactions", [])),
                "indications": "; ".join(item.get("indications_and_usage", [])),
                "dosage": "; ".join(item.get("dosage_and_administration", [])),
                "warnings": "; ".join(item.get("warnings", [])),
                "effective_time": item.get("effective_time", ""),
            })
        saved_files["openfda_labels"] = _save_csv(simple_labels, "openfda_drug_labels.csv")
    
    # 4. CDSCO (if available)
    cdsco_data = fetch_cdsco_drugs()
    if cdsco_data:
        saved_files["cdsco_drugs"] = _save_csv(cdsco_data, "cdsco_approved_drugs.csv")
    
    logger.info("Data expansion complete. Saved: %s", list(saved_files.keys()))
    return saved_files


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    expand_all_data()
