"""The three verification workflows: manual, prescription image, package image."""

from __future__ import annotations

import html
from typing import Any

import streamlit as st

from config import settings
from database import repository
from modules import medgemma_engine, prescription_ocr
from modules.comparison import compare_medicines
from modules.medicine_intelligence import get_medicine_details
from modules.report_generator import generate_reports
from modules.safety_engine import assess_safety
from ui.safety_view import render_safety
from ui.theme import badge, safety_notice


def render_product_card(medicine: dict[str, Any], title: str) -> None:
    """Minimal product card display."""
    st.markdown(f"**{title}**")
    if medicine.get("brand_name"):
        st.write(medicine["brand_name"])
    if medicine.get("composition_text"):
        st.caption(medicine["composition_text"])
    if medicine.get("manufacturer"):
        st.caption(f"Manufacturer: {medicine['manufacturer']}")


def _render_minimal_comparison(comparison: dict[str, Any]) -> None:
    """Minimal attribute comparison display."""
    checks = comparison.get("checks", {})
    results = comparison.get("attribute_results", [])
    
    if not checks:
        return
    
    st.subheader("Attribute comparison")
    rows = []
    for attr, status in checks.items():
        if status is None:
            continue
        attr_result = next((r for r in results if r.get("attribute") == attr), {})
        rows.append({
            "Attribute": attr.replace("_", " ").title(),
            "Prescribed": str(attr_result.get("prescribed", "—")),
            "Alternative": str(attr_result.get("alternative", "—")),
            "Result": badge(str(status), "match" if status else "review"),
        })
    
    if rows:
        df = st.dataframe(rows, hide_index=True, width="stretch", column_config={
            "Result": st.column_config.TextColumn(),
        })


# ---------------------------------------------------------------------------
# Medicine selection
# ---------------------------------------------------------------------------

def _perform_search(role: str, query: str) -> None:
    st.session_state.pop(f"{role}_result", None)
    if not query or not str(query).strip():
        st.session_state[f"{role}_search"] = {
            "status": "invalid_input",
            "message": "Enter a medicine name.",
        }
        return
    st.session_state[f"{role}_search"] = get_medicine_details(str(query).strip())


def _candidate_label(candidate: dict[str, Any]) -> str:
    return (
        f"{candidate.get('brand_name')} | {candidate.get('manufacturer') or 'Unknown maker'} | "
        f"{candidate.get('composition_text') or 'Composition unavailable'} | "
        f"{candidate.get('match_type')} ({candidate.get('match_score')})"
    )


def _medicine_picker(role: str, label: str, placeholder: str) -> dict[str, Any] | None:
    pending = st.session_state.pop(f"pending_{role}", None)
    if pending:
        st.session_state[f"{role}_query"] = pending
        st.session_state[f"{role}_search"] = get_medicine_details(pending)
        st.session_state.pop(f"{role}_result", None)

    query = st.text_input(label, key=f"{role}_query", placeholder=placeholder)
    if st.button(
        "Search catalogue",
        key=f"{role}_search_btn",
        icon=":material/search:",
        width="stretch",
    ):
        _perform_search(role, query)

    search = st.session_state.get(f"{role}_search")
    if not search:
        return None

    status = search.get("status")
    if status == "found":
        st.session_state[f"{role}_result"] = search
        render_product_card(search, label)
        return search

    if status == "invalid_input":
        st.warning(search.get("message", "Invalid input."))
        return None

    candidates = search.get("candidates") or []
    if status == "ambiguous":
        st.warning(
            "Multiple catalogue records match this name exactly. Select the correct "
            "product before comparing."
        )
    elif candidates:
        st.warning(
            "No exact brand match. The candidates below are probable matches only; "
            "confirm the correct product before comparing."
        )
    else:
        st.error(
            "No exact or probable match was found in the local catalogue. "
            "Check the spelling or verify the product manually."
        )
        return None

    if candidates:
        index = st.selectbox(
            "Candidate",
            options=list(range(len(candidates))),
            format_func=lambda position: _candidate_label(candidates[position]),
            key=f"{role}_candidate",
        )
        if st.button(
            "Confirm selected product",
            key=f"{role}_confirm_btn",
            icon=":material/check_circle:",
            width="stretch",
        ):
            chosen = candidates[index]
            confirmed = get_medicine_details(
                chosen.get("brand_name") or "", medicine_id=chosen.get("id")
            )
            st.session_state[f"{role}_search"] = confirmed
            st.session_state[f"{role}_result"] = confirmed
            st.rerun()
    return st.session_state.get(f"{role}_result")


# ---------------------------------------------------------------------------
# OCR workflows
# ---------------------------------------------------------------------------

def _assign_to_role(role: str, brand: str) -> None:
    st.session_state[f"pending_{role}"] = brand
    st.rerun()


def _render_extraction(extraction: dict[str, Any] | None) -> None:
    if not extraction:
        return
    status = extraction.get("status")
    model = extraction.get('model', 'Unknown')
    
    # Status badge
    if status == "success":
        st.success(f"AI extraction completed ({model})")
    elif status == "fallback":
        st.warning(f"AI unavailable — used fallback extraction ({model})")
    elif status == "model_unavailable":
        st.warning(f"AI model not loaded — used fallback ({model})")
    elif status == "invalid_model_response":
        st.warning(f"AI response invalid — used fallback ({model})")
    else:
        st.info(f"Extraction status: {status} ({model})")
    
    st.caption("Every extracted name must be confirmed against the catalogue.")
    
    if extraction.get("error"):
        st.caption(f"Note: {extraction['error']}")
    
    medicines = extraction.get("medicines") or []
    if not medicines:
        st.warning(
            "No medicine names could be extracted. Correct the OCR text and re-run "
            "extraction, or search manually."
        )
        return

    for index, item in enumerate(medicines):
        brand = (
            item.get("brand_name")
            or item.get("medicine_name")
            or item.get("name")
            or ""
        ).strip()
        confidence = str(item.get("confidence") or "unknown")
        composition = str(item.get("composition_text") or "Not extracted")
        dosage_form = str(item.get("dosage_form") or "Unknown")
        strength = str(item.get("strength") or "Unknown")
        route = str(item.get("route") or "Unknown")
        display_name = brand or "Unnamed extraction"
        
        conf_kind = "match" if confidence == "high" else "review" if confidence == "medium" else "neutral"
        
        with st.container(border=True):
            col_title, col_conf = st.columns([3, 1])
            with col_title:
                st.markdown(f"**{html.escape(display_name)}**")
            with col_conf:
                st.markdown(badge(confidence.capitalize(), conf_kind), unsafe_allow_html=True)
            
            st.caption(
                f"Composition: {composition} · Form: {dosage_form} · Strength: {strength} · Route: {route}"
            )
            if item.get("uncertain_fields"):
                st.caption(f"Uncertain: {', '.join(item['uncertain_fields'])}")
            if brand:
                col1, col2 = st.columns(2)
                col1.button(
                    "Use as prescribed",
                    key=f"use_prescribed_{index}_{brand}",
                    width="stretch",
                    on_click=_assign_to_role,
                    args=("prescribed", brand),
                )
                col2.button(
                    "Use as alternative",
                    key=f"use_alternative_{index}_{brand}",
                    width="stretch",
                    on_click=_assign_to_role,
                    args=("alternative", brand),
                )


def _ocr_workflow(mode: str, key_prefix: str) -> None:
    label = "prescription" if mode == "prescription" else "medicine package"
    if mode == "prescription":
        st.caption(
            "Upload a prescription photo or PDF. The image is processed locally, then "
            "the extracted text is structured by the local MedGemma model when available."
        )
        file_types = ["png", "jpg", "jpeg", "webp", "bmp", "tif", "tiff", "pdf"]
    else:
        st.caption(
            "Upload a medicine package photo. This only reads visible text; it does not "
            "verify authenticity, manufacturing quality or counterfeit status."
        )
        file_types = ["png", "jpg", "jpeg", "webp", "bmp", "tif", "tiff"]

    uploaded = st.file_uploader(
        f"Upload {label} image",
        type=file_types,
        key=f"{key_prefix}_uploader",
    )
    if uploaded is not None and uploaded.type and uploaded.type.startswith("image/"):
        st.image(uploaded, caption="Uploaded image", width="stretch")

    if uploaded is not None and st.button(
        "Run OCR and extract",
        key=f"{key_prefix}_run_ocr",
        type="primary",
        icon=":material/document_scanner:",
    ):
        data = uploaded.getvalue()
        with st.spinner("Running OCR..."):
            ocr = prescription_ocr.extract_text_from_bytes(data, uploaded.name)
            st.session_state[f"{key_prefix}_ocr"] = ocr
            st.session_state[f"{key_prefix}_extraction"] = None
            if ocr.get("status") == "completed":
                with st.spinner("Extracting medicines with AI (this may take 30-60s on first run)..."):
                    st.session_state[f"{key_prefix}_extraction"] = (
                        medgemma_engine.extract_medicines_from_ocr(ocr.get("text", ""))
                    )

    ocr = st.session_state.get(f"{key_prefix}_ocr")
    if not ocr:
        return

    if ocr.get("status") != "completed":
        st.error(ocr.get("message", "OCR did not produce readable text."))
        if ocr.get("errors"):
            st.caption("; ".join(str(error) for error in ocr["errors"]))
        return

    st.success(
        f"OCR completed (confidence: {ocr.get('average_confidence', 0):.1f}%). "
        "Review and correct the text below, then extract medicines."
    )
    corrected = st.text_area(
        "OCR text (editable)",
        value=ocr.get("text", ""),
        height=180,
        key=f"{key_prefix}_ocr_text",
    )
    if st.button(
        "Extract medicines from corrected text",
        key=f"{key_prefix}_reextract",
        icon=":material/auto_awesome:",
    ):
        with st.spinner("Extracting medicines with AI (this may take 30-60s on first run)..."):
            st.session_state[f"{key_prefix}_extraction"] = (
                medgemma_engine.extract_medicines_from_ocr(corrected)
            )
        st.rerun()

    extraction = st.session_state.get(f"{key_prefix}_extraction")
    if extraction:
        status = extraction.get("status")
        if status == "fallback":
            st.warning("AI model timed out or unavailable. Used conservative fallback extraction.")
        elif status == "model_unavailable":
            st.warning("AI model not available. Used conservative fallback extraction.")
        elif status == "invalid_model_response":
            st.warning("AI returned invalid response. Used conservative fallback extraction.")
        elif status == "success":
            st.success("AI extraction completed successfully.")
        _render_extraction(extraction)


# ---------------------------------------------------------------------------
# Verification run
# ---------------------------------------------------------------------------

def _download_current(result: dict[str, Any], session_uuid: str) -> None:
    reports = generate_reports(result, session_uuid)
    col1, col2, col3 = st.columns(3)
    col1.download_button(
        "Download PDF report",
        data=reports["pdf"],
        file_name=f"medverify_{session_uuid}.pdf",
        mime="application/pdf",
        width="stretch",
        key=f"current_pdf_{session_uuid}",
        icon=":material/download:",
    )
    col2.download_button(
        "Download JSON report",
        data=reports["json"],
        file_name=f"medverify_{session_uuid}.json",
        mime="application/json",
        width="stretch",
        key=f"current_json_{session_uuid}",
        icon=":material/download:",
    )
    col3.download_button(
        "Download CSV report",
        data=reports["csv"],
        file_name=f"medverify_{session_uuid}.csv",
        mime="text/csv",
        width="stretch",
        key=f"current_csv_{session_uuid}",
        icon=":material/download:",
    )


def render_verification(patient: dict[str, Any]) -> None:
    st.subheader("Medicine verification")
    st.caption(
        "Identify the prescribed product and the proposed alternative, then compare "
        "attributes and screen against the patient profile. Verification is never "
        "authorization for substitution."
    )

    workflow = st.segmented_control(
        "Workflow",
        ["Manual verification", "Prescription image", "Medicine package image"],
        key="workflow_select",
        default="Manual verification",
    )
    if workflow is None:
        workflow = "Manual verification"

    if workflow == "Prescription image":
        _ocr_workflow("prescription", "rx")
    elif workflow == "Medicine package image":
        _ocr_workflow("package", "pkg")
    else:
        st.caption(
            "Enter both products manually. Exact catalogue matches are confirmed "
            "automatically; probable candidates require an explicit confirmation."
        )

    st.divider()
    st.markdown("### Products")
    col1, col2 = st.columns(2)
    with col1:
        with st.container(border=True):
            st.markdown("#### Prescribed medicine")
            prescribed = _medicine_picker(
                "prescribed", "Prescribed medicine", "Example: Advent 625"
            )
    with col2:
        with st.container(border=True):
            st.markdown("#### Proposed alternative")
            alternative = _medicine_picker(
                "alternative", "Alternative medicine", "Example: Augmentin 625 Duo"
            )

    st.divider()
    with st.expander("Screening options", expanded=False, icon=":material/tune:"):
        use_network = st.checkbox(
            "Retrieve external label evidence (openFDA)",
            value=settings.enable_network_evidence,
            key="use_network_evidence",
            help=(
                "When disabled, screening uses only the patient profile and the local "
                "catalogue. Missing evidence is reported as insufficient, never as safe."
            ),
        )
        save_history = st.checkbox(
            "Save this session to local history",
            value=True,
            key="save_history",
            help=(
                "The patient profile is not stored separately. Screening output is "
                "saved locally so it can be reviewed later."
            ),
        )

    ready = bool(prescribed and alternative)
    if st.button(
        "Verify and screen",
        type="primary",
        disabled=not ready,
        width="stretch",
        icon=":material/health_and_safety:",
    ):
        comparison = compare_medicines(prescribed, alternative)
        if comparison.get("status") != "compared":
            st.error(comparison.get("message", "Comparison failed."))
            return
        with st.spinner("Screening against the patient profile and evidence sources..."):
            safety = assess_safety(
                comparison,
                patient,
                prescribed,
                alternative,
                allow_network=use_network,
            )
        result = {
            "workflow": workflow,
            "prescribed": prescribed,
            "alternative": alternative,
            "comparison": comparison,
            "safety": safety,
            "patient_data": patient,
        }
        st.session_state["current_result"] = result
        if save_history:
            stored = {key: value for key, value in result.items() if key != "patient_data"}
            try:
                saved = repository.save_verification_session(
                    stored,
                    workflow=workflow,
                    patient_id=None,
                )
                st.session_state["last_saved"] = saved
            except Exception as error:
                st.session_state["last_saved"] = None
                st.warning(f"The session could not be saved to history: {error}")
        else:
            st.session_state["last_saved"] = None

    result = st.session_state.get("current_result")
    if not result:
        return

    prescribed_result = result.get("prescribed") or {}
    alternative_result = result.get("alternative") or {}
    st.divider()
    st.markdown("### Verification result")
    card1, card2 = st.columns(2)
    with card1:
        render_product_card(prescribed_result, "Prescribed medicine")
    with card2:
        render_product_card(alternative_result, "Alternative medicine")

    comparison = result.get("comparison") or {}
    safety = result.get("safety") or {}
    if comparison.get("status") == "compared":
        _render_minimal_comparison(comparison)
    if safety:
        render_safety(safety)

    saved = st.session_state.get("last_saved")
    session_uuid = (saved or {}).get("session_uuid") or "unsaved"
    st.markdown("### Reports")
    st.caption(
        "Reports contain the current screening result. They are not a prescription "
        "and must not be used to authorize substitution."
    )
    _download_current(result, session_uuid)
    safety_notice(
        "Do not start, stop, replace or change any medicine based on this report. "
        "Consult the prescribing doctor or a registered pharmacist."
    )
