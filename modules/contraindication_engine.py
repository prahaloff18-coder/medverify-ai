"""Contraindication and age-warning screening from retrieved label text."""

from __future__ import annotations

import re
from functools import lru_cache
from typing import Any

from modules.allergy_intelligence import load_reference
from modules.interaction_engine import _combine, _contains_term, _snippet


def _normalize_list(value: Any) -> list[str]:
    if value is None:
        return []
    if isinstance(value, str):
        return [item.strip() for item in value.split(",") if item.strip()]
    if isinstance(value, (list, tuple, set)):
        return [str(item).strip() for item in value if str(item).strip()]
    return []


@lru_cache(maxsize=1)
def condition_synonyms() -> dict[str, list[str]]:
    return load_reference().get("condition_synonyms", {})


def _condition_terms(condition: str) -> list[str]:
    key = condition.strip().lower()
    terms = {key}
    for canonical, synonyms in condition_synonyms().items():
        if key == canonical or key in [item.lower() for item in synonyms]:
            terms.add(canonical)
            terms.update(item.lower() for item in synonyms)
        elif key in canonical or canonical in key:
            terms.add(canonical)
    return sorted(terms)


def check_contraindications(evidence: Any, conditions: Any) -> list[dict[str, Any]]:
    condition_terms = _normalize_list(conditions)
    if not condition_terms:
        return []

    findings: list[dict[str, Any]] = []
    seen: set[tuple[str, str, str]] = set()

    for item in evidence or []:
        ingredient = item.get("ingredient", "Unknown ingredient")
        for label in item.get("labels", []) or []:
            contraindication_text = _combine(label.get("contraindications"))
            warning_text = _combine(label.get("warnings")) + " " + _combine(label.get("precautions"))
            for condition in condition_terms:
                terms = _condition_terms(condition)
                matched_term = next(
                    (
                        term
                        for term in terms
                        if _contains_term(contraindication_text, term)
                        or _contains_term(warning_text, term)
                    ),
                    None,
                )
                if not matched_term:
                    continue
                marker = (ingredient, matched_term, label.get("source_url") or "")
                if marker in seen:
                    continue
                seen.add(marker)
                source_text = (
                    contraindication_text
                    if _contains_term(contraindication_text, matched_term)
                    else warning_text
                )
                section = (
                    "contraindications"
                    if _contains_term(contraindication_text, matched_term)
                    else "warnings/precautions"
                )
                findings.append(
                    {
                        "type": "POSSIBLE_CONTRAINDICATION",
                        "severity": "REVIEW",
                        "ingredient": ingredient,
                        "condition": condition,
                        "matched_label_term": matched_term,
                        "label_section": section,
                        "message": (
                            f"The patient condition '{condition}' appears in the retrieved "
                            f"{section} text for {ingredient}. Clinical verification is required."
                        ),
                        "evidence_snippet": _snippet(source_text, matched_term),
                        "source": label.get("source_url"),
                        "source_name": label.get("source_name", "openFDA"),
                        "effective_time": label.get("effective_time"),
                        "requires_professional_review": True,
                    }
                )
    return findings


def check_age_warnings(evidence: Any, age: Any) -> list[dict[str, Any]]:
    try:
        age_value = float(age)
    except (TypeError, ValueError):
        return []

    findings: list[dict[str, Any]] = []
    patterns = load_reference().get("age_warning_patterns", [])
    for item in evidence or []:
        ingredient = item.get("ingredient", "Unknown ingredient")
        for label in item.get("labels", []) or []:
            text = " ".join(
                [
                    _combine(label.get("warnings")),
                    _combine(label.get("precautions")),
                    _combine(label.get("dosage_administration")),
                    _combine(label.get("indications")),
                ]
            )
            lowered = text.lower()
            if not lowered:
                continue

            for entry in patterns:
                pattern = entry.get("pattern", "")
                try:
                    match = re.search(pattern, lowered)
                except re.error:
                    continue
                if not match:
                    continue
                meaning = entry.get("meaning")
                threshold = None
                if match.groups():
                    try:
                        threshold = float(match.group(1))
                    except (TypeError, ValueError):
                        threshold = None
                if meaning == "label_geriatric_precaution" and age_value >= 65:
                    findings.append(
                        {
                            "type": "AGE_RELATED_WARNING",
                            "severity": "REVIEW",
                            "ingredient": ingredient,
                            "age": age_value,
                            "message": (
                                f"The retrieved label contains geriatric precautions for {ingredient}. "
                                "Professional review is required."
                            ),
                            "source": label.get("source_url"),
                            "source_name": label.get("source_name", "openFDA"),
                        }
                    )
                elif threshold is not None and age_value < threshold:
                    findings.append(
                        {
                            "type": "AGE_RELATED_WARNING",
                            "severity": "REVIEW",
                            "ingredient": ingredient,
                            "age": age_value,
                            "label_threshold": threshold,
                            "message": (
                                f"The retrieved label mentions an age restriction around "
                                f"{threshold:g} years for {ingredient}. Professional review is required."
                            ),
                            "evidence_snippet": _snippet(text, match.group(0)),
                            "source": label.get("source_url"),
                            "source_name": label.get("source_name", "openFDA"),
                        }
                    )
    return findings


def screen_contraindications(evidence: Any, conditions: Any) -> dict[str, Any]:
    if conditions is None:
        return {
            "status": "not_provided",
            "findings": [],
            "message": (
                "Medical conditions were not provided, so contraindication screening was not performed."
            ),
        }
    terms = _normalize_list(conditions)
    if not terms:
        return {
            "status": "none_reported",
            "findings": [],
            "message": "No medical conditions were supplied.",
        }
    findings = check_contraindications(evidence, terms)
    labels_with_text = 0
    for item in evidence or []:
        for label in item.get("labels", []) or []:
            if _combine(label.get("contraindications")) or _combine(label.get("warnings")):
                labels_with_text += 1
    if findings:
        status = "potential_concern"
        message = "One or more patient conditions appear in retrieved label text. Review is required."
    elif labels_with_text == 0:
        status = "insufficient_evidence"
        message = "No retrieved label contained contraindication or warning text."
    else:
        status = "screened_no_mention"
        message = (
            "No supplied condition matched the retrieved label text. This does not exclude a contraindication."
        )
    return {
        "status": status,
        "findings": findings,
        "labels_with_text": labels_with_text,
        "message": message,
        "source_coverage_note": "Label-text matching is not a complete contraindication assessment.",
    }
