"""MedVerify AI — Streamlit application entry point.

Run with:
    streamlit run app.py

The application performs preliminary, evidence-based screening only.  It never
authorizes medicine substitution, provides dosing advice, or declares a
medicine safe.
"""

from __future__ import annotations

import streamlit as st

from config import DATA_PROVENANCE_WARNING, SAFETY_DISCLAIMER, settings
from database.db import ensure_database
from modules.auth import get_current_user, is_authenticated, login_user, logout_user, render_login_page, render_user_menu
from ui import patient_profile, theme
from ui.comparison_view import render_comparison
from ui.dashboard_view import render_dashboard
from ui.history_view import render_history
from ui.pharmacy_view import render_pharmacy_page
from ui.safety_view import render_safety
from ui.settings_view import render_settings
from ui.verification_view import render_verification

st.set_page_config(
    page_title=f"{settings.app_name} — Medicine verification",
    page_icon=":material/health_and_safety:",
    layout="wide",
    initial_sidebar_state="expanded",
)

theme.inject_theme()


@st.cache_resource(show_spinner=False)
def _initialise_database() -> tuple[bool, str | None]:
    try:
        ensure_database()
        return True, None
    except Exception as error:  # pragma: no cover - environment dependent
        return False, str(error)


db_ready, db_error = _initialise_database()
if not db_ready:
    st.error(
        "The medicine catalogue could not be initialised. "
        f"Check the database configuration. Details: {db_error}"
    )
    st.stop()


def _sidebar() -> tuple[str, dict]:
    theme.sidebar_brand(settings.app_name, settings.app_version)
    st.sidebar.divider()

    # User menu
    render_user_menu()
    st.sidebar.divider()

    page = st.sidebar.radio(
        "Navigation",
        [
            "Dashboard",
            "Verification",
            "Comparison",
            "Safety report",
            "Pharmacies",
            "History",
            "Settings",
        ],
        key="nav_page",
    )
    st.sidebar.divider()
    patient = patient_profile.render_patient_profile()
    st.sidebar.divider()
    st.sidebar.caption(SAFETY_DISCLAIMER)
    return page, patient


# Check authentication
if not is_authenticated():
    render_login_page()
    st.stop()

page, patient = _sidebar()

if page == "Dashboard":
    theme.hero(
        "Verify medicines with evidence, not assumptions",
        "India-focused screening for prescribed medicines, alternatives and patient-specific risks.",
        eyebrow="Dashboard",
    )
    render_dashboard()

elif page == "Verification":
    theme.hero(
        "Medicine verification",
        "Manual entry or image-assisted extraction, followed by structured comparison and screening.",
        eyebrow="Verification",
    )
    render_verification(patient)

elif page == "Comparison":
    theme.hero(
        "Attribute comparison",
        "Matching attributes are not proof of clinical equivalence or safety.",
        eyebrow="Comparison",
    )
    result = st.session_state.get("current_result")
    if not result:
        st.info(
            "No comparison has been run in this session. Use the Verification page first."
        )
    else:
        comparison = result.get("comparison") or {}
        if comparison.get("status") == "compared":
            render_comparison(comparison)
        else:
            st.warning(comparison.get("message", "No valid comparison is available."))

elif page == "Safety report":
    theme.hero(
        "Patient-specific safety report",
        "Screening findings, source evidence and missing information are shown separately.",
        eyebrow="Safety screening",
    )
    result = st.session_state.get("current_result")
    if not result:
        st.info(
            "No screening result is available in this session. Use the Verification page first."
        )
    else:
        safety = result.get("safety") or {}
        if safety:
            render_safety(safety)
        else:
            st.warning("No safety screening result is available.")

        st.divider()
        st.caption(DATA_PROVENANCE_WARNING)

elif page == "Pharmacies":
    theme.hero(
        "Pharmacy Finder & Price Comparison",
        "Find pharmacies near you and compare medicine prices across chains.",
        eyebrow="Pharmacies",
    )
    render_pharmacy_page()

elif page == "History":
    theme.hero(
        "Verification history",
        "Review saved sessions and download PDF, JSON or CSV reports.",
        eyebrow="History",
    )
    render_history()

else:
    theme.hero(
        "Settings and provenance",
        "Runtime configuration, evidence sources and the limits of this tool.",
        eyebrow="Settings",
    )
    render_settings()
