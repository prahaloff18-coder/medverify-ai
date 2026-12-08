"""Settings, data provenance and source status."""

from __future__ import annotations

import streamlit as st

from config import (
    DATA_PROVENANCE_WARNING,
    SAFETY_DISCLAIMER,
    SUBSTITUTION_WARNING,
    settings,
)
from database import repository
from modules import evidence_engine, medgemma_engine
from services import clinical_sources
from ui.theme import badge


def _status_badge(enabled: bool) -> str:
    return "Enabled" if enabled else "Disabled"


def _sentence(value: object) -> str:
    text = str(value or "").replace("_", " ").strip()
    if not text:
        return "Unknown"
    if text.isupper():
        text = text.lower()
    return text[0].upper() + text[1:]


def _source_kind(status: object) -> str:
    text = str(status or "").lower()
    if text in {"available", "enabled"}:
        return "match"
    if text == "disabled":
        return "neutral"
    return "review"


def render_settings() -> None:
    st.subheader("Settings and data provenance", icon=":material/settings:")

    try:
        stats = repository.dashboard_stats()
    except Exception:
        stats = {}

    st.markdown("### :material/medication: Local catalogue")
    with st.container(border=True):
        col1, col2, col3 = st.columns(3)
        col1.metric("Catalogue records", stats.get("medicines", 0))
        col2.metric("Active ingredients", stats.get("ingredients", 0))
        col3.metric("Evidence records", stats.get("evidence_records", 0))

    st.markdown("### :material/tune: Runtime configuration")
    runtime_rows = [
        {
            "Setting": "Application",
            "Value": f"{settings.app_name} {settings.app_version}",
        },
        {"Setting": "Database", "Value": settings.db_url},
        {
            "Setting": "Network evidence",
            "Value": _status_badge(settings.enable_network_evidence),
        },
        {"Setting": "openFDA", "Value": _status_badge(settings.openfda_enabled)},
        {"Setting": "RxNorm", "Value": _status_badge(settings.rxnorm_enabled)},
        {"Setting": "PubChem", "Value": _status_badge(settings.pubchem_enabled)},
        {"Setting": "OCR", "Value": _status_badge(settings.ocr_enabled)},
        {"Setting": "AI (MedGemma)", "Value": _status_badge(settings.ai_enabled)},
        {"Setting": "Max upload", "Value": f"{settings.max_upload_mb} MB"},
    ]
    st.dataframe(runtime_rows, hide_index=True, width="stretch")
    st.caption(
        "Secrets such as API keys are never displayed. Edit the local .env file to "
        "change configuration."
    )

    st.markdown("### :material/smart_toy: AI and OCR availability")
    model = medgemma_engine.get_model_info()
    with st.container(border=True):
        col1, col2, col3 = st.columns(3)
        col1.metric("MedGemma", "Available" if model.get("available") else "Unavailable")
        col2.metric("Model loaded", "Yes" if model.get("loaded") else "No")
        col3.metric("OCR engine", "Configured" if settings.ocr_enabled else "Disabled")
        st.caption(
            f"Model: {model.get('name')} ({model.get('provider')}). "
            "If the local model is unavailable, extraction falls back to conservative "
            "local heuristics and requires human confirmation."
        )
    if not model.get("available") and model.get("error"):
        st.warning(f"MedGemma unavailable: {model['error']}")

    st.markdown("### :material/source: Clinical evidence sources")
    for source in clinical_sources.source_status():
        status = _sentence(source.get("status"))
        st.markdown(
            f"{badge(status, _source_kind(source.get('status')))} "
            f"**{source['name']}**",
            unsafe_allow_html=True,
        )
        st.caption(source["note"])

    st.markdown("### :material/policy: Data provenance and limitations")
    st.warning(DATA_PROVENANCE_WARNING)
    st.info(SAFETY_DISCLAIMER)
    st.error(SUBSTITUTION_WARNING)

    with st.expander("Local catalogue import", icon=":material/upload_file:"):
        st.markdown(
            f"- CSV source: `{settings.legacy_csv_path}`\n"
            "- The imported rows are stored with `verified = false` and "
            "`verification_status = unverified_imported_dataset`.\n"
            "- The legacy `medicines` table is preserved untouched for backward "
            "compatibility.\n"
            "- Search results always show the identification status; fuzzy matches "
            "require user confirmation."
        )

    st.markdown("### :material/build: Maintenance")
    if st.button(
        "Clear evidence cache",
        key="clear_evidence_cache",
        icon=":material/delete_sweep:",
    ):
        evidence_engine.clear_cache()
        st.success("Evidence cache cleared.")
    st.caption(
        "Uploaded images are written to a temporary location and deleted after OCR. "
        "Uploaded files are not retained as patient records by default."
    )
