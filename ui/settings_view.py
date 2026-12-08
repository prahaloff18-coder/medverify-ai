"""Settings, data provenance and source status."""

from __future__ import annotations

from typing import Any

import streamlit as st

from config import (
    DATA_PROVENANCE_WARNING,
    SAFETY_DISCLAIMER,
    SUBSTITUTION_WARNING,
    settings,
)
from database import repository
from modules import evidence_engine, medgemma_engine, prescription_ocr
from services import clinical_sources


def _status_badge(enabled: bool) -> str:
    return "Enabled" if enabled else "Disabled"


def render_settings() -> None:
    st.subheader("Settings and data provenance")

    try:
        stats = repository.dashboard_stats()
    except Exception:
        stats = {}

    col1, col2, col3 = st.columns(3)
    col1.metric("Catalogue records", stats.get("medicines", 0))
    col2.metric("Active ingredients", stats.get("ingredients", 0))
    col3.metric("Evidence records", stats.get("evidence_records", 0))

    st.markdown("### Runtime configuration")
    st.markdown(
        f"""
| Setting | Value |
| --- | --- |
| Application | {settings.app_name} {settings.app_version} |
| Database | `{settings.db_url}` |
| Network evidence | {_status_badge(settings.enable_network_evidence)} |
| openFDA | {_status_badge(settings.openfda_enabled)} |
| RxNorm | {_status_badge(settings.rxnorm_enabled)} |
| PubChem | {_status_badge(settings.pubchem_enabled)} |
| OCR | {_status_badge(settings.ocr_enabled)} |
| AI (MedGemma) | {_status_badge(settings.ai_enabled)} |
| Max upload | {settings.max_upload_mb} MB |
"""
    )
    st.caption(
        "Secrets such as API keys are never displayed. Edit the local .env file to "
        "change configuration."
    )

    st.markdown("### AI and OCR availability")
    model = medgemma_engine.get_model_info()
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

    st.markdown("### Clinical evidence sources")
    for source in clinical_sources.source_status():
        st.markdown(
            f"- **{source['name']}** — `{source['status']}`. {source['note']}"
        )

    st.markdown("### Data provenance and limitations")
    st.warning(DATA_PROVENANCE_WARNING)
    st.info(SAFETY_DISCLAIMER)
    st.error(SUBSTITUTION_WARNING)

    with st.expander("Local catalogue import"):
        st.markdown(
            f"- CSV source: `{settings.legacy_csv_path}`\n"
            "- The imported rows are stored with `verified = false` and "
            "`verification_status = unverified_imported_dataset`.\n"
            "- The legacy `medicines` table is preserved untouched for backward "
            "compatibility.\n"
            "- Search results always show the identification status; fuzzy matches "
            "require user confirmation."
        )

    st.markdown("### Maintenance")
    if st.button("Clear evidence cache", key="clear_evidence_cache"):
        evidence_engine.clear_cache()
        st.success("Evidence cache cleared.")
    st.caption(
        "Uploaded images are written to a temporary location and deleted after OCR. "
        "Uploaded files are not retained as patient records by default."
    )
