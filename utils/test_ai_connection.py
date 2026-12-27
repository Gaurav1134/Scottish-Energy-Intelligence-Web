from pathlib import Path
import tomllib
from openai import OpenAI

# locating the project folder
root = Path(__file__).resolve().parents[1]

# reading the stored API configuration
with open(root / ".streamlit" / "secrets.toml", "rb") as file:
    config = tomllib.load(file)

# connecting to the AI service
client = OpenAI(
    api_key=config["openai"]["api_key"],
    timeout=30,
    max_retries=0
)

# testing the selected language model
try:

    response = client.responses.create(
        model=config["openai"]["model"],
        input="Explain what an Energy Performance Certificate is in one sentence.",
        max_output_tokens=150,
        store=False
    )

    print("AI connection successful.")
    print(response.output_text)

except Exception as error:

    print("AI connection failed.")
    print("Error type:", type(error).__name__)
    print("Status code:", getattr(error, "status_code", "Not available"))