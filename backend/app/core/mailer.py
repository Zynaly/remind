"""Account emails through the household's Gmail account. The app password is stored encrypted."""
import logging
import smtplib
from email.message import EmailMessage

from sqlalchemy.orm import Session

from ..config import get_config
from . import secret_store
from .errors import DomainError

log = logging.getLogger(__name__)
HOST, PORT = "smtp.gmail.com", 465


def config(db: Session) -> tuple[str, str, str]:
    """(sender address, app password, site address). What is saved in Settings wins over the environment."""
    c = get_config()
    return tuple(secret_store.read(db, name) or fallback for name, fallback in
                 (("smtp_sender", c.smtp_user), ("smtp_password", c.smtp_password), ("app_url", c.app_url)))


def ready(db: Session) -> bool:
    return all(config(db))


def _deliver(sender: str, password: str, message: EmailMessage) -> None:
    with smtplib.SMTP_SSL(HOST, PORT, timeout=20) as server:
        server.login(sender, password)
        server.send_message(message)


def send(sender: str, password: str, to: str, subject: str, text: str) -> None:
    message = EmailMessage()
    message["From"], message["To"], message["Subject"] = f"Mess Assistant <{sender}>", to, subject
    message.set_content(text)
    try:
        _deliver(sender, password, message)
    except smtplib.SMTPAuthenticationError:
        raise DomainError("Gmail rejected the address or app password", 400)
    except (OSError, smtplib.SMTPException):
        log.exception("Email could not be sent")
        raise DomainError("The email could not be sent. Try again.", 502)


def send_login(db: Session, name: str, email: str, password: str) -> None:
    sender, app_password, url = config(db)
    send(sender, app_password, email, "Your Mess Assistant sign-in",
         f"Hello {name},\n\nYou can now sign in and vote for tomorrow's food.\n\n"
         f"Website: {url}\nEmail: {email}\nPassword: {password}\n\n"
         "Please change this password after signing in. If you forget it, use \"Forgot password?\" "
         "on the sign-in page.\n")
