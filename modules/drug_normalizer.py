"""Normalization helpers for medicine names, ingredients, forms and strengths.

The functions here are intentionally deterministic and side-effect free.  They
are used by search, comparison, evidence and safety modules so that the same
text is interpreted consistently everywhere.
"""

from __future__ import annotations

import re
from typing import Any


# ---------------------------------------------------------------------------
# Text normalization
# ---------------------------------------------------------------------------

_WHITESPACE = re.compile(r"\s+")
_NON_ALNUM = re.compile(r"[^a-z0-9]+")

STRENGTH_UNITS = {
    "mcg": ("mass", 0.001, "mg"),
    "µg": ("mass", 0.001, "mg"),
    "ug": ("mass", 0.001, "mg"),
    "microgram": ("mass", 0.001, "mg"),
    "micrograms": ("mass", 0.001, "mg"),
    "mg": ("mass", 1.0, "mg"),
    "milligram": ("mass", 1.0, "mg"),
    "milligrams": ("mass", 1.0, "mg"),
    "g": ("mass", 1000.0, "mg"),
    "gram": ("mass", 1000.0, "mg"),
    "grams": ("mass", 1000.0, "mg"),
    "kg": ("mass", 1_000_000.0, "mg"),
    "ml": ("volume", 1.0, "ml"),
    "mL": ("volume", 1.0, "ml"),
    "millilitre": ("volume", 1.0, "ml"),
    "milliliter": ("volume", 1.0, "ml"),
    "l": ("volume", 1000.0, "ml"),
    "iu": ("activity", 1.0, "IU"),
    "unit": ("activity", 1.0, "unit"),
    "units": ("activity", 1.0, "unit"),
    "%": ("percentage", 1.0, "%"),
}

# Ingredient aliases used only to compare identity, never to imply
# therapeutic equivalence.  Values are canonical lower-case ingredient names.
_INGREDIENT_ALIASES = {
    "acetaminophen": "paracetamol",
    "paracetamol": "paracetamol",
    "amoxycillin": "amoxicillin",
    "amoxicillin": "amoxicillin",
    "clavulanate": "clavulanic acid",
    "clavulanic acid": "clavulanic acid",
    "potassium clavulanate": "clavulanic acid",
    "metformin hydrochloride": "metformin",
    "metformin hcl": "metformin",
    "metformin": "metformin",
    "salbutamol": "salbutamol",
    "albuterol": "salbutamol",
    "thyroxine": "levothyroxine",
    "levothyroxine sodium": "levothyroxine",
    "levothyroxine": "levothyroxine",
    "frusemide": "furosemide",
    "furosemide": "furosemide",
    "cotrimoxazole": "sulfamethoxazole+trimethoprim",
    "co-trimoxazole": "sulfamethoxazole+trimethoprim",
    "sulfamethoxazole": "sulfamethoxazole",
    "trimethoprim": "trimethoprim",
    "methylprednisolone": "methylprednisolone",
    "prednisolone": "prednisolone",
    "ascorbic acid": "vitamin c",
    "vitamin c": "vitamin c",
    "cholecalciferol": "vitamin d3",
    "vitamin d3": "vitamin d3",
    "cyanocobalamin": "vitamin b12",
    "vitamin b12": "vitamin b12",
}

# Salt / hydrate suffixes that should not change ingredient identity.  The
# suffix is preserved separately as ``salt_form`` for comparison.
_SALT_SUFFIXES = (
    "hydrochloride",
    "hydrobromide",
    "sodium",
    "potassium",
    "calcium",
    "magnesium",
    "dihydrate",
    "monohydrate",
    "trihydrate",
    "hemihydrate",
    "anhydrous",
    "succinate",
    "fumarate",
    "tartrate",
    "maleate",
    "citrate",
    "mesylate",
    "besylate",
    "tosylate",
    "acetate",
    "phosphate",
    "sulfate",
    "sulphate",
    "nitrate",
    "chloride",
    "bromide",
    "iodide",
    "oxide",
    "carbonate",
    "bicarbonate",
    "lactate",
    "gluconate",
    "propionate",
    "valerate",
    "butyrate",
    "dipropionate",
    "pivalate",
    "axetil",
    "stearate",
    "palmitate",
    "oleate",
    "benzoate",
    "salicylate",
    "bitartrate",
    "xinafoate",
    "trifenatate",
    "embonate",
    "pamoate",
    "hyclate",
    "mononitrate",
    "dinitrate",
)

_DOSAGE_FORMS = {
    "tablet": "tablet",
    "tablets": "tablet",
    "tab": "tablet",
    "tabs": "tablet",
    "film coated tablet": "tablet",
    "film-coated tablet": "tablet",
    "chewable tablet": "tablet",
    "dispersible tablet": "tablet",
    "sustained release tablet": "tablet",
    "extended release tablet": "tablet",
    "delayed release tablet": "tablet",
    "capsule": "capsule",
    "capsules": "capsule",
    "cap": "capsule",
    "syrup": "syrup",
    "oral syrup": "syrup",
    "suspension": "suspension",
    "oral suspension": "suspension",
    "dry syrup": "suspension",
    "solution": "solution",
    "oral solution": "solution",
    "injection": "injection",
    "injectable": "injection",
    "infusion": "infusion",
    "cream": "cream",
    "ointment": "ointment",
    "gel": "gel",
    "oral gel": "gel",
    "paste": "paste",
    "drops": "drops",
    "eye drops": "eye drops",
    "ear drops": "ear drops",
    "nasal spray": "nasal spray",
    "inhaler": "inhaler",
    "inhalation": "inhaler",
    "respules": "respules",
    "suppository": "suppository",
    "powder": "powder",
    "sachet": "sachet",
    "granules": "granules",
    "lotion": "lotion",
    "shampoo": "shampoo",
    "spray": "spray",
}

_ROUTES = {
    "oral": "oral",
    "orally": "oral",
    "po": "oral",
    "by mouth": "oral",
    "p.o.": "oral",
    "iv": "intravenous",
    "intravenous": "intravenous",
    "i.v.": "intravenous",
    "im": "intramuscular",
    "intramuscular": "intramuscular",
    "i.m.": "intramuscular",
    "sc": "subcutaneous",
    "subcutaneous": "subcutaneous",
    "subcut": "subcutaneous",
    "topical": "topical",
    "external": "topical",
    "inhalation": "inhalation",
    "inhaled": "inhalation",
    "nasal": "nasal",
    "intranasal": "nasal",
    "ophthalmic": "ophthalmic",
    "eye": "ophthalmic",
    "otic": "otic",
    "ear": "otic",
    "rectal": "rectal",
    "vaginal": "vaginal",
    "sublingual": "sublingual",
    "buccal": "buccal",
}

_RELEASE_TYPES = {
    "extended release": "modified_release",
    "extended-release": "modified_release",
    "sustained release": "modified_release",
    "sustained-release": "modified_release",
    "prolonged release": "modified_release",
    "controlled release": "modified_release",
    "controlled-release": "modified_release",
    "slow release": "modified_release",
    "sr": "modified_release",
    "er": "modified_release",
    "xr": "modified_release",
    "cr": "modified_release",
    "xl": "modified_release",
    "la": "modified_release",
    "delayed release": "delayed_release",
    "delayed-release": "delayed_release",
    "gastro resistant": "delayed_release",
    "enteric coated": "delayed_release",
    "immediate release": "immediate_release",
    "immediate-release": "immediate_release",
    "ir": "immediate_release",
    "dispersible": "immediate_release",
    "chewable": "immediate_release",
}


def clean_text(value: Any) -> str:
    """Collapse whitespace and strip a value without losing punctuation."""
    if value is None:
        return ""
    return _WHITESPACE.sub(" ", str(value)).strip()


def normalize_text(value: Any) -> str:
    """Lower-case alphanumeric key used for equality comparisons."""
    return _NON_ALNUM.sub("", clean_text(value).lower())


def normalize_brand(value: Any) -> str:
    """Normalize a medicine brand name.

    Strength units at the end are dropped so that ``Dolo 650`` and
    ``Dolo-650 mg`` compare equal.  Numeric strength is retained because it is
    often part of an Indian brand name.
    """
    text = clean_text(value).lower()
    text = re.sub(r"\s*(mg|mcg|µg|g|ml|iu)\s*$", "", text, flags=re.IGNORECASE)
    return _NON_ALNUM.sub("", text)


def _strip_salt(value: str) -> tuple[str, str | None]:
    """Return ``(base_ingredient, salt_form)`` for a parsed ingredient name."""
    cleaned = clean_text(value)
    lowered = cleaned.lower()
    for suffix in sorted(_SALT_SUFFIXES, key=len, reverse=True):
        # Check suffix as whole words at the end.
        pattern = r"(?:^|\s)" + re.escape(suffix) + r"\s*$"
        if re.search(pattern, lowered):
            base = re.sub(pattern, "", lowered).strip(" ,-")
            if base:
                return _title_like(base), suffix
    return _title_like(lowered), None


def _title_like(value: str) -> str:
    """Title-case a free-text ingredient while preserving common tokens."""
    tokens = []
    for token in value.split():
        if token in {"+", "-", "/"}:
            tokens.append(token)
        elif token.isupper() and len(token) <= 4:
            tokens.append(token)
        else:
            tokens.append(token[:1].upper() + token[1:])
    return " ".join(tokens).strip()


def canonical_ingredient(value: Any) -> str:
    """Return a canonical comparison key for an ingredient/phrase."""
    base, _salt = _strip_salt(clean_text(value))
    lowered = base.lower()
    lowered = re.sub(r"\s+", " ", lowered).strip()

    if lowered in _INGREDIENT_ALIASES:
        return _INGREDIENT_ALIASES[lowered]

    # Strip trailing parenthetical notes, e.g. "Paracetamol (acetaminophen)".
    lowered = re.sub(r"\s*\(.*?\)\s*", " ", lowered).strip()

    if lowered in _INGREDIENT_ALIASES:
        return _INGREDIENT_ALIASES[lowered]

    # Remove common non-specific prefixes/suffixes.
    lowered = re.sub(r"\b(as|the|drug)\b", " ", lowered).strip()
    return re.sub(r"\s+", " ", lowered)


def split_salt_form(value: Any) -> tuple[str, str | None]:
    """Split an ingredient into display base name and salt form."""
    base, salt = _strip_salt(clean_text(value))
    canonical = canonical_ingredient(base)
    if canonical != normalize_text(base):
        # Keep the canonical alias for identity, but retain a readable name.
        display = _title_like(canonical)
    else:
        display = base
    return display, salt


def normalize_dosage_form(value: Any) -> str:
    text = clean_text(value).lower()
    if not text:
        return ""
    if text in _DOSAGE_FORMS:
        return _DOSAGE_FORMS[text]
    for phrase, canonical in sorted(
        _DOSAGE_FORMS.items(), key=lambda item: len(item[0]), reverse=True
    ):
        if re.search(r"\b" + re.escape(phrase) + r"\b", text):
            return canonical
    return normalize_text(text)


def normalize_route(value: Any) -> str:
    text = clean_text(value).lower()
    if not text:
        return ""
    if text in _ROUTES:
        return _ROUTES[text]
    for phrase, canonical in sorted(
        _ROUTES.items(), key=lambda item: len(item[0]), reverse=True
    ):
        if re.search(r"\b" + re.escape(phrase) + r"\b", text):
            return canonical
    return normalize_text(text)


def normalize_release(value: Any) -> str:
    text = clean_text(value).lower()
    if not text:
        return ""
    for phrase, canonical in sorted(
        _RELEASE_TYPES.items(), key=lambda item: len(item[0]), reverse=True
    ):
        if re.search(r"\b" + re.escape(phrase) + r"\b", text):
            return canonical
    return ""


def infer_route_from_form(dosage_form: Any) -> str | None:
    form = normalize_dosage_form(dosage_form)
    mapping = {
        "tablet": "oral",
        "capsule": "oral",
        "syrup": "oral",
        "suspension": "oral",
        "solution": "oral",
        "drops": "oral",
        "inhaler": "inhalation",
        "respules": "inhalation",
        "injection": "intravenous",
        "infusion": "intravenous",
        "cream": "topical",
        "ointment": "topical",
        "gel": "topical",
        "lotion": "topical",
        "spray": "topical",
        "eye drops": "ophthalmic",
        "ear drops": "otic",
        "suppository": "rectal",
        "nasal spray": "nasal",
    }
    return mapping.get(form)


def infer_release_from_text(value: Any) -> str | None:
    text = clean_text(value).lower()
    if not text:
        return None
    release = normalize_release(text)
    if release:
        return release
    if re.search(r"\b(sr|er|xr|cr|xl)\b", text):
        return "modified_release"
    return None


def parse_strength(value: Any, unit: Any = None) -> dict[str, Any] | None:
    """Parse one strength.  Supports ``mg``, ``mcg``, ``g``, ``ml``, ``IU``,
    ``units`` and ``%`` plus concentrations such as ``mg/5 mL`` and ``mg/ml``.

    Returns a dict with both the original and a normalized representation, or
    ``None`` when the input cannot be interpreted.
    """
    if value is None:
        return None

    if unit is None:
        text = clean_text(value)
        match = re.search(
            r"(?P<value>\d+(?:[.,]\d+)?)\s*"
            r"(?P<unit>mcg|µg|ug|mg|g|kg|ml|mL|l|iu|units?|%)\b",
            text,
            flags=re.IGNORECASE,
        )
        if not match:
            return None
        amount = float(match.group("value").replace(",", "."))
        raw_unit = match.group("unit")
    else:
        try:
            amount = float(str(value).replace(",", "."))
        except (TypeError, ValueError):
            return None
        raw_unit = clean_text(unit)

    unit_key = raw_unit.strip()
    if unit_key not in STRENGTH_UNITS:
        unit_key = unit_key.lower()
    conversion = STRENGTH_UNITS.get(unit_key)
    if conversion is None:
        return None
    dimension, factor, normalized_unit = conversion

    return {
        "value": amount,
        "unit": raw_unit,
        "dimension": dimension,
        "normalized_value": round(amount * factor, 6),
        "normalized_unit": normalized_unit,
        "denominator_value": 1.0 if dimension != "volume" else 1.0,
        "denominator_unit": normalized_unit,
    }


def strengths_equal(first: Any, second: Any, tolerance: float = 0.0) -> bool | None:
    """Compare two parsed strengths, honouring unit conversion.

    Returns ``None`` when either value is unavailable or dimensions differ.
    """
    if not isinstance(first, dict) or not isinstance(second, dict):
        return None
    if first.get("normalized_value") is None or second.get("normalized_value") is None:
        return None
    if first.get("dimension") != second.get("dimension"):
        return None
    delta = abs(float(first["normalized_value"]) - float(second["normalized_value"]))
    return delta <= tolerance


def split_strength_text(value: Any) -> list[dict[str, Any]]:
    """Extract every strength-like expression from free text."""
    text = clean_text(value)
    pattern = re.compile(
        r"(?P<value>\d+(?:[.,]\d+)?)\s*"
        r"(?P<unit>mcg|µg|ug|mg|g|kg|ml|mL|l|iu|units?|%)\b"
        r"(?:\s*/\s*(?P<den_value>\d+(?:[.,]\d+)?)?\s*"
        r"(?P<den_unit>mcg|µg|ug|mg|g|ml|mL|l|iu|units?|%)\b)?",
        flags=re.IGNORECASE,
    )
    results = []
    for match in pattern.finditer(text):
        parsed = parse_strength(match.group("value"), match.group("unit"))
        if not parsed:
            continue
        if match.group("den_unit"):
            parsed["denominator_unit"] = match.group("den_unit")
            den_value = match.group("den_value") or "1"
            try:
                parsed["denominator_value"] = float(den_value.replace(",", "."))
            except ValueError:
                parsed["denominator_value"] = 1.0
        results.append(parsed)
    return results


def strength_display(strength: dict[str, Any] | None) -> str:
    if not isinstance(strength, dict):
        return "Unknown"
    value = strength.get("value")
    unit = strength.get("unit")
    if value is None or not unit:
        return "Unknown"
    text = f"{value:g} {unit}"
    den = strength.get("denominator_value")
    den_unit = strength.get("denominator_unit")
    if den and den_unit and str(den_unit) != str(unit):
        text += f"/{den:g} {den_unit}"
    return text
