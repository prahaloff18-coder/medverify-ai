import requests
import re

from datetime import datetime, timezone


BASE_URL = "https://api.fda.gov/drug/label.json"
TIMEOUT = 30


def clean_list(value):

    if isinstance(value, list):
        return [
            str(item).strip()
            for item in value
            if item
        ]

    if isinstance(value, str) and value.strip():
        return [value.strip()]

    return []


def extract_strengths(text_list):

    text = " ".join(text_list)

    pattern = (
        r"\b\d+(?:\.\d+)?\s*"
        r"(?:mg|mcg|µg|g|mg/ml|mg/5\s*ml)\b"
    )

    matches = re.findall(
        pattern,
        text,
        flags=re.IGNORECASE
    )

    return list(dict.fromkeys(
        item.strip()
        for item in matches
    ))


def extract_dosage_forms(text_list):

    text = " ".join(text_list).lower()

    forms = [
        "extended-release tablet",
        "delayed-release tablet",
        "chewable tablet",
        "oral suspension",
        "oral solution",
        "capsule",
        "tablet",
        "suspension",
        "solution",
        "injection"
    ]

    found = []

    for form in forms:

        if re.search(
            r"\b" + re.escape(form) + r"\b",
            text
        ):
            found.append(form)

    return list(dict.fromkeys(found))


def search_openfda(medicine_name, limit=10):

    if not medicine_name or not medicine_name.strip():

        return {
            "status": "invalid_input",
            "results": [],
            "total_results": 0
        }

    medicine_name = medicine_name.strip()

    params = {
        "search": f'openfda.generic_name:"{medicine_name}"',
        "limit": limit
    }

    try:

        response = requests.get(
            BASE_URL,
            params=params,
            timeout=TIMEOUT
        )

        if response.status_code == 404:

            return {
                "status": "no_results",
                "searched_name": medicine_name,
                "results": [],
                "total_results": 0
            }

        response.raise_for_status()

        data = response.json()

        results = []

        for item in data.get("results", []):

            fda = item.get("openfda", {})

            active_ingredients = clean_list(
                item.get("active_ingredient")
            )

            dosage_strength = clean_list(
                item.get("dosage_forms_and_strengths")
            )

            dosage_forms = clean_list(
                fda.get("dosage_form")
            )

            routes = clean_list(
                fda.get("route")
            )

            extracted_strengths = extract_strengths(
                dosage_strength
            )

            extracted_dosage_forms = extract_dosage_forms(
                dosage_strength
            )

            results.append({

                "database": "openFDA",

                "source": "FDA Drug Label",

                "set_id": item.get("set_id"),

                "label_id": item.get("id"),

                "effective_time": item.get("effective_time"),

                "brand_name": clean_list(
                    fda.get("brand_name")
                ),

                "generic_name": clean_list(
                    fda.get("generic_name")
                ),

                "manufacturer": clean_list(
                    fda.get("manufacturer_name")
                ),

                "active_ingredients": active_ingredients,

                "dosage_forms_and_strengths": dosage_strength,

                "dosage_form": dosage_forms,

                "route": routes,

                "extracted_strengths": extracted_strengths,

                "extracted_dosage_forms": extracted_dosage_forms,

                "extraction_source": (
                    "FDA dosage_forms_and_strengths label text"
                ),

                "extraction_requires_confirmation": True,

                "boxed_warning": clean_list(
                    item.get("boxed_warning")
                ),

                "warnings": clean_list(
                    item.get("warnings")
                ),

                "precautions": clean_list(
                    item.get("precautions")
                ),

                "contraindications": clean_list(
                    item.get("contraindications")
                ),

                "adverse_reactions": clean_list(
                    item.get("adverse_reactions")
                ),

                "drug_interactions": clean_list(
                    item.get("drug_interactions")
                ),

                "indications": clean_list(
                    item.get("indications_and_usage")
                ),

                "dosage_administration": clean_list(
                    item.get("dosage_and_administration")
                ),

                "source_url": response.url

            })

        return {

            "status": "success" if results else "no_results",

            "database": "openFDA",

            "searched_name": medicine_name,

            "retrieved_at": datetime.now(
                timezone.utc
            ).isoformat(),

            "total_results": len(results),

            "results": results

        }

    except requests.Timeout:

        return {
            "status": "error",
            "message": "FDA request timed out.",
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

    print("\n======================================")
    print("       MEDVERIFY AI - OPENFDA")
    print("======================================")

    medicine = input(
        "\nEnter medicine ingredient: "
    ).strip()

    result = search_openfda(medicine)

    print("\nStatus:", result["status"])

    print("Total results:", result["total_results"])

    if result["status"] == "error":

        print("Error:", result["message"])

    for index, item in enumerate(result["results"], 1):

        print(f"\n========== PRODUCT {index} ==========")

        print("Brand:", item["brand_name"])

        print("Generic:", item["generic_name"])

        print("Manufacturer:", item["manufacturer"])

        print("Active ingredients:", item["active_ingredients"])

        print("Extracted strengths:", item["extracted_strengths"])

        print(
            "Extracted dosage forms:",
            item["extracted_dosage_forms"]
        )

        print("Route:", item["route"])

        print("Warnings:", item["warnings"][:1])

        print(
            "Contraindications:",
            item["contraindications"][:1]
        )

        print(
            "Adverse reactions:",
            item["adverse_reactions"][:1]
        )

        print("Effective date:", item["effective_time"])

    print("\n======================================")