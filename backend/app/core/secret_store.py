"""Encrypted storage for API keys. Values are write-only from the dashboard's point of view."""
import base64
import hashlib
import logging

from cryptography.fernet import Fernet, InvalidToken
from sqlalchemy.orm import Session

from ..config import get_config
from ..db import new_session
from ..models import Secret
from .errors import DomainError

log = logging.getLogger(__name__)


def _cipher() -> Fernet:
    key = get_config().encryption_key
    if len(key) < 32:
        raise DomainError("ENCRYPTION_KEY must be set to at least 32 characters", 500)
    return Fernet(base64.urlsafe_b64encode(hashlib.sha256(key.encode()).digest()))


def put(db: Session, name: str, value: str) -> None:
    token = _cipher().encrypt(value.encode()).decode()
    row = db.get(Secret, name)
    if row:
        row.value = token
    else:
        db.add(Secret(name=name, value=token))


def read(db: Session, name: str) -> str:
    row = db.get(Secret, name)
    if not row:
        return ""
    try:
        return _cipher().decrypt(row.value.encode()).decode()
    except InvalidToken:
        log.error("Stored secret %s cannot be decrypted; was ENCRYPTION_KEY changed?", name)
        return ""


def gemini_key() -> str:
    """The key saved in the dashboard wins over the environment variable."""
    with new_session() as db:
        return read(db, "gemini_api_key") or get_config().gemini_api_key
