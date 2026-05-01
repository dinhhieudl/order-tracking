"""Telegram notification for extended features."""

import logging
from typing import Optional

import requests

from app.config import TELEGRAM_BOT_TOKEN, TELEGRAM_CHAT_ID

logger = logging.getLogger(__name__)

API = "https://api.telegram.org/bot{token}/{method}"


def _send(text: str, parse_mode: str = "HTML") -> bool:
    if not TELEGRAM_BOT_TOKEN or not TELEGRAM_CHAT_ID:
        logger.warning("Telegram not configured")
        return False

    url = API.format(token=TELEGRAM_BOT_TOKEN, method="sendMessage")
    try:
        resp = requests.post(url, json={
            "chat_id": TELEGRAM_CHAT_ID,
            "text": text,
            "parse_mode": parse_mode,
            "disable_web_page_preview": True,
        }, timeout=10)
        return resp.json().get("ok", False)
    except Exception as e:
        logger.error("Telegram send failed: %s", e)
        return False


def notify_price_drop(product_name: str, url: str, old: float, new: float, drop_pct: float):
    _send(
        f"🔥 <b>GIẢM GIÁ!</b>\n\n"
        f"🏷 <b>{product_name}</b>\n"
        f"💰 ¥{old:.0f} → ¥{new:.0f} (−{drop_pct:.0f}%)\n"
        f"🔗 <a href=\"{url}\">Xem SP</a>"
    )


def notify_sale_event(name: str, days_until: int, discount_range: str, description: str):
    emoji = "🔥" if days_until <= 3 else "📅"
    _send(
        f"{emoji} <b>Sắp diễn ra: {name}</b>\n\n"
        f"⏰ Còn {days_until} ngày\n"
        f"💰 Giảm: {discount_range}\n"
        f"📝 {description}"
    )


def notify_comparison(search_term: str, best_platform: str, best_price: float, best_url: str):
    _send(
        f"🔍 <b>So sánh giá: {search_term}</b>\n\n"
        f"🏆 Giá tốt nhất: {best_platform.upper()} — ¥{best_price:.0f}\n"
        f"🔗 <a href=\"{best_url}\">Xem SP</a>"
    )


def notify_import_summary(batch_id: int, total: int, imported: int, failed: int):
    _send(
        f"📥 <b>Import hoàn tất</b>\n\n"
        f"📦 Batch #{batch_id}\n"
        f"✅ Thành công: {imported}/{total}\n"
        f"❌ Lỗi: {failed}"
    )


def notify_shipping_estimate(product_name: str, cost_cny: float, cost_vnd: float, days: str):
    _send(
        f"🚚 <b>Ước tính ship: {product_name}</b>\n\n"
        f"💰 Phí: ¥{cost_cny:.1f} (₫{cost_vnd:,.0f})\n"
        f"⏰ Thời gian: {days} ngày"
    )


def notify_analytics_summary(total_cny: float, total_vnd: float, order_count: int, days: int):
    _send(
        f"📊 <b>Báo cáo chi tiêu ({days} ngày)</b>\n\n"
        f"💰 Tổng: ¥{total_cny:,.0f} (₫{total_vnd:,.0f})\n"
        f"📦 Đơn hàng: {order_count}\n"
        f"📈 Trung bình: ¥{total_cny/order_count:.0f}/đơn" if order_count > 0 else ""
    )
