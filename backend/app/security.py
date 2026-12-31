import hashlib
import hmac
import os
from datetime import datetime, timedelta, timezone

import jwt
from fastapi import Depends, Header, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from .config import get_config

_bearer = HTTPBearer(auto_error=False)


def hash_password(password: str, salt: bytes | None = None) -> str:
    salt = salt or os.urandom(16)
    digest = hashlib.scrypt(password.encode(), salt=salt, n=2**14, r=8, p=1)
    return f"{salt.hex()}${digest.hex()}"


def verify_password(password: str, stored: str) -> bool:
    salt = bytes.fromhex(stored.split("$")[0])
    return hmac.compare_digest(hash_password(password, salt), stored)


def _secret() -> str:
    secret = get_config().jwt_secret
    if len(secret) < 32:
        raise HTTPException(500, "JWT_SECRET must be set to at least 32 characters")
    return secret


def create_token(email: str) -> str:
    exp = datetime.now(timezone.utc) + timedelta(hours=12)
    return jwt.encode({"sub": email, "exp": exp}, _secret(), algorithm="HS256")


def require_admin(creds: HTTPAuthorizationCredentials | None = Depends(_bearer)) -> str:
    if creds is None:
        raise HTTPException(401, "Not signed in")
    try:
        return jwt.decode(creds.credentials, _secret(), algorithms=["HS256"])["sub"]
    except jwt.PyJWTError:
        raise HTTPException(401, "Session expired, sign in again")


def _member_secret() -> str:
    return hmac.new(_secret().encode(), b"member", hashlib.sha256).hexdigest()


def create_member_token(member_id: int) -> str:
    exp = datetime.now(timezone.utc) + timedelta(hours=12)
    return jwt.encode({"sub": str(member_id), "exp": exp}, _member_secret(), algorithm="HS256")


def require_voter(creds: HTTPAuthorizationCredentials | None = Depends(_bearer)) -> str:
    """"admin", or a member id. The caller must still check that the member exists."""
    if creds is None:
        raise HTTPException(401, "Not signed in")
    for key, is_admin in ((_secret(), True), (_member_secret(), False)):
        try:
            payload = jwt.decode(creds.credentials, key, algorithms=["HS256"])
        except jwt.PyJWTError:
            continue
        return "admin" if is_admin else payload["sub"]
    raise HTTPException(401, "Session expired, sign in again")


def _check_shared_secret(given: str, expected: str) -> None:
    if not expected or not hmac.compare_digest(given.encode(), expected.encode()):
        raise HTTPException(401, "Unauthorized")


def require_cron(authorization: str = Header("")) -> None:
    secret = get_config().cron_secret
    _check_shared_secret(authorization, f"Bearer {secret}" if secret else "")


def require_internal(x_internal_key: str = Header("")) -> None:
    _check_shared_secret(x_internal_key, get_config().internal_api_key)
