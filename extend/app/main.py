"""Extended features entry point & scheduler."""

import logging
import sys
import time
from datetime import datetime

import schedule

from app.config import TRACKING_INTERVAL_HOURS, PRICE_CHECK_INTERVAL_HOURS
from app.models import init_db
from app.platforms import get_platform, detect_platform
from app.currency import convert, cny_to_vnd, get_rate_table
from app.shipping import estimate_shipping, compare_tiers
from app.compare import compare_product_across_platforms
from app.sale_calendar import seed_sale_events, get_upcoming_events
from app.auto_order import crawl_my_orders, save_orders_to_db
from app.bulk_import import parse_urls_from_text, import_urls
from app.analytics import get_spending_summary, generate_insights
from app.telegram_bot import (
    notify_price_drop, notify_sale_event, notify_import_summary,
    notify_analytics_summary,
)
from app.sheets import read_tracking_orders, write_tracking_update, read_price_watch_list, write_price_update

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    handlers=[
        logging.StreamHandler(sys.stdout),
        logging.FileHandler("app.log"),
    ],
)
logger = logging.getLogger(__name__)


def run_tracking_cycle():
    """Feature 1 — Multi-platform tracking."""
    logger.info("=== Tracking cycle ===")
    try:
        orders = read_tracking_orders()
        if not orders:
            logger.info("No orders in sheet")
            return

        cookies = None
        try:
            cookies = get_platform("taobao").cookies if hasattr(get_platform("taobao"), "cookies") else None
        except Exception:
            pass

        for order in orders:
            tn = order["tracking_number"]
            platform = detect_platform(tn) if "http" in tn else "taobao"
            try:
                p = get_platform(platform)
                # For tracking, use taobao logistics API
                from app.platforms.taobao import get_taobao_cookies
                from app.tracking_ext import track_order_status
                result = track_order_status(tn, cookies)
                if result and result.get("status_vi") != order.get("status"):
                    write_tracking_update(
                        sheet_row=order["sheet_row"],
                        status=result["status_vi"],
                        est_delivery=result.get("estimated_delivery", ""),
                    )
            except Exception as e:
                logger.error("Track failed for %s: %s", tn, e)
    except Exception as e:
        logger.error("Tracking cycle failed: %s", e)


def run_price_cycle():
    """Feature 1 + 5 — Multi-platform price monitoring + comparison."""
    logger.info("=== Price check cycle ===")
    try:
        products = read_price_watch_list()
        if not products:
            logger.info("No products in watch list")
            return

        for product in products:
            url = product["product_url"]
            platform_name = detect_platform(url)
            try:
                platform = get_platform(platform_name)
                result = platform.fetch_product(url)
                if result.error:
                    logger.warning("Price fetch error: %s", result.error)
                    continue

                # Save price point
                from app.models import PricePoint, SessionLocal
                db = SessionLocal()
                try:
                    pp = PricePoint(
                        platform=platform_name,
                        product_id=result.product_id,
                        product_url=url,
                        price=result.price,
                        original_price=result.original_price,
                        discount_pct=result.discount_pct,
                    )
                    db.add(pp)
                    db.commit()
                finally:
                    db.close()

                # Check for price drop vs previous
                _check_and_alert_price_drop(url, result.price, product["product_name"])

            except Exception as e:
                logger.error("Price check failed for %s: %s", url, e)
    except Exception as e:
        logger.error("Price cycle failed: %s", e)


def _check_and_alert_price_drop(url: str, current_price: float, product_name: str):
    """Check if price dropped and send alert."""
    from app.models import PricePoint, SessionLocal
    db = SessionLocal()
    try:
        prev = (
            db.query(PricePoint)
            .filter(PricePoint.product_url == url)
            .order_by(PricePoint.checked_at.desc())
            .offset(1)  # Skip the one we just added
            .first()
        )
        if prev and current_price < prev.price and prev.price > 0:
            drop_pct = round((1 - current_price / prev.price) * 100, 1)
            if drop_pct >= 5:
                notify_price_drop(product_name, url, prev.price, current_price, drop_pct)
    finally:
        db.close()


def run_auto_order_import():
    """Feature 2 — Auto import orders from Taobao."""
    logger.info("=== Auto order import ===")
    try:
        orders = crawl_my_orders()
        if orders:
            new_count = save_orders_to_db(orders)
            logger.info("Imported %d new orders", new_count)
    except Exception as e:
        logger.error("Auto import failed: %s", e)


def check_sale_events():
    """Feature 6 — Check upcoming sale events."""
    logger.info("=== Sale event check ===")
    try:
        events = get_upcoming_events(3)
        for e in events:
            if e["days_until"] <= 3:
                notify_sale_event(e["name"], e["days_until"], e["discount_range"], e["description"])
    except Exception as e:
        logger.error("Sale check failed: %s", e)


def run_analytics_report():
    """Feature 8 — Periodic analytics summary."""
    logger.info("=== Analytics report ===")
    try:
        summary = get_spending_summary(7, "platform")
        if summary["order_count"] > 0:
            notify_analytics_summary(
                summary["total_cny"], summary["total_vnd"],
                summary["order_count"], 7,
            )
    except Exception as e:
        logger.error("Analytics report failed: %s", e)


def demo_features():
    """Demo all 8 features with sample data."""
    logger.info("=" * 60)
    logger.info("DEMO: Running all 8 extended features")
    logger.info("=" * 60)

    # Feature 3: Currency
    logger.info("\n--- Feature 3: Currency Converter ---")
    r = convert(100, "CNY", "VND")
    logger.info("100 CNY = %s VND (rate: %s, source: %s)", f"{r['result']:,.0f}", r['rate'], r['source'])
    rates = get_rate_table()
    for pair, rate in rates.items():
        logger.info("  %s: %s", pair, rate)

    # Feature 4: Shipping
    logger.info("\n--- Feature 4: Shipping Calculator ---")
    est = estimate_shipping(weight_g=500, category="clothing", tier="standard", quantity=2)
    logger.info("500g × 2 = ¥%.1f (₫%s)", est["shipping_cny"], f"{est['shipping_vnd']:,.0f}")
    tiers = compare_tiers(weight_g=800, category="shoes")
    for t in tiers:
        logger.info("  %s: ¥%.1f (₫%s) — %s days", t["tier_name"], t["shipping_cny"], f"{t['shipping_vnd']:,.0f}", t["delivery_days"])

    # Feature 6: Sale Calendar
    logger.info("\n--- Feature 6: Sale Calendar ---")
    seed_sale_events()
    events = get_upcoming_events(60)
    for e in events:
        logger.info("  %s — %s (còn %d ngày) — %s", e["name"], e["event_date"], e["days_until"], e["discount_range"])

    # Feature 8: Analytics
    logger.info("\n--- Feature 8: Analytics ---")
    from app.analytics import record_spending
    record_spending("DEMO001", "Áo khoác mùa đông", "taobao", 299.0, "clothing")
    record_spending("DEMO002", "Giày thể thao", "1688", 189.0, "shoes")
    record_spending("DEMO003", "Tai nghe BT", "jd", 89.0, "electronics")
    summary = get_spending_summary(30, "category")
    logger.info("Spending by category: %s", summary["breakdown"])
    insights = generate_insights(30)
    for i in insights:
        logger.info("  %s", i)

    logger.info("\n" + "=" * 60)
    logger.info("DEMO COMPLETE")
    logger.info("=" * 60)


def main():
    """Entry point."""
    logger.info("Initializing Taobao Tracker Extended")
    init_db()
    seed_sale_events()

    # Schedule
    schedule.every(TRACKING_INTERVAL_HOURS).hours.do(run_tracking_cycle)
    schedule.every(PRICE_CHECK_INTERVAL_HOURS).hours.do(run_price_cycle)
    schedule.every(6).hours.do(run_auto_order_import)
    schedule.every(12).hours.do(check_sale_events)
    schedule.every().day.at("09:00").do(run_analytics_report)

    # Run demo first
    demo_features()

    # Run once
    run_tracking_cycle()
    run_price_cycle()
    check_sale_events()

    logger.info("Scheduler started")
    while True:
        schedule.run_pending()
        time.sleep(60)


if __name__ == "__main__":
    main()
