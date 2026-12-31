"""Meta WhatsApp Cloud API. The only module that knows the provider."""
import hashlib
import hmac
import logging
import time

import httpx
from sqlalchemy.orm import Session

from ..config import get_config
from ..models import MessageLog

log = logging.getLogger(__name__)


def valid_signature(body: bytes, header: str) -> bool:
    secret = get_config().wa_app_secret
    if not secret or not header.startswith("sha256="):
        return False
    expected = hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected.encode(), header[7:].encode())


def _post(payload: dict) -> tuple[str | None, str]:
    config = get_config()
    if not (config.wa_token and config.wa_phone_id):
        return None, "WhatsApp is not configured"
    url = f"https://graph.facebook.com/{config.wa_api_version}/{config.wa_phone_id}/messages"
    error = ""
    for attempt in range(3):
        try:
            response = httpx.post(url, json=payload, timeout=10,
                                  headers={"Authorization": f"Bearer {config.wa_token}"})
            if response.status_code < 300:
                return response.json()["messages"][0]["id"], ""
            error = f"HTTP {response.status_code}: {response.text[:300]}"
            if response.status_code != 429 and response.status_code < 500:
                break  # a client error will not succeed on retry
        except httpx.ConnectError as exc:
            error = type(exc).__name__
        except (httpx.HTTPError, KeyError, IndexError, ValueError) as exc:
            error = type(exc).__name__  # may have been delivered: do not resend
            break
        time.sleep(2 ** attempt)
    log.warning("WhatsApp send failed: %s", error)
    return None, error


def _record(db: Session, phone: str, body: str, message_id: str | None, error: str) -> bool:
    db.add(MessageLog(direction="out", phone=phone, body=body, wa_message_id=message_id,
                      status="sent" if message_id else "failed", error=error))
    return message_id is not None


def send_text(db: Session, phone: str, text: str) -> bool:
    """Free-form text: only delivered within 24h of the user's last message."""
    text = text[:4096]
    message_id, error = _post({"messaging_product": "whatsapp", "to": phone, "type": "text",
                               "text": {"body": text}})
    return _record(db, phone, text, message_id, error)


def send_template(db: Session, phone: str, name: str, language: str, params: list[str]) -> bool:
    message_id, error = _post({
        "messaging_product": "whatsapp", "to": phone, "type": "template",
        "template": {"name": name, "language": {"code": language}, "components": [
            {"type": "body", "parameters": [{"type": "text", "text": p} for p in params]}]}})
    return _record(db, phone, f"[template {name}] " + " | ".join(params), message_id, error)
