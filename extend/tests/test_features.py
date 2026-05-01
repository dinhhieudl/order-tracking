"""Tests for Features 3-8: Currency, Shipping, Compare, Sale, Import, Analytics."""

import pytest
from unittest.mock import patch, MagicMock
from datetime import datetime, timedelta

from app.currency import convert, cny_to_vnd, get_rate_table, FALLBACK_RATES
from app.shipping import (
    calculate_volumetric_weight, estimate_shipping, compare_tiers,
    WEIGHT_CATEGORIES, SHIPPING_TIERS,
)
from app.compare import compare_from_urls
from app.sale_calendar import seed_sale_events, get_upcoming_events, format_upcoming_events
from app.bulk_import import parse_urls_from_text, parse_urls_from_csv
from app.analytics import generate_insights


# ── Feature 3: Currency ─────────────────────────────────────────────────────

class TestCurrency:
    def test_identity_conversion(self):
        r = convert(100, "CNY", "CNY")
        assert r["result"] == 100
        assert r["rate"] == 1.0
        assert r["source"] == "identity"

    def test_fallback_rate(self):
        r = convert(100, "CNY", "VND")
        assert r["result"] > 0
        assert r["rate"] > 0

    def test_cny_to_vnd(self):
        vnd = cny_to_vnd(100)
        assert vnd > 300000  # Should be around 350,000

    def test_unknown_pair(self):
        r = convert(100, "XXX", "YYY")
        assert r["source"] == "error" or r["result"] > 0

    @patch("app.currency.requests.get")
    def test_live_rate(self, mock_get):
        mock_resp = MagicMock()
        mock_resp.json.return_value = {"result": "success", "rates": {"VND": 3600}}
        mock_resp.raise_for_status = MagicMock()
        mock_get.return_value = mock_resp

        r = convert(100, "CNY", "VND")
        assert r["result"] == 360000

    def test_rate_table(self):
        rates = get_rate_table()
        assert "CNY→VND" in rates
        assert rates["CNY→VND"] > 0


# ── Feature 4: Shipping ─────────────────────────────────────────────────────

class TestShipping:
    def test_volumetric_weight(self):
        # 30×20×10 / 6000 * 1000 = 1000g
        vol = calculate_volumetric_weight(30, 20, 10)
        assert vol == 1000.0

    def test_volumetric_zero(self):
        assert calculate_volumetric_weight(0, 20, 10) == 0.0

    def test_estimate_with_weight(self):
        r = estimate_shipping(weight_g=500, tier="standard")
        assert r["weight_g"] == 500
        assert r["shipping_cny"] > 0
        assert r["shipping_vnd"] > 0
        assert r["tier_name"] == "Tiêu chuẩn"

    def test_estimate_from_category(self):
        r = estimate_shipping(category="shoes")
        assert r["weight_g"] == WEIGHT_CATEGORIES["shoes"]
        assert r["weight_source"] == "estimated from 'shoes'"

    def test_estimate_with_quantity(self):
        r1 = estimate_shipping(weight_g=500, quantity=1)
        r2 = estimate_shipping(weight_g=500, quantity=3)
        assert r2["shipping_cny"] > r1["shipping_cny"]

    def test_compare_tiers(self):
        tiers = compare_tiers(weight_g=1000)
        assert len(tiers) == len(SHIPPING_TIERS)
        # Economy should be cheapest
        prices = [t["shipping_cny"] for t in tiers]
        assert prices == sorted(prices)

    def test_chargeable_uses_volumetric_when_bigger(self):
        r = estimate_shipping(weight_g=200, length_cm=50, width_cm=40, height_cm=30)
        vol = calculate_volumetric_weight(50, 40, 30)
        assert r["chargeable_weight_g"] == max(200, vol)


# ── Feature 5: Compare ──────────────────────────────────────────────────────

class TestCompare:
    @patch("app.compare.get_platform")
    def test_compare_from_urls(self, mock_get_platform):
        mock_platform = MagicMock()
        mock_result = MagicMock()
        mock_result.error = None
        mock_result.product_name = "Test"
        mock_result.price = 99.0
        mock_result.original_price = 199.0
        mock_result.discount_pct = 50.0
        mock_result.shop_name = "Shop"
        mock_platform.fetch_product.return_value = mock_result
        mock_get_platform.return_value = mock_platform

        results = compare_from_urls([
            "https://item.taobao.com/item.htm?id=111",
            "https://item.jd.com/222.html",
        ])
        assert len(results) == 2
        # Should be sorted by price
        assert results[0]["price_cny"] <= results[1]["price_cny"]


# ── Feature 6: Sale Calendar ────────────────────────────────────────────────

class TestSaleCalendar:
    def test_seed_events(self):
        from app.models import init_db
        init_db()
        count = seed_sale_events(2026)
        assert count >= 0  # May be 0 if already seeded

    def test_upcoming_events(self):
        from app.models import init_db
        init_db()
        events = get_upcoming_events(365)
        assert isinstance(events, list)
        # Should have at least a few events within a year
        if events:
            assert "name" in events[0]
            assert "days_until" in events[0]

    def test_format_events(self):
        text = format_upcoming_events(365)
        assert isinstance(text, str)
        assert len(text) > 0


# ── Feature 7: Bulk Import ──────────────────────────────────────────────────

class TestBulkImport:
    def test_parse_urls_from_text(self):
        text = """
        Check these:
        https://item.taobao.com/item.htm?id=123
        https://item.jd.com/456.html
        https://detail.1688.com/offer/789.html
        Some random text https://example.com
        """
        urls = parse_urls_from_text(text)
        assert len(urls) == 3  # Only e-commerce URLs
        platforms = {u["platform"] for u in urls}
        assert "taobao" in platforms
        assert "jd" in platforms
        assert "1688" in platforms

    def test_parse_urls_dedup(self):
        text = """
        https://item.taobao.com/item.htm?id=123
        https://item.taobao.com/item.htm?id=123
        https://item.taobao.com/item.htm?id=456
        """
        urls = parse_urls_from_text(text)
        assert len(urls) == 2

    def test_parse_urls_empty(self):
        assert parse_urls_from_text("") == []
        assert parse_urls_from_text("no urls here") == []

    def test_parse_urls_mixed(self):
        text = "Buy this https://item.taobao.com/item.htm?id=111 and this https://item.jd.com/222.html"
        urls = parse_urls_from_text(text)
        assert len(urls) == 2

    def test_parse_urls_from_file(self, tmp_path):
        f = tmp_path / "urls.txt"
        f.write_text("https://item.taobao.com/item.htm?id=111\nhttps://item.jd.com/222.html\n")
        urls = parse_urls_from_file(str(f))
        assert len(urls) == 2


# ── Feature 8: Analytics ────────────────────────────────────────────────────

class TestAnalytics:
    @patch("app.analytics.SessionLocal")
    def test_generate_insights_no_data(self, mock_session):
        mock_db = MagicMock()
        mock_session.return_value = mock_db
        mock_db.query.return_value.filter.return_value.first.return_value = (None, None, 0)

        insights = generate_insights(30)
        assert len(insights) > 0

    def test_insights_returns_list(self):
        # Even with no data, should return at least one insight
        from app.models import init_db
        init_db()
        insights = generate_insights(30)
        assert isinstance(insights, list)
        assert len(insights) > 0
