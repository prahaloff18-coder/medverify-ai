"""Status and orchestration for external clinical evidence sources."""

from __future__ import annotations

from typing import Any

from config import settings
from modules import evidence_engine
from services import openfda, pubchem, rxnorm, sider


def source_status() -> list[dict[str, Any]]:
    return [
        {
            "name": "Local medicine catalogue",
            "type": "unverified_third_party_dataset",
            "status": "available",
            "note": "Imported Indian medicine dataset; records are not clinically verified.",
        },
        {
            "name": "openFDA drug labels",
            "type": "official_regulatory_label_us",
            "status": "enabled" if settings.enable_network_evidence and settings.openfda_enabled else "disabled",
            "note": "US label evidence; may not describe Indian products.",
        },
        {
            "name": "RxNorm",
            "type": "terminology_database_us",
            "status": "enabled" if settings.enable_network_evidence and settings.rxnorm_enabled else "disabled",
            "note": "Normalization/terminology support, not Indian brand verification.",
        },
        {
            "name": "PubChem",
            "type": "chemical_database",
            "status": "enabled" if settings.enable_network_evidence and settings.pubchem_enabled else "disabled",
            "note": "Chemical identifiers only; no clinical equivalence.",
        },
        {
            "name": "SIDER",
            "type": "adverse_reaction_database",
            "status": "local_export_optional",
            "note": "No stable public API; frequencies are never fabricated.",
        },
    ]


def retrieve_evidence(ingredients: list[str], limit: int = 5, force: bool = False) -> dict[str, Any]:
    return evidence_engine.retrieve_evidence(ingredients, limit=limit, force=force)


def terminology_lookup(name: str) -> dict[str, Any]:
    """Look up terminology without treating it as Indian product verification."""
    if not settings.enable_network_evidence:
        return {"status": "disabled", "results": []}
    output: dict[str, Any] = {"query": name, "rxnorm": None, "pubchem": None, "sider": None}
    if settings.rxnorm_enabled:
        output["rxnorm"] = rxnorm.search_rxnorm(name)
    if settings.pubchem_enabled:
        output["pubchem"] = pubchem.search_pubchem(name)
    output["sider"] = sider.search_sider(name)
    return output


def openfda_lookup(name: str, limit: int = 5) -> dict[str, Any]:
    if not settings.enable_network_evidence or not settings.openfda_enabled:
        return {"status": "disabled", "results": []}
    return openfda.search_openfda(name, limit=limit)
