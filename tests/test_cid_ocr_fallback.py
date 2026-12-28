# -*- coding: utf-8 -*-
"""CID OCR 兜底正式功能测试：筛选逻辑、依赖探测、配置默认开。"""
import unittest

from pdf2cad.core.cid_ocr_fallback import (
    estimate_ocr_cost, filter_ocr_lines, install_hint, ocr_fallback_available,
)
from pdf2cad.core.config import EngineConfig


class TestCidOcrFallback(unittest.TestCase):
    def setUp(self):
        self.skipped = [{"x": 100.0, "y": 200.0, "end_x": 300.0, "end_y": 200.0,
                         "font_h": 12.0, "layer": "TEXT", "aci": 7}]

    def test_filter_keeps_line_near_skipped_group(self):
        lines = [{"text": "钢筋混凝土墙", "conf": 0.97, "x_pt": 110.0, "y_pt": 198.0,
                  "h_pt": 12.0, "w_pt": 120.0}]
        kept = filter_ocr_lines(lines, self.skipped)
        self.assertEqual(len(kept), 1)
        self.assertEqual(kept[0]["layer"], "TEXT")

    def test_filter_drops_far_line(self):
        lines = [{"text": "无关文字", "conf": 0.99, "x_pt": 900.0, "y_pt": 900.0,
                  "h_pt": 12.0, "w_pt": 60.0}]
        self.assertEqual(filter_ocr_lines(lines, self.skipped), [])

    def test_filter_drops_duplicate_of_native_text(self):
        lines = [{"text": "剖面图", "conf": 0.98, "x_pt": 105.0, "y_pt": 201.0,
                  "h_pt": 12.0, "w_pt": 50.0}]
        existing = [{"text": "剖面图", "x": 100.0, "y": 200.0}]
        self.assertEqual(filter_ocr_lines(lines, self.skipped, existing), [])

    def test_filter_empty_inputs(self):
        self.assertEqual(filter_ocr_lines([], self.skipped), [])
        self.assertEqual(filter_ocr_lines([{"text": "x", "x_pt": 0, "y_pt": 0}], []), [])

    def test_availability_probe_shape(self):
        avail, missing = ocr_fallback_available()
        self.assertIsInstance(avail, bool)
        self.assertIsInstance(missing, list)
        self.assertEqual(avail, not missing)
        self.assertIn("ocr-fallback", install_hint(missing))

    def test_estimate_cost_large_page_lowers_scale(self):
        small = estimate_ocr_cost(595, 842)
        large = estimate_ocr_cost(2384, 3370)
        self.assertEqual(small["suggest_scale"], 2.0)
        self.assertLess(large["suggest_scale"], 2.0)

    def test_config_default_enabled(self):
        self.assertTrue(EngineConfig().cid_ocr_fallback)


if __name__ == "__main__":
    unittest.main()
