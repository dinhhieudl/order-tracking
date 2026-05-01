"""JD.com (Jingdong) platform scraper."""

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
        "Referer": "https://www.jd.com/",
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    }


class JDPlatform(Platform):
    name = "jd"
    base_url = "https://www.jd.com"
    currency = "CNY"

    def extract_product_id(self, url: str) -> Optional[str]:
        patterns = [
            r'jd\.com/(\d+)\.html',
            r'[?&]sku=(\d+)',
            r'/product/(\d+)\.',
            r'item\.jd\.com/(\d+)',
        ]
        for p in patterns:
            m = re.search(p, url)
            if m:
                return m.group(1)
        return None

    def fetch_product(self, url: str, cookies: Optional[Dict[str, str]] = None) -> PlatformResult:
        sku_id = self.extract_product_id(url)
        if not sku_id:
            return PlatformResult(platform="jd", error="Cannot extract SKU ID")

        # JD price API
        price_url = f"https://p.3.cn/prices/mgets?skuIds=J_{sku_id}"
        try:
            resp = requests.get(price_url, headers=_headers(), timeout=10)
            resp.raise_for_status()
            price_data = resp.json()
            price = self._safe_float(price_data[0].get("p", "0")) if price_data else 0.0
            orig_price = self._safe_float(price_data[0].get("m", "0")) if price_data else 0.0
        except Exception as e:
            logger.warning("JD price API failed for %s: %s", sku_id, e)
            price = 0.0
            orig_price = 0.0

        # Fetch product page for title
        product_name = ""
        try:
            page_resp = requests.get(url, headers=_headers(), timeout=10)
            page_resp.raise_for_status()
            title_match = re.search(r'<title>(.*?)</title>', page_resp.text)
            if title_match:
                product_name = title_match.group(1).strip()
                # JD titles often have "- 京东" suffix
                product_name = re.sub(r'\s*[-–—]\s*京东.*$', '', product_name)
        except Exception:
            pass

        discount = round((1 - price / orig_price) * 100, 1) if orig_price > 0 and price > 0 else 0

        return PlatformResult(
            platform="jd",
            product_id=sku_id,
            product_name=product_name,
            product_url=url,
            price=price,
            original_price=orig_price if orig_price > 0 else None,
            discount_pct=discount,
            currency="CNY",
        )

    def search_products(self, keyword: str, limit: int = 10) -> List[PlatformResult]:
        try:
            url = f"https://search.jd.com/Search?keyword={keyword}&enc=utf-8"
            resp = requests.get(url, headers=_headers(), timeout=15)
            resp.raise_for_status()

            results = []
            # Parse JD search results
            items = re.findall(
                r'data-sku="(\d+)".*?<em>(.*?)</em>.*?<i>([\d.]+)</i>',
                resp.text,
                re.DOTALL,
            )
            for sku, name_html, price in items[:limit]:
                name = re.sub(r'<[^>]+>', '', name_html).strip()
                results.append(PlatformResult(
                    platform="jd",
                    product_id=sku,
                    product_name=name,
                    product_url=f"https://item.jd.com/{sku}.html",
                    price=self._safe_float(price),
                    currency="CNY",
                ))
            return results
        except Exception as e:
            logger.error("JD search failed: %s", e)
            return []
