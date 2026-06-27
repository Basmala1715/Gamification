"""
Configuration & secrets loading.

Replaces the notebook's Colab `userdata.get(...)` / `getpass` flow.
On Render, set these as Environment Variables in the dashboard
(Settings → Environment). Locally, put them in a `.env` file.
"""
import os
from dotenv import load_dotenv

load_dotenv()


def get_required_env(name: str) -> str:
    value = os.getenv(name)
    if not value:
        raise RuntimeError(
            f"Missing required environment variable: {name}. "
            f"Set it in your .env file locally, or in Render's "
            f"Environment tab when deploying."
        )
    return value


GROQ_API_KEY = get_required_env("GROQ_API_KEY")

# Paste the ENTIRE Firebase service account JSON as a single-line string
# into this env var (same Firebase project Notebook 1 / Agent 2 writes to).
FIREBASE_CREDENTIALS_JSON = get_required_env("FIREBASE_CREDENTIALS_JSON")

# Optional — only needed for a local ngrok tunnel during device testing.
# Not used at all when deployed to Render (Render gives you a public
# HTTPS URL directly).
NGROK_AUTH_TOKEN = os.getenv("NGROK_AUTH_TOKEN")
