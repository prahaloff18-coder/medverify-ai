"""Structured pharmaceutical attribute comparison engine.

Every attribute returns one of:

* ``MATCH``
* ``MISMATCH``
* ``NOT_VERIFIED``
* ``NOT_APPLICABLE``

The overall attribute percentage is explicitly an informational match score,
never a probability of safety or clinical equivalence.
"""

from __future__ import annotations

from typing import Any

from modules import drug_normalizer as dn

MATCH = "MATCH"
MISMATCH = "MISMATCH"
NOT_VERIFIED = "NOT_VERIFIED"
NOT_APPLICABLE = "NOT_APPLICABLE"

_BOOL = {MATCH: True, MISMATCH: False, NOT_VERIFIED: None, NOT_APPLICABLE: None}


def normalize_text(value: Any) -> str:
    return dn.normalize_text(value)


def normalize_form(value: Any) -> str:
    return dn.normalize_dosage_form(value)


def percentage(matched: int, total: int) -> int | None:
    if total == 0:
        return None
    return round(matched / total * 100)


def get_composition_map(medicine: dict[str, Any]) -> dict[str, dict[str, Any]]:
    result: dict[str, dict[str, Any]] = {}
    for item in medicine.get("composition") or []:
        if not isinstance(item, dict):
            continue
        canonical = item.get("canonical_ingredient") or dn.canonical_ingredient(
            item.get("ingredient", "")
        )
        if not canonical:
            continue
        strength = item.get("strength") or {}
        result[canonical] = {
            "original_name": item.get("ingredient"),
            "base_name": item.get("base_ingredient") or item.get("ingredient"),
            "salt_form": dn.clean_text(item.get("salt_form")) or None,
            "value": strength.get("normalized_value"),
            "dimension": strength.get("dimension"),
            "unit": strength.get("normalized_unit"),
            "raw_value": strength.get("value"),
            "raw_unit": strength.get("unit"),
            "denominator_value": strength.get("denominator_value"),
            "denominator_unit": strength.get("denominator_unit"),
            "display": dn.strength_display(strength),
        }
    return result


def _attribute(
    attribute: str,
    prescribed: Any,
    alternative: Any,
    result: str,
    explanation: str,
) -> dict[str, Any]:
    return {
        "attribute": attribute,
        "prescribed": prescribed,
        "alternative": alternative,
        "result": result,
        "match": _BOOL[result],
        "explanation": explanation,
    }


def compare_ingredients(
    prescribed: dict[str, dict[str, Any]],
    alternative: dict[str, dict[str, Any]],
) -> dict[str, Any]:
    first = set(prescribed)
    second = set(alternative)
    if not first or not second:
        return {
            "attribute": "active_ingredients",
            "result": NOT_VERIFIED,
            "match": None,
            "percentage": None,
            "matched_count": 0,
            "total_count": 0,
            "missing_in_alternative": [],
            "additional_in_alternative": [],
            "explanation": "Composition could not be parsed for at least one product.",
        }

    missing = sorted(first - second)
    additional = sorted(second - first)
    matched = len(first & second)
    total = len(first | second)
    result = MATCH if first == second else MISMATCH
    explanation = (
        "Active ingredient sets are identical."
        if result == MATCH
        else "Active ingredient sets differ; substitution cannot be assumed."
    )
    return {
        "attribute": "active_ingredients",
        "result": result,
        "match": result == MATCH,
        "percentage": percentage(matched, total),
        "matched_count": matched,
        "total_count": total,
        "missing_in_alternative": missing,
        "additional_in_alternative": additional,
        "explanation": explanation,
    }


def compare_ingredient_count(
    prescribed: dict[str, dict[str, Any]],
    alternative: dict[str, dict[str, Any]],
) -> dict[str, Any]:
    if not prescribed or not alternative:
        return _attribute(
            "number_of_ingredients",
            len(prescribed) or None,
            len(alternative) or None,
            NOT_VERIFIED,
            "Ingredient count cannot be established for at least one product.",
        )
    result = MATCH if len(prescribed) == len(alternative) else MISMATCH
    return _attribute(
        "number_of_ingredients",
        len(prescribed),
        len(alternative),
        result,
        "The products contain the same number of active ingredients."
        if result == MATCH
        else "The products contain a different number of active ingredients.",
    )


def compare_strengths(
    prescribed: dict[str, dict[str, Any]],
    alternative: dict[str, dict[str, Any]],
) -> dict[str, Any]:
    if not prescribed or not alternative:
        return {
            "attribute": "strength_per_unit",
            "result": NOT_VERIFIED,
            "match": None,
            "percentage": None,
            "details": [],
            "explanation": "Strength information is unavailable.",
        }

    common = sorted(set(prescribed) & set(alternative))
    if not common:
        return {
            "attribute": "strength_per_unit",
            "result": NOT_VERIFIED,
            "match": None,
            "percentage": None,
            "details": [],
            "explanation": "No common active ingredient is available for strength comparison.",
        }

    details = []
    for ingredient in common:
        first = prescribed[ingredient]
        second = alternative[ingredient]
        comparable = (
            first.get("value") is not None
            and second.get("value") is not None
            and first.get("dimension") == second.get("dimension")
            and first.get("denominator_value", 1) == second.get("denominator_value", 1)
            and first.get("denominator_unit", first.get("unit"))
            == second.get("denominator_unit", second.get("unit"))
        )
        match = None
        if comparable:
            match = abs(float(first["value"]) - float(second["value"])) <= 1e-6

        details.append(
            {
                "ingredient": first.get("original_name"),
                "prescribed_strength": first.get("display"),
                "alternative_strength": second.get("display"),
                "match": match,
            }
        )

    known = [item for item in details if item["match"] is not None]
    matched = sum(item["match"] is True for item in known)
    if not known:
        result = NOT_VERIFIED
        explanation = "Strengths could not be compared because units or denominators differ."
    elif len(known) < len(details):
        result = NOT_VERIFIED
        explanation = "At least one strength could not be compared due to missing or non-comparable data."
    elif all(item["match"] is True for item in details):
        result = MATCH
        explanation = "All comparable strengths are equal."
    else:
        result = MISMATCH
        explanation = "At least one active ingredient strength differs."

    return {
        "attribute": "strength_per_unit",
        "result": result,
        "match": _BOOL[result],
        "percentage": percentage(matched, len(known)) if known else None,
        "details": details,
        "explanation": explanation,
    }


def compare_strength_ratio(
    prescribed: dict[str, dict[str, Any]],
    alternative: dict[str, dict[str, Any]],
) -> dict[str, Any]:
    if len(prescribed) < 2 or len(alternative) < 2:
        return _attribute(
            "strength_ratio",
            None,
            None,
            NOT_APPLICABLE,
            "Strength ratio applies to combination products with multiple ingredients.",
        )
    common = sorted(set(prescribed) & set(alternative))
    if len(common) < 2:
        return _attribute(
            "strength_ratio",
            None,
            None,
            NOT_VERIFIED,
            "Insufficient common ingredients to compare strength ratios.",
        )
    ratios_prescribed = []
    ratios_alternative = []
    base_first = prescribed[common[0]]
    base_second = alternative[common[0]]
    if not base_first.get("value") or not base_second.get("value"):
        return _attribute(
            "strength_ratio",
            None,
            None,
            NOT_VERIFIED,
            "Base ingredient strength is unavailable for ratio comparison.",
        )
    for key in common[1:]:
        first = prescribed[key]
        second = alternative[key]
        if first.get("value") is None or second.get("value") is None:
            return _attribute(
                "strength_ratio",
                None,
                None,
                NOT_VERIFIED,
                "At least one ingredient strength is unavailable for ratio comparison.",
            )
        ratios_prescribed.append(round(first["value"] / base_first["value"], 6))
        ratios_alternative.append(round(second["value"] / base_second["value"], 6))
    match = ratios_prescribed == ratios_alternative
    return _attribute(
        "strength_ratio",
        ratios_prescribed,
        ratios_alternative,
        MATCH if match else MISMATCH,
        "The relative strength ratios match."
        if match
        else "The relative strength ratios differ.",
    )


def compare_salt_forms(
    prescribed: dict[str, dict[str, Any]],
    alternative: dict[str, dict[str, Any]],
) -> dict[str, Any]:
    common = sorted(set(prescribed) & set(alternative))
    if not common:
        return _attribute(
            "salt_form",
            None,
            None,
            NOT_VERIFIED,
            "No common ingredient available to compare salt forms.",
        )
    details = []
    for key in common:
        first = prescribed[key].get("salt_form")
        second = alternative[key].get("salt_form")
        if not first and not second:
            result = NOT_APPLICABLE
        elif not first or not second:
            result = NOT_VERIFIED
        else:
            result = MATCH if dn.normalize_text(first) == dn.normalize_text(second) else MISMATCH
        details.append(
            {
                "ingredient": prescribed[key].get("original_name"),
                "prescribed_salt": first,
                "alternative_salt": second,
                "result": result,
            }
        )
    if any(item["result"] == MISMATCH for item in details):
        result = MISMATCH
        explanation = "At least one salt form differs. Salt form can affect absorption and dosing."
    elif any(item["result"] == NOT_VERIFIED for item in details):
        result = NOT_VERIFIED
        explanation = "Salt form is missing for at least one ingredient."
    elif all(item["result"] == NOT_APPLICABLE for item in details):
        result = NOT_APPLICABLE
        explanation = "Salt form was not recorded for these ingredients."
    else:
        result = MATCH
        explanation = "Recorded salt forms match."
    return _attribute("salt_form", details, None, result, explanation)


def compare_attribute(
    first: Any,
    second: Any,
    normalizer=normalize_text,
    attribute: str = "attribute",
    not_verified_message: str = "Attribute is missing for at least one product.",
) -> dict[str, Any]:
    if not first or not second:
        return _attribute(attribute, first, second, NOT_VERIFIED, not_verified_message)
    match = normalizer(first) == normalizer(second)
    return _attribute(
        attribute,
        first,
        second,
        MATCH if match else MISMATCH,
        "Values match." if match else "Values differ.",
    )


def compare_dosage_forms(prescribed: dict[str, Any], alternative: dict[str, Any]) -> dict[str, Any]:
    return compare_attribute(
        prescribed.get("dosage_form"),
        alternative.get("dosage_form"),
        normalize_form,
        "dosage_form",
        "Dosage form is missing for at least one product.",
    )


def compare_routes(prescribed: dict[str, Any], alternative: dict[str, Any]) -> dict[str, Any]:
    first = prescribed.get("route") or dn.infer_route_from_form(prescribed.get("dosage_form"))
    second = alternative.get("route") or dn.infer_route_from_form(alternative.get("dosage_form"))
    return compare_attribute(
        first,
        second,
        dn.normalize_route,
        "route",
        "Route of administration could not be established for at least one product.",
    )


def compare_release_types(prescribed: dict[str, Any], alternative: dict[str, Any]) -> dict[str, Any]:
    first = prescribed.get("release_type")
    second = alternative.get("release_type")
    if not first and not second:
        return _attribute(
            "release_type",
            None,
            None,
            NOT_VERIFIED,
            "Release mechanism is not recorded for either product; it cannot be assumed.",
        )
    if not first or not second:
        return _attribute(
            "release_type",
            first,
            second,
            NOT_VERIFIED,
            "Release mechanism is missing for at least one product.",
        )
    match = dn.normalize_release(first) == dn.normalize_release(second)
    return _attribute(
        "release_type",
        first,
        second,
        MATCH if match else MISMATCH,
        "Release mechanisms match." if match else "Immediate/modified release mechanisms differ.",
    )


def compare_concentration_basis(
    prescribed: dict[str, dict[str, Any]],
    alternative: dict[str, dict[str, Any]],
) -> dict[str, Any]:
    common = sorted(set(prescribed) & set(alternative))
    if not common:
        return _attribute(
            "concentration_basis",
            None,
            None,
            NOT_VERIFIED,
            "No common ingredient available to compare concentration basis.",
        )
    first = prescribed[common[0]]
    second = alternative[common[0]]
    first_has = bool(first.get("denominator_value") and first.get("denominator_unit"))
    second_has = bool(second.get("denominator_value") and second.get("denominator_unit"))
    if not first_has and not second_has:
        return _attribute(
            "concentration_basis",
            None,
            None,
            NOT_APPLICABLE,
            "Neither product records a concentration denominator.",
        )
    if first_has != second_has:
        return _attribute(
            "concentration_basis",
            first.get("denominator_value"),
            second.get("denominator_value"),
            NOT_VERIFIED,
            "Concentration denominator is recorded for only one product.",
        )
    first_basis = (first.get("denominator_value"), first.get("denominator_unit"))
    second_basis = (second.get("denominator_value"), second.get("denominator_unit"))
    match = first_basis == second_basis
    return _attribute(
        "concentration_basis",
        f"{first_basis[0]} {first_basis[1]}",
        f"{second_basis[0]} {second_basis[1]}",
        MATCH if match else MISMATCH,
        "Concentration denominators match." if match else "Concentration denominators differ.",
    )


def compare_product_formulation(
    prescribed: dict[str, Any],
    alternative: dict[str, Any],
) -> dict[str, Any]:
    # Product-specific formulation data (excipients, coating, bioavailability)
    # is not present in the imported catalogue.
    return _attribute(
        "product_formulation",
        prescribed.get("manufacturer"),
        alternative.get("manufacturer"),
        NOT_VERIFIED,
        "Product-specific formulation (excipients, coating, bioavailability) is not available "
        "in the catalogue and must not be assumed equivalent.",
    )


def compare_medicines(prescribed: dict[str, Any], alternative: dict[str, Any]) -> dict[str, Any]:
    if prescribed.get("status") not in {"found"}:
        return {
            "status": "error",
            "message": "Prescribed medicine was not identified.",
        }
    if alternative.get("status") not in {"found"}:
        return {
            "status": "error",
            "message": "Alternative medicine was not identified.",
        }

    first = get_composition_map(prescribed)
    second = get_composition_map(alternative)

    ingredient_result = compare_ingredients(first, second)
    count_result = compare_ingredient_count(first, second)
    strength_result = compare_strengths(first, second)
    ratio_result = compare_strength_ratio(first, second)
    salt_result = compare_salt_forms(first, second)
    form_result = compare_dosage_forms(prescribed, alternative)
    route_result = compare_routes(prescribed, alternative)
    release_result = compare_release_types(prescribed, alternative)
    concentration_result = compare_concentration_basis(first, second)
    formulation_result = compare_product_formulation(prescribed, alternative)

    attribute_results = [
        ingredient_result,
        count_result,
        strength_result,
        ratio_result,
        salt_result,
        form_result,
        route_result,
        release_result,
        concentration_result,
        formulation_result,
    ]

    checks = {
        "ingredients": ingredient_result["match"],
        "strength": strength_result["match"],
        "dosage_form": form_result["match"],
        "route": route_result["match"],
        "release_type": release_result["match"],
        "number_of_ingredients": count_result["match"],
        "strength_ratio": ratio_result["match"],
        "salt_form": salt_result["match"],
        "concentration_basis": concentration_result["match"],
        "product_formulation": formulation_result["match"],
    }

    weights = {
        "ingredients": 30,
        "strength": 25,
        "dosage_form": 10,
        "route": 8,
        "release_type": 7,
        "number_of_ingredients": 8,
        "strength_ratio": 5,
        "salt_form": 4,
        "concentration_basis": 2,
        "product_formulation": 1,
    }

    available_weight = sum(weights[key] for key, value in checks.items() if value is not None)
    matched_weight = sum(weights[key] for key, value in checks.items() if value is True)
    match_score = (
        round(matched_weight / available_weight * 100) if available_weight else None
    )
    coverage_score = round(available_weight / sum(weights.values()) * 100)

    differences = [key for key, value in checks.items() if value is False]
    missing_information = [key for key, value in checks.items() if value is None]

    if differences:
        classification = "red"
        result = "DISCREPANCY DETECTED"
    elif missing_information:
        classification = "amber"
        result = "HIGH ATTRIBUTE MATCH - INCOMPLETE DATA"
    else:
        classification = "green"
        result = "ALL CHECKED ATTRIBUTES MATCH"

    attribute_percentages = {
        "ingredients": ingredient_result.get("percentage"),
        "strength": strength_result.get("percentage"),
        "dosage_form": form_result.get("percentage"),
        "route": route_result.get("percentage"),
        "release_type": release_result.get("percentage"),
    }

    return {
        "status": "compared",
        "prescribed_medicine": prescribed.get("brand_name") or prescribed.get("brand"),
        "alternative_medicine": alternative.get("brand_name") or alternative.get("brand"),
        "checks": checks,
        "attribute_results": attribute_results,
        "attribute_percentages": attribute_percentages,
        "ingredient_details": ingredient_result,
        "strength_details": strength_result,
        "dosage_form_details": form_result,
        "route_details": route_result,
        "release_type_details": release_result,
        "salt_form_details": salt_result,
        "concentration_details": concentration_result,
        "match_score": match_score,
        "coverage_score": coverage_score,
        "score_type": (
            "Attribute match percentage. It is not a probability of safety "
            "or clinical equivalence."
        ),
        "classification": classification,
        "result": result,
        "differences": differences,
        "missing_information": missing_information,
        "requires_pharmacist_review": True,
        "warning": (
            "Matching attributes do not establish clinical equivalence or authorize "
            "substitution. Product identity, salt forms, concentration basis, release "
            "mechanisms, allergies, interactions and patient-specific factors require "
            "appropriate verification."
        ),
    }


if __name__ == "__main__":
    print("MedVerify AI comparison engine loaded successfully.")
