"""Scheduled daily notification. Safe to run repeatedly."""
from collections.abc import Callable
from datetime import timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..models import Notification, ScheduleDay, utcnow
from . import grocery, messages, whatsapp
from .settings import load_settings, local_now

MAX_ATTEMPTS = 3


def run_daily(db: Session, generate: Callable[..., None], *, ignore_time: bool = False) -> dict:
    settings = load_settings(db)
    now = local_now(settings)
    if not ignore_time:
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
        if settings.template_name:
            ok = whatsapp.send_template(db, phone, settings.template_name, settings.template_language,
                                        messages.template_params(db, menu))
        else:
            ok = whatsapp.send_text(db, phone,
                                    messages.daily_text(db, menu))
        note.status = "sent" if ok else "failed"
        sent, failed = sent + ok, failed + (not ok)
        db.commit()
    if sent or failed:
        grocery.log(db, "notification", f"{day}: {sent} sent, {failed} failed")
        db.commit()
    return {"status": "done", "sent": sent, "failed": failed, "skipped": skipped, "recipients": len(settings.recipients)}
