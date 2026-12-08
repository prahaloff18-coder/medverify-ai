"""End-to-end workflow test: identify, compare, screen, persist, report."""

from __future__ import annotations

import json

from database import repository
from modules.comparison import compare_medicines
from modules.medicine_intelligence import get_medicine_details
from modules.report_generator import generate_reports
from modules.safety_engine import assess_safety


def test_full_verification_workflow(sample_evidence) -> None:
    prescribed = get_medicine_details("Advent 625")
    alternative = get_medicine_details("Augmentin 625 Duo")
    assert prescribed["status"] == "found"
    assert alternative["status"] == "found"

    comparison = compare_medicines(prescribed, alternative)
    assert comparison["status"] == "compared"
    assert comparison["checks"]["ingredients"] is True

    patient = {
        "age": 34,
        "allergies": ["Penicillin"],
        "current_medications": ["Warfarin"],
        "medical_conditions": ["Kidney disease"],
    }
    safety = assess_safety(
        comparison, patient, prescribed, alternative, evidence=sample_evidence
    )
    assert safety["screening_classification"] in {"REVIEW_REQUIRED", "POTENTIAL_CONCERN"}
    assert safety["requires_professional_review"] is True

    result = {
        "workflow": "manual",
        "prescribed": prescribed,
        "alternative": alternative,
        "comparison": comparison,
        "safety": safety,
    }
    stored = {key: value for key, value in result.items() if key != "patient_data"}
    evidence_before = repository.dashboard_stats()["evidence_records"]
    saved = repository.save_verification_session(stored, workflow="unit-test")
    assert saved["session_uuid"]
    assert repository.dashboard_stats()["evidence_records"] > evidence_before

    try:
        loaded = repository.get_session_result(saved["session_uuid"])
        assert loaded is not None
        assert loaded["comparison"]["checks"]["ingredients"] is True
        assert "patient_data" not in loaded

        sessions = repository.list_sessions(limit=50)
        assert any(item["session_uuid"] == saved["session_uuid"] for item in sessions)

        reports = generate_reports(loaded, saved["session_uuid"])
        payload = json.loads(reports["json"])
        assert payload["session_id"] == saved["session_uuid"]
        assert reports["pdf"].startswith(b"%PDF")
        assert reports["csv"].startswith(b"\xef\xbb\xbf")
    finally:
        assert repository.delete_session(saved["session_uuid"]) is True
        assert repository.get_session_result(saved["session_uuid"]) is None
