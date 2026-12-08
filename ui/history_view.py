"""Verification history and report downloads."""

from __future__ import annotations

import json
from typing import Any

import streamlit as st

from database import repository
from modules import report_generator
from ui.safety_view import render_safety


def _sentence(value: Any) -> str:
    text = str(value or "").replace("_", " ").strip()
    if not text:
        return "—"
    if text.isupper():
        text = text.lower()
    return text[0].upper() + text[1:]


def _downloads(result: dict[str, Any], session_uuid: str) -> None:
    reports = report_generator.generate_reports(result, session_uuid)
    col1, col2, col3 = st.columns(3)
    col1.download_button(
        "Download PDF",
        data=reports["pdf"],
        file_name=f"medverify_{session_uuid}.pdf",
        mime="application/pdf",
        width="stretch",
        key=f"pdf_{session_uuid}",
        icon=":material/picture_as_pdf:",
    )
    col2.download_button(
        "Download JSON",
        data=reports["json"],
        file_name=f"medverify_{session_uuid}.json",
        mime="application/json",
        width="stretch",
        key=f"json_{session_uuid}",
        icon=":material/data_object:",
    )
    col3.download_button(
        "Download CSV",
        data=reports["csv"],
        file_name=f"medverify_{session_uuid}.csv",
        mime="text/csv",
        width="stretch",
        key=f"csv_{session_uuid}",
        icon=":material/table_view:",
    )


def render_history() -> None:
    st.subheader("Verification history", icon=":material/history:")
    st.caption(
        "History is stored locally. Patient-identifying free text is not logged by default."
    )

    try:
        sessions = repository.list_sessions(limit=100)
    except Exception as error:
        st.error(f"Could not read verification history: {error}")
        return

    if not sessions:
        st.info("No verification sessions have been saved yet.")
        return

    summary = [
        {
            "Time": item.get("created_at", "")[:19],
            "Prescribed": item.get("prescribed") or "—",
            "Alternative": item.get("alternative") or "—",
            "Classification": _sentence(item.get("classification")),
            "Workflow": _sentence(item.get("workflow")),
        }
        for item in sessions
    ]
    st.markdown("#### :material/table_view: Saved sessions")
    st.dataframe(summary, hide_index=True, width="stretch")

    labels = {
        item["session_uuid"]: (
            f"{item.get('created_at', '')[:19]} | {item.get('prescribed') or '—'} → "
            f"{item.get('alternative') or '—'} | {item.get('workflow')}"
        )
        for item in sessions
    }
    selected = st.selectbox(
        "Select a saved session",
        options=list(labels),
        format_func=lambda key: labels[key],
        key="history_session_select",
    )
    if not selected:
        return

    result = repository.get_session_result(selected)
    if not result:
        st.warning("The stored result for this session could not be loaded.")
        return

    _downloads(result, selected)

    st.markdown("#### :material/medication: Session details")
    prescribed = result.get("prescribed") or {}
    alternative = result.get("alternative") or {}
    col1, col2 = st.columns(2)
    with col1:
        st.markdown(f"**Prescribed:** {prescribed.get('brand_name') or 'Unknown'}")
        st.caption(prescribed.get("composition_text") or "")
    with col2:
        st.markdown(f"**Alternative:** {alternative.get('brand_name') or 'Unknown'}")
        st.caption(alternative.get("composition_text") or "")

    comparison = result.get("comparison") or {}
    safety = result.get("safety") or {}
    if comparison.get("status") == "compared":
        st.subheader("Attribute comparison")
        checks = comparison.get("checks", {})
        results = comparison.get("attribute_results", [])
        rows = []
        for attr, status in checks.items():
            if status is None:
                continue
            attr_result = next((r for r in results if r.get("attribute") == attr), {})
            rows.append({
                "Attribute": attr.replace("_", " ").title(),
                "Prescribed": str(attr_result.get("prescribed", "—")),
                "Alternative": str(attr_result.get("alternative", "—")),
                "Result": str(status),
            })
        if rows:
            st.dataframe(rows, hide_index=True, width="stretch")
    if safety:
        render_safety(safety)

    with st.expander(
        "Raw stored result (JSON)", icon=":material/data_object:"
    ):
        st.code(json.dumps(result, indent=2, default=str)[:20000], language="json")
