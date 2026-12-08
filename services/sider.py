"""SIDER adverse-reaction source adapter.

SIDER does not provide a stable public query API.  This adapter therefore
returns an explicit ``unavailable`` status unless a local, licensed SIDER export
is supplied.  It never invents adverse-reaction frequencies.
"""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

_BASE_DIR = Path(__file__).resolve().parent.parent
_LOCAL_EXPORT = Path(
    os.getenv("MEDVERIFY_SIDER_PATH", str(_BASE_DIR / "data" / "sider_export.json"))
)


def search_sider(drug_name: str) -> dict[str, Any]:
    if not drug_name or not str(drug_name).strip():
        return {"status": "invalid_input", "results": [], "total_results": 0}

    if not _LOCAL_EXPORT.exists():
        return {
            "status": "unavailable",
            "database": "SIDER",
            "searched_name": drug_name,
            "results": [],
            "total_results": 0,
            "message": (
                "No local SIDER export is configured. SIDER is not queried because it "
                "has no stable public API. Frequencies are not fabricated."
            ),
        }

    try:
        payload = json.loads(_LOCAL_EXPORT.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as error:
        return {
            "status": "error",
            "database": "SIDER",
            "searched_name": drug_name,
            "results": [],
            "total_results": 0,
            "message": str(error),
        }

    key = str(drug_name).strip().lower()
    records = payload.get(key, []) if isinstance(payload, dict) else []
    results = [
        {
            "database": "SIDER",
            "drug": drug_name,
            "reaction": item.get("reaction") if isinstance(item, dict) else str(item),
            "frequency": item.get("frequency") if isinstance(item, dict) else None,
            "source": "Local SIDER export (if supplied)",
        }
        for item in records
    ]
    return {
        "status": "success" if results else "no_results",
        "database": "SIDER",
        "searched_name": drug_name,
        "results": results,
        "total_results": len(results),
        "message": "Frequency values are shown only when explicitly present in the local export.",
    }


if __name__ == "__main__":
    print(search_sider(input("Drug name: ")))
