"""Feature 2: Auto Order Import — crawl Taobao 'My Orders' page."""

import re
import json
import logging
from datetime import datetime
from typing import List, Dict, Any, Optional

import requests

from app.platforms.taobao import get_taobao_cookies, _headers
from app.models import AutoOrder, SessionLocal, init_db

logger = logging.getLogger(__name__)


def crawl_my_orders(cookies: Optional[Dict[str, str]] = None) -> List[Dict[str, Any]]:
    """
    Crawl order list from Taobao 'My Orders' page.

    Returns list of dicts with order_id, product_name, price, status, etc.
    """
    if cookies is None:
        cookies = get_taobao_cookies()

    headers = _headers(cookies)

    # Taobao My Orders API
    url = "https://h5api.m.taobao.com/h5/mtop.order.list.getorderlist/1.0/"
    params = {
        "appKey": "12574478",
        "data": json.dumps({
            "tabCode": "all",
            "page": 1,
            "pageSize": 50,
        }),
    }

    try:
        resp = requests.get(url, params=params, headers=headers, timeout=15)
        resp.raise_for_status()
        data = resp.json()
    except Exception as e:
        logger.error("Failed to crawl orders: %s", e)
        return []

    orders_data = data.get("data", {}).get("moduleList", [])
    orders = []

    for module in orders_data:
        data_map = module.get("dataMap", {})
        order_id = data_map.get("orderId", "")
        if not order_id:
            continue

        # Extract items in this order
        items = data_map.get("items", [])
        product_names = ", ".join(item.get("title", "") for item in items)
        product_url = items[0].get("itemUrl", "") if items else ""
        product_image = items[0].get("pic", "") if items else ""

        # Parse price (in cents or yuan depending on API version)
        price_str = data_map.get("actualFee", "0")
        price = _safe_float(price_str)

        status = data_map.get("statusText", "")
        tracking = data_map.get("logistics", {}).get("mailNo", "")
        shop = data_map.get("shopName", "")
        order_time_str = data_map.get("createTime", "")

        order_time = None
        if order_time_str:
            try:
                order_time = datetime.strptime(order_time_str, "%Y-%m-%d %H:%M:%S")
            except ValueError:
                pass

        orders.append({
            "order_id": order_id,
            "product_name": product_names,
            "product_url": product_url,
            "product_image": product_image,
            "price": price,
            "quantity": sum(item.get("quantity", 1) for item in items),
            "status": status,
            "tracking_number": tracking,
            "shop_name": shop,
            "order_time": order_time,
        })

    logger.info("Crawled %d orders from Taobao", len(orders))
    return orders


def _safe_float(val) -> float:
    import re
    if val is None:
        return 0.0
    cleaned = re.sub(r'[^\d.]', '', str(val))
    try:
        return float(cleaned) if cleaned else 0.0
    except (ValueError, TypeError):
        return 0.0


def save_orders_to_db(orders: List[Dict[str, Any]]) -> int:
    """Save crawled orders to DB. Returns count of new orders."""
    init_db()
    db = SessionLocal()
    new_count = 0

    try:
        for order_data in orders:
            existing = db.query(AutoOrder).filter(
                AutoOrder.order_id == order_data["order_id"]
            ).first()

            if existing:
                # Update status & tracking
                existing.status = order_data.get("status", existing.status)
                existing.tracking_number = order_data.get("tracking_number", existing.tracking_number)
                continue

            order = AutoOrder(
                order_id=order_data["order_id"],
                product_name=order_data.get("product_name", ""),
                product_url=order_data.get("product_url", ""),
                product_image=order_data.get("product_image", ""),
                price=order_data.get("price", 0.0),
                quantity=order_data.get("quantity", 1),
                status=order_data.get("status", ""),
                tracking_number=order_data.get("tracking_number", ""),
                shop_name=order_data.get("shop_name", ""),
                order_time=order_data.get("order_time"),
            )
            db.add(order)
            new_count += 1

        db.commit()
        logger.info("Saved %d new orders to DB (total crawled: %d)", new_count, len(orders))
        return new_count

    except Exception as e:
        db.rollback()
        logger.error("Failed to save orders: %s", e)
        return 0
    finally:
        db.close()


def sync_orders_to_sheet(orders: List[Dict[str, Any]], sheet_row_start: int = 2) -> int:
    """
    Sync crawled orders to Google Sheets Tracking tab.
    Returns count of synced orders.
    """
    from app.sheets import write_tracking_update

    synced = 0
    for i, order in enumerate(orders):
        try:
            write_tracking_update(
                sheet_row=sheet_row_start + i,
                status=order.get("status", ""),
                est_delivery="",
                notes=f"Auto-imported | Order: {order['order_id']}",
            )
            synced += 1
        except Exception as e:
            logger.error("Failed to sync order %s: %s", order["order_id"], e)

    return synced
