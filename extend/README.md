# Taobao Smart Tracking — Extended Features

8 tính năng mở rộng, chạy độc lập trên nền tảng base project.

## Tính năng

| # | Tính năng | Mô tả |
|---|-----------|-------|
| 1 | **Multi-Platform** | Tracking & giá cho Taobao, 1688, JD, Pinduoduo |
| 2 | **Auto Order Import** | Tự crawl đơn hàng từ trang "My Orders" trên Taobao |
| 3 | **Currency Converter** | CNY → VND real-time, cache 1h, fallback offline |
| 4 | **Shipping Calculator** | Ước tính cân nặng quy đổi & phí vận chuyển |
| 5 | **Price Compare** | So sánh cùng sản phẩm giữa các sàn |
| 6 | **Sale Calendar** | Lịch sale TQ (11.11, 6.18, 3.8...) + cảnh báo |
| 7 | **Bulk Import** | Import URL từ CSV / text / clipboard |
| 8 | **Analytics** | Dashboard chi tiêu, xu hướng giá, biểu đồ |

## Cài đặt

```bash
cd extend
cp .env.example .env
pip install -r requirements.txt
python -m app.main
```

## Docker

```bash
cd extend
docker compose up -d
```

## Cấu trúc

```
extend/
├── app/
│   ├── main.py              # Entry point + scheduler
│   ├── config.py            # Config loader
│   ├── models.py            # All DB models
│   ├── platforms/
│   │   ├── __init__.py
│   │   ├── base.py          # Abstract platform
│   │   ├── taobao.py        # Taobao scraper
│   │   ├── alibaba1688.py   # 1688 scraper
│   │   ├── jd.py            # JD scraper
│   │   └── pinduoduo.py     # PDD scraper
│   ├── auto_order.py        # Crawl "My Orders"
│   ├── currency.py          # CNY↔VND converter
│   ├── shipping.py          # Shipping calculator
│   ├── compare.py           # Cross-platform compare
│   ├── sale_calendar.py     # Sale events + alerts
│   ├── bulk_import.py       # CSV/text import
│   ├── analytics.py         # Analytics engine
│   ├── telegram_bot.py      # Notifications
│   ├── sheets.py            # Google Sheets
│   └── dashboard.py         # Streamlit dashboard
├── tests/
├── static/
├── Dockerfile
├── docker-compose.yml
└── requirements.txt
```
