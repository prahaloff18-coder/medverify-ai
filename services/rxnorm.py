
import requests

BASE_URL = "https://rxnav.nlm.nih.gov/REST"

TIMEOUT = 30

HEADERS = {
    "Accept": "application/json",
    "User-Agent": "MedVerifyAI/1.0"
}

TYPE_PRIORITY = {
    "IN": 1,
    "PIN": 2,
    "SCD": 3,
    "SBD": 4
}


def search_rxnorm(medicine_name, include_packs=False):

    if not medicine_name or not medicine_name.strip():
        return {
            "status": "invalid_input",
            "results": [],
            "total_results": 0
        }

    try:
        response = requests.get(
            f"{BASE_URL}/drugs.json",
            params={"name": medicine_name.strip()},
            headers=HEADERS,
            timeout=TIMEOUT
        )

        response.raise_for_status()

        data = response.json()

        groups = (
            data.get("drugGroup", {})
            .get("conceptGroup", [])
            or []
        )

        results = []

        for group in groups:

            term_type = group.get("tty")

            # Exclude combination packs by default.
            if not include_packs and term_type in ("GPCK", "BPCK"):
                continue

            for concept in group.get("conceptProperties") or []:

                results.append({
                    "database": "RxNorm",
                    "rxcui": concept.get("rxcui"),
                    "name": concept.get("name"),
                    "term_type": term_type,
                    "synonym": concept.get("synonym"),
                    "source_status": concept.get("suppress")
                })

        results.sort(
            key=lambda item: (
                TYPE_PRIORITY.get(item["term_type"], 99),
                item["name"] or ""
            )
        )

        return {
            "status": "success" if results else "no_results",
            "database": "RxNorm",
            "searched_name": medicine_name,
            "total_results": len(results),
            "results": results
        }

    except requests.Timeout:
        return {
            "status": "error",
            "message": "RxNorm request timed out.",
            "results": [],
            "total_results": 0
        }

    except requests.RequestException as error:
        return {
            "status": "error",
            "message": str(error),
            "results": [],
            "total_results": 0
        }

    except (ValueError, TypeError, AttributeError) as error:
        return {
            "status": "error",
            "message": str(error),
            "results": [],
            "total_results": 0
        }


if __name__ == "__main__":

    print("\n========== MEDVERIFY RXNORM ==========")

    medicine = input("Enter medicine name: ").strip()

    result = search_rxnorm(medicine)

    print("\nStatus:", result["status"])

    if result["status"] == "error":
        print("Error:", result["message"])

    for item in result["results"][:20]:
        print("\nMedicine:", item["name"])
        print("RxCUI:", item["rxcui"])
        print("Type:", item["term_type"])

    print("\nTotal results:", result["total_results"])