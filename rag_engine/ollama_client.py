
import os
import requests
from requests.auth import HTTPBasicAuth

OLLAMA_BASE_URL = os.getenv(
    "OLLAMA_BASE_URL",
    "http://127.0.0.1:11434"
).rstrip("/")

OLLAMA_AUTH_USER = os.getenv("OLLAMA_AUTH_USER")
OLLAMA_AUTH_PASSWORD = os.getenv("OLLAMA_AUTH_PASSWORD")

OLLAMA_AUTH = (
    HTTPBasicAuth(OLLAMA_AUTH_USER, OLLAMA_AUTH_PASSWORD)
    if OLLAMA_AUTH_USER and OLLAMA_AUTH_PASSWORD
    else None
)


def ollama_get(endpoint, **kwargs):
    return requests.get(
        f"{OLLAMA_BASE_URL}{endpoint}",
        auth=OLLAMA_AUTH,
        **kwargs
    )


def ollama_post(endpoint, **kwargs):
    return requests.post(
        f"{OLLAMA_BASE_URL}{endpoint}",
        auth=OLLAMA_AUTH,
        **kwargs
    )
