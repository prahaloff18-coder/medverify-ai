"""Prescription and package image/PDF OCR.

EasyOCR and PyMuPDF are optional at runtime.  The module validates files,
pre-processes images, preserves per-line confidence, and degrades gracefully
when OCR dependencies or models are unavailable.
"""

from __future__ import annotations

import logging
import os
import threading
from pathlib import Path
from typing import Any

from config import settings

logger = logging.getLogger(__name__)

_OCR_READER = None
_OCR_LOCK = threading.Lock()
_ALLOWED_EXTENSIONS = {".png", ".jpg", ".jpeg", ".webp", ".bmp", ".tif", ".tiff", ".pdf"}


def validate_upload(filename: str | None, size_bytes: int | None = None) -> dict[str, Any]:
    if not filename:
        return {"valid": False, "message": "No file supplied."}
    extension = Path(filename).suffix.lower()
    if extension not in _ALLOWED_EXTENSIONS:
        return {
            "valid": False,
            "message": f"Unsupported file type '{extension}'. Use PNG, JPG, WEBP, TIFF or PDF.",
        }
    max_bytes = max(settings.max_upload_mb, 1) * 1024 * 1024
    if size_bytes is not None and size_bytes > max_bytes:
        return {
            "valid": False,
            "message": f"File exceeds the {settings.max_upload_mb} MB upload limit.",
        }
    return {"valid": True, "extension": extension, "message": "File accepted."}


def _get_reader() -> Any:
    global _OCR_READER
    if not settings.ocr_enabled:
        raise RuntimeError("OCR is disabled by configuration.")
    try:
        import easyocr  # type: ignore
    except Exception as error:  # pragma: no cover - optional dependency
        raise RuntimeError(f"EasyOCR is not available: {error}") from error

    with _OCR_LOCK:
        if _OCR_READER is None:
            logger.info("Loading EasyOCR reader (languages=%s).", settings.ocr_languages)
            _OCR_READER = easyocr.Reader(
                list(settings.ocr_languages or ("en",)),
                gpu=settings.ocr_gpu,
                verbose=False,
            )
    return _OCR_READER


def _preprocess_image(image: Any) -> Any:
    """Return a cleaned image; falls back to the original on any failure."""
    try:
        import cv2  # type: ignore
        import numpy as np  # type: ignore

        array = np.array(image.convert("RGB"))
        gray = cv2.cvtColor(array, cv2.COLOR_RGB2GRAY)
        gray = cv2.fastNlMeansDenoising(gray, None, 10, 7, 21)
        processed = cv2.adaptiveThreshold(
            gray,
            255,
            cv2.ADAPTIVE_THRESH_GAUSSIAN_C,
            cv2.THRESH_BINARY,
            31,
            15,
        )
        return processed
    except Exception:
        return image


def _ocr_image(image: Any) -> tuple[str, list[dict[str, Any]]]:
    reader = _get_reader()
    processed = _preprocess_image(image)
    results = reader.readtext(processed, detail=1, paragraph=False)
    lines: list[dict[str, Any]] = []
    text_parts: list[str] = []
    for item in results:
        if len(item) < 3:
            continue
        _box, text, confidence = item[0], item[1], item[2]
        text = str(text).strip()
        if not text:
            continue
        lines.append({"text": text, "confidence": round(float(confidence), 4)})
        text_parts.append(text)
    return "\n".join(text_parts), lines


def _read_pdf(path: Path) -> tuple[str, list[dict[str, Any]], int, list[str]]:
    errors: list[str] = []
    try:
        import fitz  # type: ignore  # PyMuPDF
    except Exception as error:  # pragma: no cover - optional dependency
        return "", [], 0, [f"PDF support unavailable: {error}"]

    document = fitz.open(str(path))
    page_count = document.page_count
    text_parts: list[str] = []
    lines: list[dict[str, Any]] = []

    for page_index in range(page_count):
        page = document.load_page(page_index)
        text = page.get_text("text").strip()
        if text:
            text_parts.append(text)
            for line in text.splitlines():
                if line.strip():
                    lines.append({"text": line.strip(), "confidence": 1.0, "page": page_index + 1})

    # If the PDF has no embedded text, render pages and OCR them.
    if not text_parts and settings.ocr_enabled:
        try:
            from PIL import Image  # type: ignore
            import io

            for page_index in range(min(page_count, 10)):
                page = document.load_page(page_index)
                pix = page.get_pixmap(matrix=fitz.Matrix(2, 2))
                image = Image.open(io.BytesIO(pix.tobytes("png")))
                text, page_lines = _ocr_image(image)
                if text:
                    text_parts.append(text)
                    for line in page_lines:
                        line["page"] = page_index + 1
                    lines.extend(page_lines)
        except Exception as error:
            errors.append(f"PDF OCR failed: {error}")

    document.close()
    return "\n".join(text_parts), lines, page_count, errors


def extract_text_from_path(path: str | Path) -> dict[str, Any]:
    path = Path(path)
    validation = validate_upload(path.name, path.stat().st_size if path.exists() else None)
    if not validation["valid"]:
        return {"status": "invalid_file", "message": validation["message"], "text": "", "lines": []}
    if not path.exists():
        return {"status": "missing_file", "message": "File does not exist.", "text": "", "lines": []}

    extension = path.suffix.lower()
    errors: list[str] = []
    page_count = 1

    try:
        if extension == ".pdf":
            text, lines, page_count, pdf_errors = _read_pdf(path)
            errors.extend(pdf_errors)
            source = "pdf_embedded_text_or_ocr"
        else:
            from PIL import Image  # type: ignore

            image = Image.open(path)
            text, lines = _ocr_image(image)
            source = "easyocr"
    except Exception as error:
        return {
            "status": "ocr_unavailable",
            "message": str(error),
            "text": "",
            "lines": [],
            "errors": errors,
            "requires_confirmation": True,
        }

    confidences = [line.get("confidence", 0) for line in lines if line.get("confidence") is not None]
    average = round(sum(confidences) / len(confidences), 3) if confidences else None

    if not str(text).strip():
        return {
            "status": "no_text_detected",
            "message": "No readable text was detected. Try a clearer image or correct the text manually.",
            "text": "",
            "lines": lines,
            "average_confidence": average,
            "page_count": page_count,
            "source": source,
            "errors": errors,
            "requires_confirmation": True,
        }

    return {
        "status": "completed",
        "text": text,
        "lines": lines,
        "average_confidence": average,
        "page_count": page_count,
        "source": source,
        "errors": errors,
        "requires_confirmation": True,
        "message": "OCR output requires human correction and medicine confirmation.",
    }


def extract_text_from_bytes(data: bytes, filename: str) -> dict[str, Any]:
    validation = validate_upload(filename, len(data))
    if not validation["valid"]:
        return {"status": "invalid_file", "message": validation["message"], "text": "", "lines": []}

    settings.uploads_dir.mkdir(parents=True, exist_ok=True)
    safe_name = Path(filename).name
    target = settings.uploads_dir / f"upload_{os.getpid()}_{safe_name}"
    target.write_bytes(data)
    try:
        return extract_text_from_path(target)
    finally:
        try:
            target.unlink(missing_ok=True)
        except OSError:
            pass
