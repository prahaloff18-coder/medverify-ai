"""Catalogue search and persistence helpers.

Search follows the documented priority order and never silently promotes a
fuzzy candidate to an exact identity.
"""

from __future__ import annotations

import json
import re
import uuid
from datetime import datetime, timezone
from typing import Any

from rapidfuzz import fuzz, process
from sqlalchemy import func, or_, select

from database import models
from database.db import session_scope
from modules import drug_normalizer as dn
from modules.medicine_parser import parse_composition

_EXACT = "exact_brand"
_NORMALIZED = "normalized_brand"
_BRAND_STRENGTH = "brand_strength"
_MANUFACTURER = "manufacturer_assisted"
_FUZZY = "fuzzy_brand"
_INGREDIENT = "active_ingredient"


def _iso(value: Any) -> str | None:
    if value is None:
        return None
    if isinstance(value, datetime):
        return value.isoformat()
    return str(value)


def _composition_payload(medicine: models.Medicine) -> list[dict[str, Any]]:
    payload = []
    for item in sorted(medicine.compositions, key=lambda row: row.position):
        payload.append(
            {
                "ingredient": item.ingredient_name,
                "base_ingredient": item.ingredient.name if item.ingredient else item.ingredient_name,
                "canonical_ingredient": item.canonical_name,
                "salt_form": item.salt_form,
                "strength": {
                    "value": item.strength_value,
                    "unit": item.strength_unit,
                    "dimension": item.dimension,
                    "normalized_value": item.normalized_value,
                    "normalized_unit": item.normalized_unit,
                    "denominator_value": item.denominator_value,
                    "denominator_unit": item.denominator_unit,
                },
            }
        )
    return payload


def serialize_medicine(medicine: models.Medicine) -> dict[str, Any]:
    composition = _composition_payload(medicine)
    composition_text = "; ".join(
        f"{item['ingredient']} {dn.strength_display(item.get('strength'))}".strip()
        for item in composition
    )
    source_name = medicine.source.name if medicine.source else "Local imported dataset"
    source_type = (
        medicine.source.source_type if medicine.source else "unverified_third_party_dataset"
    )
    return {
        "id": medicine.id,
        "product_id": medicine.id,
        "brand": medicine.brand_name,
        "brand_name": medicine.brand_name,
        "generic_name": medicine.generic_name,
        "composition_text": composition_text,
        "active_ingredients": [item["ingredient"] for item in composition],
        "ingredients": [item["ingredient"] for item in composition],
        "strengths": [dn.strength_display(item.get("strength")) for item in composition],
        "composition": composition,
        "dosage_form": medicine.dosage_form.name if medicine.dosage_form else None,
        "route": medicine.route,
        "release_type": medicine.release_type or "",
        "manufacturer": medicine.manufacturer.name if medicine.manufacturer else None,
        "source": source_name,
        "source_url": medicine.source_url
        or (medicine.source.url if medicine.source else None),
        "source_type": source_type,
        "retrieved_at": _iso(medicine.created_at),
        "verified": bool(medicine.verified),
        "verification_status": medicine.verification_status,
        "aliases": [alias.alias for alias in medicine.aliases],
    }


def _query_brand_key(query: str) -> str:
    """Normalize a user query, dropping trailing dosage-form words."""
    text = dn.clean_text(query).lower()
    text = text.replace("(", " ").replace(")", " ")
    text = re.sub(
        r"\b(tablet|tablets|tab|capsule|capsules|cap|syrup|suspension|injection|"
        r"gel|cream|ointment|drops|mg|mcg|ml|iu)\b\s*$",
        "",
        text,
        flags=re.IGNORECASE,
    )
    return dn.normalize_brand(text)


def search_candidates(query: str, limit: int = 10) -> list[dict[str, Any]]:
    """Return ranked candidates with their match type and score."""
    if not query or not str(query).strip():
        return []

    raw = str(query).strip()
    brand_key = _query_brand_key(raw)
    normalized = dn.normalize_brand(raw)

    results: list[dict[str, Any]] = []
    seen_ids: set[int] = set()

    with session_scope() as session:
        def add(medicines: list[models.Medicine], match_type: str, score: float) -> None:
            for medicine in medicines:
                if medicine.id in seen_ids:
                    continue
                seen_ids.add(medicine.id)
                payload = serialize_medicine(medicine)
                payload["match_type"] = match_type
                payload["match_score"] = round(float(score), 1)
                payload["identification_status"] = _identification_for(match_type)
                results.append(payload)

        # 1. Exact brand (case-insensitive)
        exact = session.scalars(
            select(models.Medicine).where(func.lower(models.Medicine.brand_name) == raw.lower())
        ).all()
        add(list(exact), _EXACT, 100.0)

        # 2. Normalized brand
        if normalized:
            normalized_matches = session.scalars(
                select(models.Medicine).where(models.Medicine.normalized_brand == normalized)
            ).all()
            add(list(normalized_matches), _NORMALIZED, 99.0)

        # 3. Brand + strength (base brand key without trailing strength)
        if brand_key:
            base_matches = session.scalars(
                select(models.Medicine).where(models.Medicine.normalized_brand == brand_key)
            ).all()
            add(list(base_matches), _BRAND_STRENGTH, 95.0)

        # 4. Manufacturer-assisted matching.  Support "Brand (Manufacturer)".
        if "(" in raw and ")" in raw:
            base, manufacturer = raw.split("(", 1)
            manufacturer = manufacturer.split(")", 1)[0].strip()
            base_key = _query_brand_key(base)
            manufacturer_key = dn.normalize_text(manufacturer)
            if base_key and manufacturer_key:
                assisted = session.scalars(
                    select(models.Medicine)
                    .join(models.Manufacturer, isouter=True)
                    .where(
                        models.Medicine.normalized_brand == base_key,
                        models.Manufacturer.normalized_name == manufacturer_key,
                    )
                ).all()
                add(list(assisted), _MANUFACTURER, 94.0)

        # 5. Fuzzy candidates (never auto-selected)
        all_medicines = session.scalars(select(models.Medicine)).all()
        brand_map = {medicine.id: medicine for medicine in all_medicines}
        choices = {medicine.id: medicine.brand_name for medicine in all_medicines}
        if choices and normalized:
            matches = process.extract(
                raw,
                choices,
                scorer=fuzz.WRatio,
                limit=max(limit, 5),
            )
            for _brand, score, medicine_id in matches:
                if score < 70:
                    continue
                medicine = brand_map.get(medicine_id)
                if medicine is None:
                    continue
                if medicine.id in seen_ids:
                    continue
                seen_ids.add(medicine.id)
                payload = serialize_medicine(medicine)
                payload["match_type"] = _FUZZY
                payload["match_score"] = round(float(score), 1)
                payload["identification_status"] = "PROBABLE_CANDIDATE"
                results.append(payload)

        # 6. Active ingredient search
        ingredient_key = dn.canonical_ingredient(raw)
        if ingredient_key:
            ingredient_rows = session.scalars(
                select(models.MedicineComposition)
                .where(
                    or_(
                        models.MedicineComposition.canonical_name == ingredient_key,
                        models.MedicineComposition.canonical_name.contains(ingredient_key),
                    )
                )
                .limit(limit * 3)
            ).all()
            ingredient_medicines = []
            ingredient_ids: set[int] = set()
            for row in ingredient_rows:
                if row.medicine_id in ingredient_ids:
                    continue
                ingredient_ids.add(row.medicine_id)
                medicine = session.get(models.Medicine, row.medicine_id)
                if medicine:
                    ingredient_medicines.append(medicine)
            add(ingredient_medicines, _INGREDIENT, 80.0)

    # Preserve discovery order but cap results.
    return results[: max(limit, 1) * 2]


def _identification_for(match_type: str) -> str:
    return {
        _EXACT: "EXACT_IDENTIFICATION",
        _NORMALIZED: "EXACT_IDENTIFICATION",
        _BRAND_STRENGTH: "PROBABLE_CANDIDATE",
        _MANUFACTURER: "PROBABLE_CANDIDATE",
        _FUZZY: "PROBABLE_CANDIDATE",
        _INGREDIENT: "INGREDIENT_ONLY_MATCH",
    }.get(match_type, "UNIDENTIFIED")


def find_exact_matches(query: str) -> list[dict[str, Any]]:
    """Return only exact or normalized-brand matches (no fuzzy results)."""
    return [
        item
        for item in search_candidates(query, limit=20)
        if item.get("match_type") in {_EXACT, _NORMALIZED}
    ]


def get_medicine_by_id(medicine_id: int) -> dict[str, Any] | None:
    with session_scope() as session:
        medicine = session.get(models.Medicine, medicine_id)
        return serialize_medicine(medicine) if medicine else None


def count_medicines() -> int:
    with session_scope() as session:
        return int(session.scalar(select(func.count(models.Medicine.id))) or 0)


def count_ingredients() -> int:
    with session_scope() as session:
        return int(session.scalar(select(func.count(models.ActiveIngredient.id))) or 0)


def list_brands(limit: int = 5000) -> list[str]:
    with session_scope() as session:
        rows = session.scalars(
            select(models.Medicine.brand_name).order_by(models.Medicine.brand_name).limit(limit)
        ).all()
        return list(rows)


# ---------------------------------------------------------------------------
# Evidence persistence
# ---------------------------------------------------------------------------

def save_evidence(records: list[dict[str, Any]]) -> int:
    saved = 0
    with session_scope() as session:
        for record in records:
            session.add(
                models.EvidenceRecord(
                    medicine_id=record.get("medicine_id"),
                    ingredient=record.get("ingredient"),
                    evidence_type=record.get("evidence_type", "label"),
                    source_name=record.get("source_name", "Unknown"),
                    source_url=record.get("source_url"),
                    publication_date=record.get("publication_date"),
                    extracted_text=record.get("extracted_text"),
                    status=record.get("status", "retrieved"),
                    payload=record.get("payload"),
                )
            )
            saved += 1
    return saved


# ---------------------------------------------------------------------------
# Verification sessions
# ---------------------------------------------------------------------------

def _json_safe(value: Any) -> Any:
    return json.loads(json.dumps(value, default=str))


def save_patient(patient_data: dict[str, Any]) -> int:
    with session_scope() as session:
        patient = models.Patient(
            age=patient_data.get("age"),
            allergies=patient_data.get("allergies"),
            current_medications=patient_data.get("current_medications"),
            medical_conditions=patient_data.get("medical_conditions"),
            pregnancy_status=patient_data.get("pregnancy_status"),
            breastfeeding=patient_data.get("breastfeeding"),
        )
        session.add(patient)
        session.flush()
        return patient.id


def _evidence_rows(
    result: dict[str, Any], alternative_medicine_id: int | None
) -> list[models.EvidenceRecord]:
    """Build evidence rows from a completed screening result."""
    rows: list[models.EvidenceRecord] = []
    safety = result.get("safety") or {}
    for item in safety.get("fda_evidence", []) or []:
        if not isinstance(item, dict):
            continue
        for label in item.get("labels", []) or []:
            if not isinstance(label, dict):
                continue
            extracted = "\n".join(
                str(value)
                for field in ("warnings", "contraindications", "drug_interactions")
                for value in (label.get(field) or [])
            ).strip()
            rows.append(
                models.EvidenceRecord(
                    medicine_id=alternative_medicine_id,
                    ingredient=item.get("ingredient"),
                    evidence_type="regulatory_label",
                    source_name=label.get("source_name", "Unknown"),
                    source_url=label.get("source_url"),
                    publication_date=label.get("effective_time"),
                    extracted_text=extracted[:4000] or None,
                    status=item.get("status", "retrieved"),
                    payload=_json_safe(label),
                )
            )
    return rows


def save_verification_session(
    result: dict[str, Any],
    workflow: str = "manual",
    patient_id: int | None = None,
) -> dict[str, Any]:
    session_uuid = str(uuid.uuid4())
    prescribed = result.get("prescribed") or {}
    alternative = result.get("alternative") or {}
    safety = result.get("safety") or {}
    alternative_id = alternative.get("id")

    with session_scope() as session:
        row = models.VerificationSession(
            session_uuid=session_uuid,
            patient_id=patient_id,
            workflow=workflow,
            prescribed_medicine_id=prescribed.get("id"),
            alternative_medicine_id=alternative_id,
            prescribed_text=prescribed.get("brand_name") or prescribed.get("brand"),
            alternative_text=alternative.get("brand_name") or alternative.get("brand"),
            screening_classification=safety.get("screening_classification")
            or safety.get("classification"),
            status="completed",
        )
        session.add(row)
        session.flush()
        session.add(
            models.VerificationResult(
                session_id=row.id,
                result=_json_safe(result),
            )
        )
        for record in _evidence_rows(result, alternative_id):
            session.add(record)
        session.add(
            models.AuditLog(
                action="verification_session_saved",
                actor="local_user",
                details={
                    "session_uuid": session_uuid,
                    "workflow": workflow,
                    "classification": safety.get("screening_classification")
                    or safety.get("classification"),
                },
            )
        )
        return {"id": row.id, "session_uuid": session_uuid}


def list_sessions(limit: int = 25) -> list[dict[str, Any]]:
    with session_scope() as session:
        rows = session.scalars(
            select(models.VerificationSession)
            .order_by(models.VerificationSession.created_at.desc())
            .limit(limit)
        ).all()
        return [
            {
                "id": row.id,
                "session_uuid": row.session_uuid,
                "workflow": row.workflow,
                "prescribed": row.prescribed_text,
                "alternative": row.alternative_text,
                "classification": row.screening_classification,
                "status": row.status,
                "created_at": _iso(row.created_at),
            }
            for row in rows
        ]


def get_session_result(session_uuid: str) -> dict[str, Any] | None:
    with session_scope() as session:
        row = session.scalar(
            select(models.VerificationSession).where(
                models.VerificationSession.session_uuid == session_uuid
            )
        )
        if row is None:
            return None
        result = session.scalar(
            select(models.VerificationResult)
            .where(models.VerificationResult.session_id == row.id)
            .order_by(models.VerificationResult.id.desc())
        )
        return result.result if result else None


def delete_session(session_uuid: str) -> bool:
    with session_scope() as session:
        row = session.scalar(
            select(models.VerificationSession).where(
                models.VerificationSession.session_uuid == session_uuid
            )
        )
        if row is None:
            return False
        session.delete(row)
        return True


def dashboard_stats() -> dict[str, Any]:
    with session_scope() as session:
        return {
            "medicines": int(session.scalar(select(func.count(models.Medicine.id))) or 0),
            "ingredients": int(
                session.scalar(select(func.count(models.ActiveIngredient.id))) or 0
            ),
            "sessions": int(
                session.scalar(select(func.count(models.VerificationSession.id))) or 0
            ),
            "evidence_records": int(
                session.scalar(select(func.count(models.EvidenceRecord.id))) or 0
            ),
        }


def save_audit(action: str, actor: str | None = None, details: dict[str, Any] | None = None) -> None:
    """Audit actions without storing patient-identifying content."""
    with session_scope() as session:
        session.add(
            models.AuditLog(
                action=action,
                actor=actor,
                details=_json_safe(details or {}),
            )
        )
