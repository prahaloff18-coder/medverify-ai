"""Patient profile sidebar.

Unknown information is kept distinct from negative answers.  A blank field is
never silently treated as "no allergies" or "no medicines".
"""

from __future__ import annotations

from typing import Any

import streamlit as st


def _list_from_text(value: str) -> list[str]:
    return [item.strip() for item in value.split(",") if item.strip()]


def _count_label(items: list[str] | None) -> str:
    if items is None:
        return "unknown"
    return str(len(items)) if items else "none"


def render_patient_profile() -> dict[str, Any]:
    with st.sidebar.expander("Patient profile", expanded=False):
        st.caption(
            "Used only for preliminary screening. Unknown is different from 'none'."
        )

        age_known = st.checkbox("Age provided", value=True, key="age_known")
        age = st.number_input(
            "Age (years)",
            min_value=1,
            max_value=120,
            value=int(st.session_state.get("patient_age", 30)),
            disabled=not age_known,
            key="age_input",
        )
        if age_known:
            st.session_state.patient_age = int(age)

        allergies_text = st.text_area(
            "Known allergies (comma-separated)",
            value=st.session_state.get("allergies_text", ""),
            placeholder="Example: Penicillin, Sulfa drugs",
            height=70,
            key="allergies_input",
        )
        no_allergies = st.checkbox(
            "I have no known allergies",
            value=bool(st.session_state.get("no_allergies", False)),
            key="no_allergies_input",
        )

        medications_text = st.text_area(
            "Current medicines (comma-separated)",
            value=st.session_state.get("medications_text", ""),
            placeholder="Example: Warfarin, Metformin",
            height=70,
            key="medications_input",
        )
        no_medications = st.checkbox(
            "I take no current medicines",
            value=bool(st.session_state.get("no_medications", False)),
            key="no_medications_input",
        )

        conditions_text = st.text_area(
            "Medical conditions (comma-separated)",
            value=st.session_state.get("conditions_text", ""),
            placeholder="Example: Diabetes, Asthma, Kidney disease",
            height=70,
            key="conditions_input",
        )
        no_conditions = st.checkbox(
            "No known medical conditions",
            value=bool(st.session_state.get("no_conditions", False)),
            key="no_conditions_input",
        )

        pregnancy = st.selectbox(
            "Pregnancy status",
            ["Not provided", "Not pregnant", "Pregnant", "Unknown"],
            index=0,
            key="pregnancy_input",
        )
        breastfeeding = st.selectbox(
            "Breastfeeding",
            ["Not provided", "No", "Yes", "Unknown"],
            index=0,
            key="breastfeeding_input",
        )

    st.session_state.allergies_text = allergies_text
    st.session_state.medications_text = medications_text
    st.session_state.conditions_text = conditions_text
    st.session_state.no_allergies = no_allergies
    st.session_state.no_medications = no_medications
    st.session_state.no_conditions = no_conditions

    allergies = _list_from_text(allergies_text)
    if allergies:
        allergy_value: list[str] | None = allergies
    elif no_allergies:
        allergy_value = []
    else:
        allergy_value = None

    medications = _list_from_text(medications_text)
    if medications:
        medication_value: list[str] | None = medications
    elif no_medications:
        medication_value = []
    else:
        medication_value = None

    conditions = _list_from_text(conditions_text)
    if conditions:
        condition_value: list[str] | None = conditions
    elif no_conditions:
        condition_value = []
    else:
        condition_value = None

    patient = {
        "age": int(age) if age_known else None,
        "allergies": allergy_value,
        "current_medications": medication_value,
        "medical_conditions": condition_value,
        "pregnancy_status": None if pregnancy == "Not provided" else pregnancy,
        "breastfeeding": None if breastfeeding == "Not provided" else breastfeeding,
    }
    st.session_state.patient_data = patient

    age_label = str(patient["age"]) if patient["age"] is not None else "not provided"
    pregnancy_label = (patient["pregnancy_status"] or "not provided").lower()
    breastfeeding_label = (patient["breastfeeding"] or "not provided").lower()
    st.sidebar.caption(
        f"Age {age_label} · Allergies {_count_label(patient['allergies'])} · "
        f"Medicines {_count_label(patient['current_medications'])} · "
        f"Conditions {_count_label(patient['medical_conditions'])} · "
        f"Pregnancy {pregnancy_label} · Breastfeeding {breastfeeding_label}"
    )
    st.sidebar.caption(
        "Unknown fields remain unknown. The safety engine will report insufficient "
        "evidence rather than assume the absence of a condition or allergy."
    )
    return patient
