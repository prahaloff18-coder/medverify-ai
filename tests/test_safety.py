"""Patient-specific safety screening tests."""

from __future__ import annotations

from modules.comparison import compare_medicines
from modules.medicine_intelligence import get_medicine_details
from modules.safety_engine import assess_safety


def _setup():
    prescribed = get_medicine_details("Advent 625")
    alternative = get_medicine_details("Augmentin 625 Duo")
    comparison = compare_medicines(prescribed, alternative)
    return prescribed, alternative, comparison


def test_exact_allergy_is_high_priority() -> None:
    prescribed, alternative, comparison = _setup()
    patient = {
        "age": 30,
        "allergies": ["Amoxicillin"],
        "current_medications": [],
        "medical_conditions": [],
    }
    result = assess_safety(
        comparison, patient, prescribed, alternative, evidence=[], allow_network=False
    )
    assert result["screening_classification"] == "REVIEW_REQUIRED"
    assert any(
        finding["type"] == "ALLERGY_CONFLICT" and finding["severity"] == "HIGH"
        for finding in result["findings"]
    )


def test_class_related_allergy_is_review_not_confirmed_cross_reactivity() -> None:
    prescribed, alternative, comparison = _setup()
    patient = {
        "age": 30,
        "allergies": ["Penicillin"],
        "current_medications": [],
        "medical_conditions": [],
    }
    result = assess_safety(
        comparison, patient, prescribed, alternative, evidence=[], allow_network=False
    )
    findings = [item for item in result["findings"] if item["type"] == "POTENTIAL_CLASS_ALLERGY_CONCERN"]
    assert findings
    assert findings[0]["severity"] == "REVIEW"
    assert "not a confirmed cross-reactivity prediction" in findings[0]["message"]


def test_interaction_mention_from_label_text(sample_evidence) -> None:
    prescribed, alternative, comparison = _setup()
    patient = {
        "age": 30,
        "allergies": [],
        "current_medications": ["Warfarin"],
        "medical_conditions": [],
    }
    result = assess_safety(
        comparison, patient, prescribed, alternative, evidence=sample_evidence
    )
    interactions = result["interaction_findings"]
    assert interactions
    assert interactions[0]["other_medication"] == "Warfarin"
    assert interactions[0]["source"] == "https://example.org/label/amoxicillin"


def test_contraindication_condition_match(sample_evidence) -> None:
    prescribed, alternative, comparison = _setup()
    patient = {
        "age": 30,
        "allergies": [],
        "current_medications": [],
        "medical_conditions": ["Kidney disease"],
    }
    result = assess_safety(
        comparison, patient, prescribed, alternative, evidence=sample_evidence
    )
    concerns = result["contraindication_findings"]
    assert concerns
    assert concerns[0]["condition"] == "Kidney disease"
    assert "renal impairment" in concerns[0]["evidence_snippet"].lower()


def test_missing_patient_information_is_reported_not_assumed_safe() -> None:
    prescribed, alternative, comparison = _setup()
    result = assess_safety(comparison, {}, prescribed, alternative, evidence=[], allow_network=False)
    assert result["status"] == "insufficient_data"
    assert result["screening_classification"] == "INSUFFICIENT_EVIDENCE"
    assert "allergies" in result["missing_patient_information"]
    assert "current_medications" in result["missing_patient_information"]
    assert result["safety_probability"] is None


def test_absence_of_findings_is_not_a_safety_claim() -> None:
    prescribed, alternative, comparison = _setup()
    patient = {
        "age": 30,
        "allergies": [],
        "current_medications": [],
        "medical_conditions": [],
    }
    result = assess_safety(
        comparison, patient, prescribed, alternative, evidence=[], allow_network=False
    )
    assert result["safety_probability"] is None
    assert result["status"] != "safe"
    assert "not evidence of safety" in result["warning"].lower()


def test_boxed_warning_and_adverse_reactions_are_preserved(sample_evidence) -> None:
    prescribed, alternative, comparison = _setup()
    result = assess_safety(
        comparison,
        {"age": 30, "allergies": [], "current_medications": [], "medical_conditions": []},
        prescribed,
        alternative,
        evidence=sample_evidence,
    )
    assert result["boxed_warnings"]
    assert result["boxed_warnings"][0]["source"] == "https://example.org/label/amoxicillin"
    assert result["adverse_reactions"]


def test_pregnancy_status_is_screened_against_label_text() -> None:
    prescribed, alternative, comparison = _setup()
    evidence = [
        {
            "ingredient": "Amoxicillin",
            "status": "success",
            "labels": [
                {
                    "source_name": "openFDA",
                    "source_url": "https://example.org/pregnancy",
                    "warnings": ["Not recommended during pregnancy unless clearly needed."],
                    "contraindications": [],
                    "drug_interactions": [],
                }
            ],
        }
    ]
    result = assess_safety(
        comparison,
        {
            "age": 29,
            "allergies": [],
            "current_medications": [],
            "medical_conditions": [],
            "pregnancy_status": "Pregnant",
        },
        prescribed,
        alternative,
        evidence=evidence,
    )
    assert any(
        finding.get("condition") == "pregnancy"
        for finding in result["contraindication_findings"]
    )


def test_geriatric_warning_from_label_text() -> None:
    prescribed, alternative, comparison = _setup()
    evidence = [
        {
            "ingredient": "Amoxicillin",
            "status": "success",
            "labels": [
                {
                    "source_name": "openFDA",
                    "source_url": "https://example.org/geriatric",
                    "warnings": ["Geriatric use requires caution and dose adjustment."],
                    "contraindications": [],
                    "drug_interactions": [],
                }
            ],
        }
    ]
    result = assess_safety(
        comparison,
        {"age": 72, "allergies": [], "current_medications": [], "medical_conditions": []},
        prescribed,
        alternative,
        evidence=evidence,
    )
    assert any(item["type"] == "AGE_RELATED_WARNING" for item in result["age_findings"])
