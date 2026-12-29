# -*- coding: utf-8 -*-
"""机械图符号识别测试：粗糙度 / 基准 / 形位公差框格 / BOM 球标。

背景：真实机械样本 24 页基线五类符号全 0；球标 55 个被误名
AXIS_BUBBLE（引线在默认层 0 或为直线+箭头），粗糙度要求图层
含字面量 DIM，FCF/基准要求 is_pure_dim_or_text_layer（0 层被排除）。
本文件锁定放宽后的行为与形状防误检。
"""
import unittest

from pdf2cad.core.blocks import assemble_annotation_blocks


def _assemble(lines=None, polys=None, texts=None, circles=None, arrows=None):
    circles = list(circles or [])
    used_solids = set()
    rem_lines, rem_polys, rem_texts, blocks = assemble_annotation_blocks(
        list(lines or []), list(polys or []), [], list(texts or []),
        list(arrows or []), used_solids, 1.0, 3.0,
        circles_out=circles, dimensions_out=[],
    )
    return rem_lines, rem_polys, rem_texts, blocks, circles


class TestRoughnessMark(unittest.TestCase):
    def test_check_symbol_on_annotation_layer(self):
        # 对勾：短边左上、尖点居内、长边右上；数值在 ANNOTATION_TEXT 层
        texts = [("ANNOTATION_TEXT", 7, "3.2", 6.0, 6.0, 4.0, 0.0)]
        polys = [("ANNOTATION_LINES", 7,
                  [(0.0, 5.0), (4.0, 0.0), (10.0, 11.0)], False)]
        _, rem_polys, rem_texts, blocks, _ = _assemble(texts=texts, polys=polys)
        rough = [b for b in blocks if b["block_name"].startswith("ROUGH_MARK")]
        self.assertEqual(len(rough), 1)
        self.assertEqual(rem_texts, [])
        self.assertEqual(rem_polys, [])

    def test_value_without_check_shape_not_roughness(self):
        texts = [("Annotations", 7, "25", 6.0, 6.0, 4.0, 0.0)]
        polys = [("Annotations", 7,
                  [(0.0, 0.0), (10.0, 0.0), (10.0, 10.0)], False)]
        _, _, rem_texts, blocks, _ = _assemble(texts=texts, polys=polys)
        self.assertEqual([b for b in blocks if "ROUGH" in b["block_name"]], [])


class TestDatumMark(unittest.TestCase):
    def test_datum_on_default_layer(self):
        # 粗短划底座（闭合矩形）+ 连线 + 圆圈 + 字母，全部在 0 层
        polys = [("0", 7, [(-6.0, -0.6), (6.0, -0.6), (6.0, 0.6),
                           (-6.0, 0.6), (-6.0, -0.6)], True)]
        lines = [("0", 7, (0.0, 0.0), (0.0, 9.0))]
        circles = [("0", 7, 0.0, 14.5, 5.5)]
        texts = [("0", 7, "A", -1.2, 13.0, 4.0, 0.0)]
        _, _, rem_texts, blocks, _ = _assemble(
            lines=lines, polys=polys, texts=texts, circles=circles)
        datum = [b for b in blocks if b["block_name"].startswith("DATUM_MARK")]
        self.assertEqual(len(datum), 1)
        self.assertEqual(rem_texts, [])


class TestFcfMark(unittest.TestCase):
    def test_frame_on_default_layer(self):
        polys = [("0", 7, [(0.0, 0.0), (30.0, 0.0), (30.0, 8.0),
                           (0.0, 8.0), (0.0, 0.0)], True)]
        lines = [("0", 7, (10.0, 0.0), (10.0, 8.0)),
                 ("0", 7, (22.0, 0.0), (22.0, 8.0))]
        texts = [("0", 7, "⊥", 3.0, 2.0, 4.0, 0.0),
                 ("0", 7, "0.04", 12.0, 2.0, 4.0, 0.0),
                 ("0", 7, "A", 24.0, 2.0, 4.0, 0.0)]
        _, _, rem_texts, blocks, _ = _assemble(
            lines=lines, polys=polys, texts=texts)
        fcf = [b for b in blocks if b["block_name"].startswith("FCF_MARK")]
        self.assertEqual(len(fcf), 1)
        self.assertEqual(rem_texts, [])


class TestBalloonMark(unittest.TestCase):
    def test_aligned_balloon_with_line_leader_and_arrow(self):
        # 成排对齐的球标：直线引线 + 箭头证据优先于轴线对齐判定
        circles = [("0", 7, float(x), 0.0, 5.0) for x in (0, 60, 120)]
        texts = [("0", 7, label, x - len(label) * 1.2, -1.4, 4.0, 0.0)
                 for x, label in ((0, "1"), (60, "2"), (120, "3"))]
        lines = [("0", 7, (5.0, 0.0), (25.0, -15.0)),
                 ("0", 7, (65.0, 0.0), (85.0, -15.0)),
                 ("0", 7, (125.0, 0.0), (145.0, -15.0))]
        arrows = [
            {"solid_id": i, "layer": "0", "aci": 7,
             "tip": (25.0 + 60 * i, -15.0), "base_mid": (22.0 + 60 * i, -12.0),
             "dir": (0.7, -0.7),
             "pts": [(25.0 + 60 * i, -15.0), (21.0 + 60 * i, -13.0),
                     (23.0 + 60 * i, -11.0)]}
            for i in range(3)
        ]
        _, _, rem_texts, blocks, _ = _assemble(
            lines=lines, texts=texts, circles=circles, arrows=arrows)
        balloon = [b for b in blocks if b["block_name"].startswith("BALLOON_MARK")]
        axis = [b for b in blocks if b["block_name"].startswith("AXIS_BUBBLE")]
        self.assertEqual(len(balloon), 3)
        self.assertEqual(axis, [])
        self.assertEqual(rem_texts, [])

    def test_aligned_axis_without_arrow_stays_axis(self):
        circles = [("轮廓", 7, float(x), 0.0, 4.0) for x in (0, 100, 200)]
        texts = [("文字", 7, label, x - len(label) * 1.2, -1.4, 4.0, 0.0)
                 for x, label in ((0, "1"), (100, "2"), (200, "A"))]
        lines = [("轴线", 7, (0.0, -50.0), (0.0, 50.0))]
        _, _, _, blocks, _ = _assemble(lines=lines, texts=texts, circles=circles)
        self.assertEqual(
            len([b for b in blocks if b["block_name"].startswith("AXIS_BUBBLE")]), 3)
        self.assertEqual(
            [b for b in blocks if b["block_name"].startswith("BALLOON")], [])


if __name__ == "__main__":
    unittest.main()
