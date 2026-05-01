"""
Scheduler — orchestrates tracking checks and price monitoring on a cron schedule.
"""

import logging
import sys
import time
from datetime import datetime

import schedule

from app.config import TRACKING_INTERVAL_HOURS, PRICE_CHECK_INTERVAL_HOURS
from app.models import init_db, SessionLocal, Order
from app.cookie_grabber import get_taobao_cookies
from app.tracking import track_orders_batch, normalize_status
from app.price_monitor import check_price_and_alert
from app.sheets import (
    read_tracking_orders,
    write_tracking_update,
    read_price_watch_list,
    write_price_update,
)
from app.telegram_bot import (
    notify_tracking_update,
    notify_price_drop,
    notify_error,
    notify_summary,
)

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
    """Main tracking cycle: read sheet → query Taobao → update sheet → notify."""
    logger.info("=== Starting tracking cycle ===")
    orders_updated = 0
    errors = 0

    try:
        # 1. Read orders from Google Sheets
        orders = read_tracking_orders()
        if not orders:
            logger.info("No tracking orders found in sheet")
            return

        tracking_numbers = [o["tracking_number"] for o in orders]
        logger.info("Found %d orders to track", len(tracking_numbers))

        # 2. Get cookies once for the batch
        try:
            cookies = get_taobao_cookies()
        except RuntimeError as e:
            logger.error("Cookie extraction failed: %s", e)
            notify_error("CookieGrabber", str(e))
            return

        # 3. Track all orders
        results = track_orders_batch(tracking_numbers, cookies)

        # 4. Update sheet and send notifications
        for order, result in zip(orders, results):
            if result.get("error"):
                errors += 1
                continue

            new_status = result["status_vi"]
            old_status = order.get("status", "")

            # Only update if status changed
            if new_status != old_status:
                est = result.get("estimated_delivery", "")

                try:
                    write_tracking_update(
                        sheet_row=order["sheet_row"],
                        status=new_status,
                        est_delivery=est,
                    )
                    orders_updated += 1

                    notify_tracking_update(
                        tracking_number=order["tracking_number"],
                        product_name=order["product_name"],
                        old_status=old_status,
                        new_status=new_status,
                        estimated_delivery=est,
                        carrier=result.get("carrier", ""),
                    )
                except Exception as e:
                    logger.error("Failed to update sheet for %s: %s", order["tracking_number"], e)
                    errors += 1

    except Exception as e:
        logger.error("Tracking cycle failed: %s", e)
        notify_error("TrackingCycle", str(e))
        errors += 1

    logger.info("=== Tracking cycle done: %d updated, %d errors ===", orders_updated, errors)
    return orders_updated, errors


def run_price_cycle():
    """Price monitoring cycle: read URLs → check prices → alert on drops."""
    logger.info("=== Starting price check cycle ===")
    prices_checked = 0
    price_drops = 0
    errors = 0

    try:
        # 1. Read product URLs from Google Sheets
        products = read_price_watch_list()
        if not products:
            logger.info("No products to watch in sheet")
            return

        logger.info("Found %d products to check", len(products))

        # 2. Get cookies
        try:
            cookies = get_taobao_cookies()
        except RuntimeError as e:
            logger.error("Cookie extraction failed: %s", e)
            notify_error("CookieGrabber", str(e))
            return

        # 3. Check each product
        for product in products:
            try:
                alert = check_price_and_alert(
                    product_url=product["product_url"],
                    product_name=product["product_name"],
                    cookies=cookies,
                )
                prices_checked += 1

                if alert:
                    price_drops += 1
                    notify_price_drop(
                        product_name=alert["product_name"],
                        product_url=alert["product_url"],
                        old_price=alert["old_price"],
                        new_price=alert["new_price"],
                        drop_pct=alert["drop_pct"],
                    )

                    # Update sheet
                    write_price_update(
                        sheet_row=product["sheet_row"],
                        product_name=alert["product_name"],
                        current_price=alert["new_price"],
                        old_price=alert["old_price"],
                        discount=alert["drop_pct"],
                        updated=datetime.now().strftime("%Y-%m-%d %H:%M"),
                    )

            except Exception as e:
                logger.error("Price check failed for %s: %s", product["product_url"], e)
                errors += 1

    except Exception as e:
        logger.error("Price cycle failed: %s", e)
        notify_error("PriceCycle", str(e))
        errors += 1

    logger.info(
        "=== Price cycle done: %d checked, %d drops, %d errors ===",
        prices_checked, price_drops, errors,
    )
    return prices_checked, price_drops, errors


def run_full_cycle():
    """Run both tracking and price cycles, then send summary."""
    logger.info("=" * 50)
    logger.info("Starting full cycle at %s", datetime.now().isoformat())
    logger.info("=" * 50)

    tracking_result = run_tracking_cycle()
    price_result = run_price_cycle()

    # Unpack results
    orders_updated = tracking_result[0] if tracking_result else 0
    tracking_errors = tracking_result[1] if tracking_result else 0
    prices_checked = price_result[0] if price_result else 0
    price_drops = price_result[1] if price_result else 0
    price_errors = price_result[2] if price_result else 0

    total_errors = tracking_errors + price_errors

    notify_summary(
        orders_updated=orders_updated,
        prices_checked=prices_checked,
        price_drops=price_drops,
        errors=total_errors,
    )


def main():
    """Entry point — initialize DB and start scheduler."""
    logger.info("Initializing Taobao Smart Tracking & Price Watcher")
    init_db()

    # Schedule jobs
    schedule.every(TRACKING_INTERVAL_HOURS).hours.do(run_tracking_cycle)
    schedule.every(PRICE_CHECK_INTERVAL_HOURS).hours.do(run_price_cycle)

    # Run once immediately
    run_full_cycle()

    logger.info(
        "Scheduler started — tracking every %dh, price check every %dh",
        TRACKING_INTERVAL_HOURS, PRICE_CHECK_INTERVAL_HOURS,
    )

    while True:
        schedule.run_pending()
        time.sleep(60)


if __name__ == "__main__":
    main()
