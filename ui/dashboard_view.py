"""Dashboard landing view."""

from __future__ import annotations

from typing import Any

import streamlit as st

from config import DATA_PROVENANCE_WARNING, SAFETY_DISCLAIMER, settings
from database import repository
from modules import medgemma_engine
from services import clinical_sources
from ui.theme import badge, safety_notice, status_panel

_METRICS = (
    (
        "Catalogue records",
        "medicines",
        "Medicines in the imported local catalogue.",
    ),
    (
        "Active ingredients",
        "ingredients",
        "Distinct active ingredients linked to catalogue records.",
    ),
    (
        "Verification sessions",
        "sessions",
        "Saved verification sessions in this workspace.",
    ),
    (
        "Evidence records",
        "evidence_records",
        "Retrieved evidence items stored for screening.",
    ),
)

_STEPS = (
    (
        ":material/person_search:",
        "1. Identify",
        "Verify the prescribed product and a proposed alternative against the local "
        "catalogue. Exact matches are confirmed; fuzzy matches always require "
        "confirmation.",
    ),
    (
        ":material/compare_arrows:",
        "2. Compare",
        "Check ingredients, strength, ratio, dosage form, route, release mechanism, "
        "salt form, concentration basis and product-specific formulation.",
    ),
    (
        ":material/health_and_safety:",
        "3. Screen",
        "Screen allergies, current medicines and conditions against retrieved label "
        "evidence. Missing information is reported explicitly, never treated as safe.",
    ),
)

_SOURCE_KINDS = {
    "available": "match",
    "enabled": "match",
    "active": "match",
    "partial": "info",
    "local_export_optional": "info",
    "limited": "info",
}


def _metric_row(stats: dict[str, Any]) -> None:
    columns = st.columns(4)
    for column, (label, key, help_text) in zip(columns, _METRICS):
        with column:
            with st.container(border=True):
                st.metric(label, stats.get(key, 0), help=help_text)


def _source_kind(status: Any) -> str:
    return _SOURCE_KINDS.get(str(status).strip().lower(), "neutral")


def _source_label(status: Any) -> str:
    return str(status).replace("_", " ").capitalize()


def render_dashboard() -> None:
    try:
        stats = repository.dashboard_stats()
    except Exception:
        stats = {}

    _metric_row(stats)

    st.subheader("How it works")
    step_columns = st.columns(3)
    for column, (icon, title, body) in zip(step_columns, _STEPS):
        with column:
            with st.container(border=True):
                st.markdown(f"#### {icon} {title}")
                st.caption(body)

    st.subheader("System status")
    model = medgemma_engine.get_model_info()
    model_available = bool(model.get("available"))
    status_columns = st.columns(3)
    with status_columns[0]:
        st.markdown(
            status_panel(
                "MedGemma",
                "Available" if model_available else "Fallback mode",
                "ok" if model_available else "warn",
            ),
            unsafe_allow_html=True,
        )
    with status_columns[1]:
        network_enabled = settings.enable_network_evidence
        st.markdown(
            status_panel(
                "Network evidence",
                "Enabled" if network_enabled else "Disabled",
                "ok" if network_enabled else "neutral",
            ),
            unsafe_allow_html=True,
        )
    with status_columns[2]:
        ocr_enabled = settings.ocr_enabled
        st.markdown(
            status_panel(
                "OCR",
                "Enabled" if ocr_enabled else "Disabled",
                "ok" if ocr_enabled else "neutral",
            ),
            unsafe_allow_html=True,
        )

    st.subheader("Evidence sources")
    for source in clinical_sources.source_status():
        badge_column, body_column = st.columns([1, 3], vertical_alignment="center")
        with badge_column:
            st.markdown(
                badge(_source_label(source["status"]), _source_kind(source["status"])),
                unsafe_allow_html=True,
            )
        with body_column:
            st.markdown(f"**{source['name']}**")
            st.caption(source["note"])

    st.subheader("Recent sessions")
    try:
        sessions = repository.list_sessions(limit=5)
    except Exception:
        sessions = []
    if sessions:
        rows = [
            {
                "Time": str(item.get("created_at", "")).replace("T", " ")[:19],
                "Prescribed": item.get("prescribed") or "—",
                "Alternative": item.get("alternative") or "—",
                "Classification": item.get("classification") or "No classification",
                "Workflow": item.get("workflow") or "—",
            }
            for item in sessions
        ]
        st.dataframe(rows, hide_index=True, width="stretch")
    else:
        st.info("No sessions yet. Start with the Verification page.")

    safety_notice(SAFETY_DISCLAIMER)
    st.warning(DATA_PROVENANCE_WARNING)
