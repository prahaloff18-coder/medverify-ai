from pathlib import Path
import litert_lm

MODEL_PATH = (
    Path.home()
    / ".litert-lm"
    / "cache"
    / "huggingface"
    / "litert-community"
    / "medgemma-2-e4b-it-litert-lm"
    / "medgemma-2-e4b-it.litertlm"
)

def main():
    if not MODEL_PATH.exists():
        raise FileNotFoundError(MODEL_PATH)

    print("Loading MedGemma 2...")

    with litert_lm.Engine(str(MODEL_PATH)) as engine:
        with engine.create_conversation() as conversation:

            prompt = """
            Extract medicine information from:
            Amoxicillin 500 mg and Clavulanic acid 125 mg.

            Return valid JSON containing:
            active_ingredients, strengths.
            """

            response = conversation.send_message(prompt)

            print("\nMEDGEMMA RESPONSE:")
            print(response["content"][0]["text"])


if __name__ == "__main__":
    main()
    