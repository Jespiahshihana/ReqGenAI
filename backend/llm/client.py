import os
import time
from dotenv import load_dotenv
from google import genai
from google.genai import types
from google.genai.errors import ServerError, ClientError

load_dotenv()

MODEL = "gemini-3.5-flash-lite"

_client = genai.Client(api_key=os.getenv("GEMINI_API_KEY"))


def ask_llm(prompt: str, as_json: bool = False, retries: int = 4) -> str:
    """Send a prompt to Gemini and return the reply text.
    Retries with a growing wait when the model is busy (503) or rate-limited (429)."""
    config = types.GenerateContentConfig(
        temperature=0.2,
        response_mime_type="application/json" if as_json else "text/plain",
    )
    wait = 3
    for attempt in range(retries):
        try:
            response = _client.models.generate_content(
                model=MODEL, contents=prompt, config=config
            )
            return response.text
        except (ServerError, ClientError) as e:
            code = getattr(e, "code", None)
            retryable = code in (429, 500, 503, 504)
            if not retryable or attempt == retries - 1:
                raise
            time.sleep(wait)
            wait *= 2   # 3s, 6s, 12s