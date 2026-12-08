"""Presentation of product cards and the attribute comparison table."""

from __future__ import annotations

import html
import json
from typing import Any

import streamlit as st

from ui.theme import result_badge, safety_notice


def _format_value(value: Any) -> str:
    if value is None:
        return "Not available"
    if isinstance(value, (list, tuple)):
        return ", ".join(str(item) for item in value) if value else "None"
    if isinstance(value, dict):
        return json.dumps(value, default=str)
    return str(value)


def render_product_card(medicine: dict[str, Any], title: str) -> None:
    brand = medicine.get("brand_name") or medicine.get("brand") or "Unknown"
    identification = medicine.get("identification_status") or "UNIDENTIFIED"
    verified = medicine.get("verified")
    status_text = "Catalogue record" if verified else "Unverified imported record"
    st.markdown(
        f"""
        <div class="mv-card">
            <div class="mv-muted">{html.escape(title)}</div>
            <h3 style="margin:.25rem 0 .5rem 0;">{html.escape(str(brand))}</h3>
            <div class="mv-muted">
                <b>Manufacturer:</b> {html.escape(str(medicine.get('manufacturer') or 'Unknown'))}<br/>
                <b>Composition:</b> {html.escape(str(medicine.get('composition_text') or 'Unavailable'))}<br/>
                <b>Dosage form:</b> {html.escape(str(medicine.get('dosage_form') or 'Unknown'))}<br/>
                <b>Route:</b> {html.escape(str(medicine.get('route') or 'Unknown'))}<br/>
                <b>Release:</b> {html.escape(str(medicine.get('release_type') or 'Not recorded'))}<br/>
                <b>Identification:</b> {html.escape(str(identification))}<br/>
                <b>Verification:</b> {html.escape(status_text)}
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )
    if medicine.get("source_url"):
        st.caption(f"Source: {medicine['source_url']}")


def render_comparison(comparison: dict[str, Any]) -> None:
    st.subheader("Attribute comparison")
    rows = comparison.get("attribute_results", [])
    if not rows:
        st.info("No structured comparison results are available.")
        return

    table_rows = []
    for item in rows:
        table_rows.append(
            "<tr>"
            f"<td style='padding:.5rem;border-bottom:1px solid #e2e8f0;'>"
            f"{html.escape(str(item.get('attribute', '')).replace('_', ' ').title())}</td>"
            f"<td style='padding:.5rem;border-bottom:1px solid #e2e8f0;'>"
            f"{html.escape(_format_value(item.get('prescribed')))}</td>"
            f"<td style='padding:.5rem;border-bottom:1px solid #e2e8f0;'>"
            f"{html.escape(_format_value(item.get('alternative')))}</td>"
            f"<td style='padding:.5rem;border-bottom:1px solid #e2e8f0;'>"
            f"{result_badge(item.get('result'))}</td>"
            "</tr>"
        )

    st.markdown(
        """
        <div class="mv-card" style="overflow-x:auto;">
        <table style="width:100%;border-collapse:collapse;font-size:.92rem;">
            <thead>
                <tr style="text-align:left;color:#475569;">
                    <th style="padding:.5rem;border-bottom:2px solid #dbe7e5;">Attribute</th>
                    <th style="padding:.5rem;border-bottom:2px solid #dbe7e5;">Prescribed</th>
                    <th style="padding:.5rem;border-bottom:2px solid #dbe7e5;">Alternative</th>
                    <th style="padding:.5rem;border-bottom:2px solid #dbe7e5;">Result</th>
                </tr>
            </thead>
            <tbody>
        """
        + "".join(table_rows)
        + """
            </tbody>
        </table>
        </div>
        """,
        unsafe_allow_html=True,
    )

    with st.expander("Why each attribute matters", expanded=False):
        for item in rows:
            st.markdown(
                f"**{str(item.get('attribute', '')).replace('_', ' ').title()}** — "
                f"{item.get('explanation', 'No explanation available.')}"
            )

    col1, col2, col3 = st.columns(3)
    col1.metric("Attribute match", f"{comparison.get('match_score') or 0}%")
    col2.metric("Attribute coverage", f"{comparison.get('coverage_score') or 0}%")
    col3.metric(
        "Differences",
        str(len(comparison.get("differences", []))),
    )
    st.caption(
        "Attribute match is not a probability of safety or clinical equivalence. "
        "Coverage describes how much information was available."
    )

    differences = comparison.get("differences", [])
    if differences:
        safety_notice(
            "Differences were detected in: "
            + ", ".join(item.replace("_", " ") for item in differences)
            + ". Do not substitute based on this report."
        )
    missing = comparison.get("missing_information", [])
    if missing:
        st.warning(
            "Incomplete attribute data: "
            + ", ".join(item.replace("_", " ") for item in missing)
            + "."
        )
