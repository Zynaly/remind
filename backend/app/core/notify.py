"""Daily notification: once per number when scheduled, unlimited when the admin presses send."""
from collections.abc import Callable
from datetime import timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..models import DailyMenu, Notification, ScheduleDay, utcnow
from . import grocery, messages, whatsapp
from .settings import AppSettings, load_settings, local_now

MAX_ATTEMPTS = 3


def _deliver(db: Session, phone: str, menu: DailyMenu, settings: AppSettings) -> bool:
    if settings.template_name:
        return whatsapp.send_template(db, phone, settings.template_name, settings.template_language,
                                      messages.template_params(db, menu))
    return whatsapp.send_text(db, phone, messages.daily_text(db, menu))


def send_now(db: Session, generate: Callable[..., None]) -> dict:
    """Manual send, as often as wanted. It does not affect the scheduled message."""
    settings = load_settings(db)
    day = local_now(settings).date() + timedelta(days=1)
    if grocery.menu_for(db, day) is None:
        generate(day)
        db.expire_all()
    menu = grocery.menu_for(db, day)
    results = [_deliver(db, phone, menu, settings) for phone in settings.recipients]
    sent, failed = sum(results), len(results) - sum(results)
    if sent:
        grocery.packs_sent(db, menu)
    grocery.log(db, "notification", f"{day}: sent by admin, {sent} sent, {failed} failed")
    db.commit()
    return {"status": "done", "sent": sent, "failed": failed}


def run_daily(db: Session, generate: Callable[..., None]) -> dict:
    settings = load_settings(db)
    now = local_now(settings)
    if not settings.notifications_enabled:
        return {"status": "disabled"}
    if now.strftime("%H:%M") < settings.notification_time:
        return {"status": "not_due"}
    day = now.date() + timedelta(days=1)

    if grocery.menu_for(db, day) is None:
        slot = db.scalar(select(ScheduleDay).where(ScheduleDay.weekday == day.weekday()))
        if slot is None or not slot.auto_generate:
            return {"status": "generation_disabled"}
        generate(day)
        db.expire_all()
    menu = grocery.menu_for(db, day)

    sent, failed, skipped = 0, 0, 0
    for phone in settings.recipients:
        note = db.scalar(select(Notification)
                         .where(Notification.menu_date == day, Notification.phone == phone).with_for_update())
        if note is None:
            note = Notification(menu_date=day, phone=phone, attempts=0, status="pending")
            db.add(note)
        in_flight = note.status == "sending" and utcnow() - note.updated_at < timedelta(minutes=10)
        if note.status == "sent" or in_flight or note.attempts >= MAX_ATTEMPTS:
            skipped += 1
            continue
        note.status, note.attempts = "sending", note.attempts + 1
        db.commit()  # claim before sending; the unique constraint blocks a second sender
        ok = _deliver(db, phone, menu, settings)
        note.status = "sent" if ok else "failed"
        sent, failed = sent + ok, failed + (not ok)
        db.commit()
    if sent:
        grocery.packs_sent(db, menu)
    if sent or failed:
        grocery.log(db, "notification", f"{day}: {sent} sent, {failed} failed")
        db.commit()
    return {"status": "done", "sent": sent, "failed": failed, "skipped": skipped, "recipients": len(settings.recipients)}
