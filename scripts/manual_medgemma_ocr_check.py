from modules.medgemma_engine import extract_medicines_from_ocr

ocr_text = """
ADVENT 625
Amoxicillin 500 mg
Clavulanic acid 125 mg
Tablet
"""

result = extract_medicines_from_ocr(ocr_text)

print("\nMEDGEMMA OCR EXTRACTION")
print("=======================")
print(result)