"""
Telegram Bot — sends notifications for tracking updates and price alerts.
"""

import logging
from typing import Optional, Dict, Any, List

import requests

from app.config import TELEGRAM_BOT_TOKEN, TELEGRAM_CHAT_ID

logger = logging.getLogger(__name__)

TELEGRAM_API = "https://api.telegram.org/bot{token}/{method}"


def _send_message(text: str, parse_mode: str = "HTML") -> bool:
    """Send a message via Telegram Bot API."""
    if not TELEGRAM_BOT_TOKEN or not TELEGRAM_CHAT_ID:
        logger.warning("Telegram not configured — skipping notification")
        return False

    url = TELEGRAM_API.format(token=TELEGRAM_BOT_TOKEN, method="sendMessage")
    payload = {
        "chat_id": TELEGRAM_CHAT_ID,
        "text": text,
        "parse_mode": parse_mode,
        "disable_web_page_preview": True,
    }

    try:
        resp = requests.post(url, json=payload, timeout=10)
        resp.raise_for_status()
        result = resp.json()
        if result.get("ok"):
            logger.info("Telegram message sent")
            return True
        else:
            logger.error("Telegram API error: %s", result)
            return False
    except requests.RequestException as e:
        logger.error("Failed to send Telegram message: %s", e)
        return False


def notify_tracking_update(
    tracking_number: str,
    product_name: str,
    old_status: str,
    new_status: str,
    estimated_delivery: str = "",
    carrier: str = "",
):
    """Send tracking status update notification."""
    status_emoji = {
        "Đã giao": "✅",
        "Đang giao": "🚚",
        "Đang vận chuyển": "📦",
        "Đã gửi": "📤",
        "Đã lấy hàng": "🏭",
    }
    emoji = status_emoji.get(new_status, "📋")

    text = (
        f"{emoji} <b>Cập nhật vận đơn</b>\n\n"
        f"📦 <b>Mã:</b> <code>{tracking_number}</code>\n"
        f"🏷 <b>Sản phẩm:</b> {product_name}\n"
        f"📋 <b>Trạng thái:</b> {old_status} → <b>{new_status}</b>\n"
    )

    if carrier:
        text += f"🚛 <b>Vận chuyển:</b> {carrier}\n"
    if estimated_delivery:
        text += f"📅 <b>Dự kiến:</b> {estimated_delivery}\n"

    _send_message(text)


def notify_price_drop(
    product_name: str,
    product_url: str,
    old_price: float,
    new_price: float,
    drop_pct: float,
):
    """Send price drop alert notification."""
    text = (
        f"🔥 <b>GIẢM GIÁ!</b>\n\n"
        f"🏷 <b>{product_name}</n"
        f"💰 <b>{old_price:,.0f}</b> → <b>{new_price:,.0f}</b> (−{drop_pct:.0f}%)\n"
        f"🔗 <a href=\"{product_url}\">Xem sản phẩm</a>"
    )
    _send_message(text)


def notify_error(module: str, error: str):
    """Send error notification."""
    text = (
        f"⚠️ <b>Lỗi hệ thống</b>\n\n"
        f"📍 <b>Module:</b> {module}\n"
        f"❌ <b>Chi tiết:</b> {error}"
    )
    _send_message(text)


def notify_summary(
    orders_updated: int,
    prices_checked: int,
    price_drops: int,
    errors: int,
):
    """Send periodic run summary."""
    text = (
        f"📊 <b>Báo cáo định kỳ</b>\n\n"
        f"📦 Đơn hàng cập nhật: {orders_updated}\n"
        f"💰 Sản phẩm kiểm tra giá: {prices_checked}\n"
        f"🔥 Phát hiện giảm giá: {price_drops}\n"
        f"⚠️ Lỗi: {errors}"
    )
    _send_message(text)
