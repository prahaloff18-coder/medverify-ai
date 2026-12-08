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

_EVIDENCE_KIND = {
    "available": "match",
    "enabled": "match",
    "completed": "match",
    "partial": "review",
    "unavailable": "review",
    "error": "mismatch",
    "disabled": "neutral",
    "not_queried": "neutral",
    "unknown": "neutral",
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

    with st.container(border=True):
        col1, col2, col3 = st.columns(3)
        col1.metric("Attribute coverage", f"{safety.get('safety_evidence_coverage', 0)}%")
        coverage = safety.get("source_evidence_coverage") or {}
        col2.metric("Label coverage", f"{coverage.get('percent', 0)}%")
        risk_score = safety.get("risk_confidence_score")
        risk_level = safety.get("risk_confidence_level")
        if risk_score is not None:
            col3.metric("Risk confidence", f"{risk_score}%", help=f"Level: {risk_level}")
            st.caption(safety.get("risk_confidence_explanation", ""))
        else:
            col3.metric("Safety probability", "Not established")
        st.caption(
            "Coverage measures how much screening information was available. It is not a "
            "probability of safety or clinical equivalence. Risk confidence reflects screening "
            "data completeness, not clinical safety."
        )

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

    discrepancies = safety.get("product_discrepancies") or []
    if discrepancies:
        st.markdown("#### :material/inventory_2: Product discrepancies and unverified attributes")
        for item in discrepancies:
            status = item.get("status")
            kind = "mismatch" if status == "MISMATCH" else "review"
            with st.container(border=True):
                st.markdown(
                    f"{badge(status or 'Not verified', kind)} "
                    f"<strong>{html.escape(str(item.get('label') or item.get('attribute')))}</strong>",
                    unsafe_allow_html=True,
                )
                message = item.get("message")
                if message:
                    st.markdown(html.escape(str(message)))

    missing = safety.get("missing_information") or []
    if missing:
        with st.expander("Missing information", expanded=False, icon=":material/info:"):
            for item in missing:
                st.markdown(f"- {html.escape(_sentence(item))}")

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

    evidence = safety.get("evidence") or {}
    sources = evidence.get("sources") or []
    st.markdown("#### :material/source: Evidence sources")
    evidence_status = evidence.get("status") or "unknown"
    st.markdown(
        f"{badge(_sentence(evidence_status), _EVIDENCE_KIND.get(str(evidence_status), 'neutral'))} "
        f"<span class='mv-muted'>Overall evidence status</span>",
        unsafe_allow_html=True,
    )
    for source in sources:
        status = source.get("status")
        source_kind = _EVIDENCE_KIND.get(str(status), "neutral")
        type_text = _sentence(source.get("type"))
        line = (
            f"{badge(_sentence(status), source_kind)} "
            f"**{html.escape(str(source.get('name') or 'Unknown source'))}**"
        )
        if type_text:
            line += f" · {html.escape(type_text)}"
        st.markdown(line, unsafe_allow_html=True)
        if source.get("url"):
            st.caption(str(source["url"]))

    safety_notice(safety.get("warning", ""))
