"""Feature 6: Sale Event Calendar — track Chinese e-commerce sales."""

import logging
from datetime import datetime, timedelta
from typing import List, Dict, Any

from app.models import SaleEvent, SessionLocal, init_db

logger = logging.getLogger(__name__)

# Major Chinese e-commerce sale events (recurring annually)
SALE_EVENTS_TEMPLATE = [
    {
        "name": "11.11 Singles' Day (Double 11)",
        "name_cn": "双十一",
        "platform": "all",
        "month": 11, "day": 11,
        "end_day": 12,
        "description": "Giảm giá lớn nhất năm — toàn sàn giảm 50-90%",
        "discount_range": "50-90%",
    },
    {
        "name": "6.18 Mid-Year Sale",
        "name_cn": "618年中大促",
        "platform": "jd",
        "month": 6, "day": 1,
        "end_day": 18,
        "description": "Sale giữa năm của JD, Taobao cũng tham gia",
        "discount_range": "30-70%",
    },
    {
        "name": "3.8 Women's Day",
        "name_cn": "三八女王节",
        "platform": "taobao",
        "month": 3, "day": 1,
        "end_day": 8,
        "description": "Sale cho sản phẩm nữ — mỹ phẩm, thời trang",
        "discount_range": "20-50%",
    },
    {
        "name": "12.12 Double 12",
        "name_cn": "双十二",
        "platform": "all",
        "month": 12, "day": 12,
        "end_day": 13,
        "description": "Sale cuối năm, bổ sung cho 11.11",
        "discount_range": "30-60%",
    },
    {
        "name": "Chinese New Year Sale",
        "name_cn": "年货节",
        "platform": "all",
        "month": 1, "day": 10,
        "end_day": 25,
        "description": "Sale Tết Trung Quốc — hàng hóa, quà tặng",
        "discount_range": "20-50%",
    },
    {
        "name": "5.20 Valentine's Day",
        "name_cn": "520表白日",
        "platform": "taobao",
        "month": 5, "day": 18,
        "end_day": 20,
        "description": "Sale Valentine Trung Quốc — quà tặng, thời trang",
        "discount_range": "15-40%",
    },
    {
        "name": "8.8 Summer Sale",
        "name_cn": "88会员日",
        "platform": "taobao",
        "month": 8, "day": 8,
        "end_day": 9,
        "description": "Sale mùa hè — độc quyền thành viên Taobao",
        "discount_range": "20-50%",
    },
    {
        "name": "9.9 Shopping Festival",
        "name_cn": "99划算节",
        "platform": "all",
        "month": 9, "day": 1,
        "end_day": 9,
        "description": "Lễ hội mua sắm 9.9",
        "discount_range": "20-50%",
    },
    {
        "name": "Black Friday (CN)",
        "name_cn": "黑色星期五",
        "platform": "all",
        "month": 11, "day": 22,
        "end_day": 26,
        "description": "Black Friday phiên bản Trung Quốc",
        "discount_range": "20-50%",
    },
    {
        "name": "Double 5 (5.5)",
        "name_cn": "五五盛典",
        "platform": "pdd",
        "month": 5, "day": 1,
        "end_day": 5,
        "description": "Sale lớn của Pinduoduo",
        "discount_range": "30-60%",
    },
]


def seed_sale_events(year: int = 0) -> int:
    """Seed sale events for a given year. Returns count added."""
    if year == 0:
        year = datetime.now().year

    init_db()
    db = SessionLocal()
    added = 0

    try:
        for template in SALE_EVENTS_TEMPLATE:
            event_date = datetime(year, template["month"], template["day"])
            end_date = datetime(year, template["month"], template["end_day"])

            # Check if already exists
            existing = db.query(SaleEvent).filter(
                SaleEvent.name == template["name"],
                SaleEvent.event_date >= datetime(year, 1, 1),
                SaleEvent.event_date < datetime(year + 1, 1, 1),
            ).first()

            if existing:
                continue

            event = SaleEvent(
                name=template["name"],
                name_cn=template["name_cn"],
                platform=template["platform"],
                event_date=event_date,
                end_date=end_date,
                description=template["description"],
                discount_range=template["discount_range"],
            )
            db.add(event)
            added += 1

        db.commit()
        logger.info("Seeded %d sale events for %d", added, year)
        return added
    except Exception as e:
        db.rollback()
        logger.error("Failed to seed sale events: %s", e)
        return 0
    finally:
        db.close()


def get_upcoming_events(days: int = 30) -> List[Dict[str, Any]]:
    """Get sale events coming in the next N days."""
    init_db()

    # Ensure events are seeded for this year and next
    seed_sale_events(datetime.now().year)
    seed_sale_events(datetime.now().year + 1)

    db = SessionLocal()
    try:
        now = datetime.utcnow()
        cutoff = now + timedelta(days=days)

        events = (
            db.query(SaleEvent)
            .filter(SaleEvent.event_date >= now, SaleEvent.event_date <= cutoff)
            .order_by(SaleEvent.event_date)
            .all()
        )

        result = []
        for e in events:
            days_until = (e.event_date - now).days
            result.append({
                "name": e.name,
                "name_cn": e.name_cn,
                "platform": e.platform,
                "event_date": e.event_date.strftime("%Y-%m-%d"),
                "end_date": e.end_date.strftime("%Y-%m-%d") if e.end_date else "",
                "days_until": days_until,
                "description": e.description,
                "discount_range": e.discount_range,
            })

        return result
    finally:
        db.close()


def get_active_events() -> List[Dict[str, Any]]:
    """Get currently active sale events."""
    init_db()
    db = SessionLocal()
    try:
        now = datetime.utcnow()
        events = (
            db.query(SaleEvent)
            .filter(SaleEvent.event_date <= now, SaleEvent.end_date >= now)
            .all()
        )
        return [
            {
                "name": e.name,
                "name_cn": e.name_cn,
                "platform": e.platform,
                "description": e.description,
                "discount_range": e.discount_range,
                "end_date": e.end_date.strftime("%Y-%m-%d") if e.end_date else "",
            }
            for e in events
        ]
    finally:
        db.close()


def format_upcoming_events(days: int = 30) -> str:
    """Format upcoming events as readable text."""
    events = get_upcoming_events(days)
    if not events:
        return f"Không có sự kiện sale trong {days} ngày tới."

    lines = [f"📅 Lịch sale Trung Quốc ({days} ngày tới):\n"]
    for e in events:
        emoji = "🔥" if e["days_until"] <= 3 else "📌"
        platform_tag = f"[{e['platform'].upper()}]" if e["platform"] != "all" else "[ALL]"
        lines.append(
            f"  {emoji} {e['name']} {platform_tag}\n"
            f"     📆 {e['event_date']} → {e['end_date']} (còn {e['days_until']} ngày)\n"
            f"     💰 {e['discount_range']} | {e['description']}"
        )
    return "\n".join(lines)
