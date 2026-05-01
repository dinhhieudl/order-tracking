"""Extended tracking — wraps base tracking with multi-platform support."""

import logging
from typing import Dict, Any, Optional, List

from app.platforms.taobao import get_taobao_cookies
from app.platforms import detect_platform

logger = logging.getLogger(__name__)


def track_order_status(
    tracking_number: str,
    cookies: Optional[Dict[str, str]] = None,
) -> Dict[str, Any]:
    """
    Track an order — delegates to Taobao logistics API.
    Extensible for third-party carriers after warehouse handoff.
    """
    if cookies is None:
        try:
            cookies = get_taobao_cookies()
        except RuntimeError as e:
            return {
                "tracking_number": tracking_number,
                "status": "ERROR",
                "status_vi": "Lỗi cookie",
                "estimated_delivery": "",
                "error": str(e),
            }

    # Import from base project tracking logic
    from app.tracking import query_taobao_logistics, normalize_status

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


def track_multi_platform(
    tracking_numbers: List[str],
    cookies: Optional[Dict[str, str]] = None,
) -> List[Dict[str, Any]]:
    """Track multiple orders, auto-detecting carrier."""
    if cookies is None:
        try:
            cookies = get_taobao_cookies()
        except RuntimeError:
            cookies = {}

    results = []
    for tn in tracking_numbers:
        try:
            result = track_order_status(tn, cookies)
            results.append(result)
        except Exception as e:
            results.append({
                "tracking_number": tn,
                "status": "ERROR",
                "status_vi": "Lỗi",
                "error": str(e),
            })
    return results
