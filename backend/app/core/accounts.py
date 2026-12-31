"""Forgotten passwords: a single-use emailed link. Only a hash of its token is stored."""
import hashlib
import secrets
from datetime import timedelta

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from ..models import Member, PasswordReset, User, utcnow
from ..security import hash_password
from . import grocery, mailer
from .errors import DomainError

LIFETIME = timedelta(minutes=30)
RESEND_AFTER = timedelta(minutes=2)


def _hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def _account(db: Session, email: str) -> User | Member | None:
    return (db.scalar(select(User).where(User.email == email))
            or db.scalar(select(Member).where(Member.email == email)))


def request_reset(db: Session, email: str) -> None:
    """Silent for unknown addresses, so nobody can find out who has an account."""
    if not mailer.ready(db):
        raise DomainError("Password emails are not set up yet. Ask Zain to reset your password.", 503)
    email = email.strip().lower()
    if not _account(db, email):
        return
    db.execute(delete(PasswordReset).where(PasswordReset.expires_at < utcnow()))
    if db.scalar(select(PasswordReset.token_hash).where(
            PasswordReset.email == email, PasswordReset.expires_at > utcnow() + LIFETIME - RESEND_AFTER)):
        db.commit()
        return
    token = secrets.token_urlsafe(32)
    db.add(PasswordReset(token_hash=_hash(token), email=email, expires_at=utcnow() + LIFETIME))
    sender, password, url = mailer.config(db)
    try:  # the token is after "#", so it never reaches server logs
        mailer.send(sender, password, email, "Reset your Mess Assistant password",
                    f"Open this link to choose a new password. It works once, for 30 minutes:\n\n"
                    f"{url}/reset#{token}\n\nIf you did not ask for this, ignore this email.\n",
                    mailer.render(url, "Reset your password", "Press the button to choose a new password.",
                                  "Choose a new password", f"{url}/reset#{token}",
                                  "The link works once, for 30 minutes. If you did not ask for this, ignore this email."))
    except DomainError as e:
        db.rollback()
        grocery.log(db, "email", f"Password reset email failed: {e}")
    db.commit()


def reset(db: Session, token: str, password: str) -> None:
    row = db.get(PasswordReset, _hash(token))
    account = _account(db, row.email) if row and row.expires_at > utcnow() else None
    if not account:
        raise DomainError("This link has expired or was already used. Ask for a new one.", 400)
    account.password_hash = hash_password(password)
    db.execute(delete(PasswordReset).where(PasswordReset.email == row.email))
    grocery.log(db, "settings", "A password was reset by email")
    db.commit()
