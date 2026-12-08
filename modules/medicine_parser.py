"""Deterministic composition parser.

Parses free-text Indian medicine compositions such as::

    Paracetamol 650 mg
    Amoxicillin 500 mg; Clavulanic acid 125 mg
    Metformin hydrochloride 500 mg + Glimepiride 1 mg
    Paracetamol 125 mg/5 ml

The parser never guesses an ingredient or strength.  Anything it cannot
interpret is omitted and reflected in the returned status.
"""

from __future__ import annotations

import re
from typing import Any

from modules import drug_normalizer as dn

_STRENGTH_TOKEN = re.compile(
    r"(?P<value>\d+(?:[.,]\d+)?)\s*"
    r"(?P<unit>mcg|µg|ug|mg|g|kg|ml|mL|l|iu|units?|%)\b"
    r"(?:\s*/\s*(?P<den_value>\d+(?:[.,]\d+)?)?\s*"
    r"(?P<den_unit>mcg|µg|ug|mg|g|kg|ml|mL|l|iu|units?|%)\b)?",
    flags=re.IGNORECASE,
)

_SEGMENT_SPLIT = re.compile(r"(?:;|\n|\r|\+|(?<=[a-zA-Z])\s*,\s*(?=[A-Za-z]))")


def _clean_segment(value: str) -> str:
    value = re.sub(r"^\s*(?:each|contains?|composition|active ingredients?)\s*[:\-]?\s*", "", value, flags=re.IGNORECASE)
    return value.strip(" .;:-")


def _parse_segment(segment: str) -> dict[str, Any] | None:
    segment = _clean_segment(segment)
    if not segment:
        return None

    match = _STRENGTH_TOKEN.search(segment)
    if not match:
        return None

    ingredient_text = segment[: match.start()].strip(" -:,;")
    # Drop a trailing dosage-form phrase from the ingredient name.
    ingredient_text = re.sub(
        r"\s+(?:tablet|tab|capsule|cap|syrup|suspension|injection|gel|cream|ointment|drops)\s*$",
        "",
        ingredient_text,
        flags=re.IGNORECASE,
    ).strip(" -:,;")

    if not ingredient_text:
        return None

    value = float(match.group("value").replace(",", "."))
    unit = match.group("unit")
    strength = dn.parse_strength(value, unit)
    if not strength:
        return None

    if match.group("den_unit"):
        strength["denominator_unit"] = match.group("den_unit")
        den_value = match.group("den_value") or "1"
        try:
            strength["denominator_value"] = float(den_value.replace(",", "."))
        except ValueError:
            strength["denominator_value"] = 1.0

    base_name, salt_form = dn.split_salt_form(ingredient_text)
    canonical = dn.canonical_ingredient(ingredient_text)

    return {
        "ingredient": ingredient_text,
        "base_ingredient": base_name,
        "canonical_ingredient": canonical,
        "salt_form": salt_form,
        "strength": strength,
        "source_text": segment,
    }


def parse_composition(composition: Any) -> dict[str, Any]:
    """Parse a composition string into structured ingredients and strengths."""
    if not composition or not isinstance(composition, str):
        return {
            "ingredients": [],
            "strengths": [],
            "composition": [],
            "status": "missing",
        }

    text = composition.strip()
    if not text:
        return {
            "ingredients": [],
            "strengths": [],
            "composition": [],
            "status": "missing",
        }

    segments = [_clean_segment(part) for part in _SEGMENT_SPLIT.split(text)]
    structured: list[dict[str, Any]] = []

    for segment in segments:
        if not segment:
            continue
        item = _parse_segment(segment)
        if item:
            structured.append(item)

    # If no separator worked but the text contains multiple strength tokens,
    # split at each strength token boundary.
    if not structured:
        matches = list(_STRENGTH_TOKEN.finditer(text))
        if len(matches) > 1:
            starts = [0] + [m.start() for m in matches[1:]]
            ends = [m.start() for m in matches[1:]] + [len(text)]
            for start, end in zip(starts, ends):
                item = _parse_segment(text[start:end])
                if item:
                    structured.append(item)

    seen: set[str] = set()
    unique: list[dict[str, Any]] = []
    for item in structured:
        key = item["canonical_ingredient"]
        if not key or key in seen:
            continue
        seen.add(key)
        unique.append(item)

    return {
        "ingredients": [item["ingredient"] for item in unique],
        "strengths": [dn.strength_display(item["strength"]) for item in unique],
        "composition": unique,
        "status": "parsed" if unique else "unparsed",
    }


def composition_to_text(composition: list[dict[str, Any]] | None) -> str:
    """Render structured composition back to a readable one-line string."""
    if not composition:
        return ""
    parts = []
    for item in composition:
        strength = item.get("strength") or {}
        display = dn.strength_display(strength)
        name = item.get("ingredient") or item.get("canonical_ingredient") or "Unknown"
        parts.append(f"{name} {display}".strip())
    return "; ".join(parts)


def extract_strength_from_name(name: str) -> dict[str, Any] | None:
    """Extract a strength written directly in a brand name (e.g. Dolo 650)."""
    text = dn.clean_text(name)
    match = re.search(r"(?<!\d)(\d{1,4}(?:\.\d+)?)\s*(mg|mcg|g)?\s*$", text, re.IGNORECASE)
    if not match:
        return None
    value = float(match.group(1))
    unit = match.group(2) or "mg"
    return dn.parse_strength(value, unit)
