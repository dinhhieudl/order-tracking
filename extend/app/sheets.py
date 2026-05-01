"""Google Sheets integration for extended features."""

import logging
from typing import List, Dict, Any, Optional
from pathlib import Path

import gspread
from oauth2client.service_account import ServiceAccountCredentials

from app.config import GOOGLE_CREDENTIALS_PATH, SPREADSHEET_ID

logger = logging.getLogger(__name__)

# Sheet tab names
SHEET_TRACKING = "Tracking"
SHEET_PRICE = "PriceWatch"
SHEET_ORDERS = "AutoOrders"
SHEET_COMPARE = "Comparisons"
SHEET_IMPORT = "BulkImport"

HEADERS = {
    SHEET_TRACKING: ["Mã vận đơn", "Sản phẩm", "Trạng thái", "Ngày về", "Ghi chú"],
    SHEET_PRICE: ["URL", "Tên SP", "Giá", "Giá gốc", "Giảm giá", "Cập nhật"],
    SHEET_ORDERS: ["Order ID", "Sản phẩm", "Giá", "Trạng thái", "Tracking", "Shop", "Ngày đặt"],
    SHEET_COMPARE: ["Từ khóa", "Sàn", "Tên SP", "Giá CNY", "Giá VND", "Đã bán"],
    SHEET_IMPORT: ["Batch", "URL", "Sàn", "Tên SP", "Trạng thái"],
}


def _get_client() -> gspread.Client:
    cred_path = Path(GOOGLE_CREDENTIALS_PATH)
    if not cred_path.exists():
        raise FileNotFoundError(f"credentials.json not found at {cred_path}")
    scope = [
        "https://spreadsheets.google.com/feeds",
        "https://www.googleapis.com/auth/drive",
    ]
    creds = ServiceAccountCredentials.from_json_keyfile_name(str(cred_path), scope)
    return gspread.authorize(creds)


def _get_spreadsheet() -> gspread.Spreadsheet:
    return _get_client().open_by_key(SPREADSHEET_ID)


def _ensure_sheet(spreadsheet: gspread.Spreadsheet, name: str, headers: List[str]) -> gspread.Worksheet:
    try:
        ws = spreadsheet.worksheet(name)
    except gspread.WorksheetNotFound:
        ws = spreadsheet.add_worksheet(title=name, rows=1000, cols=len(headers))
        ws.update(range_name="A1", values=[headers])
    return ws


def read_tracking_orders() -> List[Dict[str, Any]]:
    ws = _ensure_sheet(_get_spreadsheet(), SHEET_TRACKING, HEADERS[SHEET_TRACKING])
    rows = ws.get_all_values()
    if len(rows) <= 1:
        return []
    return [
        {
            "tracking_number": row[0].strip(),
            "product_name": row[1].strip() if len(row) > 1 else "",
            "status": row[2].strip() if len(row) > 2 else "",
            "estimated_delivery": row[3].strip() if len(row) > 3 else "",
            "notes": row[4].strip() if len(row) > 4 else "",
            "sheet_row": i,
        }
        for i, row in enumerate(rows[1:], start=2)
        if row and row[0].strip()
    ]


def write_tracking_update(sheet_row: int, status: str, est_delivery: str, notes: str = ""):
    ws = _get_spreadsheet().worksheet(SHEET_TRACKING)
    from gspread import Cell
    cells = [Cell(row=sheet_row, col=3, value=status), Cell(row=sheet_row, col=4, value=est_delivery)]
    if notes:
        cells.append(Cell(row=sheet_row, col=5, value=notes))
    ws.update_cells(cells)


def read_price_watch_list() -> List[Dict[str, Any]]:
    ws = _ensure_sheet(_get_spreadsheet(), SHEET_PRICE, HEADERS[SHEET_PRICE])
    rows = ws.get_all_values()
    if len(rows) <= 1:
        return []
    return [
        {
            "product_url": row[0].strip(),
            "product_name": row[1].strip() if len(row) > 1 else "",
            "sheet_row": i,
        }
        for i, row in enumerate(rows[1:], start=2)
        if row and row[0].strip()
    ]


def write_price_update(sheet_row: int, name: str, price: float, orig: Optional[float], discount: float, updated: str):
    from gspread import Cell
    ws = _get_spreadsheet().worksheet(SHEET_PRICE)
    ws.update_cells([
        Cell(row=sheet_row, col=2, value=name),
        Cell(row=sheet_row, col=3, value=f"{price:.0f}"),
        Cell(row=sheet_row, col=4, value=f"{orig:.0f}" if orig else ""),
        Cell(row=sheet_row, col=5, value=f"-{discount:.0f}%" if discount > 0 else ""),
        Cell(row=sheet_row, col=6, value=updated),
    ])


def write_auto_orders(orders: List[Dict[str, Any]]):
    ws = _ensure_sheet(_get_spreadsheet(), SHEET_ORDERS, HEADERS[SHEET_ORDERS])
    existing = ws.get_all_values()
    start_row = len(existing) + 1

    rows = []
    for o in orders:
        rows.append([
            o.get("order_id", ""),
            o.get("product_name", ""),
            f"¥{o.get('price', 0):.0f}",
            o.get("status", ""),
            o.get("tracking_number", ""),
            o.get("shop_name", ""),
            o.get("order_time", ""),
        ])

    if rows:
        ws.update(f"A{start_row}", rows)


def write_comparisons(search_term: str, results: List[Dict[str, Any]]):
    ws = _ensure_sheet(_get_spreadsheet(), SHEET_COMPARE, HEADERS[SHEET_COMPARE])
    existing = ws.get_all_values()
    start_row = len(existing) + 1

    rows = []
    for r in results:
        if "error" in r:
            continue
        rows.append([
            search_term,
            r.get("platform", "").upper(),
            r.get("product_name", "")[:50],
            f"¥{r.get('price_cny', 0):.0f}",
            f"₫{r.get('price_vnd', 0):,.0f}",
            str(r.get("sales_count", 0)),
        ])

    if rows:
        ws.update(f"A{start_row}", rows)
