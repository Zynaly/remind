import re
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError
from datetime import date, datetime, timedelta

from pydantic import BaseModel, Field, field_validator
from sqlalchemy import delete
from sqlalchemy.orm import Session

from ..models import Notification, Setting


class AppSettings(BaseModel):
    household_size: int = Field(4, ge=1, le=100)
    timezone: str = "Asia/Karachi"
    notifications_enabled: bool = False
    notification_time: str = "18:00"
    recipients: list[str] = []
    template_name: str = Field("", max_length=512, pattern=r"^[a-z0-9_]*$")  # Meta's naming rule
    template_language: str = "en"
    gemini_enabled: bool = True
    gemini_model: str = Field("", max_length=80, pattern=r"^[a-z0-9.\-]*$")  # blank = server default
    instructions: str = Field("Keep meals simple, affordable and practical for a household mess.", max_length=2000)
    preferred_dishes: list[str] = []
    excluded_ingredients: list[str] = []
    daily_budget_pkr: int = Field(0, ge=0)

    @field_validator("timezone")
    @classmethod
    def valid_zone(cls, v):
        try:
            ZoneInfo(v)
        except (ZoneInfoNotFoundError, ValueError):
            raise ValueError("Unknown timezone")
        return v

    @field_validator("notification_time")
    @classmethod
    def valid_time(cls, v):
        if not re.fullmatch(r"([01]\d|2[0-3]):[0-5]\d", v):
            raise ValueError("Use HH:MM (24 hour)")
        return v

    @field_validator("recipients")
    @classmethod
    def valid_phones(cls, v):
        phones = [re.sub(r"[\s+\-]", "", p) for p in v if p.strip()]
        if any(not re.fullmatch(r"[1-9]\d{7,14}", p) for p in phones):
            raise ValueError("Phone numbers need the country code, e.g. 923001234567")
        return list(dict.fromkeys(phones))


def load_settings(db: Session) -> AppSettings:
    row = db.get(Setting, 1)
    return AppSettings(**row.data) if row else AppSettings()


def save_settings(db: Session, value: AppSettings) -> None:
    row = db.get(Setting, 1)
    if row:
        row.data = value.model_dump()
    else:
        db.add(Setting(id=1, data=value.model_dump()))


def apply_settings(db: Session, new: AppSettings) -> None:
    """Save, and if a new send time is still ahead today, schedule tomorrow's message again."""
    if new.notification_time != load_settings(db).notification_time \
            and new.notification_time > local_now(new).strftime("%H:%M"):
        db.execute(delete(Notification).where(Notification.menu_date == local_now(new).date() + timedelta(days=1)))
    save_settings(db, new)


def local_now(settings: AppSettings) -> datetime:
    return datetime.now(ZoneInfo(settings.timezone))


def local_today(db: Session) -> date:
    return local_now(load_settings(db)).date()
