"""Professional report generation in JSON, CSV and PDF.

The PDF writer has no third-party dependency.  It produces a plain, printable
report suitable for sharing with a clinician or pharmacist.
"""

from __future__ import annotations

import csv
import io
import json
from datetime import datetime, timezone
from typing import Any

from config import DATA_PROVENANCE_WARNING, SAFETY_DISCLAIMER, SUBSTITUTION_WARNING, settings


def _json_safe(value: Any) -> Any:
    return json.loads(json.dumps(value, default=str))


def _product_lines(medicine: dict[str, Any]) -> list[str]:
    return [
        f"Brand: {medicine.get('brand_name') or medicine.get('brand') or 'Unknown'}",
        f"Manufacturer: {medicine.get('manufacturer') or 'Unknown'}",
        f"Composition: {medicine.get('composition_text') or 'Unavailable'}",
        f"Dosage form: {medicine.get('dosage_form') or 'Unknown'}",
        f"Route: {medicine.get('route') or 'Unknown'}",
        f"Release: {medicine.get('release_type') or 'Not recorded'}",
        f"Source: {medicine.get('source') or 'Local dataset'}",
        f"Verification status: {medicine.get('verification_status') or 'Unverified'}",
    ]


def build_report_model(result: dict[str, Any], session_id: str | None = None) -> dict[str, Any]:
    comparison = result.get("comparison", {}) or {}
    safety = result.get("safety", {}) or {}
    return {
        "session_id": session_id or result.get("session_id"),
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "application": settings.app_name,
        "version": settings.app_version,
        "prescribed": result.get("prescribed", {}),
        "alternative": result.get("alternative", {}),
        "comparison": comparison,
        "safety": safety,
        "patient": result.get("patient_data", {}),
        "limitations": [
            SAFETY_DISCLAIMER,
            SUBSTITUTION_WARNING,
            DATA_PROVENANCE_WARNING,
        ],
    }


def generate_json_report(result: dict[str, Any], session_id: str | None = None) -> bytes:
    model = build_report_model(result, session_id)
    return json.dumps(_json_safe(model), indent=2, ensure_ascii=False).encode("utf-8")


def generate_csv_report(result: dict[str, Any], session_id: str | None = None) -> bytes:
    model = build_report_model(result, session_id)
    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(["Section", "Field", "Value"])

    writer.writerow(["Report", "Session ID", model.get("session_id") or "Not assigned"])
    writer.writerow(["Report", "Generated at", model["generated_at"]])
    writer.writerow(["Report", "Application", f"{model['application']} {model['version']}"])

    for label, medicine in (
        ("Prescribed", model["prescribed"]),
        ("Alternative", model["alternative"]),
    ):
        for line in _product_lines(medicine):
            key, _, value = line.partition(": ")
            writer.writerow([label, key, value])

    for item in model["comparison"].get("attribute_results", []):
        writer.writerow(
            [
                "Comparison",
                item.get("attribute", "").replace("_", " ").title(),
                f"{item.get('result')} | Prescribed: {item.get('prescribed')} | "
                f"Alternative: {item.get('alternative')} | {item.get('explanation')}",
            ]
        )

    for finding in model["safety"].get("findings", []):
        writer.writerow(
            [
                "Screening",
                finding.get("type", "Finding"),
                f"{finding.get('message', '')} | Source: {finding.get('source') or 'Not available'}",
            ]
        )

    for item in model["safety"].get("product_discrepancies", []):
        writer.writerow(["Discrepancy", item.get("attribute", ""), item.get("message", "")])

    for item in model["safety"].get("missing_information", []):
        writer.writerow(["Missing", item, "Not provided or not verified"])

    writer.writerow(
        [
            "Safety",
            "Screening classification",
            model["safety"].get("screening_classification")
            or model["safety"].get("classification")
            or "Unknown",
        ]
    )
    writer.writerow(["Safety", "Safety probability", "Not established"])
    writer.writerow(["Safety", "Professional review", "Required"])

    for limitation in model["limitations"]:
        writer.writerow(["Limitations", "Notice", limitation])

    return buffer.getvalue().encode("utf-8-sig")


# ---------------------------------------------------------------------------
# Minimal dependency-free PDF writer
# ---------------------------------------------------------------------------

def _pdf_escape(text: str) -> str:
    text = (
        str(text)
        .replace("\\", "\\\\")
        .replace("(", "\\(")
        .replace(")", "\\)")
        .replace("\r", " ")
        .replace("\n", " ")
    )
    return text.encode("ascii", "replace").decode("ascii")


def _wrap(text: str, width: int = 105) -> list[str]:
    text = str(text).replace("\t", " ")
    words = text.split()
    lines: list[str] = []
    current = ""
    for word in words:
        candidate = f"{current} {word}".strip()
        if len(candidate) <= width:
            current = candidate
        else:
            if current:
                lines.append(current)
            current = word
    if current:
        lines.append(current)
    return lines or [""]


def _build_pdf_lines(model: dict[str, Any]) -> list[str]:
    lines: list[str] = []
    lines.append(f"{model['application']} - Medicine Verification Report")
    lines.append(f"Version: {model['version']}    Session: {model['session_id'] or 'Not assigned'}")
    lines.append(f"Generated: {model['generated_at']}")
    lines.append("")
    lines.append("PRESCRIBED PRODUCT")
    lines.extend(_product_lines(model["prescribed"]))
    lines.append("")
    lines.append("ALTERNATIVE PRODUCT")
    lines.extend(_product_lines(model["alternative"]))
    lines.append("")
    lines.append("ATTRIBUTE COMPARISON")
    for item in model["comparison"].get("attribute_results", []):
        lines.append(
            f"{item.get('attribute', '').replace('_', ' ').title()}: {item.get('result')} "
            f"(prescribed: {item.get('prescribed')}; alternative: {item.get('alternative')})"
        )
        if item.get("explanation"):
            lines.append(f"  {item['explanation']}")
    lines.append("")
    lines.append("SCREENING FINDINGS")
    findings = model["safety"].get("findings", [])
    if findings:
        for finding in findings:
            lines.append(f"- {finding.get('message', '')}")
            if finding.get("source"):
                lines.append(f"  Source: {finding['source']}")
    else:
        lines.append("- No screening findings were identified from the retrieved evidence.")
        lines.append("  This does not establish safety.")
    lines.append("")
    lines.append("PRODUCT DISCREPANCIES")
    discrepancies = model["safety"].get("product_discrepancies", [])
    if discrepancies:
        for item in discrepancies:
            lines.append(f"- {item.get('attribute', '').replace('_', ' ').title()}: {item.get('status')}")
            if item.get("message"):
                lines.append(f"  {item['message']}")
    else:
        lines.append("- None recorded in checked attributes.")
    lines.append("")
    lines.append("MISSING INFORMATION")
    missing = model["safety"].get("missing_information", [])
    if missing:
        for item in missing:
            lines.append(f"- {item.replace('_', ' ').title()}")
    else:
        lines.append("- None in configured screening fields.")
    lines.append("")
    lines.append("SCREENING SUMMARY")
    lines.append(
        f"Classification: {model['safety'].get('screening_classification') or model['safety'].get('classification')}"
    )
    lines.append(f"Attribute evidence coverage: {model['safety'].get('safety_evidence_coverage', 0)}%")
    lines.append("Safety probability: Not established")
    lines.append("Professional review: Required")
    lines.append("")
    lines.append("LIMITATIONS AND WARNINGS")
    for limitation in model["limitations"]:
        lines.extend(_wrap(limitation))
        lines.append("")
    return lines


def _simple_pdf(lines: list[str]) -> bytes:
    lines_per_page = 58
    pages = [lines[index : index + lines_per_page] for index in range(0, len(lines), lines_per_page)] or [[""]]
    objects: list[bytes] = []

    def add_object(payload: str | bytes) -> int:
        if isinstance(payload, str):
            payload = payload.encode("latin-1", "replace")
        objects.append(payload)
        return len(objects)

    font_obj = add_object("<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>")
    page_objects: list[int] = []
    content_objects: list[int] = []
    pages_placeholder = add_object("")  # will be replaced

    for page_lines in pages:
        content = ["BT", "/F1 10 Tf", "50 790 Td", "13 TL"]
        for line in page_lines:
            content.append(f"({_pdf_escape(line)}) Tj")
            content.append("T*")
        content.append("ET")
        stream = "\n".join(content)
        content_number = add_object(
            f"<< /Length {len(stream.encode('latin-1', 'replace'))} >>\nstream\n{stream}\nendstream"
        )
        content_objects.append(content_number)
        page_number = add_object(
            f"<< /Type /Page /Parent {pages_placeholder} 0 R /MediaBox [0 0 612 792] "
            f"/Resources << /Font << /F1 {font_obj} 0 R >> >> /Contents {content_number} 0 R >>"
        )
        page_objects.append(page_number)

    pages_payload = (
        f"<< /Type /Pages /Kids [{' '.join(f'{number} 0 R' for number in page_objects)}] "
        f"/Count {len(page_objects)} >>"
    )
    objects[pages_placeholder - 1] = pages_payload.encode("latin-1")

    catalog_number = add_object(f"<< /Type /Catalog /Pages {pages_placeholder} 0 R >>")

    buffer = io.BytesIO()
    buffer.write(b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n")
    offsets = [0]
    for index, payload in enumerate(objects, start=1):
        offsets.append(buffer.tell())
        buffer.write(f"{index} 0 obj\n".encode("ascii"))
        buffer.write(payload)
        buffer.write(b"\nendobj\n")
    xref_start = buffer.tell()
    buffer.write(f"xref\n0 {len(objects) + 1}\n".encode("ascii"))
    buffer.write(b"0000000000 65535 f \n")
    for offset in offsets[1:]:
        buffer.write(f"{offset:010d} 00000 n \n".encode("ascii"))
    buffer.write(
        f"trailer\n<< /Size {len(objects) + 1} /Root {catalog_number} 0 R >>\n"
        f"startxref\n{xref_start}\n%%EOF\n".encode("ascii")
    )
    return buffer.getvalue()


def generate_pdf_report(result: dict[str, Any], session_id: str | None = None) -> bytes:
    model = build_report_model(result, session_id)
    lines = _build_pdf_lines(model)
    try:
        from reportlab.lib.pagesizes import A4  # type: ignore
        from reportlab.pdfgen import canvas  # type: ignore

        buffer = io.BytesIO()
        pdf = canvas.Canvas(buffer, pagesize=A4)
        width, height = A4
        y = height - 50
        for line in lines:
            if y < 50:
                pdf.showPage()
                y = height - 50
            pdf.setFont("Helvetica", 9)
            pdf.drawString(40, y, _pdf_escape(line)[:110])
            y -= 13
        pdf.save()
        return buffer.getvalue()
    except Exception:
        return _simple_pdf(lines)


def generate_reports(result: dict[str, Any], session_id: str | None = None) -> dict[str, bytes]:
    return {
        "json": generate_json_report(result, session_id),
        "csv": generate_csv_report(result, session_id),
        "pdf": generate_pdf_report(result, session_id),
    }


def save_reports(
    result: dict[str, Any],
    session_id: str,
    reports_dir: str | None = None,
) -> dict[str, str]:
    from pathlib import Path

    target = Path(reports_dir) if reports_dir else settings.reports_dir
    target.mkdir(parents=True, exist_ok=True)
    payloads = generate_reports(result, session_id)
    paths: dict[str, str] = {}
    for extension, payload in payloads.items():
        path = target / f"medverify_{session_id}.{extension}"
        path.write_bytes(payload)
        paths[extension] = str(path)
    return paths
