"""Attribute comparison tests."""

from __future__ import annotations

from modules.comparison import compare_medicines
from modules.medicine_intelligence import get_medicine_details


def _pair(first: str, second: str) -> dict:
    return compare_medicines(get_medicine_details(first), get_medicine_details(second))


def test_identical_composition_products_match_known_attributes() -> None:
    result = _pair("Advent 625", "Augmentin 625 Duo")
    assert result["status"] == "compared"
    checks = result["checks"]
    assert checks["ingredients"] is True
    assert checks["strength"] is True
    assert checks["number_of_ingredients"] is True
    assert checks["strength_ratio"] is True
    assert checks["dosage_form"] is True
    assert checks["route"] is True
    assert checks["release_type"] is None
    assert result["result"] == "HIGH ATTRIBUTE MATCH - INCOMPLETE DATA"
    assert result["classification"] == "amber"


def test_different_ingredients_are_a_discrepancy() -> None:
    result = _pair("Dolo 650", "Advent 625")
    assert result["checks"]["ingredients"] is False
    assert result["result"] == "DISCREPANCY DETECTED"
    assert result["classification"] == "red"
    assert "ingredients" in result["differences"]
    assert result["requires_pharmacist_review"] is True


def test_different_strength_is_a_mismatch() -> None:
    result = _pair("Dolo 650", "Calpol 500")
    # Same active ingredient, different recorded strength.
    assert result["status"] == "compared"
    assert result["checks"]["ingredients"] is True
    assert result["checks"]["strength"] is False
    assert result["classification"] == "red"


def test_single_ingredient_ratio_is_not_applicable() -> None:
    result = _pair("Dolo 650", "Calpol 500")
    ratio = next(
        item for item in result["attribute_results"] if item["attribute"] == "strength_ratio"
    )
    assert ratio["result"] == "NOT_APPLICABLE"


def test_match_score_is_described_as_not_a_probability() -> None:
    result = _pair("Advent 625", "Amoxyclav 625")
    assert "probability" in result["score_type"].lower()
    assert "not a probability" in result["score_type"].lower()
    assert "authorize" in result["warning"].lower()


def test_unidentified_product_cannot_be_compared() -> None:
    result = compare_medicines(
        {"status": "not_found"},
        get_medicine_details("Dolo 650"),
    )
    assert result["status"] == "error"
