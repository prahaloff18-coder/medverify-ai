"""Dashboard landing view."""

from __future__ import annotations

from typing import Any

import streamlit as st

from config import DATA_PROVENANCE_WARNING, SAFETY_DISCLAIMER, settings
from database import repository
from ui.theme import safety_notice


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


def _metric_row(stats: dict[str, Any]) -> None:
    columns = st.columns(4)
    for column, (label, key, help_text) in zip(columns, _METRICS):
        with column:
            with st.container(border=True):
                st.metric(label, stats.get(key, 0), help=help_text)


def render_dashboard() -> None:
    try:
        stats = repository.dashboard_stats()
    except Exception:
        stats = {}

    _metric_row(stats)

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