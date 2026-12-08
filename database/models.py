"""SQLAlchemy ORM models for MedVerify AI.

The legacy ``medicines`` SQLite table is intentionally left untouched for
backward compatibility.  The normalized catalogue lives in the tables below
and is populated from the same local CSV, preserving provenance and the
``verified = 0`` status of the imported dataset.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from sqlalchemy import (
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    JSON,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Base(DeclarativeBase):
    pass


class MedicineSource(Base):
    __tablename__ = "medicine_sources"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    source_type: Mapped[str] = mapped_column(String(64), default="imported_dataset")
    url: Mapped[str | None] = mapped_column(Text)
    retrieved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    notes: Mapped[str | None] = mapped_column(Text)

    medicines: Mapped[list["Medicine"]] = relationship(back_populates="source")


class Manufacturer(Base):
    __tablename__ = "manufacturers"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    normalized_name: Mapped[str] = mapped_column(String(255), nullable=False, index=True)

    __table_args__ = (UniqueConstraint("normalized_name", name="uq_manufacturer_normalized"),)

    medicines: Mapped[list["Medicine"]] = relationship(back_populates="manufacturer")


class ActiveIngredient(Base):
    __tablename__ = "active_ingredients"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    normalized_name: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    drug_class: Mapped[str | None] = mapped_column(String(255))
    source_url: Mapped[str | None] = mapped_column(Text)

    __table_args__ = (UniqueConstraint("normalized_name", name="uq_ingredient_normalized"),)

    compositions: Mapped[list["MedicineComposition"]] = relationship(back_populates="ingredient")


class DosageForm(Base):
    __tablename__ = "dosage_forms"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(128), nullable=False)
    normalized_name: Mapped[str] = mapped_column(String(128), nullable=False, unique=True, index=True)


class Medicine(Base):
    __tablename__ = "medicine_catalog"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    legacy_id: Mapped[int | None] = mapped_column(Integer, index=True)
    brand_name: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    normalized_brand: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    generic_name: Mapped[str | None] = mapped_column(String(500))
    dosage_form_id: Mapped[int | None] = mapped_column(ForeignKey("dosage_forms.id"))
    manufacturer_id: Mapped[int | None] = mapped_column(ForeignKey("manufacturers.id"))
    strength_text: Mapped[str | None] = mapped_column(String(255))
    route: Mapped[str | None] = mapped_column(String(64))
    release_type: Mapped[str | None] = mapped_column(String(64))
    source_id: Mapped[int | None] = mapped_column(ForeignKey("medicine_sources.id"))
    source_url: Mapped[str | None] = mapped_column(Text)
    verified: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    verification_status: Mapped[str] = mapped_column(
        String(64), default="unverified_imported_dataset", nullable=False
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow
    )

    dosage_form: Mapped[DosageForm | None] = relationship()
    manufacturer: Mapped[Manufacturer | None] = relationship(back_populates="medicines")
    source: Mapped[MedicineSource | None] = relationship(back_populates="medicines")
    compositions: Mapped[list["MedicineComposition"]] = relationship(
        back_populates="medicine", cascade="all, delete-orphan", order_by="MedicineComposition.position"
    )
    aliases: Mapped[list["MedicineAlias"]] = relationship(
        back_populates="medicine", cascade="all, delete-orphan"
    )

    __table_args__ = (
        Index("ix_medicine_brand_manufacturer", "normalized_brand", "manufacturer_id"),
    )


class MedicineComposition(Base):
    __tablename__ = "medicine_compositions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    medicine_id: Mapped[int] = mapped_column(ForeignKey("medicine_catalog.id"), index=True)
    ingredient_id: Mapped[int | None] = mapped_column(ForeignKey("active_ingredients.id"))
    ingredient_name: Mapped[str] = mapped_column(String(255), nullable=False)
    canonical_name: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    salt_form: Mapped[str | None] = mapped_column(String(128))
    strength_value: Mapped[float | None] = mapped_column(Float)
    strength_unit: Mapped[str | None] = mapped_column(String(32))
    normalized_value: Mapped[float | None] = mapped_column(Float)
    normalized_unit: Mapped[str | None] = mapped_column(String(32))
    dimension: Mapped[str | None] = mapped_column(String(32))
    denominator_value: Mapped[float | None] = mapped_column(Float)
    denominator_unit: Mapped[str | None] = mapped_column(String(32))
    position: Mapped[int] = mapped_column(Integer, default=0)

    medicine: Mapped[Medicine] = relationship(back_populates="compositions")
    ingredient: Mapped[ActiveIngredient | None] = relationship(back_populates="compositions")


class MedicineAlias(Base):
    __tablename__ = "medicine_aliases"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    medicine_id: Mapped[int] = mapped_column(ForeignKey("medicine_catalog.id"), index=True)
    alias: Mapped[str] = mapped_column(String(255), nullable=False)
    normalized_alias: Mapped[str] = mapped_column(String(255), nullable=False, index=True)

    medicine: Mapped[Medicine] = relationship(back_populates="aliases")


class ProductIdentifier(Base):
    __tablename__ = "product_identifiers"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    medicine_id: Mapped[int | None] = mapped_column(ForeignKey("medicine_catalog.id"))
    id_type: Mapped[str] = mapped_column(String(64), nullable=False)  # gtin, barcode, sku
    id_value: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    source: Mapped[str | None] = mapped_column(String(255))

    __table_args__ = (UniqueConstraint("id_type", "id_value", name="uq_product_identifier"),)


class EvidenceRecord(Base):
    __tablename__ = "evidence_records"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    medicine_id: Mapped[int | None] = mapped_column(ForeignKey("medicine_catalog.id"))
    ingredient: Mapped[str | None] = mapped_column(String(255), index=True)
    evidence_type: Mapped[str] = mapped_column(String(64), nullable=False)
    source_name: Mapped[str] = mapped_column(String(255), nullable=False)
    source_url: Mapped[str | None] = mapped_column(Text)
    retrieved_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    publication_date: Mapped[str | None] = mapped_column(String(64))
    extracted_text: Mapped[str | None] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(64), default="retrieved")
    payload: Mapped[dict[str, Any] | None] = mapped_column(JSON)


class Patient(Base):
    __tablename__ = "patients"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    external_ref: Mapped[str | None] = mapped_column(String(128), index=True)
    age: Mapped[int | None] = mapped_column(Integer)
    allergies: Mapped[list[str] | None] = mapped_column(JSON)
    current_medications: Mapped[list[str] | None] = mapped_column(JSON)
    medical_conditions: Mapped[list[str] | None] = mapped_column(JSON)
    pregnancy_status: Mapped[str | None] = mapped_column(String(64))
    breastfeeding: Mapped[str | None] = mapped_column(String(64))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow
    )


class VerificationSession(Base):
    __tablename__ = "verification_sessions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    session_uuid: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    patient_id: Mapped[int | None] = mapped_column(ForeignKey("patients.id"))
    workflow: Mapped[str] = mapped_column(String(64), default="manual")
    prescribed_medicine_id: Mapped[int | None] = mapped_column(ForeignKey("medicine_catalog.id"))
    alternative_medicine_id: Mapped[int | None] = mapped_column(ForeignKey("medicine_catalog.id"))
    prescribed_text: Mapped[str | None] = mapped_column(String(255))
    alternative_text: Mapped[str | None] = mapped_column(String(255))
    screening_classification: Mapped[str | None] = mapped_column(String(128))
    status: Mapped[str] = mapped_column(String(64), default="completed")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)

    patient: Mapped[Patient | None] = relationship()
    results: Mapped[list["VerificationResult"]] = relationship(
        back_populates="session", cascade="all, delete-orphan"
    )


class VerificationResult(Base):
    __tablename__ = "verification_results"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    session_id: Mapped[int] = mapped_column(ForeignKey("verification_sessions.id"), index=True)
    result: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    session: Mapped[VerificationSession] = relationship(back_populates="results")


class AuditLog(Base):
    __tablename__ = "audit_logs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)
    action: Mapped[str] = mapped_column(String(128), nullable=False, index=True)
    actor: Mapped[str | None] = mapped_column(String(128))
    details: Mapped[dict[str, Any] | None] = mapped_column(JSON)


class ReviewTask(Base):
    __tablename__ = "review_tasks"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    session_id: Mapped[int] = mapped_column(ForeignKey("verification_sessions.id"), index=True)
    status: Mapped[str] = mapped_column(String(64), default="pending")
    reviewer: Mapped[str | None] = mapped_column(String(128))
    comments: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow
    )


class Pharmacy(Base):
    __tablename__ = "pharmacies"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    pharmacy_id: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    chain: Mapped[str | None] = mapped_column(String(128))
    address: Mapped[str | None] = mapped_column(Text)
    city: Mapped[str | None] = mapped_column(String(128), index=True)
    state: Mapped[str | None] = mapped_column(String(128), index=True)
    pincode: Mapped[str | None] = mapped_column(String(10))
    latitude: Mapped[float | None] = mapped_column(Float)
    longitude: Mapped[float | None] = mapped_column(Float)
    phone: Mapped[str | None] = mapped_column(String(32))
    email: Mapped[str | None] = mapped_column(String(255))
    is_24h: Mapped[bool] = mapped_column(Boolean, default=False)
    has_delivery: Mapped[bool] = mapped_column(Boolean, default=False)
    jan_aushadhi: Mapped[bool] = mapped_column(Boolean, default=False)
    license_number: Mapped[str | None] = mapped_column(String(64))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    prices: Mapped[list["PharmacyPrice"]] = relationship(
        back_populates="pharmacy", cascade="all, delete-orphan"
    )


class PharmacyPrice(Base):
    __tablename__ = "pharmacy_prices"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    pharmacy_id: Mapped[int] = mapped_column(ForeignKey("pharmacies.id"), index=True)
    medicine_name: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    form: Mapped[str | None] = mapped_column(String(64))
    price_inr: Mapped[float | None] = mapped_column(Float)
    mrp_inr: Mapped[float | None] = mapped_column(Float)
    discount_percent: Mapped[float | None] = mapped_column(Float)
    in_stock: Mapped[bool] = mapped_column(Boolean, default=True)
    quantity_available: Mapped[int | None] = mapped_column(Integer)
    last_updated: Mapped[str | None] = mapped_column(String(32))

    pharmacy: Mapped[Pharmacy] = relationship(back_populates="prices")


class WHOEssentialMedicine(Base):
    __tablename__ = "who_essential_medicines"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    category: Mapped[str | None] = mapped_column(String(255))
    formulation: Mapped[str | None] = mapped_column(String(255))
    strength: Mapped[str | None] = mapped_column(String(128))
    route: Mapped[str | None] = mapped_column(String(64))
    age_group: Mapped[str | None] = mapped_column(String(64))
    notes: Mapped[str | None] = mapped_column(Text)
    year: Mapped[int] = mapped_column(Integer, default=2023)
