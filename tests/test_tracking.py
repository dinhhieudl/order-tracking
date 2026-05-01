"""
Tests for tracking module — simulates network errors, malformed data, edge cases.
"""

import pytest
from unittest.mock import patch, MagicMock
from app.tracking import (
    detect_carrier,
    normalize_status,
    estimate_delivery_days,
    track_order,
    track_orders_batch,
    query_taobao_logistics,
)


class TestDetectCarrier:
    def test_yt_prefix(self):
        assert detect_carrier("YT1234567890") == "圆通速递"

    def test_sf_prefix(self):
        assert detect_carrier("SF9876543210") == "顺丰速运"

    def test_zto_prefix(self):
        assert detect_carrier("ZTO1234567890") == "中通快递"

    def test_unknown_prefix(self):
        assert detect_carrier("XX1234567890") == "未知快递"

    def test_empty_string(self):
        assert detect_carrier("") == "未知快递"

    def test_case_insensitive(self):
        assert detect_carrier("yt1234567890") == "圆通速递"


class TestNormalizeStatus:
    def test_delivered(self):
        assert normalize_status("已签收") == "Đã giao"

    def test_in_transit(self):
        assert normalize_status("运输中") == "Đang vận chuyển"

    def test_out_for_delivery(self):
        assert normalize_status("派件中") == "Đang giao"

    def test_unknown_chinese(self):
        result = normalize_status("自定义状态")
        assert result == "自定义状态"  # Returns raw if no match

    def test_empty(self):
        assert normalize_status("") == ""


class TestEstimateDelivery:
    def test_delivered(self):
        assert estimate_delivery_days("Đã giao") == 0

    def test_in_transit(self):
        assert estimate_delivery_days("Đang vận chuyển") == 3

    def test_unknown(self):
        assert estimate_delivery_days("Unknown status") is None


class TestQueryTaobaoLogistics:
    @patch("app.tracking.requests.get")
    def test_success(self, mock_get):
        mock_resp = MagicMock()
        mock_resp.json.return_value = {
            "data": {
                "result": {
                    "mailTraceDO": {
                        "traceList": [
                            {"time": "2025-01-01 10:00", "desc": "已揽收"},
                            {"time": "2025-01-02 14:00", "desc": "运输中"},
                        ]
                    },
                    "estimateTime": "2025-01-05",
                }
            }
        }
        mock_resp.raise_for_status = MagicMock()
        mock_get.return_value = mock_resp

        result = query_taobao_logistics("YT1234567890", {"cookie": "val"})
        assert result["status"] == "运输中"
        assert result["estimated_delivery"] == "2025-01-05"
        assert len(result["details"]) == 2

    @patch("app.tracking.requests.get")
    def test_network_error(self, mock_get):
        import requests
        mock_get.side_effect = requests.ConnectionError("Connection refused")

        result = query_taobao_logistics("YT1234567890", {"cookie": "val"})
        assert result["status"] == "查询失败"
        assert "error" in result

    @patch("app.tracking.requests.get")
    def test_empty_response(self, mock_get):
        mock_resp = MagicMock()
        mock_resp.json.return_value = {"data": {"result": {}}}
        mock_resp.raise_for_status = MagicMock()
        mock_get.return_value = mock_resp

        result = query_taobao_logistics("YT1234567890", {"cookie": "val"})
        assert result["status"] == "无物流信息"

    @patch("app.tracking.requests.get")
    def test_timeout(self, mock_get):
        import requests
        mock_get.side_effect = requests.Timeout("Request timed out")

        result = query_taobao_logistics("YT1234567890", {"cookie": "val"})
        assert result["status"] == "查询失败"


class TestTrackOrder:
    @patch("app.tracking.query_taobao_logistics")
    def test_normalizes_status(self, mock_query):
        mock_query.return_value = {
            "status": "已签收",
            "estimated_delivery": "2025-01-05",
            "details": [],
            "carrier": "圆通速递",
        }
        result = track_order("YT1234567890", cookies={"c": "v"})
        assert result["status_vi"] == "Đã giao"

    @patch("app.tracking.query_taobao_logistics")
    def test_error_passthrough(self, mock_query):
        mock_query.return_value = {
            "status": "查询失败",
            "estimated_delivery": "",
            "details": [],
            "carrier": "圆通速递",
            "error": "timeout",
        }
        result = track_order("YT1234567890", cookies={"c": "v"})
        assert result["error"] == "timeout"


class TestTrackOrdersBatch:
    @patch("app.tracking.track_order")
    def test_batch_partial_failure(self, mock_track):
        """One order fails, others succeed — batch should continue."""
        mock_track.side_effect = [
            {"tracking_number": "YT111", "status_vi": "Đã giao", "error": None},
            Exception("Network error"),
            {"tracking_number": "YT333", "status_vi": "Đang vận chuyển", "error": None},
        ]

        results = track_orders_batch(["YT111", "YT222", "YT333"], cookies={"c": "v"})
        assert len(results) == 3
        assert results[0]["status_vi"] == "Đã giao"
        assert results[1]["status"] == "ERROR"
        assert results[2]["status_vi"] == "Đang vận chuyển"
