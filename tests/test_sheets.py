"""
Tests for Google Sheets integration — mocks gspread to avoid real API calls.
"""

import pytest
from unittest.mock import patch, MagicMock
from app.sheets import (
    read_tracking_orders,
    read_price_watch_list,
    write_tracking_update,
    write_price_update,
)


class TestReadTrackingOrders:
    @patch("app.sheets._get_spreadsheet")
    @patch("app.sheets._ensure_sheet")
    def test_reads_rows_correctly(self, mock_ensure, mock_spreadsheet):
        mock_ws = MagicMock()
        mock_ws.get_all_values.return_value = [
            ["Mã vận đơn", "Sản phẩm", "Trạng thái", "Ngày về dự kiến", "Ghi chú"],
            ["YT1234567890", "Áo thun", "Đang vận chuyển", "2025-02-15", ""],
            ["SF9876543210", "Giày", "Đã giao", "2025-02-10", "Giao thành công"],
        ]
        mock_ensure.return_value = mock_ws

        orders = read_tracking_orders()
        assert len(orders) == 2
        assert orders[0]["tracking_number"] == "YT1234567890"
        assert orders[0]["sheet_row"] == 2
        assert orders[1]["status"] == "Đã giao"

    @patch("app.sheets._get_spreadsheet")
    @patch("app.sheets._ensure_sheet")
    def test_empty_sheet(self, mock_ensure, mock_spreadsheet):
        mock_ws = MagicMock()
        mock_ws.get_all_values.return_value = [
            ["Mã vận đơn", "Sản phẩm", "Trạng thái", "Ngày về dự kiến", "Ghi chú"],
        ]
        mock_ensure.return_value = mock_ws

        orders = read_tracking_orders()
        assert len(orders) == 0

    @patch("app.sheets._get_spreadsheet")
    @patch("app.sheets._ensure_sheet")
    def test_skips_empty_rows(self, mock_ensure, mock_spreadsheet):
        mock_ws = MagicMock()
        mock_ws.get_all_values.return_value = [
            ["Mã vận đơn", "Sản phẩm", "Trạng thái", "Ngày về dự kiến", "Ghi chú"],
            ["YT1234567890", "Áo thun", "Đang vận chuyển", "", ""],
            ["", "", "", "", ""],  # Empty row
            ["SF9876543210", "Giày", "Đã giao", "", ""],
        ]
        mock_ensure.return_value = mock_ws

        orders = read_tracking_orders()
        assert len(orders) == 2


class TestReadPriceWatchList:
    @patch("app.sheets._get_spreadsheet")
    @patch("app.sheets._ensure_sheet")
    def test_reads_products(self, mock_ensure, mock_spreadsheet):
        mock_ws = MagicMock()
        mock_ws.get_all_values.return_value = [
            ["URL sản phẩm", "Tên sản phẩm", "Giá hiện tại", "Giá cũ", "Giảm giá", "Cập nhật"],
            ["https://item.taobao.com/item.htm?id=123", "Áo khoác", "199", "299", "-33%", "2025-02-10"],
        ]
        mock_ensure.return_value = mock_ws

        products = read_price_watch_list()
        assert len(products) == 1
        assert products[0]["product_url"] == "https://item.taobao.com/item.htm?id=123"
        assert products[0]["sheet_row"] == 2


class TestWriteTrackingUpdate:
    @patch("app.sheets._get_spreadsheet")
    def test_writes_cells(self, mock_spreadsheet):
        mock_ws = MagicMock()
        mock_spreadsheet.return_value.worksheet.return_value = mock_ws

        write_tracking_update(3, "Đã giao", "2025-02-10", "Giao OK")
        mock_ws.update_cells.assert_called_once()
        cells = mock_ws.update_cells.call_args[0][0]
        assert any(c.value == "Đã giao" for c in cells)


class TestWritePriceUpdate:
    @patch("app.sheets._get_spreadsheet")
    def test_writes_price(self, mock_spreadsheet):
        mock_ws = MagicMock()
        mock_spreadsheet.return_value.worksheet.return_value = mock_ws

        write_price_update(2, "Áo khoác", 199.0, 299.0, 33.0, "2025-02-10")
        mock_ws.update_cells.assert_called_once()
        cells = mock_ws.update_cells.call_args[0][0]
        assert any(c.value == "199" for c in cells)
