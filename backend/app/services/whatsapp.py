"""WhatsApp service: webhook, manual send, message log and the scheduled job."""
import json
import logging
from datetime import date, timedelta

import httpx
from fastapi import APIRouter, Depends, HTTPException, Query, Request
from fastapi.responses import PlainTextResponse
from sqlalchemy import or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from starlette.concurrency import run_in_threadpool

from ..config import get_config
from ..core import assistant, commands, messages, notify, whatsapp
from ..core.errors import DomainError
from ..core.settings import load_settings
from ..db import get_db, new_session
from ..models import MessageLog, utcnow
from ..security import require_admin, require_cron
from ..web import create_app

log = logging.getLogger(__name__)
app = create_app("whatsapp")
public = APIRouter(prefix="/api")
api = APIRouter(prefix="/api/whatsapp", dependencies=[Depends(require_admin)])


def generate_via_menu_service(day: date, **options) -> None:
    config = get_config()
    try:
        response = httpx.post(
            config.menu_service_url.rstrip("/") + "/internal/generate",
            json={"date": day.isoformat(), **options},
            headers={"x-internal-key": config.internal_api_key}, timeout=60)
    except httpx.HTTPError:
        raise DomainError("The menu service is unavailable, please try again", 503)
    if response.status_code >= 400:
        try:
            detail = response.json()["detail"]
        except (ValueError, KeyError, TypeError):
            detail = "Menu generation failed"
        raise DomainError(str(detail), response.status_code)


@public.get("/whatsapp/webhook")
def verify(mode: str = Query("", alias="hub.mode"), token: str = Query("", alias="hub.verify_token"),
           challenge: str = Query("", alias="hub.challenge")):
    expected = get_config().wa_verify_token
    if mode == "subscribe" and expected and token == expected:
        return PlainTextResponse(challenge)
    raise HTTPException(403, "Verification failed")


FOLLOW_UPS = 3
# Anything that would change the menu, list or stock. The admin does these in the dashboard.
CHANGES = {"add_item", "purchased", "remove_item", "change_dish"}
FINAL = (f"Yeh list {assistant.DECIDER} ne banayi hai, is mein tabdeeli sirf wohi kar sakte hain. "
         f"{assistant.DECIDER} se baat kar lein.")
HELP = """Aap mujh se pooch sakte hain:
- kal kya pakana hai
- kya kya laana hai
- chawal kitne chahiye
- kitna kharcha hoga
- khana kaise banana hai"""


def since_last_menu(db: Session, phone: str) -> list[MessageLog]:
    """This number's conversation since the last menu message (or the last 24 hours if none was sent)."""
    mine = MessageLog.phone == phone
    menu_id = db.scalar(select(MessageLog.id).where(
        mine, MessageLog.direction == "out", MessageLog.status != "failed",
        or_(MessageLog.body.startswith(messages.GREETING), MessageLog.body.startswith("[template ")),
    ).order_by(MessageLog.id.desc()).limit(1))
    start = MessageLog.id >= menu_id if menu_id else MessageLog.created_at >= utcnow() - timedelta(hours=24)
    return list(db.scalars(select(MessageLog).where(mine, start).order_by(MessageLog.id)))


def answer(db: Session, text: str, conversation: list[MessageLog]) -> str:
    if load_settings(db).gemini_enabled:
        history = [{"role": "user", "text": "(The daily menu message follows.)"}] + [
            {"role": "user" if m.direction == "in" else "assistant", "text": m.body[:1500]}
            for m in conversation[-8:] if m.body]
        db.commit()  # the assistant works in its own transactions
        result = assistant.chat(history, whatsapp=True)
        db.expire_all()
        if not result.get("failed"):
            return result["reply"]
    # Fallback when Gemini is off or not answering.
    command = commands.parse_rules(text) or commands.parse_with_ai(text)
    if command["intent"] in CHANGES:
        return FINAL
    if command["intent"] == "help":
        return HELP
    return commands.execute(db, command, generate_via_menu_service)


def handle_message(db: Session, message: dict) -> None:
    phone, message_id = str(message.get("from", "")), message.get("id")
    # Only configured household numbers may read or change data.
    if not message_id or phone not in load_settings(db).recipients:
        log.info("Ignored message from a number that is not configured")
        return
    interactive = message.get("interactive") or {}
    text = ((message.get("text") or {}).get("body")
            or (message.get("button") or {}).get("text")
            or (interactive.get("button_reply") or interactive.get("list_reply") or {}).get("title") or "")
    db.add(MessageLog(wa_message_id=message_id, direction="in", phone=phone,
                      body=text[:2000], status="received"))
    try:
        db.commit()
    except IntegrityError:  # Meta redelivered it
        db.rollback()
        return
    conversation = since_last_menu(db, phone)
    if sum(m.direction == "in" for m in conversation) > FOLLOW_UPS:
        log.info("Follow-up limit reached; message not answered")
        return  # logged for the admin, but no reply and no action
    try:
        reply = answer(db, text, conversation)
        db.commit()
    except DomainError as exc:
        db.rollback()
        reply = str(exc)
    except Exception:
        db.rollback()
        log.exception("Failed to handle message")
        reply = "Sorry, something went wrong. Please try again."
    whatsapp.send_text(db, phone, reply)
    db.commit()


def process(payload: dict) -> None:
    with new_session() as db:
        for entry in payload.get("entry", []):
            for change in entry.get("changes", []):
                value = change.get("value", {})
                for status in value.get("statuses", []):
                    row = db.scalar(select(MessageLog).where(MessageLog.wa_message_id == status.get("id")))
                    if row:
                        row.status = str(status.get("status", ""))[:20]
                        row.error = json.dumps(status.get("errors", ""))[:500] if status.get("errors") else ""
                        db.commit()
                for message in value.get("messages", []):
                    handle_message(db, message)


@public.post("/whatsapp/webhook")
async def receive(request: Request):
    body = await request.body()
    if not whatsapp.valid_signature(body, request.headers.get("x-hub-signature-256", "")):
        raise HTTPException(401, "Bad signature")
    try:
        payload = json.loads(body)
        assert isinstance(payload, dict)
    except (ValueError, AssertionError):
        raise HTTPException(400, "Invalid payload")
    await run_in_threadpool(process, payload)
    return {"ok": True}


@public.get("/cron/daily", dependencies=[Depends(require_cron)])
def cron_daily(db: Session = Depends(get_db)):
    return notify.run_daily(db, generate_via_menu_service)


@api.post("/send")
def send_now(db: Session = Depends(get_db)):
    """Send tomorrow's menu now, as often as the admin likes."""
    if not load_settings(db).recipients:
        raise DomainError("Add at least one WhatsApp number in Settings")
    return notify.send_now(db, generate_via_menu_service)


@api.get("/messages")
def message_log(db: Session = Depends(get_db)):
    rows = db.scalars(select(MessageLog).order_by(MessageLog.id.desc()).limit(50))
    return [{"id": m.id, "direction": m.direction, "phone": m.phone, "body": m.body, "status": m.status,
             "error": m.error, "at": m.created_at.isoformat() + "Z"} for m in rows]


app.include_router(public)
app.include_router(api)
