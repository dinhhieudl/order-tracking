"""Extended models — all tables for 8 features."""

from datetime import datetime
from sqlalchemy import (
    create_engine, Column, Integer, String, Float, DateTime, Text, Boolean, JSON
)
from sqlalchemy.orm import declarative_base, sessionmaker

from app.config import DATABASE_URL

engine = create_engine(DATABASE_URL, echo=False)
SessionLocal = sessionmaker(bind=engine)
Base = declarative_base()


# ── Feature 1: Multi-Platform ───────────────────────────────────────────────

class PlatformProduct(Base):
    """Product tracked across any platform."""
    __tablename__ = "platform_products"

    id = Column(Integer, primary_key=True, autoincrement=True)
    platform = Column(String(32), nullable=False, index=True)  # taobao, 1688, jd, pdd
    product_id = Column(String(64), nullable=False)
    product_url = Column(String(512), nullable=False)
    product_name = Column(String(256), default="")
    shop_name = Column(String(128), default="")
    current_price = Column(Float, default=0.0)
    currency = Column(String(8), default="CNY")
    sales_count = Column(Integer, default=0)
    rating = Column(Float, default=0.0)
    last_checked = Column(DateTime, default=datetime.utcnow)
    created_at = Column(DateTime, default=datetime.utcnow)

    __table_args__ = (
        {"sqlite_autoincrement": True},
    )


class PricePoint(Base):
    """Price history for any platform product."""
    __tablename__ = "price_points"

    id = Column(Integer, primary_key=True, autoincrement=True)
    platform = Column(String(32), nullable=False, index=True)
    product_id = Column(String(64), nullable=False, index=True)
    product_url = Column(String(512), nullable=False)
    price = Column(Float, nullable=False)
    original_price = Column(Float, nullable=True)
    discount_pct = Column(Float, default=0.0)
    checked_at = Column(DateTime, default=datetime.utcnow)


# ── Feature 2: Auto Order Import ────────────────────────────────────────────

class AutoOrder(Base):
    """Orders auto-crawled from Taobao My Orders page."""
    __tablename__ = "auto_orders"

    id = Column(Integer, primary_key=True, autoincrement=True)
    order_id = Column(String(64), unique=True, nullable=False, index=True)
    product_name = Column(String(256), default="")
    product_url = Column(String(512), default="")
    product_image = Column(String(512), default="")
    price = Column(Float, default=0.0)
    quantity = Column(Integer, default=1)
    status = Column(String(64), default="")
    tracking_number = Column(String(64), default="")
    shop_name = Column(String(128), default="")
    order_time = Column(DateTime, nullable=True)
    imported_at = Column(DateTime, default=datetime.utcnow)
    synced_to_sheet = Column(Boolean, default=False)


# ── Feature 3: Currency Converter ───────────────────────────────────────────

class CurrencyRate(Base):
    """Cached exchange rates."""
    __tablename__ = "currency_rates"

    id = Column(Integer, primary_key=True, autoincrement=True)
    from_currency = Column(String(8), nullable=False)
    to_currency = Column(String(8), nullable=False)
    rate = Column(Float, nullable=False)
    source = Column(String(32), default="api")  # api, fallback, manual
    fetched_at = Column(DateTime, default=datetime.utcnow)


# ── Feature 4: Shipping Calculator ──────────────────────────────────────────

class ShippingEstimate(Base):
    """Shipping cost estimates."""
    __tablename__ = "shipping_estimates"

    id = Column(Integer, primary_key=True, autoincrement=True)
    product_url = Column(String(512), default="")
    product_name = Column(String(256), default="")
    weight_g = Column(Float, default=0.0)
    length_cm = Column(Float, default=0.0)
    width_cm = Column(Float, default=0.0)
    height_cm = Column(Float, default=0.0)
    volumetric_weight_g = Column(Float, default=0.0)
    chargeable_weight_g = Column(Float, default=0.0)
    shipping_cny = Column(Float, default=0.0)
    shipping_vnd = Column(Float, default=0.0)
    carrier = Column(String(32), default="")
    notes = Column(Text, default="")
    estimated_at = Column(DateTime, default=datetime.utcnow)


# ── Feature 5: Price Comparison ─────────────────────────────────────────────

class Comparison(Base):
    """Cross-platform price comparison result."""
    __tablename__ = "comparisons"

    id = Column(Integer, primary_key=True, autoincrement=True)
    search_term = Column(String(256), nullable=False)
    platform = Column(String(32), nullable=False)
    product_id = Column(String(64), default="")
    product_name = Column(String(256), default="")
    product_url = Column(String(512), default="")
    price = Column(Float, default=0.0)
    currency = Column(String(8), default="CNY")
    price_vnd = Column(Float, default=0.0)
    sales_count = Column(Integer, default=0)
    rating = Column(Float, default=0.0)
    searched_at = Column(DateTime, default=datetime.utcnow)


# ── Feature 6: Sale Calendar ────────────────────────────────────────────────

class SaleEvent(Base):
    """Chinese e-commerce sale events."""
    __tablename__ = "sale_events"

    id = Column(Integer, primary_key=True, autoincrement=True)
    name = Column(String(128), nullable=False)
    name_cn = Column(String(128), default="")
    platform = Column(String(32), default="all")  # taobao, jd, pdd, 1688, all
    event_date = Column(DateTime, nullable=False)
    end_date = Column(DateTime, nullable=True)
    description = Column(Text, default="")
    discount_range = Column(String(64), default="")  # e.g. "50-90%"
    is_active = Column(Boolean, default=False)
    notified = Column(Boolean, default=False)


# ── Feature 7: Bulk Import ──────────────────────────────────────────────────

class ImportBatch(Base):
    """Bulk import batch tracking."""
    __tablename__ = "import_batches"

    id = Column(Integer, primary_key=True, autoincrement=True)
    source = Column(String(32), default="csv")  # csv, text, clipboard
    filename = Column(String(256), default="")
    total_urls = Column(Integer, default=0)
    imported = Column(Integer, default=0)
    failed = Column(Integer, default=0)
    created_at = Column(DateTime, default=datetime.utcnow)


class ImportedURL(Base):
    """Individual URLs from bulk import."""
    __tablename__ = "imported_urls"

    id = Column(Integer, primary_key=True, autoincrement=True)
    batch_id = Column(Integer, nullable=False, index=True)
    platform = Column(String(32), default="")
    product_url = Column(String(512), nullable=False)
    product_name = Column(String(256), default="")
    status = Column(String(32), default="pending")  # pending, done, error
    error_msg = Column(Text, default="")
    created_at = Column(DateTime, default=datetime.utcnow)


# ── Feature 8: Analytics ────────────────────────────────────────────────────

class SpendingRecord(Base):
    """Manual or auto spending records."""
    __tablename__ = "spending"

    id = Column(Integer, primary_key=True, autoincrement=True)
    order_id = Column(String(64), default="")
    product_name = Column(String(256), default="")
    platform = Column(String(32), default="taobao")
    amount_cny = Column(Float, default=0.0)
    amount_vnd = Column(Float, default=0.0)
    category = Column(String(64), default="other")
    order_date = Column(DateTime, nullable=True)
    recorded_at = Column(DateTime, default=datetime.utcnow)


def init_db():
    Base.metadata.create_all(engine)
