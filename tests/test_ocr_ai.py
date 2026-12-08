"""Graceful-degradation tests for OCR and the optional AI model."""

from __future__ import annotations

from modules import medgemma_engine, medicine_ocr, prescription_ocr


def test_invalid_upload_extension_is_rejected() -> None:
    result = prescription_ocr.validate_upload("prescription.exe", 100)
    assert result["valid"] is False
    assert "Unsupported" in result["message"]


def test_upload_size_limit_is_enforced() -> None:
    result = prescription_ocr.validate_upload("scan.png", 10_000 * 1024 * 1024)
    assert result["valid"] is False
    assert "limit" in result["message"].lower()


def test_ocr_failure_degrades_without_crashing() -> None:
    result = prescription_ocr.extract_text_from_bytes(b"not really an image", "scan.png")
    assert result["status"] in {"ocr_unavailable", "no_text_detected", "invalid_file"}
    assert result["requires_confirmation"] is True
    assert result["text"] == ""


def test_package_analysis_never_claims_authenticity() -> None:
    result = medicine_ocr.analyze_medicine_bytes(b"not really an image", "package.png")
    assert result["authenticity_not_verified"] is True
    assert "authenticity" in " ".join(result.get("warnings", [])).lower()
    assert result["status"] != "verified"


def test_ai_failure_returns_structured_status() -> None:
    result = medgemma_engine.generate_json("test prompt", {"type": "object"})
    assert result["status"] == "model_unavailable"
    assert result["model"] == "MedGemma-2-E4B"


def test_extraction_falls_back_to_local_catalogue() -> None:
    result = medgemma_engine.extract_medicines_from_ocr("Rx\nAdvent 625\nTake one tablet")
    assert result["status"] in {"fallback", "model_unavailable"}
    assert result["requires_human_confirmation"] is True
    brands = {item.get("brand_name") for item in result["medicines"]}
    assert "Advent 625" in brands


def test_empty_ocr_text_is_handled() -> None:
    result = medgemma_engine.extract_medicines_from_ocr("")
    assert result["status"] == "empty_input"
    assert result["medicines"] == []


def test_comparison_explanation_fallback_hides_no_limitations() -> None:
    result = medgemma_engine.explain_comparison(
        {
            "comparison": {"result": "DISCREPANCY DETECTED", "differences": ["strength"]},
            "safety": {"screening_classification": "REVIEW_REQUIRED"},
        }
    )
    assert result["status"] == "fallback"
    assert "professional review" in result["explanation"].lower()
    assert "not medical advice" in result["limitations"].lower()
