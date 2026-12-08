"""Centralized MedGemma / LiteRT-LM integration.

The model is optional.  Every public function degrades gracefully and never
fabricates medical facts.  Model output is treated as a preliminary extraction
or explanation only; catalogue matching and user confirmation remain mandatory.
"""

from __future__ import annotations

import json
import logging
import re
import threading
from concurrent.futures import ThreadPoolExecutor, TimeoutError as FutureTimeout
from datetime import datetime, timezone
from typing import Any

from config import settings

logger = logging.getLogger(__name__)

try:  # LiteRT-LM may not be installed on every deployment.
    import litert_lm  # type: ignore
except Exception:  # pragma: no cover - import guard
    litert_lm = None

_ENGINE_LOCK = threading.Lock()
_ENGINE: Any = None
_ENGINE_ERROR: str | None = None

MODEL_NAME = "MedGemma-2-E4B"

EXTRACTION_SCHEMA: dict[str, Any] = {
    "type": "object",
    "required": ["medicines"],
    "properties": {
        "document_type": {"type": "string"},
        "medicines": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "brand_name": {"type": "string"},
                    "medicine_name": {"type": "string"},
                    "composition_text": {"type": "string"},
                    "strength": {"type": "string"},
                    "dosage_form": {"type": "string"},
                    "route": {"type": "string"},
                    "frequency": {"type": "string"},
                    "duration": {"type": "string"},
                    "instructions": {"type": "string"},
                    "confidence": {"type": "string"},
                    "uncertain_fields": {"type": "array"},
                    "visible_text": {"type": "string"},
                },
            },
        },
        "other_visible_information": {"type": "array"},
        "requires_human_confirmation": {"type": "boolean"},
        "warnings": {"type": "array"},
    },
}

EXPLANATION_SCHEMA: dict[str, Any] = {
    "type": "object",
    "required": ["explanation"],
    "properties": {
        "explanation": {"type": "string"},
        "limitations": {"type": "string"},
    },
}


def _model_path_string() -> str:
    return str(settings.medgemma_model_path)


def is_available() -> bool:
    if not settings.ai_enabled:
        return False
    if litert_lm is None:
        return False
    return settings.medgemma_model_path.exists()


def get_model_info() -> dict[str, Any]:
    return {
        "name": MODEL_NAME,
        "provider": "LiteRT-LM",
        "path": _model_path_string(),
        "available": is_available(),
        "enabled": settings.ai_enabled,
        "loaded": _ENGINE is not None,
        "error": _ENGINE_ERROR,
        "version": "medgemma-2-e4b-it",
    }


def _load_engine() -> Any:
    global _ENGINE, _ENGINE_ERROR
    if not settings.ai_enabled:
        raise RuntimeError("MedGemma is disabled by configuration.")
    if litert_lm is None:
        raise RuntimeError("litert_lm is not installed.")
    if not settings.medgemma_model_path.exists():
        raise FileNotFoundError(
            f"MedGemma model not found at {settings.medgemma_model_path}"
        )
    with _ENGINE_LOCK:
        if _ENGINE is None:
            logger.info("Loading MedGemma model (local inference).")
            try:
                _ENGINE = litert_lm.Engine(_model_path_string())
                _ENGINE_ERROR = None
            except Exception as error:  # pragma: no cover - model dependency
                _ENGINE_ERROR = str(error)
                raise
    return _ENGINE


def extract_json(response_text: str) -> dict[str, Any]:
    text = str(response_text or "").strip()
    text = re.sub(r"^```(?:json)?\s*", "", text)
    text = re.sub(r"\s*```$", "", text)
    # Try the whole response first.
    try:
        payload = json.loads(text)
        if isinstance(payload, dict):
            return payload
    except json.JSONDecodeError:
        pass
    # Fall back to the first balanced JSON object.
    start = text.find("{")
    if start >= 0:
        depth = 0
        for index in range(start, len(text)):
            char = text[index]
            if char == "{":
                depth += 1
            elif char == "}":
                depth -= 1
                if depth == 0:
                    payload = json.loads(text[start : index + 1])
                    if isinstance(payload, dict):
                        return payload
                    break
    raise ValueError("No valid JSON object found in model response.")


def validate_payload(payload: Any, schema: dict[str, Any]) -> tuple[bool, str | None]:
    if not isinstance(payload, dict):
        return False, "Response is not a JSON object."
    for key in schema.get("required", []):
        if key not in payload:
            return False, f"Missing required field: {key}"
    properties = schema.get("properties", {})
    for key, value in payload.items():
        spec = properties.get(key)
        if not spec:
            continue
        expected = spec.get("type")
        if expected == "array" and not isinstance(value, list):
            return False, f"Field {key} must be an array."
        if expected == "object" and not isinstance(value, dict):
            return False, f"Field {key} must be an object."
        if expected == "string" and not isinstance(value, str):
            return False, f"Field {key} must be a string."
        if expected == "boolean" and not isinstance(value, bool):
            return False, f"Field {key} must be a boolean."
    medicines = payload.get("medicines")
    if medicines is not None:
        if not isinstance(medicines, list):
            return False, "medicines must be an array."
        for index, medicine in enumerate(medicines):
            if not isinstance(medicine, dict):
                return False, f"medicines[{index}] must be an object."
    return True, None


def _run_prompt(prompt: str, timeout: int | None = None) -> str:
    engine = _load_engine()
    timeout = timeout or settings.ai_timeout_seconds

    def _infer() -> str:
        with engine.create_conversation() as conversation:
            response = conversation.send_message(prompt)
        return response["content"][0]["text"]

    with ThreadPoolExecutor(max_workers=1) as pool:
        future = pool.submit(_infer)
        try:
            return future.result(timeout=timeout)
        except FutureTimeout as error:
            raise TimeoutError(f"MedGemma inference exceeded {timeout}s.") from error


def generate_json(
    prompt: str,
    schema: dict[str, Any],
    timeout: int | None = None,
) -> dict[str, Any]:
    """Run a prompt and validate a JSON response.  Never logs the prompt."""
    try:
        response_text = _run_prompt(prompt, timeout=timeout)
    except Exception as error:  # model missing, timeout, inference failure
        logger.warning("MedGemma unavailable: %s", type(error).__name__)
        return {
            "status": "model_unavailable",
            "error": str(error),
            "model": MODEL_NAME,
        }

    try:
        payload = extract_json(response_text)
    except (ValueError, json.JSONDecodeError):
        return {
            "status": "invalid_model_response",
            "raw_response": response_text,
            "model": MODEL_NAME,
        }

    valid, message = validate_payload(payload, schema)
    if not valid:
        return {
            "status": "invalid_model_response",
            "validation_error": message,
            "raw_response": response_text,
            "model": MODEL_NAME,
        }

    return {
        "status": "success",
        "data": payload,
        "model": MODEL_NAME,
        "model_version": "medgemma-2-e4b-it",
        "generated_at": datetime.now(timezone.utc).isoformat(),
    }


# ---------------------------------------------------------------------------
# Heuristic fallback extraction (no AI required)
# ---------------------------------------------------------------------------

def _heuristic_extract(text: str) -> list[dict[str, Any]]:
    """Conservative fallback: locate catalogue candidates in OCR text."""
    from database import repository
    from modules.medicine_parser import parse_composition

    medicines: list[dict[str, Any]] = []
    seen: set[str] = set()
    lines = [line.strip() for line in str(text or "").splitlines() if line.strip()]

    # First, try to identify known brands directly from each line.
    for line in lines:
        candidates = repository.search_candidates(line, limit=10)
        exact = [
            item
            for item in candidates
            if item.get("match_type") in {"exact_brand", "normalized_brand", "fuzzy_brand", "fuzzy_normalized"}
        ]
        for candidate in exact[:3]:  # Take top 3 matches
            brand = candidate.get("brand_name") or ""
            key = brand.lower()
            if not brand or key in seen:
                continue
            seen.add(key)
            medicines.append(
                {
                    "brand_name": brand,
                    "medicine_name": brand,
                    "composition_text": candidate.get("composition_text", ""),
                    "strength": "; ".join(candidate.get("strengths", [])),
                    "dosage_form": candidate.get("dosage_form") or "",
                    "route": candidate.get("route") or "",
                    "frequency": "",
                    "duration": "",
                    "instructions": "",
                    "confidence": "medium",
                    "uncertain_fields": ["ocr_derived_candidate_requires_confirmation"],
                    "visible_text": line,
                }
            )

    # If no brand was found, extract explicit "Name strength" lines.
    if not medicines:
        for line in lines:
            parsed = parse_composition(line)
            if parsed["status"] != "parsed":
                continue
            first = parsed["composition"][0]
            name = first.get("ingredient")
            if not name:
                continue
            key = name.lower()
            if key in seen:
                continue
            seen.add(key)
            medicines.append(
                {
                    "brand_name": "",
                    "medicine_name": name,
                    "composition_text": line,
                    "strength": "; ".join(parsed["strengths"]),
                    "dosage_form": "",
                    "route": "",
                    "frequency": "",
                    "duration": "",
                    "instructions": "",
                    "confidence": "low",
                    "uncertain_fields": ["medicine_identity_requires_confirmation"],
                    "visible_text": line,
                }
            )

    return medicines


def _preload_model_async() -> None:
    """Pre-load model in background to reduce first-request latency."""
    import threading
    def _load():
        try:
            _load_engine()
            logger.info("MedGemma model pre-loaded successfully")
        except Exception as e:
            logger.warning("MedGemma pre-load failed: %s", e)
    threading.Thread(target=_load, daemon=True).start()


# ---------------------------------------------------------------------------
# Public extraction API
# ---------------------------------------------------------------------------

def extract_medicines_from_ocr(ocr_text: str) -> dict[str, Any]:
    if not ocr_text or not str(ocr_text).strip():
        return {"status": "empty_input", "medicines": [], "model": MODEL_NAME}

    prompt = f"""
You are extracting medicine information from OCR text for MedVerify AI.

Rules:
- Extract only information explicitly present in the text.
- Do not invent medicine names, ingredients, strengths, manufacturers, routes,
  frequencies, durations or dosage forms.
- Mark unclear fields as uncertain.
- Return valid JSON only.

Schema:
{{
  "document_type": "prescription or medicine_package or unknown",
  "medicines": [
    {{
      "brand_name": "",
      "medicine_name": "",
      "composition_text": "",
      "strength": "",
      "dosage_form": "",
      "route": "",
      "frequency": "",
      "duration": "",
      "instructions": "",
      "confidence": "high/medium/low/uncertain",
      "uncertain_fields": [],
      "visible_text": ""
    }}
  ],
  "other_visible_information": [],
  "requires_human_confirmation": true,
  "warnings": []
}}

OCR TEXT:
{ocr_text}
"""
    result = generate_json(prompt, EXTRACTION_SCHEMA)
    if result.get("status") == "success":
        data = result["data"]
        return {
            "status": "success",
            "medicines": data.get("medicines", []),
            "document_type": data.get("document_type", "unknown"),
            "warnings": data.get("warnings", []),
            "model": MODEL_NAME,
            "model_version": result.get("model_version"),
            "requires_human_confirmation": True,
        }

    # Fallback extraction keeps the workflow usable without a model.
    fallback = _heuristic_extract(ocr_text)
    return {
        "status": "fallback" if fallback else result.get("status", "model_unavailable"),
        "medicines": fallback,
        "model": MODEL_NAME,
        "requires_human_confirmation": True,
        "error": result.get("error") or result.get("validation_error"),
        "note": "AI extraction unavailable; conservative local heuristics used.",
    }


def extract_prescription_info(ocr_text: str) -> dict[str, Any]:
    result = extract_medicines_from_ocr(ocr_text)
    result["document_type"] = result.get("document_type", "prescription")
    result["requires_human_confirmation"] = True
    return result


def suggest_ocr_corrections(ocr_text: str, candidate_brands: list[str] | None = None) -> dict[str, Any]:
    if not ocr_text or not str(ocr_text).strip():
        return {"status": "empty_input", "corrections": [], "model": MODEL_NAME}

    candidates = candidate_brands or []
    prompt = f"""
You are correcting OCR medicine-name errors for MedVerify AI.
Use only the OCR text and the candidate brand list. Do not invent a medicine.
Return JSON: {{"corrections": [{{"ocr_text": "", "suggested_text": "", "reason": "", "confidence": "high/medium/low"}}]}}

CANDIDATES:
{json.dumps(candidates[:50])}

OCR TEXT:
{ocr_text}
"""
    schema = {
        "type": "object",
        "required": ["corrections"],
        "properties": {"corrections": {"type": "array"}},
    }
    result = generate_json(prompt, schema)
    if result.get("status") == "success":
        return {
            "status": "success",
            "corrections": result["data"].get("corrections", []),
            "model": MODEL_NAME,
            "requires_human_confirmation": True,
        }
    return {
        "status": result.get("status", "model_unavailable"),
        "corrections": [],
        "model": MODEL_NAME,
        "requires_human_confirmation": True,
        "error": result.get("error") or result.get("validation_error"),
    }


def explain_comparison(context: dict[str, Any]) -> dict[str, Any]:
    """Explain already-computed results; never decides substitutability."""
    fallback = _fallback_explanation(context)
    prompt = f"""
You are the explanation component of MedVerify AI, a medicine verification
screening tool. Explain the supplied structured comparison and screening
results to a non-technical patient.

Rules:
- Do not diagnose, prescribe, recommend a substitution, or give dosing advice.
- Do not claim a medicine is safe.
- Only use the supplied facts. State when information is missing.
- Explain why professional review is required.
- Return JSON: {{"explanation": "...", "limitations": "..."}}

FACTS:
{json.dumps(context, default=str)[:12000]}
"""
    result = generate_json(prompt, EXPLANATION_SCHEMA)
    if result.get("status") == "success":
        data = result["data"]
        return {
            "status": "success",
            "explanation": data.get("explanation", ""),
            "limitations": data.get("limitations", ""),
            "model": MODEL_NAME,
        }
    return {
        "status": "fallback",
        "explanation": fallback,
        "limitations": (
            "Generated from structured comparison data without an AI model. "
            "This is not medical advice."
        ),
        "model": MODEL_NAME,
    }


def _fallback_explanation(context: dict[str, Any]) -> str:
    comparison = context.get("comparison", {}) or {}
    safety = context.get("safety", {}) or {}
    lines = []
    if comparison.get("result"):
        lines.append(f"Attribute comparison result: {comparison['result']}.")
    differences = comparison.get("differences") or []
    if differences:
        lines.append(
            "Differences were detected in: "
            + ", ".join(item.replace("_", " ") for item in differences)
            + "."
        )
    missing = safety.get("missing_information") or []
    if missing:
        lines.append(
            "Some information was unavailable: "
            + ", ".join(item.replace("_", " ") for item in missing)
            + "."
        )
    classification = safety.get("screening_classification") or safety.get("classification")
    if classification:
        lines.append(f"Screening classification: {classification}.")
    lines.append(
        "Professional review is required. This tool does not authorize a medicine "
        "substitution and cannot establish that a medicine is safe."
    )
    return " ".join(lines)


def explain_terminology(term: str) -> dict[str, Any]:
    if not term or not str(term).strip():
        return {"status": "invalid_input", "explanation": "", "model": MODEL_NAME}
    prompt = f"""
Explain the medical/pharmaceutical term below for a patient in plain language.
Do not give treatment or dosing advice. Keep it concise. Return JSON with keys
"explanation" and "limitations".

TERM: {term}
"""
    result = generate_json(prompt, EXPLANATION_SCHEMA)
    if result.get("status") == "success":
        return {
            "status": "success",
            "explanation": result["data"].get("explanation", ""),
            "limitations": result["data"].get("limitations", ""),
            "model": MODEL_NAME,
        }
    return {
        "status": "unavailable",
        "explanation": (
            "A plain-language explanation is available only when the local AI model "
            "is loaded. Consult a pharmacist for terminology questions."
        ),
        "limitations": "No AI model response was available.",
        "model": MODEL_NAME,
    }


# Pre-load model on import (background thread)
_preload_model_async()
