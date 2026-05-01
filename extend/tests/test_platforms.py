"""Tests for Feature 1: Multi-Platform."""

import pytest
from unittest.mock import patch, MagicMock
from app.platforms import detect_platform, get_platform
from app.platforms.base import PlatformResult
from app.platforms.taobao import TaobaoPlatform
from app.platforms.alibaba1688 import Alibaba1688Platform
from app.platforms.jd import JDPlatform
from app.platforms.pinduoduo import PinduoduoPlatform


class TestDetectPlatform:
    def test_taobao_url(self):
        assert detect_platform("https://item.taobao.com/item.htm?id=123") == "taobao"

    def test_tmall_url(self):
        assert detect_platform("https://detail.tmall.com/item.htm?id=123") == "taobao"

    def test_1688_url(self):
        assert detect_platform("https://detail.1688.com/offer/123.html") == "1688"

    def test_jd_url(self):
        assert detect_platform("https://item.jd.com/123.html") == "jd"

    def test_pdd_url(self):
        assert detect_platform("https://mobile.yangkeduo.com/goods.html?goods_id=123") == "pdd"

    def test_unknown_defaults_taobao(self):
        assert detect_platform("https://example.com/product") == "taobao"


class TestTaobaoPlatform:
    def test_extract_id_standard(self):
        p = TaobaoPlatform()
        assert p.extract_product_id("https://item.taobao.com/item.htm?id=123456") == "123456"

    def test_extract_id_short(self):
        p = TaobaoPlatform()
        assert p.extract_product_id("https://item.taobao.com/i123456.htm") == "123456"

    def test_extract_id_none(self):
        p = TaobaoPlatform()
        assert p.extract_product_id("https://www.taobao.com/") is None

    @patch("app.platforms.taobao.requests.get")
    def test_fetch_product_success(self, mock_get):
        mock_resp = MagicMock()
        mock_resp.json.return_value = {
            "data": {
                "itemInfoModel": {"title": "Test Item", "shopName": "TestShop"},
                "priceModel": {"price": "99.5", "extraPrice": {"price": "199.0"}},
            }
        }
        mock_resp.raise_for_status = MagicMock()
        mock_get.return_value = mock_resp

        p = TaobaoPlatform()
        result = p.fetch_product("https://item.taobao.com/item.htm?id=123", {"c": "v"})
        assert result.product_name == "Test Item"
        assert result.price == 99.5
        assert result.original_price == 199.0

    @patch("app.platforms.taobao.requests.get")
    def test_fetch_product_network_error(self, mock_get):
        import requests
        mock_get.side_effect = requests.ConnectionError("refused")

        p = TaobaoPlatform()
        result = p.fetch_product("https://item.taobao.com/item.htm?id=123", {"c": "v"})
        assert result.error is not None


class TestJDPlatform:
    def test_extract_id(self):
        p = JDPlatform()
        assert p.extract_product_id("https://item.jd.com/123456.html") == "123456"

    def test_extract_id_param(self):
        p = JDPlatform()
        assert p.extract_product_id("https://product.jd.com?sku=789") == "789"


class Test1688Platform:
    def test_extract_id(self):
        p = Alibaba1688Platform()
        assert p.extract_product_id("https://detail.1688.com/offer/12345678.html") == "12345678"


class TestPDDPlatform:
    def test_extract_id(self):
        p = PinduoduoPlatform()
        assert p.extract_product_id("https://mobile.yangkeduo.com/goods.html?goods_id=12345") == "12345"


class TestGetPlatform:
    def test_get_taobao(self):
        p = get_platform("taobao")
        assert isinstance(p, TaobaoPlatform)

    def test_get_jd(self):
        p = get_platform("jd")
        assert isinstance(p, JDPlatform)

    def test_invalid_platform(self):
        with pytest.raises(ValueError):
            get_platform("ebay")
