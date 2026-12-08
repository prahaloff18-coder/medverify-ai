"""Medicine identification engine.

Identification is deliberately conservative:

* exact / normalized brand matches may be auto-confirmed;
* fuzzy and ingredient-only results are returned as candidates only;
* multiple exact records are reported as ambiguous and require a choice.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from database import repository
from modules import drug_normalizer as dn
from modules.medicine_parser import parse_composition


def normalize_brand_name(value: Any) -> str:
    return dn.normalize_brand(value)


def normalize_name(value: Any) -> str:
    return dn.normalize_text(value)


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _payload_from_candidate(candidate: dict[str, Any]) -> dict[str, Any]:
    payload = dict(candidate)
    payload["brand"] = candidate.get("brand_name") or candidate.get("brand")
    payload["status"] = "found"
    payload["ingredients"] = candidate.get("ingredients", [])
    payload["active_ingredients"] = candidate.get("active_ingredients", [])
    payload["composition"] = candidate.get("composition", [])
    payload["strengths"] = candidate.get("strengths", [])
    payload["composition_text"] = candidate.get("composition_text", "")
    payload["retrieved_at"] = candidate.get("retrieved_at") or _now()
    payload.setdefault("identification_status", "EXACT_IDENTIFICATION")
    payload.setdefault("match_type", "exact_brand")
    payload.setdefault("match_score", 100.0)
    return payload


def get_medicine_details(
    brand_name: str,
    medicine_id: int | None = None,
) -> dict[str, Any]:
    """Identify a medicine and return structured pharmaceutical details."""
    if medicine_id is not None:
        selected = repository.get_medicine_by_id(medicine_id)
        if selected:
            payload = _payload_from_candidate(selected)
            payload["identification_status"] = "USER_CONFIRMED"
            payload["identification_method"] = "user_confirmed_catalogue_record"
            return payload

    if not brand_name or not str(brand_name).strip():
        return {
            "status": "invalid_input",
            "brand_name": None,
            "message": "Enter a valid medicine name.",
        }

    query = str(brand_name).strip()
    candidates = repository.search_candidates(query, limit=10)
    exact = [
        item
        for item in candidates
        if item.get("match_type") in {"exact_brand", "normalized_brand"}
    ]

    if len(exact) == 1:
        payload = _payload_from_candidate(exact[0])
        payload["identification_method"] = "exact_normalized_brand_match"
        return payload

    if len(exact) > 1:
        return {
            "status": "ambiguous",
            "brand_name": query,
            "message": (
                "More than one catalogue record matches this brand. "
                "Select the correct product before comparing."
            ),
            "candidates": [_payload_from_candidate(item) for item in exact],
            "identification_status": "REQUIRES_CONFIRMATION",
            "retrieved_at": _now(),
        }

    probable = [
        item for item in candidates if item.get("identification_status") != "UNIDENTIFIED"
    ]
    return {
        "status": "not_found",
        "brand_name": query,
        "message": (
            "No exact brand match was found in the local catalogue. "
            "Probable candidates require confirmation and must not be treated "
            "as identified products."
        ),
        "candidates": probable,
        "identification_status": "UNIDENTIFIED",
        "source": "local_database",
        "retrieved_at": _now(),
    }


def search_medicine_intelligence(brand_name: str) -> dict[str, Any]:
    result = get_medicine_details(brand_name)
    return {"query": brand_name, "result": result, "status": result.get("status")}


def search_candidates(query: str, limit: int = 10) -> list[dict[str, Any]]:
    return repository.search_candidates(query, limit=limit)


def process_ocr_result(ocr_result: Any) -> dict[str, Any]:
    """Verify OCR/MedGemma medicine names against the catalogue.

    ``ocr_result`` may be raw OCR text or the structured dictionary returned by
    the OCR/AI layers.  Every name is matched conservatively; candidates are
    never auto-confirmed.
    """
    from modules.medgemma_engine import extract_medicines_from_ocr

    if isinstance(ocr_result, str):
        text = ocr_result
        structured = extract_medicines_from_ocr(text)
    elif isinstance(ocr_result, dict):
        text = (
            ocr_result.get("text")
            or ocr_result.get("extracted_text")
            or ""
        )
        structured = ocr_result if ocr_result.get("medicines") is not None else extract_medicines_from_ocr(text)
    else:
        return {
            "status": "invalid_input",
            "medicines": [],
            "unconfirmed_candidates": [],
            "message": "OCR input must be text or a structured dictionary.",
        }

    if not text and not structured.get("medicines"):
        return {
            "status": "empty_ocr",
            "ai_model": structured.get("model", "MedGemma-2-E4B"),
            "medicines": [],
            "unconfirmed_candidates": [],
        }

    identified: list[dict[str, Any]] = []
    unconfirmed: list[dict[str, Any]] = []

    for item in structured.get("medicines", []) or []:
        brand = str(
            item.get("brand_name")
            or item.get("medicine_name")
            or item.get("name")
            or ""
        ).strip()
        if not brand:
            continue

        details = get_medicine_details(brand)
        if details.get("status") == "found":
            detail = dict(details)
            detail["ocr_confidence"] = item.get("confidence")
            detail["ocr_uncertain_fields"] = item.get("uncertain_fields", [])
            identified.append(detail)
        elif details.get("status") == "ambiguous":
            for candidate in details.get("candidates", []):
                unconfirmed.append(
                    {
                        "extracted_brand": brand,
                        "candidate": candidate,
                        "identification_status": "REQUIRES_CONFIRMATION",
                        "reason": "multiple_exact_matches",
                    }
                )
        else:
            for candidate in details.get("candidates", []):
                unconfirmed.append(
                    {
                        "extracted_brand": brand,
                        "candidate": candidate,
                        "identification_status": "REQUIRES_CONFIRMATION",
                        "reason": "no_exact_match",
                    }
                )

    unique = {
        (item.get("id") or dn.normalize_brand(item.get("brand_name"))): item
        for item in identified
    }

    return {
        "status": "completed",
        "ai_model": structured.get("model", "MedGemma-2-E4B"),
        "medicines": list(unique.values()),
        "unconfirmed_candidates": unconfirmed,
        "requires_human_confirmation": True,
    }


def explain_composition(composition_text: str) -> dict[str, Any]:
    """Parse composition without making clinical claims."""
    parsed = parse_composition(composition_text)
    parsed["explanation_available"] = bool(parsed.get("composition"))
    return parsed
