"""Central configuration for MedVerify AI.

All runtime settings are read from environment variables (optionally loaded
from a local ``.env`` file).  Nothing in this module logs or prints secrets.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent

# Load .env once.  Existing environment variables always win.
load_dotenv(BASE_DIR / ".env", override=False)


def _env_bool(name: str, default: bool) -> bool:
    raw = os.getenv(name)
    if raw is None:
        return default
    return raw.strip().lower() in {"1", "true", "yes", "on"}


def _env_int(name: str, default: int) -> int:
    raw = os.getenv(name)
    if raw is None or not raw.strip():
        return default
    try:
        return int(raw)
    except ValueError:
        return default


def _env_path(name: str, default: Path) -> Path:
    raw = os.getenv(name)
    if not raw:
        return default
    path = Path(raw).expanduser()
    return path if path.is_absolute() else (BASE_DIR / path)


@dataclass(frozen=True)
class Settings:
    """Immutable application settings."""

    base_dir: Path = BASE_DIR
    data_dir: Path = BASE_DIR / "data"
    database_dir: Path = BASE_DIR / "database"
    uploads_dir: Path = _env_path("MEDVERIFY_UPLOADS_DIR", BASE_DIR / "uploads")
    reports_dir: Path = _env_path("MEDVERIFY_REPORTS_DIR", BASE_DIR / "reports")
    logs_dir: Path = _env_path("MEDVERIFY_LOGS_DIR", BASE_DIR / "logs")
    cache_dir: Path = _env_path("MEDVERIFY_CACHE_DIR", BASE_DIR / "cache")

    db_url: str = (
        os.getenv("MEDVERIFY_DB_URL")
        or f"sqlite:///{(BASE_DIR / 'database' / 'medicines.db').as_posix()}"
    )
    legacy_csv_path: Path = BASE_DIR / "data" / "medicines.csv"

    ai_provider: str = os.getenv("MEDVERIFY_AI_PROVIDER") or "litert_lm"
    medgemma_model_path: Path = _env_path(
        "MEDVERIFY_MEDGEMMA_MODEL_PATH",
        Path.home()
        / ".litert-lm"
        / "cache"
        / "huggingface"
        / "litert-community"
        / "medgemma-2-e4b-it-litert-lm"
        / "medgemma-2-e4b-it.litertlm",
    )
    ai_enabled: bool = _env_bool("MEDVERIFY_AI_ENABLED", True)
    ai_timeout_seconds: int = _env_int("MEDVERIFY_AI_TIMEOUT_SECONDS", 300)

    gemini_api_key: str | None = field(
        default_factory=lambda: os.getenv("GEMINI_API_KEY") or None,
        repr=False,
    )
    gemini_model: str = os.getenv("GEMINI_MODEL") or "gemini-2.0-flash"

    enable_network_evidence: bool = _env_bool("MEDVERIFY_ENABLE_NETWORK", True)
    http_timeout_seconds: int = _env_int("MEDVERIFY_HTTP_TIMEOUT_SECONDS", 20)
    evidence_cache_seconds: int = _env_int(
        "MEDVERIFY_EVIDENCE_CACHE_SECONDS", 60 * 60 * 24
    )
    openfda_enabled: bool = _env_bool("MEDVERIFY_OPENFDA_ENABLED", True)
    rxnorm_enabled: bool = _env_bool("MEDVERIFY_RXNORM_ENABLED", True)
    pubchem_enabled: bool = _env_bool("MEDVERIFY_PUBCHEM_ENABLED", True)

    max_upload_mb: int = _env_int("MEDVERIFY_MAX_UPLOAD_MB", 15)
    ocr_enabled: bool = _env_bool("MEDVERIFY_OCR_ENABLED", True)
    ocr_languages: tuple[str, ...] = tuple(
        item.strip()
        for item in os.getenv("MEDVERIFY_OCR_LANGUAGES", "en").split(",")
        if item.strip()
    )
    ocr_gpu: bool = _env_bool("MEDVERIFY_OCR_GPU", False)

    session_retention_days: int = _env_int("MEDVERIFY_SESSION_RETENTION_DAYS", 365)
    log_level: str = os.getenv("MEDVERIFY_LOG_LEVEL") or "INFO"

    app_name: str = "MedVerify AI"
    app_version: str = "2.0.0"
    schema_version: str = "2.0"

    @property
    def db_path(self) -> Path:
        """Return the SQLite file path when a SQLite URL is configured."""
        prefix = "sqlite:///"
        if self.db_url.startswith(prefix):
            return Path(self.db_url[len(prefix) :])
        return self.database_dir / "medicines.db"


settings = Settings()

# Ensure writable application directories exist.
for _directory in (
    settings.uploads_dir,
    settings.reports_dir,
    settings.logs_dir,
    settings.cache_dir,
    settings.data_dir,
    settings.database_dir,
):
    _directory.mkdir(parents=True, exist_ok=True)


# Central safety language.  Reused by the UI and reports so the product never
# presents an attribute match as a clinical guarantee.
SAFETY_DISCLAIMER = (
    "MedVerify AI performs preliminary, evidence-based screening only. "
    "It does not authorize medicine substitution, does not provide dosing "
    "advice, and cannot establish that a medicine is safe. Absence of a "
    "detected concern is not evidence of safety. Always consult the "
    "prescribing doctor or a registered pharmacist."
)

SUBSTITUTION_WARNING = (
    "Do not start, stop, replace or change any medicine based on this report."
)

DATA_PROVENANCE_WARNING = (
    "The local Indian medicine catalogue is an imported, unverified dataset "
    "and is not an authoritative regulatory registry. Evidence retrieved from "
    "US sources (for example openFDA) may not describe the Indian product."
)
