"""1688.com (Alibaba China) platform scraper."""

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
        "Referer": "https://www.1688.com/",
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    }


class Alibaba1688Platform(Platform):
    name = "1688"
    base_url = "https://www.1688.com"
    currency = "CNY"

    def extract_product_id(self, url: str) -> Optional[str]:
        patterns = [
            r'offer/(\d+)\.html',
            r'[?&]offerId=(\d+)',
            r'/(\d{10,})\.html',
        ]
        for p in patterns:
            m = re.search(p, url)
            if m:
                return m.group(1)
        return None

    def fetch_product(self, url: str, cookies: Optional[Dict[str, str]] = None) -> PlatformResult:
        item_id = self.extract_product_id(url)
        if not item_id:
            return PlatformResult(platform="1688", error="Cannot extract offer ID")

        try:
            # 1688 mobile API
            api_url = f"https://h5api.m.1688.com/h5/mtop.alibaba.trade.read.detail/1.0/"
            params = {
                "appKey": "12574478",
                "data": json.dumps({"offerId": item_id}),
            }
            headers = _headers()
            if cookies:
                headers["Cookie"] = "; ".join(f"{k}={v}" for k, v in cookies.items())

            resp = requests.get(api_url, params=params, headers=headers, timeout=15)
            resp.raise_for_status()
            data = resp.json()
        except Exception as e:
            # Fallback: parse HTML page directly
            return self._fetch_from_html(url, item_id, cookies)

        result_data = data.get("data", {})
        title = result_data.get("subject", "")
        price_range = result_data.get("priceRange", [])
        price = self._safe_float(price_range[0]) if price_range else 0.0

        return PlatformResult(
            platform="1688",
            product_id=item_id,
            product_name=title,
            product_url=url,
            shop_name=result_data.get("companyName", ""),
            price=price,
            currency="CNY",
        )

    def _fetch_from_html(
        self, url: str, item_id: str, cookies: Optional[Dict[str, str]] = None
    ) -> PlatformResult:
        """Fallback: scrape product page HTML."""
        try:
            headers = _headers()
            if cookies:
                headers["Cookie"] = "; ".join(f"{k}={v}" for k, v in cookies.items())

            resp = requests.get(url, headers=headers, timeout=15)
            resp.raise_for_status()
            html = resp.text

            # Extract title from <title> tag
            title_match = re.search(r'<title>(.*?)</title>', html)
            title = title_match.group(1).strip() if title_match else ""

            # Extract price — 1688 uses various patterns
            price = 0.0
            price_patterns = [
                r'"price"\s*:\s*"?([\d.]+)"?',
                r'data-price="([\d.]+)"',
                r'class="price"[^>]*>([\d.]+)',
                r'¥\s*([\d.]+)',
            ]
            for pp in price_patterns:
                m = re.search(pp, html)
                if m:
                    price = self._safe_float(m.group(1))
                    if price > 0:
                        break

            return PlatformResult(
                platform="1688",
                product_id=item_id,
                product_name=title,
                product_url=url,
                price=price,
                currency="CNY",
            )
        except Exception as e:
            return PlatformResult(platform="1688", product_url=url, error=str(e))

    def search_products(self, keyword: str, limit: int = 10) -> List[PlatformResult]:
        try:
            url = f"https://s.1688.com/selloffer/offer_search.htm?keywords={keyword}"
            resp = requests.get(url, headers=_headers(), timeout=15)
            resp.raise_for_status()

            # Parse search results from HTML
            results = []
            # 1688 search results are embedded in __INIT_DATA or similar JSON
            items_match = re.findall(
                r'"id"\s*:\s*"(\d+)".*?"subject"\s*:\s*"([^"]+)".*?"price"\s*:\s*"?([\d.]+)"?',
                resp.text,
            )
            for item_id, name, price in items_match[:limit]:
                results.append(PlatformResult(
                    platform="1688",
                    product_id=item_id,
                    product_name=name,
                    product_url=f"https://detail.1688.com/offer/{item_id}.html",
                    price=self._safe_float(price),
                    currency="CNY",
                ))
            return results
        except Exception as e:
            logger.error("1688 search failed: %s", e)
            return []
