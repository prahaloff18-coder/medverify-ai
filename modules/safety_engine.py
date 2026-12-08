"""Evidence-based preliminary safety screening engine.

The engine never fabricates a safety probability.  It reports what was checked,
what evidence was available, what is missing, and why professional review is
required.
"""

from __future__ import annotations

import re
from datetime import datetime, timezone
from typing import Any

from config import SAFETY_DISCLAIMER, settings
from modules import allergy_intelligence, contraindication_engine, evidence_engine
from modules import interaction_engine

REQUIRED_ATTRIBUTES = [
    "ingredients",
    "strength",
    "dosage_form",
    "route",
    "release_type",
    "number_of_ingredients",
    "strength_ratio",
    "salt_form",
    "concentration_basis",
    "product_formulation",
]

PATIENT_FIELDS = ["allergies", "current_medications", "medical_conditions"]


# ---------------------------------------------------------------------------
# Normalization helpers (kept for backward compatibility)
# ---------------------------------------------------------------------------

def normalize(value: Any) -> str:
    if not value:
        return ""
    return re.sub(r"[^a-z0-9]", "", str(value).lower())


def normalize_list(value: Any) -> list[str]:
    if value is None:
        return []
    if isinstance(value, str):
        return [item.strip() for item in value.split(",") if item.strip()]
    if isinstance(value, (list, tuple, set)):
        return [str(item).strip() for item in value if str(item).strip()]
    return []


def contains_term(text: Any, term: Any) -> bool:
    if not text or not term:
        return False
    pattern = r"(?<![a-z0-9])" + re.escape(str(term).strip().lower()) + r"(?![a-z0-9])"
    return bool(re.search(pattern, str(text).lower()))


def combine_text(values: Any) -> str:
    return " ".join(normalize_list(values))


# ---------------------------------------------------------------------------
# Evidence collection
# ---------------------------------------------------------------------------

def collect_fda_evidence(ingredients: Any, limit: int = 5, force: bool = False) -> list[dict[str, Any]]:
    result = evidence_engine.retrieve_evidence(normalize_list(ingredients), limit=limit, force=force)
    return result.get("evidence", [])


def _empty_evidence(ingredients: list[str], status: str = "disabled") -> list[dict[str, Any]]:
    return [
        {
            "ingredient": ingredient,
            "status": status,
            "labels": [],
            "message": "External evidence retrieval was not performed.",
        }
        for ingredient in ingredients
    ]


# ---------------------------------------------------------------------------
# Product discrepancy detection
# ---------------------------------------------------------------------------

_RISK_ORDER = {"MISMATCH": 0, "NOT_VERIFIED": 1}

_ATTRIBUTE_LABELS = {
    "ingredients": "active ingredients",
    "strength": "strength per unit",
    "dosage_form": "dosage form",
    "route": "route of administration",
    "release_type": "release mechanism",
    "number_of_ingredients": "number of active ingredients",
    "strength_ratio": "strength ratio",
    "salt_form": "salt form",
    "concentration_basis": "concentration basis",
    "product_formulation": "product-specific formulation",
}


def detect_product_discrepancies(comparison: dict[str, Any]) -> list[dict[str, Any]]:
    attribute_results = {
        item.get("attribute"): item for item in comparison.get("attribute_results", [])
    }
    checks = comparison.get("checks", {})
    discrepancies: list[dict[str, Any]] = []

    for attribute in REQUIRED_ATTRIBUTES:
        result = checks.get(attribute)
        detail = attribute_results.get(attribute, {})
        label = _ATTRIBUTE_LABELS.get(attribute, attribute)
        if result is False:
            discrepancies.append(
                {
                    "attribute": attribute,
                    "label": label,
                    "status": "MISMATCH",
                    "prescribed": detail.get("prescribed"),
                    "alternative": detail.get("alternative"),
                    "message": detail.get("explanation")
                    or f"Prescribed and alternative products differ in {label}.",
                }
            )
        elif result is None:
            if detail.get("result") == "NOT_APPLICABLE":
                continue
            discrepancies.append(
                {
                    "attribute": attribute,
                    "label": label,
                    "status": "NOT_VERIFIED",
                    "prescribed": detail.get("prescribed"),
                    "alternative": detail.get("alternative"),
                    "message": detail.get("explanation")
                    or f"{label.capitalize()} could not be verified.",
                }
            )
    return discrepancies


# ---------------------------------------------------------------------------
# Evidence coverage
# ---------------------------------------------------------------------------

def calculate_evidence_coverage(comparison: dict[str, Any], patient_data: dict[str, Any]) -> int:
    checks = comparison.get("checks", {})
    total = len(REQUIRED_ATTRIBUTES) + len(PATIENT_FIELDS)
    available = sum(
        1
        for key in REQUIRED_ATTRIBUTES
        if checks.get(key) is not None or _attribute_result(comparison, key) == "NOT_APPLICABLE"
    )
    available += sum(1 for field in PATIENT_FIELDS if patient_data.get(field) is not None)
    return round(available / total * 100) if total else 0


def _evidence_coverage(evidence: list[dict[str, Any]]) -> dict[str, Any]:
    labels = sum(len(item.get("labels", [])) for item in evidence)
    with_labels = sum(1 for item in evidence if item.get("labels"))
    return {
        "ingredients_checked": len(evidence),
        "ingredients_with_label_evidence": with_labels,
        "labels_retrieved": labels,
        "percent": round(with_labels / len(evidence) * 100) if evidence else 0,
        "note": "Evidence coverage is not a probability of safety.",
    }


def _attribute_result(comparison: dict[str, Any], attribute: str) -> str | None:
    for item in comparison.get("attribute_results", []) or []:
        if item.get("attribute") == attribute:
            return item.get("result")
    return None


# ---------------------------------------------------------------------------
# Main engine
# ---------------------------------------------------------------------------

def assess_safety(
    comparison: dict[str, Any],
    patient_data: dict[str, Any] | None = None,
    prescribed: dict[str, Any] | None = None,
    alternative: dict[str, Any] | None = None,
    evidence: Any = None,
    allow_network: bool | None = None,
) -> dict[str, Any]:
    patient_data = patient_data or {}
    prescribed = prescribed or {}
    alternative = alternative or {}

    if not isinstance(comparison, dict):
        return {"status": "error", "message": "Invalid comparison input."}
    if comparison.get("status") != "compared":
        return {"status": "error", "message": "Valid medicine comparison required."}

    ingredients = normalize_list(alternative.get("ingredients", []))
    if not ingredients:
        ingredients = normalize_list(alternative.get("active_ingredients", []))

    patient_known = {field: patient_data.get(field) is not None for field in PATIENT_FIELDS}
    age = patient_data.get("age")

    base_conditions = patient_data.get("medical_conditions")
    conditions = normalize_list(base_conditions)
    normalized_conditions = {item.lower() for item in conditions}
    pregnancy = str(patient_data.get("pregnancy_status") or "").strip().lower()
    if pregnancy in {"pregnant", "yes"} and "pregnancy" not in normalized_conditions:
        conditions.append("pregnancy")
    breastfeeding = str(patient_data.get("breastfeeding") or "").strip().lower()
    if breastfeeding in {"yes", "breastfeeding", "breast feeding"} and "breastfeeding" not in normalized_conditions:
        conditions.append("breastfeeding")
    contraindication_input: Any = (
        None if base_conditions is None and not conditions else conditions
    )

    missing_patient_information = [
        field for field in PATIENT_FIELDS if patient_data.get(field) is None
    ]
    if age is None:
        missing_patient_information.append("age")

    missing_product_attributes = [
        attribute
        for attribute in REQUIRED_ATTRIBUTES
        if comparison.get("checks", {}).get(attribute) is None
        and _attribute_result(comparison, attribute) != "NOT_APPLICABLE"
    ]

    # ------------------------------------------------------------------
    # Evidence
    # ------------------------------------------------------------------
    if evidence is None:
        use_network = settings.enable_network_evidence if allow_network is None else allow_network
        if use_network:
            evidence_response = evidence_engine.retrieve_evidence(ingredients)
            evidence_list = evidence_response.get("evidence", [])
            evidence_status = evidence_response.get("status", "unavailable")
            evidence_sources = evidence_response.get("sources", [])
        else:
            evidence_list = _empty_evidence(ingredients, "disabled")
            evidence_status = "disabled"
            evidence_sources = []
    elif isinstance(evidence, dict):
        evidence_list = evidence.get("evidence", [])
        evidence_status = evidence.get("status", "completed")
        evidence_sources = evidence.get("sources", [])
    else:
        evidence_list = list(evidence)
        evidence_status = "completed" if any(item.get("labels") for item in evidence_list) else "unavailable"
        evidence_sources = []

    # ------------------------------------------------------------------
    # Screening modules
    # ------------------------------------------------------------------
    product_discrepancies = detect_product_discrepancies(comparison)

    allergy_result = allergy_intelligence.screen_allergies(
        ingredients, patient_data.get("allergies")
    )
    interaction_result = interaction_engine.screen_interactions(
        evidence_list, patient_data.get("current_medications")
    )
    contraindication_result = contraindication_engine.screen_contraindications(
        evidence_list, contraindication_input
    )
    age_findings = (
        contraindication_engine.check_age_warnings(evidence_list, age)
        if age is not None
        else []
    )

    findings: list[dict[str, Any]] = []
    for finding in allergy_result.get("findings", []):
        findings.append({**finding, "category": "allergy"})
    for finding in interaction_result.get("findings", []):
        findings.append({**finding, "category": "interaction"})
    for finding in contraindication_result.get("findings", []):
        findings.append({**finding, "category": "contraindication"})
    for finding in age_findings:
        findings.append({**finding, "category": "age"})

    boxed_warnings = _collect_boxed_warnings(evidence_list)
    adverse_reactions = _collect_adverse_reactions(evidence_list)

    # ------------------------------------------------------------------
    # Classification
    # ------------------------------------------------------------------
    mismatches = [item for item in product_discrepancies if item["status"] == "MISMATCH"]
    unverified = [item for item in product_discrepancies if item["status"] == "NOT_VERIFIED"]
    high_priority = any(finding.get("severity") == "HIGH" for finding in findings)
    review_findings = [finding for finding in findings if finding.get("severity") != "HIGH"]

    module_status = {
        "allergy": allergy_result.get("status"),
        "interaction": interaction_result.get("status"),
        "contraindication": contraindication_result.get("status"),
        "age": "not_provided" if age is None else "screened",
        "evidence": evidence_status,
    }

    evidence_insufficient = evidence_status in {"unavailable", "disabled", "partial"}
    module_insufficient = any(
        status in {"insufficient_evidence", "not_provided"}
        for status in module_status.values()
    )

    if mismatches or high_priority:
        screening_classification = "REVIEW_REQUIRED"
        status = "review_required"
        if mismatches:
            classification = "PRODUCT DISCREPANCY DETECTED"
        else:
            classification = "HIGH-PRIORITY SAFETY CONCERN"
    elif review_findings:
        screening_classification = "POTENTIAL_CONCERN"
        status = "review_required"
        classification = "POTENTIAL SAFETY CONCERNS"
    elif missing_patient_information or missing_product_attributes or evidence_insufficient or module_insufficient:
        screening_classification = "INSUFFICIENT_EVIDENCE"
        status = "insufficient_data"
        classification = "INSUFFICIENT SAFETY EVIDENCE"
    else:
        screening_classification = "NO_SCREENING_DISCREPANCY_IDENTIFIED"
        status = "screening_completed"
        classification = "NO SCREENING DISCREPANCY IDENTIFIED"

    attribute_coverage = calculate_evidence_coverage(comparison, patient_data)
    source_coverage = _evidence_coverage(evidence_list)

    # Calculate a risk confidence score based on evidence and findings
    # This is NOT a probability of safety - it's a confidence metric for the screening result
    risk_confidence = _calculate_risk_confidence(
        attribute_coverage, source_coverage, mismatches, high_priority,
        review_findings, evidence_status, module_insufficient
    )

    return {
        "status": status,
        "screening_classification": screening_classification,
        "classification": classification,
        "safety_probability": None,
        "risk_confidence_score": risk_confidence["score"],
        "risk_confidence_level": risk_confidence["level"],
        "risk_confidence_explanation": risk_confidence["explanation"],
        "safety_evidence_coverage": attribute_coverage,
        "attribute_evidence_coverage": attribute_coverage,
        "source_evidence_coverage": source_coverage,
        "score_explanation": (
            "Evidence coverage measures available screening information. It is NOT a "
            "probability of safety. The risk confidence score reflects the completeness "
            "of the screening data, not clinical safety."
        ),
        "prescribed_medicine": prescribed.get("brand_name") or prescribed.get("brand"),
        "alternative_medicine": alternative.get("brand_name") or alternative.get("brand"),
        "findings": findings,
        "allergy_findings": allergy_result.get("findings", []),
        "interaction_findings": interaction_result.get("findings", []),
        "contraindication_findings": contraindication_result.get("findings", []),
        "age_findings": age_findings,
        "product_discrepancies": product_discrepancies,
        "discrepancies": [item["attribute"] for item in mismatches],
        "missing_information": list(
            dict.fromkeys(missing_product_attributes + missing_patient_information)
        ),
        "missing_product_attributes": missing_product_attributes,
        "missing_patient_information": missing_patient_information,
        "patient_information_known": patient_known,
        "boxed_warnings": boxed_warnings,
        "adverse_reactions": adverse_reactions,
        "fda_evidence": evidence_list,
        "evidence": {
            "status": evidence_status,
            "sources": evidence_sources,
            "coverage": source_coverage,
        },
        "screening_modules": module_status,
        "external_evidence_summary": {
            "source": "openFDA",
            "labels_retrieved": source_coverage["labels_retrieved"],
            "ingredients_without_label_evidence": [
                item["ingredient"] for item in evidence_list if not item.get("labels")
            ],
        },
        "retrieved_at": datetime.now(timezone.utc).isoformat(),
        "requires_professional_review": True,
        "warning": SAFETY_DISCLAIMER,
    }


def _collect_boxed_warnings(evidence: list[dict[str, Any]]) -> list[dict[str, Any]]:
    warnings = []
    seen = set()
    for item in evidence:
        for label in item.get("labels", []):
            for warning in normalize_list(label.get("boxed_warning")):
                key = (item.get("ingredient"), warning[:120])
                if key in seen:
                    continue
                seen.add(key)
                warnings.append(
                    {
                        "ingredient": item.get("ingredient"),
                        "warning": warning,
                        "source": label.get("source_url"),
                        "source_name": label.get("source_name", "openFDA"),
                        "effective_time": label.get("effective_time"),
                    }
                )
    return warnings


def _collect_adverse_reactions(evidence: list[dict[str, Any]]) -> list[dict[str, Any]]:
    reactions = []
    seen = set()
    for item in evidence:
        for label in item.get("labels", []):
            for reaction in normalize_list(label.get("adverse_reactions")):
                key = (item.get("ingredient"), reaction[:120])
                if key in seen:
                    continue
                seen.add(key)
                reactions.append(
                    {
                        "ingredient": item.get("ingredient"),
                        "reaction": reaction,
                        "source": label.get("source_url"),
                        "source_name": label.get("source_name", "openFDA"),
                        "effective_time": label.get("effective_time"),
                    }
                )
    return reactions


def _calculate_risk_confidence(
    attribute_coverage: int,
    source_coverage: dict[str, Any],
    mismatches: list[dict[str, Any]],
    high_priority: bool,
    review_findings: list[dict[str, Any]],
    evidence_status: str,
    module_insufficient: bool,
) -> dict[str, Any]:
    """Calculate a risk confidence score based on screening completeness.
    
    This is NOT a probability of safety. It reflects how complete the screening data is.
    Higher score = more complete screening data available.
    """
    # Base score from attribute coverage (0-100)
    score = attribute_coverage * 0.4
    
    # Add source evidence coverage (0-100)
    score += source_coverage.get("percent", 0) * 0.3
    
    # Penalize for mismatches and high-priority findings
    if mismatches:
        score -= len(mismatches) * 15
    if high_priority:
        score -= 25
    if review_findings:
        score -= len(review_findings) * 5
    
    # Penalize for insufficient evidence
    if evidence_status in {"unavailable", "disabled"}:
        score -= 20
    elif evidence_status == "partial":
        score -= 10
    
    if module_insufficient:
        score -= 10
    
    # Clamp to 0-100
    score = max(0, min(100, round(score)))
    
    # Determine level
    if score >= 80:
        level = "HIGH"
        explanation = "Screening data is comprehensive. Most attributes and evidence sources were checked."
    elif score >= 60:
        level = "MODERATE"
        explanation = "Screening data is reasonably complete. Some attributes or evidence sources could not be verified."
    elif score >= 40:
        level = "LOW"
        explanation = "Screening data has significant gaps. Multiple attributes or evidence sources are missing."
    else:
        level = "VERY_LOW"
        explanation = "Screening data is very limited. Most attributes and evidence sources could not be verified."
    
    return {
        "score": score,
        "level": level,
        "explanation": explanation,
    }
