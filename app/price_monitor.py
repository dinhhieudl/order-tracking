"""
Price Monitor — fetches current price from Taobao product pages,
detects discounts, and stores history in SQLite.
"""

import re
import json
import logging
from datetime import datetime
from typing import Optional, Dict, Any, List, Tuple
from urllib.parse import urlparse, parse_qs

import requests

from app.cookie_grabber import get_taobao_cookies, get_session_headers
from app.models import PriceRecord, PriceAlert, SessionLocal, init_db

logger = logging.getLogger(__name__)


def extract_item_id(url: str) -> Optional[str]:
    """Extract Taobao item ID from various URL formats."""
    # Handle taobao.com, tmall.com, detail.tmall.com, item.taobao.com
    patterns = [
        r'[?&]id=(\d+)',
        r'/item/(\d+)',
        r'/i(\d+)\.htm',
        r'taobao\.com.*?/(\d{8,})',
    ]
    for pattern in patterns:
        m = re.search(pattern, url)
        if m:
            return m.group(1)

    # Try parsing URL params
    parsed = urlparse(url)
    qs = parse_qs(parsed.query)
    if "id" in qs:
        return qs["id"][0]

    return None


def fetch_product_price(
    product_url: str,
    cookies: Optional[Dict[str, str]] = None,
) -> Dict[str, Any]:
    """
    Fetch current price for a Taobao/Tmall product.

    Args:
        product_url: Full product URL.
        cookies: Taobao login cookies.

    Returns:
        Dict with: product_name, price, original_price, discount_pct
    """
    if cookies is None:
        cookies = get_taobao_cookies()

    item_id = extract_item_id(product_url)
    if not item_id:
        return {
            "product_url": product_url,
            "product_name": "",
            "price": 0.0,
            "original_price": None,
            "discount_pct": 0.0,
            "error": "Cannot extract item ID from URL",
        }

    headers = get_session_headers(cookies)

    # Use Taobao detail API
    api_url = "https://h5api.m.taobao.com/h5/mtop.taobao.detail.getdetail/6.0/"
    params = {
        "appKey": "12574478",
        "data": json.dumps({"itemNumId": item_id}),
    }

    try:
        resp = requests.get(api_url, params=params, headers=headers, timeout=15)
        resp.raise_for_status()
        data = resp.json()
    except requests.RequestException as e:
        logger.warning("Price API failed for %s: %s", product_url, e)
        return {
            "product_url": product_url,
            "product_name": "",
            "price": 0.0,
            "original_price": None,
            "discount_pct": 0.0,
            "error": str(e),
        }

    # Parse price from response
    api_data = data.get("data", {})
    item_info = api_data.get("itemInfoModel", {})
    price_info = api_data.get("priceModel", {})

    product_name = item_info.get("title", "Unknown")

    # Current price
    price_str = price_info.get("price", "0")
    try:
        price = float(re.sub(r'[^\d.]', '', str(price_str)))
    except (ValueError, TypeError):
        price = 0.0

    # Original / cross-out price
    orig_price_str = price_info.get("extraPrice", {}).get("price", "")
    original_price = None
    if orig_price_str:
        try:
            original_price = float(re.sub(r'[^\d.]', '', str(orig_price_str)))
        except (ValueError, TypeError):
            pass

    # Calculate discount
    discount_pct = 0.0
    if original_price and original_price > 0 and price > 0:
        discount_pct = round((1 - price / original_price) * 100, 1)

    return {
        "product_url": product_url,
        "product_name": product_name,
        "price": price,
        "original_price": original_price,
        "discount_pct": discount_pct,
        "error": None,
    }


def check_price_and_alert(
    product_url: str,
    product_name: str = "",
    cookies: Optional[Dict[str, str]] = None,
) -> Optional[Dict[str, Any]]:
    """
    Check price, save to DB, detect drops, return alert info if price dropped.

    Returns:
        Alert dict if price dropped vs last check, else None.
    """
    init_db()
    db = SessionLocal()

    try:
        result = fetch_product_price(product_url, cookies)
        if result.get("error"):
            logger.warning("Price fetch error: %s", result["error"])
            return None

        current_price = result["price"]
        if current_price <= 0:
            return None

        # Get last recorded price
        last_record = (
            db.query(PriceRecord)
            .filter(PriceRecord.product_url == product_url)
            .order_by(PriceRecord.checked_at.desc())
            .first()
        )

        # Save new record
        record = PriceRecord(
            product_url=product_url,
            product_name=product_name or result["product_name"],
            price=current_price,
            original_price=result.get("original_price"),
            discount_pct=result.get("discount_pct", 0),
            checked_at=datetime.utcnow(),
        )
        db.add(record)
        db.commit()

        # Detect price drop
        if last_record and current_price < last_record.price:
            drop_pct = round(
                (1 - current_price / last_record.price) * 100, 1
            )
            # Only alert if drop >= 5%
            if drop_pct >= 5.0:
                alert = {
                    "product_url": product_url,
                    "product_name": product_name or result["product_name"],
                    "old_price": last_record.price,
                    "new_price": current_price,
                    "drop_pct": drop_pct,
                }

                # Save alert record
                alert_record = PriceAlert(
                    product_url=product_url,
                    old_price=last_record.price,
                    new_price=current_price,
                    discount_pct=drop_pct,
                )
                db.add(alert_record)
                db.commit()

                logger.info(
                    "Price drop detected: %s — %.0f → %.0f (−%.1f%%)",
                    product_name, last_record.price, current_price, drop_pct,
                )
                return alert

        return None

    except Exception as e:
        db.rollback()
        logger.error("Price check failed for %s: %s", product_url, e)
        return None
    finally:
        db.close()


def get_price_history(product_url: str, limit: int = 30) -> List[Dict[str, Any]]:
    """Get recent price history for a product."""
    init_db()
    db = SessionLocal()
    try:
        records = (
            db.query(PriceRecord)
            .filter(PriceRecord.product_url == product_url)
            .order_by(PriceRecord.checked_at.desc())
            .limit(limit)
            .all()
        )
        return [
            {
                "price": r.price,
                "original_price": r.original_price,
                "discount_pct": r.discount_pct,
                "checked_at": r.checked_at.isoformat(),
            }
            for r in records
        ]
    finally:
        db.close()
