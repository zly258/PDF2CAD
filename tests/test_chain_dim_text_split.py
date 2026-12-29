# -*- coding: utf-8 -*-
"""链式尺寸文字粘连拆分回归测试（甘肃基础平面 p29 实测）。

实测形态：结构详图链式尺寸段距 14~17pt、SHX 数字字高约 6.84pt、
3 位数字标签宽约 12.36pt，相邻标签间隙仅 1.8~4.1pt（字内间隙约
1.38pt）。原尺寸文字簇扩张阈值 gap <= alen*1.6 会跨段吞掉相邻段
数字，识别成 '4006006'/'350500' 等粘连串，后续段只剩 '006'/'5'
等碎片。修复：与相邻段共享斜线端点的一侧为链式边界，文字簇不得
跨越；孤立尺寸（无共享端点）标签宽于段距时不截断。
另：详图斜线落在 '0_cad_copy' 层、尺寸线/数字在 'BASE_SING_XT_DIM'
或 '剖面图尺寸标注' 层时也应重建 DIMENSION；未重建的独立纯数字
长串按异常大字距拆分，正常长数字（字距均匀）不误拆。
"""
import math
import unittest

from pdf2cad.core.annotations import (
    _is_tick_candidate_layer,
    _layers_compatible_for_tick,
    _split_long_digit_chain_items,
    assemble_all_annotations,
)
from pdf2cad.core.config import EngineConfig
from pdf2cad.core.text_extract import _digit_gap_breaks_cluster


def _tick_triangle(cx, cy, length=5.0, base=1.2, angle_deg=45.0):
    ux, uy = math.cos(math.radians(angle_deg)), math.sin(math.radians(angle_deg))
    nx, ny = -uy, ux
    apex = (cx - 0.5 * length * ux, cy - 0.5 * length * uy)
    base_mid = (cx + 0.5 * length * ux, cy + 0.5 * length * uy)
    b1 = (base_mid[0] + 0.5 * base * nx, base_mid[1] + 0.5 * base * ny)
    b2 = (base_mid[0] - 0.5 * base * nx, base_mid[1] - 0.5 * base * ny)
    return [b1, b2, apex]


def _stroke(pts, layer="DIM", aci=7, closed=False):
    return {"layer": layer, "aci": aci, "pts": pts, "closed": closed,
            "has_bezier": False}


def _glyph(x0, y0, layer="DIM"):
    """单个数字字形笔画（多点折线，宽 3.2pt、高 6.84pt，同 p29 实测）。"""
    return _stroke(
        [(x0, y0), (x0 + 3.2, y0), (x0 + 3.2, y0 + 6.84), (x0, y0 + 6.84)],
        layer=layer,
    )


class _CountRecognizer:
    """以笔画数充当识别结果：每段 3 位数字应为 '3'，吞邻段则变大。"""

    def __init__(self):
        self.cfg = EngineConfig(shx_text_fidelity="exact")

    def recognize_cluster(self, strokes_pt, angle_deg=0.0, allow_ocr=True):
        return str(len(strokes_pt)), False


def _chain_strokes(xs, layer="DIM", tick_layer=None):
    """链式尺寸：共线尺寸线 + 共享斜线 + 界线 + 每段居中 3 位数字。"""
    tick_layer = tick_layer or layer
    strokes = [_stroke([(x, 200.0) for x in xs], layer=layer)]
    for i, x in enumerate(xs):
        strokes.append(_stroke(_tick_triangle(x, 200.0), layer=tick_layer,
                               closed=True))
        strokes.append(_stroke([(x, 170.0), (x, 212.0)], layer=layer))
        if i + 1 < len(xs):
            cx = 0.5 * (x + xs[i + 1])
            for k in range(3):
                strokes.append(_glyph(cx - 6.16 + k * 4.56, 202.0, layer=layer))
    return strokes


class TestChainDimTextSplit(unittest.TestCase):
    def test_chain_segments_do_not_swallow_neighbour_digits(self):
        """3 段链式尺寸（段距 17pt）每段只吸收本段 3 位数字。"""
        strokes = _chain_strokes([100.0, 117.0, 134.0, 151.0])
        _, _, _, dims, _, _, _, _ = assemble_all_annotations(
            [], strokes, [], _CountRecognizer())
        self.assertEqual(len(dims), 3)
        self.assertEqual([d["text"] for d in dims], ["3", "3", "3"])

    def test_chain_segments_tight_pitch(self):
        """段距 14.16pt（500 段实测，相邻标签间隙仅 1.8pt）同样拆分。"""
        strokes = _chain_strokes([100.0, 114.16, 128.32, 142.48])
        _, _, _, dims, _, _, _, _ = assemble_all_annotations(
            [], strokes, [], _CountRecognizer())
        self.assertEqual(len(dims), 3)
        self.assertEqual([d["text"] for d in dims], ["3", "3", "3"])

    def test_isolated_wide_label_not_truncated(self):
        """孤立小尺寸标签宽于段距（无共享端点）不得按段界截断。"""
        strokes = _chain_strokes([100.0, 110.0])
        _, _, _, dims, _, _, _, _ = assemble_all_annotations(
            [], strokes, [], _CountRecognizer())
        self.assertEqual(len(dims), 1)
        self.assertEqual(dims[0]["text"], "3")

    def test_zero_cad_copy_ticks_rebuild_chain(self):
        """斜线在 0_cad_copy 层、尺寸线/数字在详图尺寸层时重建链式尺寸。"""
        strokes = _chain_strokes(
            [100.0, 117.0, 134.0, 151.0],
            layer="BASE_SING_XT_DIM", tick_layer="0_cad_copy")
        _, _, _, dims, _, _, _, _ = assemble_all_annotations(
            [], strokes, [], _CountRecognizer())
        self.assertEqual(len(dims), 3)
        self.assertEqual([d["text"] for d in dims], ["3", "3", "3"])

    def test_tick_layer_eligibility(self):
        self.assertTrue(_is_tick_candidate_layer("0_cad_copy"))
        self.assertTrue(_is_tick_candidate_layer("剖面图尺寸标注"))
        self.assertTrue(_is_tick_candidate_layer("BASE_SING_XT_DIM"))
        self.assertFalse(_is_tick_candidate_layer("墙体"))
        self.assertFalse(_is_tick_candidate_layer("图框"))
        self.assertTrue(_layers_compatible_for_tick(
            "0_cad_copy", "BASE_SING_XT_DIM"))
        self.assertTrue(_layers_compatible_for_tick(
            "0_cad_copy", "剖面图尺寸标注"))
        self.assertFalse(_layers_compatible_for_tick("墙体", "DIM"))


class TestStandaloneDigitChainSplit(unittest.TestCase):
    def _items(self, starts, w=3.2, h=6.84):
        return [
            (i, x, 0.0, x + w, h, {"layer": "DIM", "aci": 7})
            for i, x in enumerate(starts)
        ]

    def test_split_at_anomalous_gaps(self):
        """350|500|500|350：字内间隙 1.38、段间间隙 >=4.74 应拆 4 组。"""
        starts = []
        x = 0.0
        for seg in range(4):
            for k in range(3):
                starts.append(x + k * 4.56)
            x += 3 * 4.56 + 3.36  # 段间间隙 4.74
        groups = _split_long_digit_chain_items(self._items(starts), False, 6.84)
        self.assertIsNotNone(groups)
        self.assertEqual([len(g) for g in groups], [3, 3, 3, 3])

    def test_uniform_long_number_not_split(self):
        """正常长数字字距均匀（如 1230000）不得误拆。"""
        starts = [i * 4.56 for i in range(7)]
        self.assertIsNone(
            _split_long_digit_chain_items(self._items(starts), False, 6.84))

    def test_letter_spaced_number_not_split(self):
        """字距整体放宽但均匀的数字不得误拆。"""
        starts = [i * 8.0 for i in range(7)]
        self.assertIsNone(
            _split_long_digit_chain_items(self._items(starts), False, 6.84))


class TestEmbeddedDigitGap(unittest.TestCase):
    def test_digit_digit_large_gap_breaks(self):
        self.assertTrue(_digit_gap_breaks_cluster("0", "5", 3.0, 6.84))
        self.assertFalse(_digit_gap_breaks_cluster("0", "5", 0.4, 6.84))
        # 小数点/空格参与时不按数字间隙拆分
        self.assertFalse(_digit_gap_breaks_cluster(".", "5", 3.0, 6.84))
        self.assertFalse(_digit_gap_breaks_cluster("0", " ", 3.0, 6.84))
        self.assertFalse(_digit_gap_breaks_cluster("A", "5", 3.0, 6.84))


if __name__ == "__main__":
    unittest.main()
