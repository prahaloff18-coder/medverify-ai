import json

from pathlib import Path
from modules.medicine_intelligence import process_ocr_result


def main():

    report_path = Path("uploads/ocr_result.json")

    if not report_path.exists():
        print("OCR report not found. Run medicine OCR first.")
        return

    with report_path.open("r", encoding="utf-8") as file:
        ocr_result = json.load(file)

    result = process_ocr_result(ocr_result)

    print("\n========== OCR DATABASE INTEGRATION ==========")

    for key, value in result.items():
        print(f"\n{key}: {value}")

    print("\n==============================================")


if __name__ == "__main__":
    main()
    