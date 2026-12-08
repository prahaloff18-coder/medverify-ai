"""Safety screening presentation."""

from __future__ import annotations

import html
from typing import Any

import streamlit as st

from ui.theme import badge, safety_notice, status_panel


_CLASSIFICATION_KIND = {
    "REVIEW_REQUIRED": "danger",
    "POTENTIAL_CONCERN": "warn",
    "INSUFFICIENT_EVIDENCE": "info",
    "NO_SCREENING_DISCREPANCY_IDENTIFIED": "ok",
}


def _sentence(value: Any) -> str:
    """Return a compact sentence-cased label from a constant-style value."""
    text = str(value or "").replace("_", " ").strip()
    if not text:
        return ""
    if text.isupper():
        text = text.lower()
    return text[0].upper() + text[1:]


def _finding_card(finding: dict[str, Any]) -> None:
    severity = str(finding.get("severity") or "REVIEW")
    kind = "mismatch" if severity == "HIGH" else "review"
    source = finding.get("source") or finding.get("source_name") or "Not available"
    snippet = finding.get("evidence_snippet")

    with st.container(border=True):
        st.markdown(
            f"{badge(severity, kind)} "
            f"<strong>{html.escape(_sentence(finding.get('type', 'Finding')))}</strong>",
            unsafe_allow_html=True,
        )
        st.markdown(html.escape(str(finding.get("message", ""))))
        st.caption(f"Source: {source}")
        if snippet:
            st.markdown(
                f'<div class="mv-source">Label excerpt: '
                f"{html.escape(str(snippet)[:400])}</div>",
                unsafe_allow_html=True,
            )


def _get_gemini_label_coverage(ingredients: list[str], patient_data: dict[str, Any] | None = None) -> dict[str, Any]:
    """Use Gemini to analyze label coverage for the given ingredients."""
    try:
        from config import settings
        if not settings.gemini_api_key:
            return {"percent": 0, "details": "Gemini API key not configured", "sources": []}
        
        import google.generativeai as genai
        genai.configure(api_key=settings.gemini_api_key)
        model = genai.GenerativeModel(settings.gemini_model)
        
        ingredients_str = ", ".join(ingredients) if ingredients else "None specified"
        patient_context = ""
        if patient_data:
            if patient_data.get("allergies"):
                patient_context += f"Allergies: {', '.join(patient_data['allergies'])}. "
            if patient_data.get("current_medications"):
                patient_context += f"Current medications: {', '.join(patient_data['current_medications'])}. "
            if patient_data.get("medical_conditions"):
                patient_context += f"Medical conditions: {', '.join(patient_data['medical_conditions'])}. "
        
        prompt = f"""You are a medical safety screening assistant. Analyze the label coverage for these ingredients: {ingredients_str}.
Patient context: {patient_context if patient_context else 'Not provided'}

Provide a JSON response with:
1. "percent" - estimated label coverage percentage (0-100)
2. "details" - brief explanation of what information is available/missing
3. "sources" - list of evidence sources you would recommend checking (e.g., "openFDA", "DailyMed", "PubChem", "RxNorm")

Be concise. This is for a safety screening tool, not clinical advice."""
        
        response = model.generate_content(prompt)
        import json
        try:
            result = json.loads(response.text.strip().replace("```json", "").replace("```", ""))
            return {
                "percent": min(100, max(0, int(result.get("percent", 0)))),
                "details": result.get("details", "Gemini analysis"),
                "sources": result.get("sources", [])
            }
        except json.JSONDecodeError:
            return {"percent": 50, "details": "Gemini analysis completed (parse error)", "sources": ["Gemini AI"]}
    except Exception as e:
        return {"percent": 0, "details": f"Gemini unavailable: {str(e)}", "sources": []}


def render_safety(safety: dict[str, Any]) -> None:
    st.subheader("Safety screening", icon=":material/health_and_safety:")
    if not safety or safety.get("status") == "error":
        st.warning(safety.get("message", "Safety screening was not completed."))
        return

    classification = safety.get("screening_classification") or safety.get("classification")
    status_kind = _CLASSIFICATION_KIND.get(str(classification), "neutral")
    panel_title = "Screening classification"
    if classification:
        panel_title = f"Screening classification · {_sentence(classification)}"
    st.markdown(
        status_panel(
            panel_title,
            str(safety.get("classification") or ""),
            status_kind,
        ),
        unsafe_allow_html=True,
    )

    # Get ingredients for Gemini analysis
    prescribed = safety.get("prescribed_medicine") or {}
    alternative = safety.get("alternative_medicine") or {}
    ingredients = []
    for med in [prescribed, alternative]:
        if isinstance(med, dict):
            ingredients.extend(med.get("ingredients", []))
        elif isinstance(med, str):
            pass
    
    # Get patient data for context
    patient_data = safety.get("patient_data") or {}
    
    # Use Gemini for label coverage
    gemini_coverage = _get_gemini_label_coverage(ingredients, patient_data)

    with st.container(border=True):
        col1, col2, col3 = st.columns(3)
        col1.metric("Attribute coverage", f"{safety.get('safety_evidence_coverage', 0)}%")
        col2.metric("Label coverage (AI)", f"{gemini_coverage['percent']}%")
        st.caption(gemini_coverage['details'])
        risk_score = safety.get("risk_confidence_score")
        risk_level = safety.get("risk_confidence_level")
        if risk_score is not None:
            col3.metric("Risk confidence", f"{risk_score}%", help=f"Level: {risk_level}")
            st.caption(safety.get("risk_confidence_explanation", ""))
        else:
            col3.metric("Safety probability", "Not established")

    findings = safety.get("findings") or []
    st.markdown("#### :material/fact_check: Screening findings")
    if findings:
        for finding in findings:
            _finding_card(finding)
    else:
        st.info(
            "No screening finding was identified from the supplied data. "
            "This does not establish that the medicine is safe."
        )

    # Show boxed warnings and adverse reactions (keep these)
    boxed = safety.get("boxed_warnings") or []
    if boxed:
        with st.expander(
            f"Boxed warnings from retrieved labels ({len(boxed)})",
            expanded=False,
            icon=":material/warning:",
        ):
            for item in boxed:
                st.markdown(
                    f"**{html.escape(str(item.get('ingredient') or 'Ingredient'))}**"
                )
                st.markdown(html.escape(str(item.get("warning") or "")))
                st.caption(f"Source: {item.get('source') or 'Not available'}")

    adverse = safety.get("adverse_reactions") or []
    if adverse:
        with st.expander(
            f"Adverse reactions from retrieved labels ({len(adverse)})",
            expanded=False,
            icon=":material/health_and_safety:",
        ):
            for item in adverse:
                st.markdown(
                    f"**{html.escape(str(item.get('ingredient') or 'Ingredient'))}**"
                )
                st.markdown(html.escape(str(item.get("reaction") or "")))
                st.caption(f"Source: {item.get('source') or 'Not available'}")

    # AI-suggested sources
    if gemini_coverage.get("sources"):
        st.markdown("#### :material/psychology: AI-suggested evidence sources")
        for src in gemini_coverage["sources"]:
            st.markdown(f"- {badge(src, 'info')} {src}")