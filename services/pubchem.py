
import requests
from urllib.parse import quote

BASE_URL = "https://pubchem.ncbi.nlm.nih.gov/rest/pug"

TIMEOUT = 30


def search_pubchem(medicine_name):

    if not medicine_name or not medicine_name.strip():
        return {
            "status": "invalid_input",
            "results": []
        }

    name = quote(medicine_name.strip(), safe="")

    try:
        url = (
            f"{BASE_URL}/compound/name/"
            f"{name}/property/"
            "Title,IUPACName,MolecularFormula,"
            "MolecularWeight,InChIKey/JSON"
        )

        response = requests.get(
            url,
            timeout=TIMEOUT,
            headers={"Accept": "application/json"}
        )

        if response.status_code == 404:
            return {
                "status": "no_results",
                "results": []
            }

        response.raise_for_status()

        data = response.json()

        compounds = (
            data.get("PropertyTable", {})
            .get("Properties", [])
        )

        results = []

        for compound in compounds:

            results.append({
                "database": "PubChem",
                "cid": compound.get("CID"),
                "name": compound.get("Title"),
                "iupac_name": compound.get("IUPACName"),
                "molecular_formula": compound.get("MolecularFormula"),
                "molecular_weight": compound.get("MolecularWeight"),
                "inchikey": compound.get("InChIKey"),
                "source": "PubChem"
            })

        return {
            "status": "success" if results else "no_results",
            "searched_name": medicine_name,
            "total_results": len(results),
            "results": results
        }

    except requests.Timeout:
        return {
            "status": "error",
            "message": "PubChem request timed out.",
            "results": []
        }

    except requests.RequestException as error:
        return {
            "status": "error",
            "message": str(error),
            "results": []
        }

    except (ValueError, TypeError, AttributeError) as error:
        return {
            "status": "error",
            "message": str(error),
            "results": []
        }


if __name__ == "__main__":

    print("\n========== MEDVERIFY PUBCHEM ==========")

    medicine = input("Enter medicine ingredient: ")

    result = search_pubchem(medicine)

    print("\nStatus:", result["status"])

    for item in result.get("results", [])[:10]:

        print("\nName:", item["name"])
        print("CID:", item["cid"])
        print("Formula:", item["molecular_formula"])
        print("Molecular Weight:", item["molecular_weight"])
        print("InChIKey:", item["inchikey"])

    print("\nTotal results:", result.get("total_results", 0))

    print("\n=======================================")
