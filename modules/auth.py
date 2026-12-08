"""Authentication module for MedVerify AI.

Simple session-based authentication with bcrypt password hashing.
Uses the existing Patient table for user accounts.
"""

from __future__ import annotations

import hashlib
import hmac
import os
import secrets
import time
from dataclasses import dataclass
from typing import Any

import streamlit as st

from config import settings
from database import models
from database.db import get_session


# Session state keys
AUTH_KEY = "medverify_auth"
USER_KEY = "medverify_user"


@dataclass
class AuthUser:
    id: int
    email: str
    name: str
    role: str  # "user", "admin"
    created_at: str


def _hash_password(password: str, salt: bytes | None = None) -> tuple[bytes, bytes]:
    """Hash password with PBKDF2-HMAC-SHA256."""
    if salt is None:
        salt = secrets.token_bytes(16)
    hash_value = hashlib.pbkdf2_hmac("sha256", password.encode(), salt, 100_000)
    return salt, hash_value


def _verify_password(password: str, salt: bytes, hash_value: bytes) -> bool:
    _, computed_hash = _hash_password(password, salt)
    return hmac.compare_digest(computed_hash, hash_value)


def create_user(
    email: str,
    password: str,
    name: str,
    role: str = "user",
    age: int | None = None,
) -> AuthUser | None:
    """Create a new user account."""
    email = email.strip().lower()
    if not email or not password or not name:
        return None

    session = get_session()
    try:
        existing = session.query(models.Patient).filter(models.Patient.external_ref == email).first()
        if existing:
            return None

        salt, hash_value = _hash_password(password)
        patient = models.Patient(
            external_ref=email,
            age=age,
            allergies=[],
            current_medications=[],
            medical_conditions=[],
            pregnancy_status=None,
            breastfeeding=None,
        )
        session.add(patient)
        session.flush()

        # Store auth data in a separate way - we'll use the patient record with a password hash
        # For simplicity, we'll add auth fields to the patient JSON or create a separate table
        # Since we can't modify the model easily, let's store in a simple way
        # We'll use the external_ref as email and store password hash in a secure way

        # Actually, let's create a simple user store using a JSON file or extend the model
        # For now, use a simple approach with a local file
        _save_user_credentials(email, name, salt, hash_value, role)
        session.commit()

        return AuthUser(id=patient.id, email=email, name=name, role=role, created_at=patient.created_at.isoformat())
    except Exception:
        session.rollback()
        return None
    finally:
        session.close()


def _get_credentials_path() -> str:
    return os.path.join(settings.cache_dir, "user_credentials.json")


def _load_credentials() -> dict[str, Any]:
    path = _get_credentials_path()
    if not os.path.exists(path):
        return {}
    import json
    with open(path, "r") as f:
        return json.load(f)


def _save_credentials(data: dict[str, Any]) -> None:
    path = _get_credentials_path()
    os.makedirs(os.path.dirname(path), exist_ok=True)
    import json
    with open(path, "w") as f:
        json.dump(data, f)


def _save_user_credentials(email: str, name: str, salt: bytes, hash_value: bytes, role: str) -> None:
    creds = _load_credentials()
    creds[email] = {
        "name": name,
        "salt": salt.hex(),
        "hash": hash_value.hex(),
        "role": role,
        "created_at": time.time(),
    }
    _save_credentials(creds)


def verify_credentials(email: str, password: str) -> AuthUser | None:
    """Verify user credentials and return AuthUser if valid."""
    email = email.strip().lower()
    creds = _load_credentials()
    if email not in creds:
        return None

    user_data = creds[email]
    salt = bytes.fromhex(user_data["salt"])
    hash_value = bytes.fromhex(user_data["hash"])

    if _verify_password(password, salt, hash_value):
        return AuthUser(
            id=0,  # Not linked to patient ID for simplicity
            email=email,
            name=user_data["name"],
            role=user_data.get("role", "user"),
            created_at=str(user_data.get("created_at", "")),
        )
    return None


def login_user(email: str, password: str) -> AuthUser | None:
    """Authenticate and set session state."""
    user = verify_credentials(email, password)
    if user:
        st.session_state[AUTH_KEY] = True
        st.session_state[USER_KEY] = {
            "email": user.email,
            "name": user.name,
            "role": user.role,
        }
        return user
    return None


def logout_user() -> None:
    """Clear authentication state."""
    st.session_state[AUTH_KEY] = False
    st.session_state[USER_KEY] = None


def is_authenticated() -> bool:
    """Check if user is authenticated."""
    return st.session_state.get(AUTH_KEY, False)


def get_current_user() -> dict[str, Any] | None:
    """Get current user info."""
    return st.session_state.get(USER_KEY)


def require_auth() -> bool:
    """Decorator-like function to require authentication.
    Returns True if authenticated, False otherwise and shows login.
    """
    if not is_authenticated():
        render_login_page()
        return False
    return True


def render_login_page() -> None:
    """Render the login/register page."""
    from ui.theme import hero, card, safety_notice, inject_theme
    inject_theme()

    hero(
        "MedVerify AI",
        "Evidence-based medicine verification and safety screening for the Indian market.",
        "Clinical screening aid"
    )

    tab_login, tab_register = st.tabs(["Login", "Register"])

    with tab_login:
        with st.form("login_form"):
            st.subheader("Sign in")
            email = st.text_input("Email", placeholder="you@example.com")
            password = st.text_input("Password", type="password")
            submitted = st.form_submit_button("Sign in", width="stretch", type="primary")
            if submitted:
                user = login_user(email, password)
                if user:
                    st.success(f"Welcome back, {user.name}!")
                    st.rerun()
                else:
                    st.error("Invalid email or password.")

    with tab_register:
        with st.form("register_form"):
            st.subheader("Create account")
            reg_name = st.text_input("Full name", placeholder="Dr. Jane Smith")
            reg_email = st.text_input("Email", placeholder="you@example.com")
            reg_password = st.text_input("Password", type="password", help="At least 8 characters")
            reg_confirm = st.text_input("Confirm password", type="password")
            reg_age = st.number_input("Age (optional)", min_value=1, max_value=120, value=30, step=1)
            submitted = st.form_submit_button("Create account", width="stretch", type="primary")
            if submitted:
                if reg_password != reg_confirm:
                    st.error("Passwords do not match.")
                elif len(reg_password) < 8:
                    st.error("Password must be at least 8 characters.")
                elif not reg_email or not reg_name:
                    st.error("Email and name are required.")
                else:
                    user = create_user(reg_email, reg_password, reg_name, age=reg_age)
                    if user:
                        st.success("Account created! Please sign in.")
                    else:
                        st.error("Account already exists or could not be created.")

    safety_notice(
        "MedVerify AI performs preliminary, evidence-based screening only. "
        "It does not authorize medicine substitution, does not provide dosing "
        "advice, and cannot establish that a medicine is safe. Always consult "
        "the prescribing doctor or a registered pharmacist."
    )


def render_user_menu() -> None:
    """Render user menu in sidebar."""
    user = get_current_user()
    if not user:
        return

    with st.sidebar:
        st.divider()
        st.caption(f"Signed in as **{user['name']}** ({user['email']})")
        if st.button("Sign out", width="stretch"):
            logout_user()
            st.rerun()
