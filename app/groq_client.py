"""
Groq client + chat-model selection.

Direct port of the notebook's model-discovery logic.
"""
import requests
from groq import Groq

from app.config import GROQ_API_KEY

client = Groq(api_key=GROQ_API_KEY)

SKIP = ["whisper", "vision", "tts", "guard", "tool"]

PREFERRED = [
    "llama-3.3-70b-versatile",
    "llama-3.1-8b-instant",
    "llama3-70b-8192",
    "llama3-8b-8192",
    "mixtral-8x7b-32768",
    "gemma2-9b-it",
]


def discover_chat_models() -> list[str]:
    resp = requests.get(
        "https://api.groq.com/openai/v1/models",
        headers={"Authorization": f"Bearer {GROQ_API_KEY}"},
        timeout=15,
    )
    resp.raise_for_status()
    all_models = [m["id"] for m in resp.json().get("data", [])]
    return [m for m in all_models if not any(s in m.lower() for s in SKIP)]


def select_model(chat_models: list[str]) -> str | None:
    selected = next((m for m in PREFERRED if m in chat_models), None)
    if not selected and chat_models:
        selected = sorted(chat_models)[0]
    return selected


chat_models = discover_chat_models()
selected_model = select_model(chat_models)

print(f"✅ Groq client ready. Using model: {selected_model}")
