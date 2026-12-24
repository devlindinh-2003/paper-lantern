"""The Gemini settings and connection that upload.py and assistant.py share."""

import os

from dotenv import load_dotenv
from google import genai
from google.genai import types

STORE_NAME = "optibot-articles"


def connect():
    """Return a Gemini client that uses the key in the API_KEY setting."""
    load_dotenv()  # reads the .env file, if there is one
    key = os.environ.get("API_KEY")
    if not key:
        raise SystemExit("API_KEY is missing. Copy .env.sample to .env and put your Gemini key in it.")
    # If Gemini is busy or over its per-minute limit, wait and try again.
    retry = types.HttpRetryOptions(attempts=6, initial_delay=2)
    return genai.Client(api_key=key, http_options=types.HttpOptions(retry_options=retry))


def find_store(client):
    """Return the store that holds our articles, or None if it doesn't exist yet."""
    for store in client.file_search_stores.list():
        if store.display_name == STORE_NAME:
            return store
    return None
