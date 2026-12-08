"""Report generation tests."""

from __future__ import annotations

import json

from modules.comparison import compare_medicines
from modules.medicine_intelligence import get_medicine_details
from modules.report_generator import generate_reports
from modules.safety_engine import assess_safety


def _result() -> dict:
    prescribed = get_medicine_details("Advent 625")
    alternative = get_medicine_details("Augmentin 625 Duo")
    comparison = compare_medicines(prescribed, alternative)
    safety = assess_safety(
        comparison,
        {"age": 30, "allergies": ["Penicillin"], "current_medications": [], "medical_conditions": []},
        prescribed,
        alternative,
        evidence=[],
        allow_network=False,
    )
    return {
        "prescribed": prescribed,
        "alternative": alternative,
        "comparison": comparison,
        "safety": safety,
        "patient_data": {"age": 30},
    }


def test_reports_are_generated_in_three_formats() -> None:
    reports = generate_reports(_result(), "report-test")
    assert reports["pdf"].startswith(b"%PDF")
    assert reports["json"]
    assert reports["csv"]


def test_json_report_is_valid_and_contains_limitations() -> None:
    payload = json.loads(generate_reports(_result(), "json-test")["json"])
    assert payload["session_id"] == "json-test"
    assert payload["comparison"]["status"] == "compared"
    assert payload["limitations"]
    assert payload["safety"]["safety_probability"] is None


def test_csv_report_includes_review_requirement() -> None:
    text = generate_reports(_result(), "csv-test")["csv"].decode("utf-8-sig")
    assert "Professional review" in text
    assert "Not established" in text
    assert "Limitations" in text


def test_pdf_report_handles_missing_information() -> None:
    minimal = {
        "prescribed": {"brand_name": "Unknown product"},
        "alternative": {},
        "comparison": {},
        "safety": {"findings": [], "missing_information": ["release_type"]},
    }
    reports = generate_reports(minimal, "pdf-test")
    assert reports["pdf"].startswith(b"%PDF")
    assert len(reports["pdf"]) > 1000
