import os
from pathlib import Path

from dotenv import load_dotenv
from google import genai


PROJECT_ROOT = Path(__file__).resolve().parent
load_dotenv(PROJECT_ROOT / ".env", override=True)

api_key = os.getenv("GEMINI_API_KEY", "").strip()

print("API key loaded:", bool(api_key))

try:
    client = genai.Client(api_key=api_key)

    response = client.models.generate_content(
        model="gemini-2.5-flash",
        contents="Reply with: Gemini connection successful."
    )

    print(response.text)

except Exception as error:
    print("Gemini test failed:", repr(error))