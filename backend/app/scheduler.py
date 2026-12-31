"""Local stand-in for Vercel Schedules: calls the cron endpoint every minute."""
import logging
import os
import time

import httpx

logging.basicConfig(level=logging.INFO)
url = os.getenv("CRON_URL", "http://whatsapp/api/cron/daily")

while True:
    try:
        r = httpx.get(url, headers={"Authorization": f"Bearer {os.getenv('CRON_SECRET', '')}"}, timeout=120)
        logging.info("cron %s %s", r.status_code, r.text[:200])
    except httpx.HTTPError as exc:
        logging.warning("cron call failed: %s", type(exc).__name__)
    time.sleep(60)
