import os
from functools import lru_cache


class Config:
    """Server-side configuration. Secrets come only from environment variables."""

    def __init__(self) -> None:
        env = lambda k, d="": os.getenv(k, d).strip()
        self.database_url = env("DATABASE_URL", "sqlite:///./local.db")
        self.jwt_secret = env("JWT_SECRET")
        self.encryption_key = env("ENCRYPTION_KEY")
        self.cron_secret = env("CRON_SECRET")
        self.internal_api_key = env("INTERNAL_API_KEY")
        self.menu_service_url = env("MENU_SERVICE_URL", "http://menu:80")
        self.gemini_api_key = env("GEMINI_API_KEY")
        self.gemini_model = env("GEMINI_MODEL", "gemini-3.8-flash")
        self.smtp_user = env("SMTP_USER")
        self.smtp_password = env("SMTP_PASSWORD").replace(" ", "")
        self.app_url = env("APP_URL").rstrip("/")  # links in emails point here
        self.wa_token = env("WHATSAPP_ACCESS_TOKEN")
        self.wa_phone_id = env("WHATSAPP_PHONE_NUMBER_ID")
        self.wa_verify_token = env("WHATSAPP_VERIFY_TOKEN")
        self.wa_app_secret = env("WHATSAPP_APP_SECRET")
        self.wa_api_version = env("WHATSAPP_API_VERSION", "v25.0")


@lru_cache
def get_config() -> Config:
    return Config()
