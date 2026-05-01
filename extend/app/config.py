"""Configuration loader for extended features."""

import os
from pathlib import Path
from dotenv import load_dotenv

_project_root = Path(__file__).resolve().parent.parent
load_dotenv(_project_root / ".env")


def _get(key: str, default: str = "") -> str:
    return os.getenv(key, default).strip()


TELEGRAM_BOT_TOKEN = _get("TELEGRAM_BOT_TOKEN")
TELEGRAM_CHAT_ID = _get("TELEGRAM_CHAT_ID")
GOOGLE_CREDENTIALS_PATH = _get("GOOGLE_CREDENTIALS_PATH", "./credentials.json")
SPREADSHEET_ID = _get("SPREADSHEET_ID")
TRACKING_INTERVAL_HOURS = int(_get("TRACKING_INTERVAL_HOURS", "4"))
PRICE_CHECK_INTERVAL_HOURS = int(_get("PRICE_CHECK_INTERVAL_HOURS", "2"))
COOKIE_BROWSER = _get("COOKIE_BROWSER", "chrome")
DATABASE_PATH = _get("DATABASE_PATH", "./db/extended.db")
STREAMLIT_PORT = int(_get("STREAMLIT_PORT", "8501"))
CURRENCY_CACHE_HOURS = int(_get("CURRENCY_CACHE_HOURS", "1"))
SHIPPING_RATE_PER_KG = float(_get("SHIPPING_RATE_PER_KG", "35"))
VOLUME_DIVISOR = int(_get("VOLUME_DIVISOR", "6000"))

Path(DATABASE_PATH).parent.mkdir(parents=True, exist_ok=True)
DATABASE_URL = f"sqlite:///{DATABASE_PATH}"
