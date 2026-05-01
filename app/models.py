"""
SQLAlchemy models — orders & price_history tables.
"""

from datetime import datetime
from sqlalchemy import (
    create_engine, Column, Integer, String, Float, DateTime, Text, Boolean
)
from sqlalchemy.orm import declarative_base, sessionmaker

from app.config import DATABASE_URL

engine = create_engine(DATABASE_URL, echo=False)
SessionLocal = sessionmaker(bind=engine)
Base = declarative_base()


class Order(Base):
    """Tracking order from Taobao."""
    __tablename__ = "orders"

    id = Column(Integer, primary_key=True, autoincrement=True)
    tracking_number = Column(String(64), unique=True, nullable=False, index=True)
    product_name = Column(String(256), default="")
    status = Column(String(128), default="Chờ xử lý")
    estimated_delivery = Column(String(32), default="")
    notes = Column(Text, default="")
    sheet_row = Column(Integer, default=0)  # Row index in Google Sheet for write-back
    carrier = Column(String(32), default="")  # e.g. YTO, SF, ZTO
    last_checked = Column(DateTime, default=datetime.utcnow)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    is_delivered = Column(Boolean, default=False)


class PriceRecord(Base):
    """Price history for a Taobao product."""
    __tablename__ = "price_history"

    id = Column(Integer, primary_key=True, autoincrement=True)
    product_url = Column(String(512), nullable=False, index=True)
    product_name = Column(String(256), default="")
    price = Column(Float, nullable=False)
    original_price = Column(Float, nullable=True)
    discount_pct = Column(Float, default=0.0)
    sheet_row = Column(Integer, default=0)
    checked_at = Column(DateTime, default=datetime.utcnow)


class PriceAlert(Base):
    """Alert sent for price drops."""
    __tablename__ = "price_alerts"

    id = Column(Integer, primary_key=True, autoincrement=True)
    product_url = Column(String(512), nullable=False)
    old_price = Column(Float, nullable=False)
    new_price = Column(Float, nullable=False)
    discount_pct = Column(Float, nullable=False)
    sent_at = Column(DateTime, default=datetime.utcnow)


def init_db():
    """Create all tables if they don't exist."""
    Base.metadata.create_all(engine)
