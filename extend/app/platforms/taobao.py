"""Taobao/Tmall platform scraper."""

import re
import json
import logging
from typing import Optional, Dict, List

import requests

from app.platforms.base import Platform, PlatformResult

logger = logging.getLogger(__name__)

TAOBAO_DOMAINS = [".taobao.com", ".tmall.com", ".alibaba.com"]


def get_taobao_cookies(browser: str = "chrome") -> Dict[str, str]:
    """Extract Taobao cookies from browser."""
    try:
        import browser_cookie3
        getters = {
            "chrome": browser_cookie3.chrome,
            "edge": browser_cookie3.edge,
            "arc": browser_cookie3.arc,
            "firefox": browser_cookie3.firefox,
        }
        getter = getters.get(browser, browser_cookie3.chrome)
        cj = getter(domain_name=".taobao.com")
        cookies = {}
        for c in cj:
            if any(d in c.domain for d in TAOBAO_DOMAINS):
                cookies[c.name] = c.value
        if not cookies:
            raise RuntimeError("No Taobao cookies found")
        return cookies
    except Exception as e:
        raise RuntimeError(f"Cookie extraction failed: {e}") from e


def _headers(cookies: Dict[str, str]) -> Dict[str, str]:
    return {
        "User-Agent": (
            "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
            "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
        ),
        "Referer": "https://www.taobao.com/",
        "Accept": "application/json, text/plain, */*",
        "Cookie": "; ".join(f"{k}={v}" for k, v in cookies.items()),
    }


class TaobaoPlatform(Platform):
    name = "taobao"
    base_url = "https://www.taobao.com"
    currency = "CNY"

    def extract_product_id(self, url: str) -> Optional[str]:
        patterns = [
            r'[?&]id=(\d+)',
            r'/item/(\d+)',
            r'/i(\d+)\.htm',
        ]
        for p in patterns:
            m = re.search(p, url)
            if m:
                return m.group(1)
        return None

    def fetch_product(self, url: str, cookies: Optional[Dict[str, str]] = None) -> PlatformResult:
        if cookies is None:
            cookies = get_taobao_cookies()

        item_id = self.extract_product_id(url)
        if not item_id:
            return PlatformResult(platform="taobao", error="Cannot extract item ID")

        api_url = "https://h5api.m.taobao.com/h5/mtop.taobao.detail.getdetail/6.0/"
        params = {"appKey": "12574478", "data": json.dumps({"itemNumId": item_id})}

        try:
            resp = requests.get(api_url, params=params, headers=_headers(cookies), timeout=15)
            resp.raise_for_status()
            data = resp.json().get("data", {})
        except Exception as e:
            return PlatformResult(platform="taobao", product_url=url, error=str(e))

        item_info = data.get("itemInfoModel", {})
        price_info = data.get("priceModel", {})

        price = self._safe_float(price_info.get("price"))
        orig = self._safe_float(price_info.get("extraPrice", {}).get("price"))
        discount = round((1 - price / orig) * 100, 1) if orig > 0 and price > 0 else 0

        return PlatformResult(
            platform="taobao",
            product_id=item_id,
            product_name=item_info.get("title", ""),
            product_url=url,
            shop_name=item_info.get("shopName", ""),
            price=price,
            original_price=orig if orig > 0 else None,
            discount_pct=discount,
            sales_count=int(self._safe_float(item_info.get("sellCount", "0"))),
        )

    def search_products(self, keyword: str, limit: int = 10) -> List[PlatformResult]:
        """Search not implemented via API — requires Selenium."""
        logger.warning("Taobao search requires browser automation — not available headless")
        return []
