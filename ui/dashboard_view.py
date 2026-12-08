"""Dashboard landing view."""

from __future__ import annotations

from typing import Any

import streamlit as st

from config import DATA_PROVENANCE_WARNING, SAFETY_DISCLAIMER, settings
from database import repository
from modules import medgemma_engine
from services import clinical_sources
from ui.theme import badge, safety_notice


def _metric_row(stats: dict[str, Any]) -> None:
    col1, col2, col3, col4 = st.columns(4)
    col1.metric("Catalogue records", stats.get("medicines", 0))
    col2.metric("Active ingredients", stats.get("ingredients", 0))
    col3.metric("Verification sessions", stats.get("sessions", 0))
    col4.metric("Evidence records", stats.get("evidence_records", 0))


def render_dashboard() -> None:
    try:
        stats = repository.dashboard_stats()
    except Exception:
        stats = {}

    _metric_row(stats)
    st.divider()

    col1, col2, col3 = st.columns(3)
    with col1:
        st.markdown(
            "<div class='mv-card'><h4>1. Identify</h4>"
            "<p class='mv-muted'>Verify the prescribed product and a proposed "
            "alternative against the local catalogue. Exact matches are confirmed; "
            "fuzzy matches always require confirmation.</p></div>",
            unsafe_allow_html=True,
        )
    with col2:
        st.markdown(
            "<div class='mv-card'><h4>2. Compare</h4>"
            "<p class='mv-muted'>Check ingredients, strength, ratio, dosage form, "
            "route, release mechanism, salt form, concentration basis and "
            "product-specific formulation.</p></div>",
            unsafe_allow_html=True,
        )
    with col3:
        st.markdown(
            "<div class='mv-card'><h4>3. Screen</h4>"
            "<p class='mv-muted'>Screen allergies, current medicines and conditions "
            "against retrieved label evidence. Missing information is reported "
            "explicitly, never treated as safe.</p></div>",
            unsafe_allow_html=True,
        )

    st.markdown("### System status")
    model = medgemma_engine.get_model_info()
    col1, col2, col3 = st.columns(3)
    col1.metric("MedGemma", "Available" if model.get("available") else "Fallback mode")
    col2.metric(
        "Network evidence",
        "Enabled" if settings.enable_network_evidence else "Disabled",
    )
    col3.metric("OCR", "Enabled" if settings.ocr_enabled else "Disabled")

    st.markdown("### Evidence sources")
    for source in clinical_sources.source_status():
        kind = "match" if "available" in str(source["status"]) else "neutral"
        st.markdown(
            f"{badge(str(source['status']).replace('_', ' ').upper(), kind)} "
            f"**{source['name']}** — {source['note']}"
        )

    st.markdown("### Recent sessions")
    try:
        sessions = repository.list_sessions(limit=5)
    except Exception:
        sessions = []
    if sessions:
        for item in sessions:
            st.markdown(
                f"- `{item.get('created_at', '')[:19]}` | "
                f"**{item.get('prescribed') or '—'}** → "
                f"**{item.get('alternative') or '—'}** | "
                f"{item.get('classification') or 'No classification'} "
                f"({item.get('workflow')})"
            )
    else:
        st.info("No sessions yet. Start with the Verification page.")

    st.divider()
    safety_notice(SAFETY_DISCLAIMER)
    st.warning(DATA_PROVENANCE_WARNING)
