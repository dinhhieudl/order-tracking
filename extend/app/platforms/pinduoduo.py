"""Pinduoduo (拼多多) platform scraper."""

import re
import json
import logging
from typing import Optional, Dict, List

import requests

from app.platforms.base import Platform, PlatformResult

logger = logging.getLogger(__name__)


def _headers() -> Dict[str, str]:
    return {
        "User-Agent": (
            "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
            "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
        ),
        "Referer": "https://www.pinduoduo.com/",
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    }


class PinduoduoPlatform(Platform):
    name = "pdd"
    base_url = "https://www.pinduoduo.com"
    currency = "CNY"

    def extract_product_id(self, url: str) -> Optional[str]:
        patterns = [
            r'goods_id=(\d+)',
            r'/goods/(\d+)',
            r'pinduoduo\.com.*?/(\d{8,})',
        ]
        for p in patterns:
            m = re.search(p, url)
            if m:
                return m.group(1)
        return None

    def fetch_product(self, url: str, cookies: Optional[Dict[str, str]] = None) -> PlatformResult:
        goods_id = self.extract_product_id(url)
        if not goods_id:
            return PlatformResult(platform="pdd", error="Cannot extract goods_id")

        try:
            # PDD mobile API
            api_url = "https://mobile.yangkeduo.com/proxy/api/api/mozart/goods/detail"
            payload = {"goods_id": goods_id, "page_from": "17"}
            headers = _headers()
            if cookies:
                headers["Cookie"] = "; ".join(f"{k}={v}" for k, v in cookies.items())

            resp = requests.post(api_url, json=payload, headers=headers, timeout=15)
            resp.raise_for_status()
            data = resp.json()
        except Exception as e:
            return self._fetch_from_html(url, goods_id, cookies)

        goods = data.get("goods_detail_response", {}).get("goods_details", {})
        if not goods:
            return PlatformResult(platform="pdd", product_url=url, error="No data")

        price = self._safe_float(goods.get("min_group_price", 0)) / 100  # PDD prices in cents
        orig = self._safe_float(goods.get("market_price", 0)) / 100
        discount = round((1 - price / orig) * 100, 1) if orig > 0 and price > 0 else 0

        return PlatformResult(
            platform="pdd",
            product_id=goods_id,
            product_name=goods.get("goods_name", ""),
            product_url=url,
            shop_name=goods.get("mall_name", ""),
            price=price,
            original_price=orig if orig > 0 else None,
            discount_pct=discount,
            sales_count=int(self._safe_float(goods.get("sold_quantity", 0))),
            currency="CNY",
        )

    def _fetch_from_html(
        self, url: str, goods_id: str, cookies: Optional[Dict[str, str]] = None
    ) -> PlatformResult:
        """Fallback: scrape HTML page."""
        try:
            headers = _headers()
            if cookies:
                headers["Cookie"] = "; ".join(f"{k}={v}" for k, v in cookies.items())

            resp = requests.get(url, headers=headers, timeout=15)
            resp.raise_for_status()
            html = resp.text

            title_match = re.search(r'<title>(.*?)</title>', html)
            title = title_match.group(1).strip() if title_match else ""

            price = 0.0
            price_match = re.search(r'"price"\s*:\s*(\d+)', html)
            if price_match:
                price = self._safe_float(price_match.group(1)) / 100

            return PlatformResult(
                platform="pdd",
                product_id=goods_id,
                product_name=title,
                product_url=url,
                price=price,
                currency="CNY",
            )
        except Exception as e:
            return PlatformResult(platform="pdd", product_url=url, error=str(e))

    def search_products(self, keyword: str, limit: int = 10) -> List[PlatformResult]:
        try:
            api_url = "https://mobile.yangkeduo.com/proxy/api/search"
            payload = {"keyword": keyword, "page": 1, "size": limit}
            resp = requests.post(api_url, json=payload, headers=_headers(), timeout=15)
            resp.raise_for_status()
            data = resp.json()

            results = []
            items = data.get("goods_search_response", {}).get("goods_list", [])
            for item in items[:limit]:
                price = self._safe_float(item.get("min_group_price", 0)) / 100
                results.append(PlatformResult(
                    platform="pdd",
                    product_id=str(item.get("goods_id", "")),
                    product_name=item.get("goods_name", ""),
                    product_url=f"https://mobile.yangkeduo.com/goods.html?goods_id={item.get('goods_id')}",
                    price=price,
                    sales_count=int(self._safe_float(item.get("sold_quantity", 0))),
                    currency="CNY",
                ))
            return results
        except Exception as e:
            logger.error("PDD search failed: %s", e)
            return []
