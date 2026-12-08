"""Database engine, schema creation, seeding and session helpers."""

from __future__ import annotations

import csv
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterator

from sqlalchemy import create_engine, func, select
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker

from config import settings
from database import models
from modules import drug_normalizer as dn
from modules.medicine_parser import parse_composition

_engine: Engine | None = None
_session_factory: sessionmaker[Session] | None = None
_engine_url: str | None = None


def _connect_args(url: str) -> dict:
    if url.startswith("sqlite"):
        return {"check_same_thread": False}
    return {}


def get_engine(url: str | None = None) -> Engine:
    """Return a cached SQLAlchemy engine (re-created if the URL changes)."""
    global _engine, _session_factory, _engine_url
    target = url or settings.db_url
    if _engine is None or _engine_url != target:
        if _engine is not None:
            _engine.dispose()
        _engine = create_engine(
            target,
            future=True,
            pool_pre_ping=True,
            connect_args=_connect_args(target),
        )
        _session_factory = sessionmaker(bind=_engine, expire_on_commit=False, class_=Session)
        _engine_url = target
    return _engine


def get_session_factory() -> sessionmaker[Session]:
    get_engine()
    assert _session_factory is not None
    return _session_factory


def get_session() -> Session:
    return get_session_factory()()


@contextmanager
def session_scope() -> Iterator[Session]:
    session = get_session()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()


def reset_engine(url: str | None = None) -> None:
    """Dispose the current engine; mainly used by tests."""
    global _engine, _session_factory, _engine_url
    if _engine is not None:
        _engine.dispose()
    _engine = None
    _session_factory = None
    _engine_url = None
    if url:
        get_engine(url)


# ---------------------------------------------------------------------------
# Schema creation
# ---------------------------------------------------------------------------

def init_db(url: str | None = None, seed: bool = True) -> None:
    engine = get_engine(url)
    models.Base.metadata.create_all(engine)
    if seed:
        seed_catalog_if_empty()


def ensure_database() -> None:
    """Idempotent startup helper used by the Streamlit app."""
    init_db()


def catalogue_count() -> int:
    try:
        with session_scope() as session:
            return int(session.scalar(select(func.count(models.Medicine.id))) or 0)
    except Exception:
        return 0


# ---------------------------------------------------------------------------
# CSV seeding
# ---------------------------------------------------------------------------

def _get_or_create_source(session: Session) -> models.MedicineSource:
    name = "medicinenutri.com imported dataset"
    source = session.scalar(
        select(models.MedicineSource).where(models.MedicineSource.name == name)
    )
    if source is None:
        source = models.MedicineSource(
            name=name,
            source_type="unverified_third_party_dataset",
            url="https://medicinenutri.com/",
            retrieved_at=datetime.now(timezone.utc),
            notes=(
                "Imported Indian medicine dataset supplied with the project. "
                "Records are not independently clinically verified and must not "
                "be treated as an authoritative regulatory registry."
            ),
        )
        session.add(source)
        session.flush()
    return source


def seed_catalog_if_empty(csv_path: Path | None = None) -> int:
    """Populate the normalized catalogue from the local CSV if it is empty."""
    path = Path(csv_path or settings.legacy_csv_path)
    if not path.exists():
        return 0

    with session_scope() as session:
        existing = int(session.scalar(select(func.count(models.Medicine.id))) or 0)
        if existing:
            return 0
        return _seed_catalog(session, path)


def _seed_catalog(session: Session, path: Path) -> int:
    source = _get_or_create_source(session)
    manufacturers: dict[str, models.Manufacturer] = {}
    forms: dict[str, models.DosageForm] = {}
    ingredients: dict[str, models.ActiveIngredient] = {}
    seen: set[tuple[str, str]] = set()
    imported = 0

    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        for row in reader:
            brand = (row.get("brand") or "").strip()
            if not brand:
                continue

            normalized_brand = dn.normalize_brand(brand)
            if not normalized_brand:
                continue

            manufacturer_name = (row.get("maker") or "").strip() or None
            manufacturer_key = dn.normalize_text(manufacturer_name) if manufacturer_name else None
            dedupe_key = (normalized_brand, manufacturer_key or "")
            if dedupe_key in seen:
                continue
            seen.add(dedupe_key)

            manufacturer = None
            if manufacturer_key:
                manufacturer = manufacturers.get(manufacturer_key)
                if manufacturer is None:
                    manufacturer = models.Manufacturer(
                        name=manufacturer_name or "Unknown",
                        normalized_name=manufacturer_key,
                    )
                    session.add(manufacturer)
                    session.flush()
                    manufacturers[manufacturer_key] = manufacturer

            form_name = (row.get("form") or "").strip() or None
            dosage_form = None
            form_key = dn.normalize_dosage_form(form_name) if form_name else None
            if form_key:
                dosage_form = forms.get(form_key)
                if dosage_form is None:
                    dosage_form = models.DosageForm(
                        name=form_name or form_key,
                        normalized_name=form_key,
                    )
                    session.add(dosage_form)
                    session.flush()
                    forms[form_key] = dosage_form

            composition_text = (row.get("composition") or "").strip()
            parsed = parse_composition(composition_text)
            release_type = dn.infer_release_from_text(
                " ".join(filter(None, [brand, form_name or "", composition_text]))
            )
            route = dn.infer_route_from_form(form_name)
            source_url = (row.get("page") or "").strip() or None

            medicine = models.Medicine(
                brand_name=brand,
                normalized_brand=normalized_brand,
                generic_name=None,
                dosage_form_id=dosage_form.id if dosage_form else None,
                manufacturer_id=manufacturer.id if manufacturer else None,
                strength_text="; ".join(parsed["strengths"]) or None,
                route=route,
                release_type=release_type,
                source_id=source.id,
                source_url=source_url,
                verified=False,
                verification_status="unverified_imported_dataset",
            )
            session.add(medicine)
            session.flush()

            session.add(
                models.MedicineAlias(
                    medicine_id=medicine.id,
                    alias=brand,
                    normalized_alias=normalized_brand,
                )
            )

            for position, item in enumerate(parsed["composition"]):
                canonical = item.get("canonical_ingredient") or dn.canonical_ingredient(
                    item.get("ingredient", "")
                )
                if not canonical:
                    continue
                ingredient = ingredients.get(canonical)
                if ingredient is None:
                    ingredient = models.ActiveIngredient(
                        name=item.get("base_ingredient") or item.get("ingredient") or canonical,
                        normalized_name=canonical,
                    )
                    session.add(ingredient)
                    session.flush()
                    ingredients[canonical] = ingredient

                strength = item.get("strength") or {}
                session.add(
                    models.MedicineComposition(
                        medicine_id=medicine.id,
                        ingredient_id=ingredient.id,
                        ingredient_name=item.get("ingredient") or canonical,
                        canonical_name=canonical,
                        salt_form=item.get("salt_form"),
                        strength_value=strength.get("value"),
                        strength_unit=strength.get("unit"),
                        normalized_value=strength.get("normalized_value"),
                        normalized_unit=strength.get("normalized_unit"),
                        dimension=strength.get("dimension"),
                        denominator_value=strength.get("denominator_value"),
                        denominator_unit=strength.get("denominator_unit"),
                        position=position,
                    )
                )

            imported += 1

    return imported


# ---------------------------------------------------------------------------
# Legacy compatibility helpers
# ---------------------------------------------------------------------------

def get_connection() -> sqlite3.Connection:
    """Legacy sqlite helper retained for older scripts."""
    if not settings.db_url.startswith("sqlite"):
        raise RuntimeError("get_connection() only supports SQLite databases.")
    return sqlite3.connect(settings.db_path)


def create_tables() -> None:
    """Create all normalized tables (legacy name retained)."""
    init_db()


if __name__ == "__main__":
    ensure_database()
    print(f"Database ready. Catalogue records: {catalogue_count()}")
