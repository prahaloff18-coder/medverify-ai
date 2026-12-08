"""Presentation of product cards and the attribute comparison table."""

from __future__ import annotations

import html
import json
from typing import Any

import streamlit as st

from ui.theme import badge, result_badge, safety_notice


def _format_value(value: Any) -> str:
    if value is None:
        return "Not available"
    if isinstance(value, (list, tuple)):
        return ", ".join(str(item) for item in value) if value else "None"
    if isinstance(value, dict):
        return json.dumps(value, default=str)
    return str(value)


def _identification_badge(status: Any) -> str:
    status_text = str(status or "UNIDENTIFIED").upper()
    if status_text in {"EXACT", "CONFIRMED", "CATALOGUE_RECORD", "CATALOGUE"}:
        return badge("Catalogue record", "info")
    if status_text in {"PROBABLE", "CANDIDATE"}:
        return badge("Probable match", "review")
    return badge(status_text.replace("_", " ").title(), "neutral")


def _verification_badge(verified: Any) -> str:
    if verified is True:
        return badge("Verified record", "match")
    if verified is False:
        return badge("Unverified imported record", "review")
    return badge("Verification unknown", "neutral")


def _detail_row(label: str, value: Any) -> str:
    return (
        f"<div style='display:flex; gap:.5rem; padding:.28rem 0; "
        f"border-bottom:1px solid var(--mv-border, #D5E3E6);'>"
        f"<div class='mv-muted' style='min-width:8.5rem; flex:0 0 auto;'><b>{html.escape(label)}</b></div>"
        f"<div style='color:var(--mv-ink, #0F172A);'>{html.escape(_format_value(value))}</div>"
        f"</div>"
    )


def render_product_card(medicine: dict[str, Any], title: str) -> None:
    brand = medicine.get("brand_name") or medicine.get("brand") or "Unknown"
    identification = medicine.get("identification_status") or "UNIDENTIFIED"
    verified = medicine.get("verified")

    details = "".join(
        [
            _detail_row("Manufacturer", medicine.get("manufacturer") or "Unknown"),
            _detail_row("Composition", medicine.get("composition_text") or "Unavailable"),
            _detail_row("Dosage form", medicine.get("dosage_form") or "Unknown"),
            _detail_row("Route", medicine.get("route") or "Unknown"),
            _detail_row("Release", medicine.get("release_type") or "Not recorded"),
        ]
    )

    st.markdown(
        f"""
        <div class="mv-card">
            <div class="mv-muted">{html.escape(title)}</div>
            <h3 style="margin:.25rem 0 .55rem 0;">{html.escape(str(brand))}</h3>
            <div style="display:flex; flex-wrap:wrap; gap:.4rem; margin-bottom:.7rem;">
                {_identification_badge(identification)}
                {_verification_badge(verified)}
            </div>
            <div style="font-size:.9rem; line-height:1.45;">
                {details}
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )
    if medicine.get("source_url"):
        st.caption(f"Source: {medicine['source_url']}")


def render_comparison(comparison: dict[str, Any]) -> None:
    st.subheader("Attribute comparison", anchor=False)
    rows = comparison.get("attribute_results", [])
    if not rows:
        st.info("No structured comparison results are available.")
        return

    table_rows = []
    for item in rows:
        attribute = str(item.get("attribute", "")).replace("_", " ").title()
        table_rows.append(
            "<tr>"
            f"<td>{html.escape(attribute)}</td>"
            f"<td>{html.escape(_format_value(item.get('prescribed')))}</td>"
            f"<td>{html.escape(_format_value(item.get('alternative')))}</td>"
            f"<td>{result_badge(item.get('result'))}</td>"
            "</tr>"
        )

    st.markdown(
        """
        <div class="mv-table-wrap">
        <table class="mv-table">
            <thead>
                <tr>
                    <th>Attribute</th>
                    <th>Prescribed</th>
                    <th>Alternative</th>
                    <th>Result</th>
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

    with st.expander("Why each attribute matters", expanded=False, icon=":material/help:"):
        for item in rows:
            attribute = str(item.get("attribute", "")).replace("_", " ").title()
            explanation = item.get("explanation", "No explanation available.")
            st.markdown(f"**{attribute}** — {explanation}")

    col1, col2, col3 = st.columns(3)
    with col1:
        with st.container(border=True):
            st.metric("Attribute match", f"{comparison.get('match_score') or 0}%")
            st.caption("Matching attributes only.")
    with col2:
        with st.container(border=True):
            st.metric("Attribute coverage", f"{comparison.get('coverage_score') or 0}%")
            st.caption("Available comparison data.")
    with col3:
        with st.container(border=True):
            st.metric("Differences", str(len(comparison.get("differences", []))))
            st.caption("Attributes not matching.")

    st.caption(
        "Attribute match is not a probability of safety or clinical equivalence. "
        "Coverage describes how much information was available."
    )

    differences = comparison.get("differences", [])
    if differences:
        safety_notice(
            "Differences were detected in: "
            + ", ".join(str(item).replace("_", " ") for item in differences)
            + ". Do not substitute based on this report."
        )
    missing = comparison.get("missing_information", [])
    if missing:
        st.warning(
            "Incomplete attribute data: "
            + ", ".join(str(item).replace("_", " ") for item in missing)
            + "."
        )
