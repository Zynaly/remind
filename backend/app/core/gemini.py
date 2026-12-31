"""Thin Gemini REST client. Gemini only chooses or interprets; it never calculates."""
import json
import logging

import httpx

from ..config import get_config
from ..db import new_session
from .secret_store import gemini_key
from .settings import load_settings

log = logging.getLogger(__name__)


def ask_json(prompt: str, schema: dict) -> dict | None:
    """Return a parsed JSON object, or None so callers can fall back without AI."""
    key = gemini_key()
    if not key:
        return None
    with new_session() as db:
        model = load_settings(db).gemini_model or get_config().gemini_model
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
    body = {
        "contents": [{"role": "user", "parts": [{"text": prompt}]}],
        "generationConfig": {"responseMimeType": "application/json", "responseSchema": schema},
    }
    try:
        response = httpx.post(url, json=body, timeout=40, headers={"x-goog-api-key": key})
        response.raise_for_status()
        parts = response.json()["candidates"][0]["content"]["parts"]
        value = json.loads("".join(p.get("text", "") for p in parts if not p.get("thought")))
        return value if isinstance(value, dict) else None
    except httpx.HTTPStatusError as exc:
        log.warning("Gemini HTTP %s: %s", exc.response.status_code, exc.response.text[:300])
    except (httpx.HTTPError, KeyError, IndexError, ValueError) as exc:
        log.warning("Gemini call failed: %s", type(exc).__name__)
    return None
