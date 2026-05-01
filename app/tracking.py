"""
Tracking Module — fetches shipping status from Taobao logistics API.

Supports:
- Direct Taobao logistics query via h5 API
- Extensible for third-party carriers (after handoff to VN warehouse)
"""

import re
import json
import logging
from datetime import datetime, timedelta
from typing import Optional, Dict, Any, List

import requests

from app.cookie_grabber import get_taobao_cookies, get_session_headers

logger = logging.getLogger(__name__)

# Carrier code mapping
CARRIER_MAP = {
    "YT": "圆通速递",
    "SF": "顺丰速运",
    "ZTO": "中通快递",
    "STO": "申通快递",
    "YD": "韵达快递",
    "EMS": "EMS",
    "DBL": "德邦快递",
}


def detect_carrier(tracking_number: str) -> str:
    """Detect carrier from tracking number prefix."""
    tn = tracking_number.upper().strip()
    for prefix, name in CARRIER_MAP.items():
        if tn.startswith(prefix):
            return name
    return "未知快递"


def query_taobao_logistics(tracking_number: str, cookies: Dict[str, str]) -> Dict[str, Any]:
    """
    Query Taobao's internal logistics API for tracking status.

    Args:
        tracking_number: The shipping tracking number.
        cookies: Taobao login cookies.

    Returns:
        Dict with keys: status, estimated_delivery, details, carrier
    """
    headers = get_session_headers(cookies)
    carrier = detect_carrier(tracking_number)

    # Taobao H5 logistics query endpoint
    url = "https://h5api.m.taobao.com/h5/mtop.logistics.querylogistics/1.0/"
    params = {
        "appKey": "12574478",
        "data": json.dumps({
            "mailNo": tracking_number,
            "cpCode": _carrier_to_cpcode(carrier),
        }),
    }

    try:
        resp = requests.get(url, params=params, headers=headers, timeout=15)
        resp.raise_for_status()
        data = resp.json()
    except requests.RequestException as e:
        logger.warning("Logistics API request failed for %s: %s", tracking_number, e)
        return {
            "status": "查询失败",
            "estimated_delivery": "",
            "details": [],
            "carrier": carrier,
            "error": str(e),
        }

    # Parse response — Taobao wraps data in mtop format
    result = data.get("data", {}).get("result", {})
    if not result:
        return {
            "status": "无物流信息",
            "estimated_delivery": "",
            "details": [],
            "carrier": carrier,
        }

    # Extract latest status
    traces = result.get("mailTraceDO", {}).get("traceList", [])
    latest_status = traces[-1].get("desc", "未知") if traces else "未知"
    est_delivery = result.get("estimateTime", "")

    return {
        "status": latest_status,
        "estimated_delivery": est_delivery,
        "details": [
            {"time": t.get("time", ""), "desc": t.get("desc", "")}
            for t in traces
        ],
        "carrier": carrier,
    }


def _carrier_to_cpcode(carrier: str) -> str:
    """Map carrier name to Taobao cpCode."""
    mapping = {
        "圆通速递": "YTO",
        "顺丰速运": "SF",
        "中通快递": "ZTO",
        "申通快递": "STO",
        "韵达快递": "YD",
        "EMS": "EMS",
        "德邦快递": "DBL",
    }
    return mapping.get(carrier, "")


def normalize_status(raw_status: str) -> str:
    """
    Normalize raw Taobao status into user-friendly Vietnamese labels.
    """
    status_map = {
        "已签收": "Đã giao",
        "已签": "Đã giao",
        "派件中": "Đang giao",
        "运输中": "Đang vận chuyển",
        "已发出": "Đã gửi",
        "已揽收": "Đã lấy hàng",
        "待揽收": "Chờ lấy hàng",
        "到达": "Đã đến",
        "无物流信息": "Chưa có thông tin",
        "查询失败": "Lỗi tra cứu",
    }
    for cn, vi in status_map.items():
        if cn in raw_status:
            return vi
    return raw_status


def estimate_delivery_days(status: str) -> Optional[int]:
    """Rough ETA estimate based on current status (for display)."""
    estimates = {
        "Đã giao": 0,
        "Đang giao": 1,
        "Đang vận chuyển": 3,
        "Đã gửi": 4,
        "Đã lấy hàng": 5,
        "Chờ lấy hàng": 6,
    }
    return estimates.get(status, None)


def track_order(tracking_number: str, cookies: Optional[Dict[str, str]] = None) -> Dict[str, Any]:
    """
    High-level tracking: fetch cookies if needed, query logistics, normalize.

    Returns:
        Dict with: tracking_number, status, status_vi, estimated_delivery, carrier, details
    """
    if cookies is None:
        cookies = get_taobao_cookies()

    raw = query_taobao_logistics(tracking_number, cookies)
    status_vi = normalize_status(raw["status"])

    return {
        "tracking_number": tracking_number,
        "status": raw["status"],
        "status_vi": status_vi,
        "estimated_delivery": raw.get("estimated_delivery", ""),
        "carrier": raw.get("carrier", ""),
        "details": raw.get("details", []),
        "error": raw.get("error"),
    }


def track_orders_batch(
    tracking_numbers: List[str],
    cookies: Optional[Dict[str, str]] = None,
) -> List[Dict[str, Any]]:
    """Track multiple orders, sharing one cookie session."""
    if cookies is None:
        cookies = get_taobao_cookies()

    results = []
    for tn in tracking_numbers:
        try:
            result = track_order(tn, cookies)
            results.append(result)
        except Exception as e:
            logger.error("Failed to track %s: %s", tn, e)
            results.append({
                "tracking_number": tn,
                "status": "ERROR",
                "status_vi": "Lỗi",
                "estimated_delivery": "",
                "carrier": detect_carrier(tn),
                "details": [],
                "error": str(e),
            })
    return results
