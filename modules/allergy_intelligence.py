"""Allergy screening.

Exact ingredient matches are reported as high-priority findings.  Class-related
concerns are deliberately labelled as review items because this module uses a
small curated screening list, not a validated cross-reactivity model.
"""

from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path
from typing import Any

from modules import drug_normalizer as dn

_REFERENCE_PATH = Path(__file__).resolve().parent.parent / "data" / "clinical_reference.json"


@lru_cache(maxsize=1)
def load_reference() -> dict[str, Any]:
    try:
        return json.loads(_REFERENCE_PATH.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {"allergy_classes": [], "condition_synonyms": {}, "age_warning_patterns": []}


def _class_for(term: str) -> tuple[str, str] | None:
    key = dn.canonical_ingredient(term)
    for group in load_reference().get("allergy_classes", []):
        members = {dn.canonical_ingredient(member) for member in group.get("members", [])}
        if key in members:
            return group.get("class", ""), group.get("note", "")
    return None


def normalize_allergy_list(allergies: Any) -> list[str]:
    if allergies is None:
        return []
    if isinstance(allergies, str):
        items = [item.strip() for item in allergies.split(",")]
    elif isinstance(allergies, (list, tuple, set)):
        items = [str(item).strip() for item in allergies]
    else:
        return []
    return [item for item in items if item]


def check_allergies(ingredients: Any, allergies: Any) -> list[dict[str, Any]]:
    """Legacy-compatible function returning a list of findings."""
    return screen_allergies(ingredients, allergies)["findings"]


def screen_allergies(ingredients: Any, allergies: Any) -> dict[str, Any]:
    if allergies is None:
        return {
            "status": "not_provided",
            "findings": [],
            "message": "Allergy history was not provided. This is not the same as no allergies.",
        }

    allergy_terms = normalize_allergy_list(allergies)
    if not allergy_terms:
        return {
            "status": "none_reported",
            "findings": [],
            "message": "No allergy terms were supplied.",
        }

    ingredient_terms = normalize_allergy_list(ingredients)
    findings: list[dict[str, Any]] = []
    seen: set[tuple[str, str]] = set()

    for allergy in allergy_terms:
        allergy_key = dn.canonical_ingredient(allergy)
        class_info = _class_for(allergy)

        for ingredient in ingredient_terms:
            ingredient_key = dn.canonical_ingredient(ingredient)

            # 1. Exact ingredient identity.
            if allergy_key and allergy_key == ingredient_key:
                marker = ("exact", ingredient_key)
                if marker in seen:
                    continue
                seen.add(marker)
                findings.append(
                    {
                        "type": "ALLERGY_CONFLICT",
                        "severity": "HIGH",
                        "ingredient": ingredient,
                        "patient_allergy": allergy,
                        "match_basis": "exact_ingredient_name",
                        "message": (
                            "The patient-reported allergy matches an active ingredient. "
                            "Do not proceed without clinical verification."
                        ),
                        "source": "Patient-reported allergy + active ingredient identity",
                        "requires_professional_review": True,
                    }
                )
                continue

            # 2. Conservative class-related concern.
            if class_info:
                class_name, note = class_info
                member_keys = {
                    dn.canonical_ingredient(member)
                    for group in load_reference().get("allergy_classes", [])
                    if group.get("class") == class_name
                    for member in group.get("members", [])
                }
                if ingredient_key in member_keys:
                    marker = ("class", f"{class_name}:{ingredient_key}")
                    if marker in seen:
                        continue
                    seen.add(marker)
                    findings.append(
                        {
                            "type": "POTENTIAL_CLASS_ALLERGY_CONCERN",
                            "severity": "REVIEW",
                            "ingredient": ingredient,
                            "patient_allergy": allergy,
                            "match_basis": "curated_class_screening_list",
                            "drug_class": class_name,
                            "message": (
                                f"The reported allergy and {ingredient} are both listed in the "
                                f"{class_name} screening group. This is a potential class-related "
                                "concern, not a confirmed cross-reactivity prediction."
                            ),
                            "source": "Curated screening list; verify with current labelling and a pharmacist.",
                            "note": note,
                            "requires_professional_review": True,
                        }
                    )

    return {
        "status": "screened",
        "findings": findings,
        "message": (
            "Allergy screening combines exact ingredient matches with a limited curated "
            "class list. It is not a validated cross-reactivity assessment."
        ),
    }
