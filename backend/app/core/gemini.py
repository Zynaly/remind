"""Gemini REST client. If the configured model is slow or down, a lighter one is used."""
import json
import logging

import httpx

from ..config import get_config
from ..db import new_session
from .secret_store import gemini_key
from .settings import load_settings

log = logging.getLogger(__name__)
FALLBACK_MODEL = "gemini-3.5-flash-lite"


def models() -> list[str]:
    with new_session() as db:
        primary = load_settings(db).gemini_model or get_config().gemini_model
    return list(dict.fromkeys([primary, FALLBACK_MODEL]))


def generate(body: dict, candidates: list[str] | None = None) -> tuple[dict, str] | None:
    """Return (model reply content, model used), or None if no model answered."""
    key = gemini_key()
    if not key:
        return None
    candidates = candidates or models()
    for index, model in enumerate(candidates):
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
        # Fail fast while there is still another model to try.
        timeout = 15 if index < len(candidates) - 1 else 30
        try:
            response = httpx.post(url, json=body, timeout=timeout, headers={"x-goog-api-key": key})
            response.raise_for_status()
            return response.json()["candidates"][0]["content"], model
        except httpx.HTTPStatusError as exc:
            log.warning("Gemini %s HTTP %s: %s", model, exc.response.status_code, exc.response.text[:300])
        except (httpx.HTTPError, KeyError, IndexError, ValueError) as exc:
            log.warning("Gemini %s failed: %s", model, type(exc).__name__)
    return None


def text_of(content: dict) -> str:
    return "".join(p.get("text", "") for p in content.get("parts", []) if not p.get("thought"))


def ask_json(prompt: str, schema: dict) -> dict | None:
    """Return a parsed JSON object, or None so callers can fall back without AI."""
    reply = generate({
        "contents": [{"role": "user", "parts": [{"text": prompt}]}],
        "generationConfig": {"responseMimeType": "application/json", "responseSchema": schema},
    })
    if not reply:
        return None
    try:
        value = json.loads(text_of(reply[0]))
    except ValueError:
        return None
    return value if isinstance(value, dict) else None
