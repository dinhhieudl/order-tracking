"""
Tests for price monitor module — simulates price data, drops, edge cases.
"""

import pytest
from unittest.mock import patch, MagicMock
from app.price_monitor import (
    extract_item_id,
    fetch_product_price,
    check_price_and_alert,
)


class TestExtractItemId:
    def test_standard_url(self):
        url = "https://item.taobao.com/item.htm?id=123456789&spm=abc"
        assert extract_item_id(url) == "123456789"

    def test_tmall_url(self):
        url = "https://detail.tmall.com/item.htm?id=987654321"
        assert extract_item_id(url) == "987654321"

    def test_short_url(self):
        url = "https://item.taobao.com/i12345678.htm"
        assert extract_item_id(url) == "12345678"

    def test_no_id(self):
        url = "https://www.taobao.com/"
        assert extract_item_id(url) is None

    def test_empty_string(self):
        assert extract_item_id("") is None

    def test_malformed_url(self):
        assert extract_item_id("not-a-url") is None

    def test_id_in_path(self):
        url = "https://item.taobao.com/item/1234567890"
        assert extract_item_id(url) == "1234567890"


class TestFetchProductPrice:
    @patch("app.price_monitor.requests.get")
    def test_success(self, mock_get):
        mock_resp = MagicMock()
        mock_resp.json.return_value = {
            "data": {
                "itemInfoModel": {"title": "Test Product"},
                "priceModel": {
                    "price": "199.00",
                    "extraPrice": {"price": "299.00"},
                },
            }
        }
        mock_resp.raise_for_status = MagicMock()
        mock_get.return_value = mock_resp

        result = fetch_product_price(
            "https://item.taobao.com/item.htm?id=123",
            cookies={"c": "v"},
        )
        assert result["product_name"] == "Test Product"
        assert result["price"] == 199.0
        assert result["original_price"] == 299.0
        assert result["discount_pct"] == pytest.approx(33.4, rel=0.1)

    @patch("app.price_monitor.requests.get")
    def test_network_error(self, mock_get):
        import requests
        mock_get.side_effect = requests.ConnectionError("refused")

        result = fetch_product_price(
            "https://item.taobao.com/item.htm?id=123",
            cookies={"c": "v"},
        )
        assert result["error"] is not None
        assert result["price"] == 0.0

    @patch("app.price_monitor.requests.get")
    def test_invalid_price_data(self, mock_get):
        """API returns non-numeric price — should handle gracefully."""
        mock_resp = MagicMock()
        mock_resp.json.return_value = {
            "data": {
                "itemInfoModel": {"title": "Weird Product"},
                "priceModel": {"price": "N/A", "extraPrice": {}},
            }
        }
        mock_resp.raise_for_status = MagicMock()
        mock_get.return_value = mock_resp

        result = fetch_product_price(
            "https://item.taobao.com/item.htm?id=123",
            cookies={"c": "v"},
        )
        assert result["price"] == 0.0

    def test_invalid_url(self):
        result = fetch_product_price("not-a-url", cookies={"c": "v"})
        assert result["error"] is not None


class TestCheckPriceAndAlert:
    @patch("app.price_monitor.fetch_product_price")
    @patch("app.price_monitor.SessionLocal")
    @patch("app.price_monitor.init_db")
    def test_price_drop_alert(self, mock_init, mock_session, mock_fetch):
        """Price drops from 299 to 199 — should trigger alert."""
        mock_fetch.return_value = {
            "product_url": "https://item.taobao.com/item.htm?id=123",
            "product_name": "Test",
            "price": 199.0,
            "original_price": 299.0,
            "discount_pct": 33.4,
            "error": None,
        }

        # Mock DB with a previous record at 299
        mock_db = MagicMock()
        mock_session.return_value = mock_db
        mock_last = MagicMock()
        mock_last.price = 299.0
        mock_db.query.return_value.filter.return_value.order_by.return_value.first.return_value = mock_last

        alert = check_price_and_alert("https://item.taobao.com/item.htm?id=123", cookies={"c": "v"})
        assert alert is not None
        assert alert["old_price"] == 299.0
        assert alert["new_price"] == 199.0
        assert alert["drop_pct"] == pytest.approx(33.4, rel=0.1)

    @patch("app.price_monitor.fetch_product_price")
    @patch("app.price_monitor.SessionLocal")
    @patch("app.price_monitor.init_db")
    def test_no_drop_no_alert(self, mock_init, mock_session, mock_fetch):
        """Price stays same — no alert."""
        mock_fetch.return_value = {
            "product_url": "https://item.taobao.com/item.htm?id=123",
            "product_name": "Test",
            "price": 199.0,
            "original_price": None,
            "discount_pct": 0.0,
            "error": None,
        }

        mock_db = MagicMock()
        mock_session.return_value = mock_db
        mock_last = MagicMock()
        mock_last.price = 199.0
        mock_db.query.return_value.filter.return_value.order_by.return_value.first.return_value = mock_last

        alert = check_price_and_alert("https://item.taobao.com/item.htm?id=123", cookies={"c": "v"})
        assert alert is None
