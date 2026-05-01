# Taobao Smart Tracking & Price Watcher

Theo dõi vận đơn Taobao & biến động giá tự động. Thông báo qua Telegram.

## Cấu trúc thư mục

```
order-tracking/
├── app/
│   ├── __init__.py
│   ├── config.py          # Load .env, cấu hình
│   ├── models.py          # SQLAlchemy models (orders, price_history)
│   ├── cookie_grabber.py  # Lấy cookie Taobao từ browser
│   ├── tracking.py        # Tracking mã vận đơn
│   ├── price_monitor.py   # Theo dõi biến động giá
│   ├── sheets.py          # Google Sheets integration
│   ├── telegram_bot.py    # Gửi thông báo Telegram
│   ├── scheduler.py       # Cron scheduler
│   └── dashboard.py       # Streamlit dashboard
├── db/                    # SQLite database (auto-created)
├── tests/
│   ├── test_tracking.py
│   ├── test_price.py
│   └── test_sheets.py
├── .env.example
├── .gitignore
├── requirements.txt
├── Dockerfile
├── docker-compose.yml
├── deploy.sh
└── README.md
```

## Cài đặt

### 1. Clone & Setup

```bash
git clone https://github.com/dinhhieudl/order-tracking.git
cd order-tracking
cp .env.example .env
# Edit .env with your values
```

### 2. Google Sheets Credentials

1. Vào [Google Cloud Console](https://console.cloud.google.com/)
2. Tạo project mới hoặc chọn project có sẵn
3. Bật API: **Google Sheets API** + **Google Drive API**
4. Tạo **Service Account** → tải `credentials.json`
5. Copy file `credentials.json` vào thư mục gốc project
6. Mở Google Sheets → **Share** → thêm email service account (trong credentials.json) với quyền **Editor**
7. Copy Spreadsheet ID từ URL: `https://docs.google.com/spreadsheets/d/{SPREADSHEET_ID}/edit`

**Format cột trong Google Sheet (Tracking):**

| Mã vận đơn | Sản phẩm | Trạng thái | Ngày về dự kiến | Ghi chú |
|-----------|----------|------------|-----------------|---------|
| YT1234567890 | Áo thun | Đang vận chuyển | 2025-02-15 | |
| SF9876543210 | Giày | Đã giao | 2025-02-10 | |

**Format cột trong Google Sheet (Price Watch):**

| URL sản phẩm | Tên sản phẩm | Giá hiện tại | Giá cũ | Giảm giá | Cập nhật |
|-------------|-------------|-------------|--------|----------|---------|
| https://item.taobao.com/... | Áo khoác | 199 | 299 | -33% | 2025-02-10 |

### 3. Telegram Bot

1. Chat với [@BotFather](https://t.me/BotFather) → `/newbot` → lấy **Bot Token**
2. Gửi tin nhắn bất kỳ cho bot của bạn
3. Truy cập: `https://api.telegram.org/bot{YOUR_TOKEN}/getUpdates`
4. Tìm `"chat":{"id": 123456789}` → đó là **Chat ID**
5. Điền vào `.env`

### 4. Chạy local

```bash
pip install -r requirements.txt
python -m app.scheduler
```

### 5. Chạy với Docker

```bash
docker compose up -d
```

### 6. Dashboard (tùy chọn)

```bash
streamlit run app/dashboard.py
```

## Cron Schedule

- **Tracking**: Mỗi 4 giờ (configurable via `TRACKING_INTERVAL_HOURS`)
- **Price Check**: Mỗi 2 giờ (configurable via `PRICE_CHECK_INTERVAL_HOURS`)

## Mở rộng

- Tracking bên thứ 3 (sau khi nhập kho trung chuyển): thêm provider mới trong `tracking.py`
- Multi-user: thêm cột `user_id` vào sheets
- Webhook: thay Telegram bằng Discord/Slack
