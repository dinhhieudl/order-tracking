"""Feature 5: Cross-Platform Price Comparison."""

import logging
from typing import List, Dict, Any, Optional
from concurrent.futures import ThreadPoolExecutor, as_completed

from app.platforms import PLATFORMS, detect_platform, get_platform
from app.platforms.base import PlatformResult
from app.currency import cny_to_vnd
from app.models import Comparison, SessionLocal, init_db

logger = logging.getLogger(__name__)


def compare_product_across_platforms(
    product_name: str,
    platforms: Optional[List[str]] = None,
    limit_per_platform: int = 5,
) -> List[Dict[str, Any]]:
    """
    Search for a product across multiple platforms and compare prices.

    Args:
        product_name: Product search keyword.
        platforms: List of platform names to search (default: all).
        limit_per_platform: Max results per platform.

    Returns:
        Sorted list of results with price comparison data.
    """
    if platforms is None:
        platforms = list(PLATFORMS.keys())

    all_results = []

    # Search each platform in parallel
    with ThreadPoolExecutor(max_workers=4) as executor:
        futures = {}
        for pname in platforms:
            try:
                platform = get_platform(pname)
                future = executor.submit(
                    _search_platform, platform, product_name, limit_per_platform
                )
                futures[future] = pname
            except Exception as e:
                logger.warning("Cannot search %s: %s", pname, e)

        for future in as_completed(futures):
            pname = futures[future]
            try:
                results = future.result(timeout=30)
                all_results.extend(results)
            except Exception as e:
                logger.error("Search failed for %s: %s", pname, e)

    # Sort by price (lowest first)
    all_results.sort(key=lambda x: x["price"])

    # Save to DB
    _save_comparisons(product_name, all_results)

    return all_results


def _search_platform(platform, keyword: str, limit: int) -> List[Dict[str, Any]]:
    """Search a single platform and format results."""
    results = platform.search_products(keyword, limit)
    formatted = []

    for r in results:
        if r.error or r.price <= 0:
            continue
        price_vnd = cny_to_vnd(r.price)
        formatted.append({
            "platform": r.platform,
            "product_id": r.product_id,
            "product_name": r.product_name,
            "product_url": r.product_url,
            "price_cny": r.price,
            "price_vnd": round(price_vnd, 0),
            "sales_count": r.sales_count,
            "rating": r.rating,
        })

    return formatted


def compare_from_urls(urls: List[str]) -> List[Dict[str, Any]]:
    """
    Compare prices for a list of product URLs (potentially from different platforms).
    """
    results = []

    for url in urls:
        pname = detect_platform(url)
        try:
            platform = get_platform(pname)
            product = platform.fetch_product(url)
            if product.error:
                results.append({"url": url, "platform": pname, "error": product.error})
                continue

            price_vnd = cny_to_vnd(product.price)
            results.append({
                "platform": pname,
                "product_name": product.product_name,
                "product_url": url,
                "price_cny": product.price,
                "price_vnd": round(price_vnd, 0),
                "original_price": product.original_price,
                "discount_pct": product.discount_pct,
                "shop_name": product.shop_name,
            })
        except Exception as e:
            results.append({"url": url, "platform": pname, "error": str(e)})

    results.sort(key=lambda x: x.get("price_cny", float("inf")))
    return results


def _save_comparisons(search_term: str, results: List[Dict[str, Any]]):
    """Save comparison results to DB."""
    init_db()
    db = SessionLocal()
    try:
        for r in results:
            if "error" in r:
                continue
            comp = Comparison(
                search_term=search_term,
                platform=r.get("platform", ""),
                product_id=r.get("product_id", ""),
                product_name=r.get("product_name", ""),
                product_url=r.get("product_url", ""),
                price=r.get("price_cny", 0),
                price_vnd=r.get("price_vnd", 0),
                sales_count=r.get("sales_count", 0),
            )
            db.add(comp)
        db.commit()
    except Exception as e:
        db.rollback()
        logger.warning("Failed to save comparisons: %s", e)
    finally:
        db.close()


def format_comparison(results: List[Dict[str, Any]], top_n: int = 10) -> str:
    """Format comparison results as readable text."""
    if not results:
        return "Không tìm thấy kết quả."

    lines = [f"🔍 So sánh giá — Top {min(top_n, len(results))} kết quả:\n"]

    for i, r in enumerate(results[:top_n], 1):
        if "error" in r:
            lines.append(f"  {i}. [{r['platform']}] ❌ {r['error']}")
            continue

        name = r.get("product_name", "N/A")[:40]
        price_cny = r.get("price_cny", 0)
        price_vnd = r.get("price_vnd", 0)
        platform = r.get("platform", "?").upper()
        sales = r.get("sales_count", 0)

        lines.append(
            f"  {i}. [{platform}] {name}\n"
            f"     ¥{price_cny:.0f} (₫{price_vnd:,.0f})"
            + (f" | Đã bán: {sales}" if sales > 0 else "")
        )

    return "\n".join(lines)
