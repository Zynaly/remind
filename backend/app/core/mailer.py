"""Account emails through the household's Gmail account. The app password is stored encrypted."""
import logging
import smtplib
from email.message import EmailMessage
from html import escape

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


def render(url: str, heading: str, intro: str, button: str, link: str, note: str,
           details: tuple[tuple[str, str], ...] = ()) -> str:
    """The HTML version. Tables and inline styles, because mail apps ignore most other styling."""
    heading, intro, button, note, url, link = map(escape, (heading, intro, button, note, url, link))
    rows = "".join(
        f'<tr><td style="padding:6px 0;font-size:12px;color:#85715d;width:90px">{escape(label)}</td>'
        f'<td style="padding:6px 0;font-size:15px;font-weight:bold;color:#2b1d12;word-break:break-all">{escape(value)}</td></tr>'
        for label, value in details)
    box = (f'<table role="presentation" width="100%" style="background:#fbf6ee;border:1px solid #eadfd0;'
           f'border-radius:12px;padding:10px 16px;margin:0 0 24px">{rows}</table>') if rows else ""
    return f"""<!DOCTYPE html>
<html><body style="margin:0;padding:0;background:#fbf6ee;font-family:Segoe UI,Helvetica,Arial,sans-serif">
<table role="presentation" width="100%" cellspacing="0" cellpadding="0" style="background:#fbf6ee;padding:24px 12px"><tr><td align="center">
<table role="presentation" width="100%" cellspacing="0" cellpadding="0" style="max-width:480px;background:#ffffff;border-radius:20px;overflow:hidden;border:1px solid #eadfd0">
<tr><td align="center" bgcolor="#3a2317" style="padding:28px 24px 22px">
<img src="{url}/photos/thali.webp" width="76" height="76" alt="" style="border-radius:38px;border:3px solid #ee7326">
<div style="font-family:Georgia,serif;font-size:22px;font-weight:bold;color:#ffffff;padding-top:10px">Mess Assistant</div>
<div style="font-size:12px;color:#dccdb9">Ghar ka khana</div>
</td></tr>
<tr><td style="padding:28px 28px 8px">
<h1 style="margin:0 0 10px;font-family:Georgia,serif;font-size:24px;color:#2b1d12">{heading}</h1>
<p style="margin:0 0 20px;font-size:15px;line-height:1.6;color:#665443">{intro}</p>
{box}
<table role="presentation" cellspacing="0" cellpadding="0" align="center" style="margin:0 auto 24px"><tr>
<td bgcolor="#d65a12" style="border-radius:12px"><a href="{link}" style="display:inline-block;padding:13px 30px;font-size:15px;font-weight:bold;color:#ffffff;text-decoration:none">{button}</a></td>
</tr></table>
<p style="margin:0 0 20px;font-size:13px;line-height:1.6;color:#85715d">{note}</p>
</td></tr>
<tr><td align="center" style="padding:16px 24px;border-top:1px solid #f3ece2;font-size:12px;color:#ab9883">Sent by your household's Mess Assistant</td></tr>
</table></td></tr></table></body></html>"""


def send(sender: str, password: str, to: str, subject: str, text: str, html: str = "") -> None:
    message = EmailMessage()
    message["From"], message["To"], message["Subject"] = f"Mess Assistant <{sender}>", to, subject
    message.set_content(text)
    if html:  # mail apps that cannot show it fall back to the text above
        message.add_alternative(html, subtype="html")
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
         "on the sign-in page.\n",
         render(url, f"Welcome, {name}!", "Your account is ready. Sign in and vote for what you want to eat tomorrow.",
                "Sign in and vote", f"{url}/login",
                "Please change this password after signing in. If you forget it, use \"Forgot password?\" on the sign-in page.",
                (("Email", email), ("Password", password))))
