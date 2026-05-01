"""
Google Sheets Integration — read tracking URLs & price watch URLs,
write back status updates.
"""

import logging
from typing import List, Dict, Any, Optional
from pathlib import Path

import gspread
from oauth2client.service_account import ServiceAccountCredentials

from app.config import GOOGLE_CREDENTIALS_PATH, SPREADSHEET_ID

logger = logging.getLogger(__name__)

# Sheet tab names
TRACKING_SHEET = "Tracking"
PRICE_WATCH_SHEET = "PriceWatch"

# Column indices (0-based)
TRACKING_COLS = {
    "tracking_number": 0,
    "product_name": 1,
    "status": 2,
    "estimated_delivery": 3,
    "notes": 4,
}

PRICE_COLS = {
    "product_url": 0,
    "product_name": 1,
    "current_price": 2,
    "old_price": 3,
    "discount": 4,
    "updated": 5,
}


def _get_client() -> gspread.Client:
    """Authenticate and return a gspread client."""
    cred_path = Path(GOOGLE_CREDENTIALS_PATH)
    if not cred_path.exists():
        raise FileNotFoundError(
            f"Google credentials not found at {cred_path}. "
            "Download credentials.json from Google Cloud Console."
        )

    scope = [
        "https://spreadsheets.google.com/feeds",
        "https://www.googleapis.com/auth/drive",
    ]
    creds = ServiceAccountCredentials.from_json_keyfile_name(str(cred_path), scope)
    return gspread.authorize(creds)


def _get_spreadsheet() -> gspread.Spreadsheet:
    """Open the configured spreadsheet."""
    client = _get_client()
    return client.open_by_key(SPREADSHEET_ID)


def _ensure_sheet(spreadsheet: gspread.Spreadsheet, name: str, headers: List[str]) -> gspread.Worksheet:
    """Get or create a worksheet with given headers."""
    try:
        ws = spreadsheet.worksheet(name)
    except gspread.WorksheetNotFound:
        ws = spreadsheet.add_worksheet(title=name, rows=1000, cols=len(headers))
        ws.update(range_name="A1", values=[headers])
        logger.info("Created sheet: %s", name)
    return ws


def read_tracking_orders() -> List[Dict[str, Any]]:
    """
    Read orders from the Tracking sheet.

    Returns:
        List of dicts with tracking_number, product_name, status, etc.
    """
    spreadsheet = _get_spreadsheet()
    ws = _ensure_sheet(
        spreadsheet,
        TRACKING_SHEET,
        ["Mã vận đơn", "Sản phẩm", "Trạng thái", "Ngày về dự kiến", "Ghi chú"],
    )

    rows = ws.get_all_values()
    if len(rows) <= 1:
        return []

    orders = []
    for i, row in enumerate(rows[1:], start=2):  # start=2 for sheet row index
        if len(row) < 1 or not row[0].strip():
            continue
        orders.append({
            "tracking_number": row[0].strip(),
            "product_name": row[1].strip() if len(row) > 1 else "",
            "status": row[2].strip() if len(row) > 2 else "",
            "estimated_delivery": row[3].strip() if len(row) > 3 else "",
            "notes": row[4].strip() if len(row) > 4 else "",
            "sheet_row": i,
        })

    logger.info("Read %d tracking orders from sheet", len(orders))
    return orders


def write_tracking_update(sheet_row: int, status: str, est_delivery: str, notes: str = ""):
    """Write tracking status back to a specific row in the Tracking sheet."""
    spreadsheet = _get_spreadsheet()
    ws = spreadsheet.worksheet(TRACKING_SHEET)

    updates = [
        gspread.Cell(row=sheet_row, col=3, value=status),
        gspread.Cell(row=sheet_row, col=4, value=est_delivery),
    ]
    if notes:
        updates.append(gspread.Cell(row=sheet_row, col=5, value=notes))

    ws.update_cells(updates)
    logger.info("Updated sheet row %d: status=%s", sheet_row, status)


def read_price_watch_list() -> List[Dict[str, Any]]:
    """
    Read product URLs from the PriceWatch sheet.

    Returns:
        List of dicts with product_url, product_name, sheet_row.
    """
    spreadsheet = _get_spreadsheet()
    ws = _ensure_sheet(
        spreadsheet,
        PRICE_WATCH_SHEET,
        ["URL sản phẩm", "Tên sản phẩm", "Giá hiện tại", "Giá cũ", "Giảm giá", "Cập nhật"],
    )

    rows = ws.get_all_values()
    if len(rows) <= 1:
        return []

    products = []
    for i, row in enumerate(rows[1:], start=2):
        if len(row) < 1 or not row[0].strip():
            continue
        products.append({
            "product_url": row[0].strip(),
            "product_name": row[1].strip() if len(row) > 1 else "",
            "sheet_row": i,
        })

    logger.info("Read %d price watch items from sheet", len(products))
    return products


def write_price_update(
    sheet_row: int,
    product_name: str,
    current_price: float,
    old_price: Optional[float],
    discount: float,
    updated: str,
):
    """Write price update back to PriceWatch sheet."""
    spreadsheet = _get_spreadsheet()
    ws = spreadsheet.worksheet(PRICE_WATCH_SHEET)

    cells = [
        gspread.Cell(row=sheet_row, col=2, value=product_name),
        gspread.Cell(row=sheet_row, col=3, value=f"{current_price:.0f}"),
        gspread.Cell(row=sheet_row, col=4, value=f"{old_price:.0f}" if old_price else ""),
        gspread.Cell(row=sheet_row, col=5, value=f"-{discount:.0f}%" if discount > 0 else ""),
        gspread.Cell(row=sheet_row, col=6, value=updated),
    ]
    ws.update_cells(cells)
    logger.info("Updated price sheet row %d: %.0f", sheet_row, current_price)
