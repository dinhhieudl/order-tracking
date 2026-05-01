"""
Streamlit Dashboard — lightweight UI for viewing order tracking & price history.

Run: streamlit run app/dashboard.py
"""

import sys
from pathlib import Path

# Add project root to path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import streamlit as st
from datetime import datetime
from app.models import init_db, SessionLocal, Order, PriceRecord, PriceAlert

st.set_page_config(
    page_title="Taobao Tracker",
    page_icon="📦",
    layout="wide",
)

init_db()


def get_orders():
    db = SessionLocal()
    try:
        return db.query(Order).order_by(Order.updated_at.desc()).all()
    finally:
        db.close()


def get_price_records(product_url: str = None, limit: int = 100):
    db = SessionLocal()
    try:
        q = db.query(PriceRecord).order_by(PriceRecord.checked_at.desc())
        if product_url:
            q = q.filter(PriceRecord.product_url == product_url)
        return q.limit(limit).all()
    finally:
        db.close()


def get_price_alerts(limit: int = 50):
    db = SessionLocal()
    try:
        return db.query(PriceAlert).order_by(PriceAlert.sent_at.desc()).limit(limit).all()
    finally:
        db.close()


# --- Sidebar ---
st.sidebar.title("📦 Taobao Tracker")
page = st.sidebar.radio("Điều hướng", ["🏠 Tổng quan", "📦 Đơn hàng", "💰 Giá", "🔥 Cảnh báo"])

# --- Overview ---
if page == "🏠 Tổng quan":
    st.title("🏠 Tổng quan")

    col1, col2, col3 = st.columns(3)

    orders = get_orders()
    col1.metric("📦 Đơn hàng", len(orders))
    col2.metric("✅ Đã giao", sum(1 for o in orders if o.is_delivered))
    col3.metric("🚚 Đang vận chuyển", sum(1 for o in orders if not o.is_delivered))

    st.divider()

    alerts = get_price_alerts(10)
    if alerts:
        st.subheader("🔥 Cảnh báo giảm giá gần đây")
        for a in alerts:
            st.write(
                f"**{a.product_url[:50]}...** — "
                f"~~{a.old_price:,.0f}~~ → **{a.new_price:,.0f}** (−{a.discount_pct:.0f}%) "
                f"— {a.sent_at.strftime('%Y-%m-%d %H:%M')}"
            )
    else:
        st.info("Chưa có cảnh báo giảm giá nào.")

# --- Orders ---
elif page == "📦 Đơn hàng":
    st.title("📦 Đơn hàng")
    orders = get_orders()

    if not orders:
        st.info("Chưa có đơn hàng nào trong database.")
    else:
        for o in orders:
            status_color = "🟢" if o.is_delivered else "🟡"
            with st.expander(f"{status_color} {o.tracking_number} — {o.product_name}"):
                col1, col2 = st.columns(2)
                col1.write(f"**Trạng thái:** {o.status}")
                col2.write(f"**Ngày về dự kiến:** {o.estimated_delivery or 'N/A'}")
                col1.write(f"**Vận chuyển:** {o.carrier or 'N/A'}")
                col2.write(f"**Cập nhật:** {o.updated_at.strftime('%Y-%m-%d %H:%M') if o.updated_at else 'N/A'}")
                if o.notes:
                    st.write(f"**Ghi chú:** {o.notes}")

# --- Prices ---
elif page == "💰 Giá":
    st.title("💰 Lịch sử giá")
    records = get_price_records(limit=200)

    if not records:
        st.info("Chưa có dữ liệu giá nào.")
    else:
        # Group by product
        products = {}
        for r in records:
            key = r.product_url
            if key not in products:
                products[key] = {"name": r.product_name, "records": []}
            products[key]["records"].append(r)

        for url, data in products.items():
            with st.expander(f"🏷 {data['name'] or url[:60]}"):
                latest = data["records"][0]
                st.metric(
                    "Giá hiện tại",
                    f"{latest.price:,.0f}",
                    delta=f"−{latest.discount_pct:.0f}%" if latest.discount_pct > 0 else None,
                )

                # Price history table
                import pandas as pd
                df = pd.DataFrame([
                    {
                        "Ngày": r.checked_at.strftime("%Y-%m-%d %H:%M"),
                        "Giá": r.price,
                        "Giá gốc": r.original_price or "",
                        "Giảm": f"{r.discount_pct:.0f}%" if r.discount_pct > 0 else "",
                    }
                    for r in data["records"]
                ])
                st.dataframe(df, use_container_width=True)

# --- Alerts ---
elif page == "🔥 Cảnh báo":
    st.title("🔥 Cảnh báo giảm giá")
    alerts = get_price_alerts(100)

    if not alerts:
        st.info("Chưa có cảnh báo nào.")
    else:
        for a in alerts:
            st.error(
                f"🔥 **{a.product_url[:60]}** — "
                f"~~{a.old_price:,.0f}~~ → **{a.new_price:,.0f}** "
                f"(−{a.discount_pct:.0f}%) — "
                f"{a.sent_at.strftime('%Y-%m-%d %H:%M')}"
            )
