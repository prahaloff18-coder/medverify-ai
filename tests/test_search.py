"""Catalogue search and identification tests."""

from __future__ import annotations

from database import repository
from modules.medicine_intelligence import get_medicine_details


def test_exact_brand_is_identified() -> None:
    result = get_medicine_details("Dolo 650")
    assert result["status"] == "found"
    assert result["brand_name"] == "Dolo 650"
    assert result["identification_status"] == "EXACT_IDENTIFICATION"
    assert result["composition"][0]["canonical_ingredient"] == "paracetamol"


def test_normalized_brand_is_identified() -> None:
    result = get_medicine_details("  dolo   650 ")
    assert result["status"] == "found"
    assert result["brand_name"] == "Dolo 650"


def test_combination_product_parses_both_ingredients() -> None:
    result = get_medicine_details("Advent 625")
    assert result["status"] == "found"
    ingredients = {item["canonical_ingredient"] for item in result["composition"]}
    assert ingredients == {"amoxicillin", "clavulanic acid"}
    assert len(result["strengths"]) == 2


def test_fuzzy_match_is_only_a_candidate() -> None:
    result = get_medicine_details("Doloo 650")
    assert result["status"] == "not_found"
    assert result["identification_status"] == "UNIDENTIFIED"
    assert result["candidates"], "A fuzzy candidate should be offered for confirmation"
    assert result["candidates"][0]["match_type"] == "fuzzy_brand"
    assert result["candidates"][0]["brand_name"] == "Dolo 650"
    assert all(item["identification_status"] == "PROBABLE_CANDIDATE" for item in result["candidates"])


def test_unknown_medicine_is_not_fabricated() -> None:
    result = get_medicine_details("Zzunknownmedicine 98765")
    assert result["status"] == "not_found"
    assert result.get("identification_status") == "UNIDENTIFIED"
    # Any offered candidates remain unconfirmed; no product is auto-selected.
    for candidate in result.get("candidates", []):
        assert candidate["identification_status"] != "EXACT_IDENTIFICATION"
    assert "composition" not in result or not result.get("composition")


def test_ingredient_search_lists_products_but_not_as_exact() -> None:
    candidates = repository.search_candidates("Amoxicillin", limit=10)
    assert candidates
    assert any(item["match_type"] == "active_ingredient" for item in candidates)
    assert all(
        item["identification_status"] != "EXACT_IDENTIFICATION"
        for item in candidates
        if item["match_type"] == "active_ingredient"
    )


def test_user_confirmed_catalogue_record() -> None:
    candidates = repository.search_candidates("Advent 625", limit=1)
    medicine_id = candidates[0]["id"]
    result = get_medicine_details("ignored", medicine_id=medicine_id)
    assert result["status"] == "found"
    assert result["identification_status"] == "USER_CONFIRMED"


def test_empty_query_is_invalid() -> None:
    result = get_medicine_details("   ")
    assert result["status"] == "invalid_input"
