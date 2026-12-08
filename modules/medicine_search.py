"""Backward-compatible medicine search facade.

New code should use :mod:`database.repository` or
:mod:`modules.medicine_intelligence`.  This module preserves the original
``search_medicine(query)`` contract used by older scripts.
"""

from __future__ import annotations

from typing import Any

from database import repository
from modules import drug_normalizer as dn


def search_medicine(query: str) -> list[dict[str, Any]]:
    if not query or not str(query).strip():
        return []

    candidates = repository.search_candidates(query, limit=20)
    results: list[dict[str, Any]] = []
    for item in candidates:
        results.append(
            {
                "id": item.get("id"),
                "brand_name": item.get("brand_name"),
                "generic_name": item.get("generic_name"),
                "active_ingredients": item.get("composition_text"),
                "composition": item.get("composition_text"),
                "dosage_form": item.get("dosage_form"),
                "manufacturer": item.get("manufacturer"),
                "source": item.get("source_url") or item.get("source"),
                "verified": item.get("verified", False),
                "match_type": item.get("match_type"),
                "match_score": item.get("match_score"),
                "identification_status": item.get("identification_status"),
            }
        )
    return results


def search_ingredient(ingredient: str) -> list[dict[str, Any]]:
    if not ingredient or not str(ingredient).strip():
        return []
    key = dn.canonical_ingredient(ingredient)
    return [
        item
        for item in repository.search_candidates(key, limit=30)
        if item.get("match_type") == "active_ingredient"
    ]


if __name__ == "__main__":
    medicine = input("Enter medicine name or ingredient: ")
    for item in search_medicine(medicine):
        print(item)
