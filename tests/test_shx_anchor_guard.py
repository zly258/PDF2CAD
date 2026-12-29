# -*- coding: utf-8 -*-
"""SHX 尺度锚点守卫测试。

甘肃样本实测：建筑斜线尺寸成对「箭头」长度中位数 1.62pt，而
字高 8.7pt；锚点过小使 max_char_size 过滤全部 SHX 字形笔画，
20 个轴线圆轴号全漏检。锚点须与字高交叉校验。
"""
import unittest

from pdf2cad.core.annotations import (
    _estimate_typical_arrow_len,
    _is_plausible_shx_cluster,
)


def _arrow(length):
    return {"length": length, "layer": "0"}


class TestArrowLenAnchorGuard(unittest.TestCase):
    def test_tiny_tick_pairs_fall_back_to_font_anchor(self):
        pairs = [(_arrow(1.6), _arrow(1.7)), (_arrow(1.5), _arrow(1.62))]
        texts = [{"font_h": 8.7}] * 10
        alen = _estimate_typical_arrow_len(pairs, [], [], texts, [])
        self.assertGreaterEqual(alen, 4.5)

    def test_normal_arrow_pairs_kept(self):
        pairs = [(_arrow(8.0), _arrow(8.4)), (_arrow(7.8), _arrow(8.2))]
        texts = [{"font_h": 8.7}] * 10
        alen = _estimate_typical_arrow_len(pairs, [], [], texts, [])
        self.assertAlmostEqual(alen, 8.1, places=1)

    def test_small_drawing_without_font_kept(self):
        pairs = [(_arrow(2.0), _arrow(2.1))]
        alen = _estimate_typical_arrow_len(pairs, [], [], [], [])
        self.assertAlmostEqual(alen, 2.05, places=2)


class TestPlausibleClusterTwoStrokes(unittest.TestCase):
    def _item(self, pts):
        return (0, 0, 0, 0, 0, {"pts": pts, "closed": False})

    def test_two_multipoint_strokes_plausible(self):
        items = [self._item([(0, 0), (2, 5), (4, 0)]),
                 self._item([(0, 5), (4, 5), (4, 0)])]
        self.assertTrue(_is_plausible_shx_cluster(
            0, 0, 5, 7, items, 4.5, False))

    def test_two_straight_segments_rejected(self):
        items = [self._item([(0, 0), (4, 5)]),
                 self._item([(0, 5), (4, 0)])]
        self.assertFalse(_is_plausible_shx_cluster(
            0, 0, 5, 7, items, 4.5, False))


if __name__ == "__main__":
    unittest.main()
