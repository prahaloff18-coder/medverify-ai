from modules.medicine_intelligence import get_medicine_details
from modules.comparison import compare_medicines
from modules.safety_engine import assess_safety


def print_section(title):
    print("\n" + "=" * 55)
    print(title)
    print("=" * 55)


def main():

    print_section("MEDVERIFY AI - MEDICINE VERIFICATION")

    prescribed_name = input(
        "\nEnter prescribed medicine: "
    ).strip()

    alternative_name = input(
        "Enter alternative medicine: "
    ).strip()

    print("\nIdentifying medicines...")

    prescribed = get_medicine_details(prescribed_name)
    alternative = get_medicine_details(alternative_name)

    if prescribed.get("status") != "found":
        print("\nPrescribed medicine not identified.")
        print(prescribed)
        return

    if alternative.get("status") != "found":
        print("\nAlternative medicine not identified.")
        print(alternative)
        return

    comparison = compare_medicines(
        prescribed,
        alternative
    )

    if comparison.get("status") != "compared":
        print(comparison)
        return

    # Patient information is not yet collected.
    # None means not assessed, not absent.
    patient_data = {
    "allergies": input(
        "\nPatient allergies (comma-separated, or leave blank): "
    ).strip() or None,

    "current_medications": input(
        "Current medications (comma-separated, or leave blank): "
    ).strip() or None,

    "medical_conditions": input(
        "Medical conditions (comma-separated, or leave blank): "
    ).strip() or None
}
    

    safety = assess_safety(
        comparison,
        patient_data
    )

    print_section("MEDICINE IDENTIFICATION")

    print("Prescribed:", prescribed.get("brand_name"))
    print("Alternative:", alternative.get("brand_name"))


    print("\nPrescribed composition:")
    print(prescribed.get("composition_text"))

    print("\nAlternative composition:")
    print(alternative.get("composition_text"))

    print_section("ATTRIBUTE COMPARISON")

    for attribute, result in comparison["checks"].items():

        if result is True:
            status = "MATCH"

        elif result is False:
            status = "DIFFERENCE"

        else:
            status = "NOT VERIFIED"

        print(f"{attribute.upper():20} {status}")

    print_section("PERCENTAGE RESULTS")

    print(
        "Ingredient match:",
        comparison["attribute_percentages"]["ingredients"]
    )

    print(
        "Strength match:",
        comparison["attribute_percentages"]["strength"]
    )

    print(
        "Dosage form match:",
        comparison["attribute_percentages"]["dosage_form"]
    )

    print(
        "Overall attribute match:",
        comparison["match_score"], "%"
    )

    print(
        "Attribute data coverage:",
        comparison["coverage_score"], "%"
    )

    print_section("SAFETY EVIDENCE ASSESSMENT")

    print(
        "Safety evidence coverage:",
        safety["safety_evidence_coverage"], "%"
    )

    print(
        "Assessment:",
        safety["classification"]
    )

    print("\nMissing information:")

    for item in safety["missing_information"]:
        print("-", item)

    print("\nPotential discrepancies:")

    if safety["discrepancies"]:
        for item in safety["discrepancies"]:
            print("-", item)
    else:
        print("No discrepancies detected in checked attributes.")

    print_section("FINAL REPORT")

    print("Safety assessment:", safety["classification"])

    print("Professional review required: YES")

    print("\nIMPORTANT:")
    print(safety["warning"])

    print("\nThis is an automated screening result,")
    print("not a medicine substitution authorization.")

    print("\n" + "=" * 55)


if __name__ == "__main__":
    main()