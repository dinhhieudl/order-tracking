"""Streamlit Dashboard — Extended features visualization."""

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import streamlit as st
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from datetime import datetime, timedelta

from app.models import init_db, SessionLocal, SpendingRecord, PricePoint, AutoOrder, SaleEvent, ImportBatch
from app.analytics import get_spending_summary, get_price_trend, get_top_products, generate_insights
from app.sale_calendar import get_upcoming_events, get_active_events
from app.currency import get_rate_table, convert
from app.shipping import estimate_shipping, compare_tiers, format_estimate
from app.bulk_import import get_import_batches
from app.compare import compare_product_across_platforms, format_comparison

st.set_page_config(page_title="Taobao Tracker Extended", page_icon="🛒", layout="wide")
init_db()

# ── Sidebar ─────────────────────────────────────────────────────────────────

st.sidebar.title("🛒 Taobao Tracker+")
page = st.sidebar.radio("Menu", [
    "🏠 Tổng quan",
    "📦 Đơn hàng",
    "💰 Lịch sử giá",
    "🔍 So sánh giá",
    "📅 Lịch sale",
    "💱 Tỷ giá",
    "🚚 Tính ship",
    "📥 Import URL",
    "📊 Phân tích chi tiêu",
])

# ── 1. Overview ─────────────────────────────────────────────────────────────

if page == "🏠 Tổng quan":
    st.title("🏠 Tổng quan")

    col1, col2, col3, col4 = st.columns(4)
    db = SessionLocal()
    try:
        order_count = db.query(AutoOrder).count()
        price_count = db.query(PricePoint).count()
        spend_total = db.query(SpendingRecord.amount_cny).all()
        total_cny = sum(r[0] for r in spend_total) if spend_total else 0
    finally:
        db.close()

    col1.metric("📦 Đơn hàng", order_count)
    col2.metric("📈 Lượt check giá", price_count)
    col3.metric("💰 Chi tiêu", f"¥{total_cny:,.0f}")
    col4.metric("💱 Tỷ giá CNY→VND", f"₫{convert(1, 'CNY', 'VND')['result']:,.0f}")

    st.divider()

    # Upcoming sales
    st.subheader("📅 Sale sắp tới")
    events = get_upcoming_events(30)
    if events:
        for e in events[:5]:
            emoji = "🔥" if e["days_until"] <= 3 else "📌"
            st.write(f"{emoji} **{e['name']}** — còn {e['days_until']} ngày ({e['discount_range']})")
    else:
        st.info("Không có sale trong 30 ngày tới.")

    # Insights
    st.subheader("💡 Insights")
    insights = generate_insights(30)
    for insight in insights:
        st.write(insight)

# ── 2. Orders ───────────────────────────────────────────────────────────────

elif page == "📦 Đơn hàng":
    st.title("📦 Đơn hàng tự động")
    db = SessionLocal()
    try:
        orders = db.query(AutoOrder).order_by(AutoOrder.imported_at.desc()).limit(100).all()
    finally:
        db.close()

    if not orders:
        st.info("Chưa có đơn hàng nào. Chạy Auto Import để lấy dữ liệu.")
    else:
        for o in orders:
            status_icon = "✅" if "签收" in o.status or "giao" in o.status.lower() else "🚚"
            with st.expander(f"{status_icon} {o.order_id} — {o.product_name[:50]}"):
                c1, c2, c3 = st.columns(3)
                c1.write(f"**Giá:** ¥{o.price:.0f}")
                c2.write(f"**Trạng thái:** {o.status}")
                c3.write(f"**Shop:** {o.shop_name}")
                if o.tracking_number:
                    st.write(f"**Vận đơn:** `{o.tracking_number}`")

# ── 3. Price History ────────────────────────────────────────────────────────

elif page == "💰 Lịch sử giá":
    st.title("💰 Lịch sử giá")

    db = SessionLocal()
    try:
        urls = db.query(PricePoint.product_url).distinct().limit(20).all()
    finally:
        db.close()

    if not urls:
        st.info("Chưa có dữ liệu giá.")
    else:
        selected_url = st.selectbox("Chọn sản phẩm", [u[0] for u in urls])
        days = st.slider("Số ngày", 7, 90, 30)

        trend = get_price_trend(selected_url, days)
        if trend:
            df = pd.DataFrame(trend)
            fig = px.line(df, x="date", y="price", title="Biểu đồ giá")
            if "original_price" in df.columns and df["original_price"].notna().any():
                fig.add_scatter(x=df["date"], y=df["original_price"], name="Giá gốc", line=dict(dash="dash"))
            st.plotly_chart(fig, use_container_width=True)
            st.dataframe(df, use_container_width=True)
        else:
            st.info("Không có dữ liệu cho sản phẩm này.")

# ── 4. Price Comparison ────────────────────────────────────────────────────

elif page == "🔍 So sánh giá":
    st.title("🔍 So sánh giá đa sàn")

    keyword = st.text_input("Nhập tên sản phẩm để so sánh:")
    platforms = st.multiselect("Sàn", ["taobao", "1688", "jd", "pdd"], default=["taobao", "1688", "jd"])

    if st.button("So sánh") and keyword:
        with st.spinner("Đang tìm kiếm trên các sàn..."):
            results = compare_product_across_platforms(keyword, platforms, limit_per_platform=5)

        if results:
            df = pd.DataFrame(results)
            st.dataframe(df[["platform", "product_name", "price_cny", "price_vnd", "sales_count"]], use_container_width=True)

            fig = px.bar(df, x="platform", y="price_cny", color="platform", title="So sánh giá (CNY)")
            st.plotly_chart(fig, use_container_width=True)

            st.code(format_comparison(results, top_n=10))
        else:
            st.warning("Không tìm thấy kết quả.")

# ── 5. Sale Calendar ────────────────────────────────────────────────────────

elif page == "📅 Lịch sale":
    st.title("📅 Lịch sale Trung Quốc")

    col1, col2 = st.columns(2)
    days = col1.slider("Xem trước (ngày)", 7, 90, 30)

    events = get_upcoming_events(days)
    active = get_active_events()

    if active:
        st.subheader("🔴 Đang diễn ra!")
        for e in active:
            st.success(f"🔥 **{e['name']}** — {e['discount_range']} — {e['description']}")

    if events:
        st.subheader(f"📌 Sắp tới ({len(events)} sự kiện)")
        df = pd.DataFrame(events)
        st.dataframe(
            df[["name", "platform", "event_date", "end_date", "days_until", "discount_range"]],
            use_container_width=True,
        )
    else:
        st.info(f"Không có sự kiện trong {days} ngày tới.")

# ── 6. Currency ─────────────────────────────────────────────────────────────

elif page == "💱 Tỷ giá":
    st.title("💱 Tỷ giá ngoại tệ")

    st.subheader("Bảng tỷ giá hiện tại")
    rates = get_rate_table()
    for pair, rate in rates.items():
        st.write(f"**{pair}:** {rate:,.4f}")

    st.divider()
    st.subheader("Chuyển đổi nhanh")
    c1, c2, c3 = st.columns(3)
    amount = c1.number_input("Số tiền", value=100.0, step=10.0)
    from_curr = c2.selectbox("Từ", ["CNY", "USD", "VND"], index=0)
    to_curr = c3.selectbox("Đến", ["VND", "CNY", "USD"], index=0)

    result = convert(amount, from_curr, to_curr)
    st.metric(f"{from_curr} → {to_curr}", f"{result['result']:,.2f}", help=f"Rate: {result['rate']} ({result['source']})")

# ── 7. Shipping ─────────────────────────────────────────────────────────────

elif page == "🚚 Tính ship":
    st.title("🚚 Tính phí vận chuyển")

    col1, col2 = st.columns(2)
    weight = col1.number_input("Cân nặng (gram)", value=500, step=100)
    category = col2.selectbox("Loại hàng", ["clothing", "shoes", "electronics", "accessories", "bags", "toys", "home", "default"])

    st.subheader("Kích thước (để tính volumetric, bỏ qua nếu không biết)")
    c1, c2, c3 = st.columns(3)
    length = c1.number_input("Dài (cm)", value=0.0, step=1.0)
    width = c2.number_input("Rộng (cm)", value=0.0, step=1.0)
    height = c3.number_input("Cao (cm)", value=0.0, step=1.0)

    qty = st.number_input("Số lượng", value=1, min_value=1, step=1)

    if st.button("Tính phí"):
        tiers = compare_tiers(weight_g=weight, category=category, quantity=qty)

        cols = st.columns(3)
        for i, tier in enumerate(tiers):
            with cols[i]:
                st.metric(
                    tier["tier_name"],
                    f"¥{tier['shipping_cny']:.1f}",
                    help=f"₫{tier['shipping_vnd']:,.0f} | {tier['delivery_days']} ngày",
                )
                st.caption(f"Chargeable: {tier['chargeable_weight_g']:.0f}g × {qty}")

# ── 8. Bulk Import ──────────────────────────────────────────────────────────

elif page == "📥 Import URL":
    st.title("📥 Import URL hàng loạt")

    tab1, tab2 = st.tabs(["Import mới", "Lịch sử"])

    with tab1:
        input_method = st.radio("Phương thức", ["Nhập text", "Upload CSV", "Upload TXT"])

        urls_text = ""
        if input_method == "Nhập text":
            urls_text = st.text_area("Dán URL vào đây (mỗi dòng hoặc bất kỳ đâu):", height=200)
        elif input_method == "Upload CSV":
            file = st.file_uploader("Chọn file CSV", type=["csv"])
            if file:
                urls_text = file.read().decode("utf-8")
        elif input_method == "Upload TXT":
            file = st.file_uploader("Chọn file TXT", type=["txt"])
            if file:
                urls_text = file.read().decode("utf-8")

        if st.button("Import") and urls_text:
            from app.bulk_import import parse_urls_from_text, import_urls

            parsed = parse_urls_from_text(urls_text)
            if parsed:
                st.write(f"Tìm thấy {len(parsed)} URL:")
                for p in parsed[:10]:
                    st.write(f"  [{p['platform'].upper()}] {p['url'][:80]}")

                result = import_urls(parsed, source="text")
                st.success(f"Import xong: {result['imported']} thành công, {result['failed']} lỗi")
            else:
                st.warning("Không tìm thấy URL nào.")

    with tab2:
        batches = get_import_batches()
        if batches:
            df = pd.DataFrame(batches)
            st.dataframe(df, use_container_width=True)
        else:
            st.info("Chưa có batch import nào.")

# ── 9. Analytics ────────────────────────────────────────────────────────────

elif page == "📊 Phân tích chi tiêu":
    st.title("📊 Phân tích chi tiêu")

    days = st.slider("Khoảng thời gian (ngày)", 7, 365, 30)
    group_by = st.selectbox("Nhóm theo", ["platform", "category", "month"])

    summary = get_spending_summary(days, group_by)

    col1, col2, col3 = st.columns(3)
    col1.metric("💰 Tổng CNY", f"¥{summary['total_cny']:,.0f}")
    col2.metric("💰 Tổng VND", f"₫{summary['total_vnd']:,.0f}")
    col3.metric("📦 Đơn hàng", summary["order_count"])

    if summary["breakdown"]:
        st.subheader("Phân tích")
        df = pd.DataFrame([
            {"Nhóm": k, "CNY": v["cny"], "VND": v["vnd"], "Đơn": v["orders"]}
            for k, v in summary["breakdown"].items()
        ])

        fig = px.pie(df, names="Nhóm", values="CNY", title=f"Chi tiêu theo {group_by}")
        st.plotly_chart(fig, use_container_width=True)
        st.dataframe(df, use_container_width=True)

    # Top products
    st.subheader("🏆 Top sản phẩm")
    top = get_top_products(10)
    if top:
        df_top = pd.DataFrame(top)
        st.dataframe(df_top, use_container_width=True)

    # Insights
    st.subheader("💡 Gợi ý")
    insights = generate_insights(days)
    for insight in insights:
        st.write(insight)
