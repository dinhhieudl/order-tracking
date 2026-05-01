"""
Configuration loader — reads .env and provides typed access to all settings.
"""

import os
from pathlib import Path
from dotenv import load_dotenv

# Load .env from project root
_project_root = Path(__file__).resolve().parent.parent
load_dotenv(_project_root / ".env")


def _get(key: str, default: str = "") -> str:
    return os.getenv(key, default).strip()


# Telegram
TELEGRAM_BOT_TOKEN: str = _get("TELEGRAM_BOT_TOKEN")
TELEGRAM_CHAT_ID: str = _get("TELEGRAM_CHAT_ID")

# Google Sheets
GOOGLE_CREDENTIALS_PATH: str = _get("GOOGLE_CREDENTIALS_PATH", "./credentials.json")
SPREADSHEET_ID: str = _get("SPREADSHEET_ID")

# Scheduling
TRACKING_INTERVAL_HOURS: int = int(_get("TRACKING_INTERVAL_HOURS", "4"))
PRICE_CHECK_INTERVAL_HOURS: int = int(_get("PRICE_CHECK_INTERVAL_HOURS", "2"))

# Cookie browser
COOKIE_BROWSER: str = _get("COOKIE_BROWSER", "chrome")

# Database
DATABASE_PATH: str = _get("DATABASE_PATH", "./db/taobao.db")

# Streamlit
STREAMLIT_PORT: int = int(_get("STREAMLIT_PORT", "8501"))

# Ensure db directory exists
Path(DATABASE_PATH).parent.mkdir(parents=True, exist_ok=True)

# SQLAlchemy URL
DATABASE_URL: str = f"sqlite:///{DATABASE_PATH}"
