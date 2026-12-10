"""Unified LLM client supporting Google Gemini Cloud API and Local LLM servers (Ollama / llama.cpp)."""

from __future__ import annotations

import json
import re
from typing import Any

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
    if url.lower().endswith("/v1"):
        url = url[:-3].rstrip("/")
    return url


def _scan_last_json_dict(text: str) -> dict[str, Any] | None:
    """Scan `text` left-to-right and return the last valid top-level JSON object."""
    if not text:
        return None
    decoder = json.JSONDecoder()
    found: list[dict[str, Any]] = []
    pos = 0
    length = len(text)
    while pos < length:
        brace_idx = text.find("{", pos)
        if brace_idx == -1:
            break
        try:
            obj, end_pos = decoder.raw_decode(text, brace_idx)
            if isinstance(obj, dict):
                found.append(obj)
                pos = end_pos
            else:
                pos = brace_idx + 1
        except json.JSONDecodeError:
            pos = brace_idx + 1
    return found[-1] if found else None


def extract_last_json_object(raw_text: str) -> dict[str, Any] | None:
    """Extract the final JSON object from LLM output, ignoring earlier prose braces."""
    if not raw_text or not raw_text.strip():
        return None

    fenced_blocks = re.findall(r"```(?:json)?\s*([\s\S]*?)```", raw_text, flags=re.IGNORECASE)
    for block in reversed(fenced_blocks):
        parsed = _scan_last_json_dict(block.strip())
        if parsed is not None:
            return parsed

    return _scan_last_json_dict(raw_text)


def fetch_local_models(base_url: str = DEFAULT_LOCAL_URL, timeout: int = 5) -> list[str]:
    """Fetch available model names from an Ollama (/api/tags) or OpenAI-compatible (/v1/models) server."""
    url = _normalize_base_url(base_url)

    # 1. Try Ollama native /api/tags
    ollama_ok = False
    try:
        resp = requests.get(f"{url}/api/tags", timeout=timeout)
        if resp.status_code == 200:
            try:
                data = resp.json()
                if isinstance(data, dict) and "models" in data:
                    ollama_ok = True
                    models = [
                        m.get("name", "")
                        for m in (data.get("models") or [])
                        if isinstance(m, dict) and m.get("name")
                    ]
                    if models:
                        return models
            except ValueError:
                pass
    except requests.RequestException as exc:
        raise ConnectionError(f"Could not connect to local LLM server at {url}: {exc}") from exc

    # 2. Fallback to OpenAI-compatible /v1/models (llama.cpp / LM Studio / vLLM)
    try:
        resp = requests.get(f"{url}/v1/models", timeout=timeout)
        if resp.status_code == 200:
            try:
                data = resp.json()
                models = [
                    m.get("id", "")
                    for m in (data.get("data") or [])
                    if isinstance(m, dict) and m.get("id")
                ]
                return models
            except ValueError:
                pass
    except requests.RequestException as exc:
        if ollama_ok:
            return []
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
        if resp.status_code in (400, 404, 405, 501):
            # Fallback to OpenAI-compatible /v1/chat/completions (llama.cpp / LM Studio)
            openai_payload = {
                "model": model_name,
                "messages": [{"role": "user", "content": prompt}],
                "temperature": 0.0,
            }
            fallback_resp = requests.post(
                f"{url}/v1/chat/completions", json=openai_payload, timeout=timeout
            )
            if 200 <= fallback_resp.status_code < 300:
                data = fallback_resp.json()
                choices = data.get("choices") or []
                if choices:
                    return (choices[0].get("message", {}).get("content") or "").strip()
                return ""
            if resp.status_code == 400:
                resp.raise_for_status()
            fallback_resp.raise_for_status()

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
