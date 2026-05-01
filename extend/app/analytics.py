"""Feature 8: Analytics Engine — spending analysis, price trends, insights."""

import logging
from datetime import datetime, timedelta
from typing import List, Dict, Any, Optional
from collections import defaultdict

from sqlalchemy import func, extract

from app.models import (
    SpendingRecord, PricePoint, PlatformProduct,
    SessionLocal, init_db,
)
from app.currency import cny_to_vnd

logger = logging.getLogger(__name__)


def record_spending(
    order_id: str,
    product_name: str,
    platform: str,
    amount_cny: float,
    category: str = "other",
    order_date: Optional[datetime] = None,
) -> Dict[str, Any]:
    """Record a spending entry."""
    init_db()
    db = SessionLocal()
    try:
        amount_vnd = cny_to_vnd(amount_cny)
        record = SpendingRecord(
            order_id=order_id,
            product_name=product_name,
            platform=platform,
            amount_cny=amount_cny,
            amount_vnd=amount_vnd,
            category=category,
            order_date=order_date or datetime.utcnow(),
        )
        db.add(record)
        db.commit()
        return {
            "id": record.id,
            "amount_cny": amount_cny,
            "amount_vnd": round(amount_vnd, 0),
            "category": category,
        }
    finally:
        db.close()


def get_spending_summary(
    days: int = 30,
    group_by: str = "platform",
) -> Dict[str, Any]:
    """
    Get spending summary for the last N days.

    Args:
        days: Number of days to look back.
        group_by: 'platform', 'category', or 'month'.

    Returns:
        Summary with totals, breakdown, and trends.
    """
    init_db()
    db = SessionLocal()
    try:
        cutoff = datetime.utcnow() - timedelta(days=days)

        # Total spending
        total = db.query(
            func.sum(SpendingRecord.amount_cny),
            func.sum(SpendingRecord.amount_vnd),
            func.count(SpendingRecord.id),
        ).filter(SpendingRecord.recorded_at >= cutoff).first()

        total_cny = total[0] or 0
        total_vnd = total[1] or 0
        order_count = total[2] or 0

        # Breakdown
        breakdown = {}
        if group_by == "platform":
            rows = (
                db.query(
                    SpendingRecord.platform,
                    func.sum(SpendingRecord.amount_cny),
                    func.count(SpendingRecord.id),
                )
                .filter(SpendingRecord.recorded_at >= cutoff)
                .group_by(SpendingRecord.platform)
                .all()
            )
            breakdown = {r[0]: {"cny": r[1], "orders": r[2], "vnd": round(cny_to_vnd(r[1]), 0)} for r in rows}

        elif group_by == "category":
            rows = (
                db.query(
                    SpendingRecord.category,
                    func.sum(SpendingRecord.amount_cny),
                    func.count(SpendingRecord.id),
                )
                .filter(SpendingRecord.recorded_at >= cutoff)
                .group_by(SpendingRecord.category)
                .all()
            )
            breakdown = {r[0]: {"cny": r[1], "orders": r[2], "vnd": round(cny_to_vnd(r[1]), 0)} for r in rows}

        elif group_by == "month":
            rows = (
                db.query(
                    extract("year", SpendingRecord.order_date),
                    extract("month", SpendingRecord.order_date),
                    func.sum(SpendingRecord.amount_cny),
                    func.count(SpendingRecord.id),
                )
                .filter(SpendingRecord.recorded_at >= cutoff)
                .group_by(
                    extract("year", SpendingRecord.order_date),
                    extract("month", SpendingRecord.order_date),
                )
                .order_by(
                    extract("year", SpendingRecord.order_date),
                    extract("month", SpendingRecord.order_date),
                )
                .all()
            )
            breakdown = {
                f"{int(r[0])}-{int(r[1]):02d}": {"cny": r[2], "orders": r[3], "vnd": round(cny_to_vnd(r[2]), 0)}
                for r in rows
            }

        return {
            "period_days": days,
            "total_cny": round(total_cny, 2),
            "total_vnd": round(total_vnd, 0),
            "order_count": order_count,
            "avg_order_cny": round(total_cny / order_count, 2) if order_count > 0 else 0,
            "breakdown": breakdown,
            "group_by": group_by,
        }
    finally:
        db.close()


def get_price_trend(
    product_url: str,
    days: int = 30,
) -> List[Dict[str, Any]]:
    """Get price history for charting."""
    init_db()
    db = SessionLocal()
    try:
        cutoff = datetime.utcnow() - timedelta(days=days)
        records = (
            db.query(PricePoint)
            .filter(
                PricePoint.product_url == product_url,
                PricePoint.checked_at >= cutoff,
            )
            .order_by(PricePoint.checked_at)
            .all()
        )

        return [
            {
                "date": r.checked_at.strftime("%Y-%m-%d %H:%M"),
                "price": r.price,
                "original_price": r.original_price,
                "discount_pct": r.discount_pct,
                "platform": r.platform,
            }
            for r in records
        ]
    finally:
        db.close()


def get_top_products(limit: int = 10) -> List[Dict[str, Any]]:
    """Get top spending products."""
    init_db()
    db = SessionLocal()
    try:
        rows = (
            db.query(
                SpendingRecord.product_name,
                SpendingRecord.platform,
                func.sum(SpendingRecord.amount_cny).label("total_cny"),
                func.count(SpendingRecord.id).label("count"),
            )
            .group_by(SpendingRecord.product_name, SpendingRecord.platform)
            .order_by(func.sum(SpendingRecord.amount_cny).desc())
            .limit(limit)
            .all()
        )

        return [
            {
                "product_name": r[0],
                "platform": r[1],
                "total_cny": round(r[2], 2),
                "total_vnd": round(cny_to_vnd(r[2]), 0),
                "order_count": r[3],
            }
            for r in rows
        ]
    finally:
        db.close()


def generate_insights(days: int = 30) -> List[str]:
    """Generate spending insights and recommendations."""
    insights = []

    summary = get_spending_summary(days, "platform")
    if summary["order_count"] == 0:
        return ["Chưa có dữ liệu chi tiêu trong period này."]

    # Platform concentration
    breakdown = summary["breakdown"]
    if breakdown:
        top_platform = max(breakdown.items(), key=lambda x: x[1]["cny"])
        pct = (top_platform[1]["cny"] / summary["total_cny"] * 100) if summary["total_cny"] > 0 else 0
        if pct > 70:
            insights.append(
                f"⚠️ {pct:.0f}% chi tiêu tập trung ở {top_platform[0].upper()} — "
                f"thử so sánh giá ở sàn khác để tiết kiệm."
            )

    # High average order
    if summary["avg_order_cny"] > 500:
        insights.append(
            f"💰 Trung bình mỗi đơn ¥{summary['avg_order_cny']:.0f} "
            f"(₫{cny_to_vnd(summary['avg_order_cny']):,.0f}) — cân nhắc gom đơn để giảm phí ship."
        )

    # Spending velocity
    daily_avg = summary["total_cny"] / days
    if daily_avg > 100:
        insights.append(
            f"📈 Chi tiêu trung bình ¥{daily_avg:.0f}/ngày — "
            f"đặt alert để kiểm soát ngân sách."
        )

    return insights if insights else ["✅ Chi tiêu ổn định, không có gì bất thường."]
