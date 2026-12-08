"""Normalization and parsing tests."""

from __future__ import annotations

from modules import drug_normalizer as dn
from modules.medicine_parser import parse_composition


def test_normalize_brand_collapses_case_and_punctuation() -> None:
    assert dn.normalize_brand("  Augmentin-625  DUO ") == "augmentin625duo"
    assert dn.normalize_brand("Dolo 650") == dn.normalize_brand("dolo   650")


def test_canonical_ingredient_aliases() -> None:
    assert dn.canonical_ingredient("Amoxycillin") == dn.canonical_ingredient("Amoxicillin")
    assert dn.canonical_ingredient("Paracetamol") == dn.canonical_ingredient("Acetaminophen")


def test_parse_single_ingredient() -> None:
    parsed = parse_composition("Paracetamol 650 mg")
    assert parsed["status"] == "parsed"
    assert len(parsed["composition"]) == 1
    item = parsed["composition"][0]
    assert item["canonical_ingredient"] == "paracetamol"
    assert item["strength"]["normalized_value"] == 650
    assert item["strength"]["normalized_unit"] == "mg"


def test_parse_combination() -> None:
    parsed = parse_composition("Amoxicillin 500 mg; Clavulanic acid 125 mg")
    assert parsed["status"] == "parsed"
    assert len(parsed["composition"]) == 2
    names = {item["canonical_ingredient"] for item in parsed["composition"]}
    assert "amoxicillin" in names
    assert "clavulanic acid" in names


def test_parse_concentration() -> None:
    parsed = parse_composition("Salbutamol 100 mcg/actuation")
    assert parsed["status"] == "parsed"
    item = parsed["composition"][0]
    assert item["strength"]["value"] == 100
    assert item["strength"]["normalized_value"] == 0.1


def test_parse_empty_composition_is_not_fabricated() -> None:
    parsed = parse_composition("")
    assert parsed["composition"] == []
    assert parsed["status"] == "missing"
