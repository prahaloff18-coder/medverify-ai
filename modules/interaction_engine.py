"""Drug-interaction screening from retrieved product-label text.

This is a label-text screen, not a comprehensive interaction database.  Results
are review prompts and carry their source and retrieval metadata.
"""

from __future__ import annotations

import re
from typing import Any

from modules import drug_normalizer as dn


def _normalize_list(value: Any) -> list[str]:
    if value is None:
        return []
    if isinstance(value, str):
        return [item.strip() for item in value.split(",") if item.strip()]
    if isinstance(value, (list, tuple, set)):
        return [str(item).strip() for item in value if str(item).strip()]
    return []


def _combine(values: Any) -> str:
    return " ".join(_normalize_list(values))


def _contains_term(text: str, term: str) -> bool:
    if not text or not term:
        return False
    pattern = r"(?<![a-z0-9])" + re.escape(str(term).strip().lower()) + r"(?![a-z0-9])"
    return bool(re.search(pattern, str(text).lower()))


def _snippet(text: str, term: str, width: int = 220) -> str:
    lowered = text.lower()
    index = lowered.find(str(term).lower())
    if index < 0:
        return text[:width].strip()
    start = max(0, index - width // 2)
    end = min(len(text), index + len(str(term)) + width // 2)
    return text[start:end].strip()


def check_interactions(evidence: Any, medications: Any) -> list[dict[str, Any]]:
    medication_terms = _normalize_list(medications)
    if not medication_terms:
        return []

    findings: list[dict[str, Any]] = []
    seen: set[tuple[str, str, str]] = set()

    for item in evidence or []:
        ingredient = item.get("ingredient", "Unknown ingredient")
        for label in item.get("labels", []) or []:
            interaction_text = _combine(label.get("drug_interactions"))
            if not interaction_text:
                continue
            for medication in medication_terms:
                if not _contains_term(interaction_text, medication):
                    continue
                marker = (ingredient, medication, label.get("source_url") or "")
                if marker in seen:
                    continue
                seen.add(marker)
                findings.append(
                    {
                        "type": "LABEL_INTERACTION_MENTION",
                        "severity": "REVIEW",
                        "ingredient": ingredient,
                        "other_medication": medication,
                        "message": (
                            f"The retrieved product label for {ingredient} mentions "
                            f"{medication} in its drug-interactions section. "
                            "Clinical verification is required."
                        ),
                        "evidence_snippet": _snippet(interaction_text, medication),
                        "source": label.get("source_url"),
                        "source_name": label.get("source_name", "openFDA"),
                        "effective_time": label.get("effective_time"),
                        "requires_professional_review": True,
                    }
                )
    return findings


def screen_interactions(evidence: Any, medications: Any) -> dict[str, Any]:
    if medications is None:
        return {
            "status": "not_provided",
            "findings": [],
            "message": (
                "Current medicines were not provided, so interaction screening was not performed. "
                "This is not the same as no interactions."
            ),
        }

    terms = _normalize_list(medications)
    if not terms:
        return {
            "status": "none_reported",
            "findings": [],
            "message": "No current medicines were supplied.",
        }

    findings = check_interactions(evidence, terms)
    labels_with_interaction_text = 0
    for item in evidence or []:
        for label in item.get("labels", []) or []:
            if _combine(label.get("drug_interactions")):
                labels_with_interaction_text += 1

    if labels_with_interaction_text == 0:
        status = "insufficient_evidence"
        message = (
            "No retrieved label contained interaction text, so a negative result cannot be "
            "interpreted. Interaction coverage is incomplete."
        )
    elif findings:
        status = "potential_concern"
        message = "Label text mentions one or more patient medicines. Professional review is required."
    else:
        status = "screened_no_mention"
        message = (
            "No patient medicine was mentioned in the retrieved label interaction text. "
            "This does not exclude interactions."
        )

    return {
        "status": status,
        "findings": findings,
        "labels_with_interaction_text": labels_with_interaction_text,
        "message": message,
        "source_coverage_note": (
            "Coverage depends on the retrieved labels and is not a comprehensive interaction checker."
        ),
    }
