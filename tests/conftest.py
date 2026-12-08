"""Shared pytest configuration.

The test suite always runs against an isolated temporary SQLite database and
never calls external services or the optional AI/OCR runtime.
"""

from __future__ import annotations

import os
import tempfile
from pathlib import Path

_TMP = Path(tempfile.mkdtemp(prefix="medverify_tests_"))
os.environ["MEDVERIFY_DB_URL"] = f"sqlite:///{(_TMP / 'test.db').as_posix()}"
os.environ["MEDVERIFY_ENABLE_NETWORK"] = "false"
os.environ["MEDVERIFY_AI_ENABLED"] = "false"
os.environ["MEDVERIFY_OCR_ENABLED"] = "false"
os.environ["MEDVERIFY_UPLOADS_DIR"] = str(_TMP / "uploads")
os.environ["MEDVERIFY_REPORTS_DIR"] = str(_TMP / "reports")
os.environ["MEDVERIFY_CACHE_DIR"] = str(_TMP / "cache")
os.environ["MEDVERIFY_LOGS_DIR"] = str(_TMP / "logs")

import pytest  # noqa: E402

from database.db import init_db, reset_engine  # noqa: E402


@pytest.fixture(scope="session", autouse=True)
def database() -> None:
    reset_engine(os.environ["MEDVERIFY_DB_URL"])
    init_db(seed=True)
    yield
    reset_engine()


@pytest.fixture()
def patient() -> dict:
    return {
        "age": 34,
        "allergies": ["Penicillin"],
        "current_medications": [],
        "medical_conditions": [],
        "pregnancy_status": None,
        "breastfeeding": None,
    }


@pytest.fixture()
def sample_evidence() -> list[dict]:
    return [
        {
            "ingredient": "Amoxicillin",
            "status": "success",
            "labels": [
                {
                    "source_name": "openFDA",
                    "source_url": "https://example.org/label/amoxicillin",
                    "effective_time": "20240101",
                    "boxed_warning": ["Serious hypersensitivity reactions have been reported."],
                    "warnings": ["Use with caution in patients with renal impairment."],
                    "precautions": [],
                    "contraindications": ["History of penicillin hypersensitivity."],
                    "adverse_reactions": ["Diarrhea", "Nausea"],
                    "drug_interactions": ["Warfarin may increase the risk of bleeding."],
                    "dosage_administration": [],
                    "indications": [],
                }
            ],
        },
        {
            "ingredient": "Clavulanic acid",
            "status": "no_labels",
            "labels": [],
        },
    ]
