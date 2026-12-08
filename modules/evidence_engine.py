"""Centralized evidence retrieval with provenance and local caching.

Every retrieved fact carries a source name, URL, retrieval timestamp and
extracted text.  Network failures degrade gracefully; they never become a
"safe" result.
"""

from __future__ import annotations

import json
import threading
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from config import settings
from services import openfda

_CACHE_PATH: Path = settings.cache_dir / "evidence_cache.json"
_LOCK = threading.Lock()


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _load_cache() -> dict[str, Any]:
    if not _CACHE_PATH.exists():
        return {}
    try:
        return json.loads(_CACHE_PATH.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}


def _save_cache(cache: dict[str, Any]) -> None:
    try:
        _CACHE_PATH.parent.mkdir(parents=True, exist_ok=True)
        _CACHE_PATH.write_text(json.dumps(cache, indent=2), encoding="utf-8")
    except OSError:
        pass


def clear_cache() -> None:
    with _LOCK:
        _save_cache({})


def _cache_get(key: str) -> dict[str, Any] | None:
    cache = _load_cache()
    entry = cache.get(key)
    if not entry:
        return None
    timestamp = entry.get("_cached_at", 0)
    ttl = max(settings.evidence_cache_seconds, 0)
    if ttl and time.time() - float(timestamp) > ttl:
        return None
    return entry.get("payload")


def _cache_put(key: str, payload: dict[str, Any]) -> None:
    with _LOCK:
        cache = _load_cache()
        cache[key] = {"_cached_at": time.time(), "payload": payload}
        _save_cache(cache)


def _normalise_labels(result: dict[str, Any], ingredient: str) -> list[dict[str, Any]]:
    labels = []
    for item in result.get("results", []) or []:
        labels.append(
            {
                "source_name": "openFDA",
                "source_type": "official_regulatory_label_us",
                "ingredient": ingredient,
                "effective_time": item.get("effective_time"),
                "source_url": item.get("source_url"),
                "boxed_warning": item.get("boxed_warning", []),
                "warnings": item.get("warnings", []),
                "precautions": item.get("precautions", []),
                "contraindications": item.get("contraindications", []),
                "adverse_reactions": item.get("adverse_reactions", []),
                "drug_interactions": item.get("drug_interactions", []),
                "dosage_administration": item.get("dosage_administration", []),
                "indications": item.get("indications", []),
            }
        )
    return labels


def retrieve_openfda(ingredient: str, limit: int = 5, force: bool = False) -> dict[str, Any]:
    key = f"openfda:{ingredient.strip().lower()}:{limit}"
    if not force:
        cached = _cache_get(key)
        if cached is not None:
            cached = dict(cached)
            cached["cache_hit"] = True
            return cached

    if not settings.enable_network_evidence or not settings.openfda_enabled:
        return {
            "ingredient": ingredient,
            "status": "disabled",
            "labels": [],
            "message": "Network evidence retrieval is disabled in configuration.",
            "retrieved_at": _now_iso(),
        }

    try:
        result = openfda.search_openfda(ingredient, limit=limit)
    except Exception as error:  # pragma: no cover - defensive
        result = {"status": "error", "message": str(error), "results": []}

    if not isinstance(result, dict):
        result = {"status": "error", "message": "Invalid evidence response", "results": []}

    status = result.get("status")
    labels = _normalise_labels(result, ingredient) if status == "success" else []
    payload = {
        "ingredient": ingredient,
        "status": "success" if labels else ("no_labels" if status in {"success", "no_results"} else status),
        "labels": labels,
        "source_name": "openFDA",
        "source_url": "https://api.fda.gov/drug/label.json",
        "retrieved_at": result.get("retrieved_at") or _now_iso(),
        "message": result.get("message"),
        "cache_hit": False,
    }
    _cache_put(key, payload)
    return payload


def retrieve_evidence(
    ingredients: list[str],
    limit: int = 5,
    force: bool = False,
) -> dict[str, Any]:
    """Retrieve label evidence for every ingredient and summarize coverage."""
    evidence: list[dict[str, Any]] = []
    sources: dict[str, dict[str, Any]] = {
        "openFDA": {
            "name": "openFDA",
            "type": "official_regulatory_label_us",
            "status": "not_queried",
            "url": "https://api.fda.gov/drug/label.json",
        }
    }

    for ingredient in ingredients or []:
        result = retrieve_openfda(ingredient, limit=limit, force=force)
        evidence.append(result)
        if result.get("status") == "success":
            sources["openFDA"]["status"] = "available"
        elif result.get("status") in {"error", "unavailable"}:
            sources["openFDA"]["status"] = "unavailable"
        elif result.get("status") == "disabled":
            sources["openFDA"]["status"] = "disabled"

    with_evidence = [item for item in evidence if item.get("labels")]
    unavailable = [item["ingredient"] for item in evidence if not item.get("labels")]

    if not settings.enable_network_evidence:
        status = "disabled"
    elif with_evidence and unavailable:
        status = "partial"
    elif with_evidence:
        status = "completed"
    else:
        status = "unavailable"

    return {
        "status": status,
        "evidence": evidence,
        "sources": list(sources.values()),
        "ingredients_without_evidence": unavailable,
        "labels_retrieved": sum(len(item.get("labels", [])) for item in evidence),
        "retrieved_at": _now_iso(),
        "coverage_note": (
            "openFDA labels are US regulatory sources and may not describe the Indian "
            "product. Missing evidence is not evidence of safety."
        ),
    }


def summarize_evidence(evidence: list[dict[str, Any]]) -> dict[str, Any]:
    labels = [label for item in evidence for label in item.get("labels", [])]
    return {
        "ingredients_checked": len(evidence),
        "labels_retrieved": len(labels),
        "sources": sorted({label.get("source_name", "Unknown") for label in labels}),
        "retrieved_at": _now_iso(),
    }
