"""Safety screening presentation."""

from __future__ import annotations

import html
from typing import Any

import streamlit as st

from ui.theme import badge, safety_notice


_CLASSIFICATION_KIND = {
    "REVIEW_REQUIRED": "mismatch",
    "POTENTIAL_CONCERN": "review",
    "INSUFFICIENT_EVIDENCE": "review",
    "NO_SCREENING_DISCREPANCY_IDENTIFIED": "match",
}


def _finding_card(finding: dict[str, Any]) -> str:
    severity = str(finding.get("severity") or "REVIEW")
    kind = "mismatch" if severity == "HIGH" else "review"
    source = finding.get("source") or finding.get("source_name") or "Not available"
    snippet = finding.get("evidence_snippet")
    parts = [
        '<div class="mv-card" style="margin-bottom:.6rem;">',
        f"<div>{badge(html.escape(severity), kind)} "
        f"<b>{html.escape(str(finding.get('type', 'Finding')).replace('_', ' ').title())}</b></div>",
        f"<p style='margin:.45rem 0 .3rem 0;'>{html.escape(str(finding.get('message', '')))}</p>",
        f"<div class='mv-source'>Source: {html.escape(str(source))}</div>",
    ]
    if snippet:
        parts.append(
            f"<div class='mv-muted' style='margin-top:.4rem;'>"
            f"Label excerpt: {html.escape(str(snippet)[:400])}</div>"
        )
    parts.append("</div>")
    return "".join(parts)


def render_safety(safety: dict[str, Any]) -> None:
    st.subheader("Safety screening")
    if not safety or safety.get("status") == "error":
        st.warning(safety.get("message", "Safety screening was not completed."))
        return

    classification = safety.get("screening_classification") or safety.get("classification")
    kind = _CLASSIFICATION_KIND.get(str(classification), "neutral")
    st.markdown(
        f"<div class='mv-card' style='margin-bottom:.8rem;'>"
        f"<div class='mv-muted'>Screening classification</div>"
        f"<h3 style='margin:.3rem 0;'>{badge(html.escape(str(classification)), kind)}</h3>"
        f"<div class='mv-muted'>{html.escape(str(safety.get('classification') or ''))}</div>"
        f"</div>",
        unsafe_allow_html=True,
    )

    col1, col2, col3 = st.columns(3)
    col1.metric("Attribute coverage", f"{safety.get('safety_evidence_coverage', 0)}%")
    coverage = safety.get("source_evidence_coverage") or {}
    col2.metric("Label coverage", f"{coverage.get('percent', 0)}%")
    col3.metric("Safety probability", "Not established")

    st.caption(
        "Coverage measures how much screening information was available. It is not a "
        "probability of safety or clinical equivalence."
    )

    findings = safety.get("findings") or []
    st.markdown("#### Screening findings")
    if findings:
        for finding in findings:
            st.markdown(_finding_card(finding), unsafe_allow_html=True)
    else:
        st.info(
            "No screening finding was identified from the supplied data. "
            "This does not establish that the medicine is safe."
        )

    discrepancies = safety.get("product_discrepancies") or []
    if discrepancies:
        st.markdown("#### Product discrepancies and unverified attributes")
        for item in discrepancies:
            status = item.get("status")
            kind = "mismatch" if status == "MISMATCH" else "review"
            st.markdown(
                f"<div class='mv-card' style='margin-bottom:.5rem;'>"
                f"<div>{badge(html.escape(str(status)), kind)} "
                f"<b>{html.escape(str(item.get('label') or item.get('attribute')))}</b></div>"
                f"<div class='mv-muted' style='margin-top:.35rem;'>"
                f"{html.escape(str(item.get('message') or ''))}</div></div>",
                unsafe_allow_html=True,
            )

    missing = safety.get("missing_information") or []
    if missing:
        with st.expander("Missing information", expanded=False):
            for item in missing:
                st.markdown(f"- {str(item).replace('_', ' ').title()}")

    boxed = safety.get("boxed_warnings") or []
    if boxed:
        with st.expander(f"Boxed warnings from retrieved labels ({len(boxed)})", expanded=False):
            for item in boxed:
                st.markdown(
                    f"**{item.get('ingredient')}**: {item.get('warning')}\n\n"
                    f"Source: {item.get('source') or 'Not available'}"
                )

    adverse = safety.get("adverse_reactions") or []
    if adverse:
        with st.expander(f"Adverse reactions from retrieved labels ({len(adverse)})", expanded=False):
            for item in adverse:
                st.markdown(
                    f"**{item.get('ingredient')}**: {item.get('reaction')}\n\n"
                    f"Source: {item.get('source') or 'Not available'}"
                )

    evidence = safety.get("evidence") or {}
    sources = evidence.get("sources") or []
    st.markdown("#### Evidence sources")
    st.caption(evidence.get("status", "unknown"))
    for source in sources:
        st.markdown(
            f"<div class='mv-source' style='margin-bottom:.35rem;'>"
            f"<b>{html.escape(str(source.get('name')))}</b> "
            f"({html.escape(str(source.get('type')))}): "
            f"{html.escape(str(source.get('status')))}<br/>"
            f"{html.escape(str(source.get('url') or ''))}</div>",
            unsafe_allow_html=True,
        )

    safety_notice(html.escape(safety.get("warning", "")))
