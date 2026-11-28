"""Unified LLM client supporting Google Gemini Cloud API and Local LLM servers (Ollama / llama.cpp)."""

from __future__ import annotations

import requests
from google import genai
from google.genai import types

BACKEND_CLOUD = "Gemini Cloud API"
BACKEND_LOCAL = "Local LLM (Ollama / llama.cpp)"
DEFAULT_LOCAL_URL = "http://localhost:11434"


def _normalize_base_url(base_url: str) -> str:
    url = (base_url or DEFAULT_LOCAL_URL).strip().rstrip("/")
    if not url.startswith(("http://", "https://")):
        url = f"http://{url}"
    return url


def fetch_local_models(base_url: str = DEFAULT_LOCAL_URL, timeout: int = 5) -> list[str]:
    """Fetch available model names from an Ollama (/api/tags) or OpenAI-compatible (/v1/models) server."""
    url = _normalize_base_url(base_url)

    # 1. Try Ollama native /api/tags
    try:
        resp = requests.get(f"{url}/api/tags", timeout=timeout)
        if resp.status_code == 200:
            data = resp.json()
            models = [m.get("name", "") for m in data.get("models", []) if m.get("name")]
            if models:
                return models
    except requests.RequestException as exc:
        raise ConnectionError(f"Could not connect to local LLM server at {url}: {exc}") from exc

    # 2. Fallback to OpenAI-compatible /v1/models (llama.cpp / LM Studio / vLLM)
    try:
        resp = requests.get(f"{url}/v1/models", timeout=timeout)
        if resp.status_code == 200:
            data = resp.json()
            models = [m.get("id", "") for m in data.get("data", []) if m.get("id")]
            return models
    except requests.RequestException as exc:
        raise ConnectionError(f"Could not connect to local LLM server at {url}: {exc}") from exc

    return []


def generate_coding_response(
    prompt: str,
    model_name: str,
    backend: str = BACKEND_CLOUD,
    api_key: str = "",
    local_base_url: str = DEFAULT_LOCAL_URL,
    timeout: int = 180,
) -> str:
    """Generate a coding response from either Gemini Cloud API or a Local LLM server."""
    if backend == BACKEND_LOCAL:
        url = _normalize_base_url(local_base_url)
        # Try Ollama /api/chat first
        ollama_payload = {
            "model": model_name,
            "messages": [{"role": "user", "content": prompt}],
            "stream": False,
            "options": {"temperature": 0.0},
        }
        resp = requests.post(f"{url}/api/chat", json=ollama_payload, timeout=timeout)
        if resp.status_code == 404:
            # Fallback to OpenAI-compatible /v1/chat/completions (llama.cpp / LM Studio)
            openai_payload = {
                "model": model_name,
                "messages": [{"role": "user", "content": prompt}],
                "temperature": 0.0,
            }
            resp = requests.post(f"{url}/v1/chat/completions", json=openai_payload, timeout=timeout)
            resp.raise_for_status()
            data = resp.json()
            choices = data.get("choices") or []
            if choices:
                return (choices[0].get("message", {}).get("content") or "").strip()
            return ""

        resp.raise_for_status()
        data = resp.json()
        return (data.get("message", {}).get("content") or "").strip()

    # Default: Gemini Cloud API
    with genai.Client(api_key=api_key.strip()) as client:
        response = client.models.generate_content(
            model=model_name,
            contents=prompt,
            config=types.GenerateContentConfig(temperature=0.0),
        )
    return response.text.strip() if response and response.text else ""
