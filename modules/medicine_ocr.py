"""Medicine package image analysis.

Uses local OCR plus MedGemma for structured extraction.  It never claims to
verify authenticity, manufacturing quality or counterfeit status.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from modules import medgemma_engine, prescription_ocr


def validate_image(image_path: str | Path) -> tuple[Path, str]:
    path = Path(image_path)
    validation = prescription_ocr.validate_upload(path.name, path.stat().st_size if path.exists() else None)
    if not validation["valid"]:
        raise ValueError(validation["message"])
    if not path.exists():
        raise FileNotFoundError(f"Image not found: {path}")
    import mimetypes

    mime_type, _ = mimetypes.guess_type(str(path))
    if not mime_type or not mime_type.startswith("image/"):
        raise ValueError("Invalid image format")
    return path, mime_type


def analyze_medicine_image(image_path: str | Path) -> dict[str, Any]:
    path, _mime = validate_image(image_path)
    ocr = prescription_ocr.extract_text_from_path(path)
    if ocr.get("status") not in {"completed"}:
        return {
            "status": ocr.get("status", "ocr_failed"),
            "document_type": "medicine_package",
            "medicines": [],
            "ocr_text": ocr.get("text", ""),
            "ocr_confidence": ocr.get("average_confidence"),
            "requires_human_confirmation": True,
            "authenticity_not_verified": True,
            "message": ocr.get("message"),
            "warnings": [
                "Image analysis cannot verify authenticity, manufacturing quality or counterfeit status."
            ],
        }

    extraction = medgemma_engine.extract_medicines_from_ocr(ocr.get("text", ""))
    return {
        "status": extraction.get("status", "completed"),
        "document_type": "medicine_package",
        "medicines": extraction.get("medicines", []),
        "ocr_text": ocr.get("text", ""),
        "ocr_lines": ocr.get("lines", []),
        "ocr_confidence": ocr.get("average_confidence"),
        "ai_model": extraction.get("model"),
        "ai_status": extraction.get("status"),
        "requires_human_confirmation": True,
        "authenticity_not_verified": True,
        "warnings": [
            "This analysis only structures visible text. It does not verify authenticity, "
            "manufacturing quality or counterfeit status.",
            "Medicine identity must be confirmed against the catalogue.",
        ],
    }


def analyze_medicine_bytes(data: bytes, filename: str) -> dict[str, Any]:
    ocr = prescription_ocr.extract_text_from_bytes(data, filename)
    if ocr.get("status") != "completed":
        return {
            "status": ocr.get("status", "ocr_failed"),
            "document_type": "medicine_package",
            "medicines": [],
            "ocr_text": ocr.get("text", ""),
            "requires_human_confirmation": True,
            "authenticity_not_verified": True,
            "message": ocr.get("message"),
            "warnings": [
                "This analysis only structures visible text. It does not verify "
                "authenticity, manufacturing quality or counterfeit status."
            ],
        }
    extraction = medgemma_engine.extract_medicines_from_ocr(ocr.get("text", ""))
    return {
        "status": extraction.get("status", "completed"),
        "document_type": "medicine_package",
        "medicines": extraction.get("medicines", []),
        "ocr_text": ocr.get("text", ""),
        "ocr_lines": ocr.get("lines", []),
        "ocr_confidence": ocr.get("average_confidence"),
        "ai_model": extraction.get("model"),
        "requires_human_confirmation": True,
        "authenticity_not_verified": True,
        "warnings": ["This analysis does not verify authenticity or counterfeit status."],
    }


def generate_ocr_report(image_path: str | Path) -> dict[str, Any]:
    result = analyze_medicine_image(image_path)
    output = Path("uploads") / "ocr_result.json"
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(result, indent=2, ensure_ascii=False, default=str), encoding="utf-8")
    return result


if __name__ == "__main__":
    path = input("Enter prescription or medicine image path: ").strip().strip('"')
    try:
        report = generate_ocr_report(path)
        print(json.dumps(report, indent=2, default=str))
    except Exception as error:
        print("ERROR:", error)
