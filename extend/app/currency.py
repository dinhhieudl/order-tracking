"""Feature 3: Currency Converter — CNY ↔ VND with caching."""

import logging
from datetime import datetime, timedelta
from typing import Optional, Dict

import requests

from app.config import CURRENCY_CACHE_HOURS
from app.models import CurrencyRate, SessionLocal, init_db

logger = logging.getLogger(__name__)

# Fallback rates (approximate, updated periodically)
FALLBACK_RATES = {
    ("CNY", "VND"): 3500.0,
    ("VND", "CNY"): 1 / 3500.0,
    ("CNY", "USD"): 0.14,
    ("USD", "CNY"): 7.15,
    ("USD", "VND"): 25000.0,
    ("VND", "USD"): 1 / 25000.0,
}


def _get_cached_rate(from_curr: str, to_curr: str) -> Optional[float]:
    """Get rate from DB cache if fresh enough."""
    init_db()
    db = SessionLocal()
    try:
        cutoff = datetime.utcnow() - timedelta(hours=CURRENCY_CACHE_HOURS)
        record = (
            db.query(CurrencyRate)
            .filter(
                CurrencyRate.from_currency == from_curr,
                CurrencyRate.to_currency == to_curr,
                CurrencyRate.fetched_at >= cutoff,
            )
            .order_by(CurrencyRate.fetched_at.desc())
            .first()
        )
        return record.rate if record else None
    finally:
        db.close()


def _save_rate(from_curr: str, to_curr: str, rate: float, source: str = "api"):
    """Save rate to DB cache."""
    init_db()
    db = SessionLocal()
    try:
        record = CurrencyRate(
            from_currency=from_curr,
            to_currency=to_curr,
            rate=rate,
            source=source,
            fetched_at=datetime.utcnow(),
        )
        db.add(record)
        db.commit()
    except Exception as e:
        db.rollback()
        logger.warning("Failed to cache rate: %s", e)
    finally:
        db.close()


def _fetch_live_rate(from_curr: str, to_curr: str) -> Optional[float]:
    """Fetch live exchange rate from free API."""
    try:
        # Use exchangerate-api.com (free, no key needed)
        url = f"https://open.er-api.com/v6/latest/{from_curr}"
        resp = requests.get(url, timeout=10)
        resp.raise_for_status()
        data = resp.json()

        if data.get("result") == "success":
            rate = data.get("rates", {}).get(to_curr)
            if rate:
                _save_rate(from_curr, to_curr, rate, "api")
                logger.info("Live rate: 1 %s = %.4f %s", from_curr, rate, to_curr)
                return rate
    except Exception as e:
        logger.warning("Live rate fetch failed: %s", e)

    return None


def convert(amount: float, from_curr: str = "CNY", to_curr: str = "VND") -> Dict:
    """
    Convert currency with caching + fallback.

    Returns dict with: amount, from, to, rate, result, source.
    """
    from_curr = from_curr.upper().strip()
    to_curr = to_curr.upper().strip()

    if from_curr == to_curr:
        return {
            "amount": amount, "from": from_curr, "to": to_curr,
            "rate": 1.0, "result": amount, "source": "identity",
        }

    # Try cache first
    rate = _get_cached_rate(from_curr, to_curr)
    source = "cache"

    # Try live API
    if rate is None:
        rate = _fetch_live_rate(from_curr, to_curr)
        source = "live"

    # Fallback
    if rate is None:
        rate = FALLBACK_RATES.get((from_curr, to_curr))
        source = "fallback"
        if rate:
            _save_rate(from_curr, to_curr, rate, "fallback")

    if rate is None:
        # Try via USD pivot
        rate1 = FALLBACK_RATES.get((from_curr, "USD"))
        rate2 = FALLBACK_RATES.get(("USD", to_curr))
        if rate1 and rate2:
            rate = rate1 * rate2
            source = "fallback_pivot"

    if rate is None:
        return {
            "amount": amount, "from": from_curr, "to": to_curr,
            "rate": 0, "result": 0, "source": "error",
            "error": f"No rate found for {from_curr} → {to_curr}",
        }

    result = round(amount * rate, 2)

    return {
        "amount": amount,
        "from": from_curr,
        "to": to_curr,
        "rate": round(rate, 6),
        "result": result,
        "source": source,
    }


def cny_to_vnd(amount_cny: float) -> float:
    """Quick CNY → VND conversion."""
    return convert(amount_cny, "CNY", "VND")["result"]


def vnd_to_cny(amount_vnd: float) -> float:
    """Quick VND → CNY conversion."""
    return convert(amount_vnd, "VND", "CNY")["result"]


def get_rate_table() -> Dict[str, float]:
    """Get current rates for common pairs."""
    pairs = [
        ("CNY", "VND"), ("CNY", "USD"),
        ("USD", "VND"), ("VND", "CNY"),
    ]
    table = {}
    for from_c, to_c in pairs:
        result = convert(1, from_c, to_c)
        table[f"{from_c}→{to_c}"] = result["rate"]
    return table
