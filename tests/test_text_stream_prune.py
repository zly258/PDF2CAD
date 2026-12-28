# -*- coding: utf-8 -*-
"""内容流瘦身（文字提取性能）回归测试。"""
import unittest

from pdf2cad.core.text_extract import _prune_content_stream_for_text


class TestPruneContentStream(unittest.TestCase):
    def test_drops_path_ops_keeps_text_and_state(self):
        raw = (
            b"q 0.5 0 0 0.5 0 0 cm q /G0 gs 0 0 0 rg /F1 8 Tf "
            b"BT 1 0 0 -1 100 200 Tm [<004e006f>] TJ ET Q Q "
            b"q 10 10 m 100 10 l 100 100 l h S Q"
        )
        out = _prune_content_stream_for_text(raw)
        self.assertIn(b"BT", out)
        self.assertIn(b"<004e006f>", out)
        self.assertIn(b"cm", out)
        self.assertIn(b"/F1 8 Tf", out)
        self.assertNotIn(b"100 10 l", out)
        self.assertEqual(out.split().count(b"q"), out.split().count(b"Q"))

    def test_string_containing_operators_preserved(self):
        raw = b"BT /F1 10 Tf 10 10 Td (a BT ET q Q m l) Tj ET 0 0 m 5 5 l S"
        out = _prune_content_stream_for_text(raw)
        self.assertIn(b"(a BT ET q Q m l) Tj", out)
        self.assertNotIn(b"5 5 l", out)

    def test_no_text_returns_empty(self):
        self.assertEqual(_prune_content_stream_for_text(b"0 0 m 1 1 l S"), b"")

    def test_inline_image_untouched(self):
        raw = b"q BI /W 1 /H 1 ID \x00 EI Q BT (x) Tj ET"
        self.assertEqual(_prune_content_stream_for_text(raw), raw)


if __name__ == "__main__":
    unittest.main()
