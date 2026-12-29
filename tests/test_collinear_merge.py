# -*- coding: utf-8 -*-
"""merge_collinear_lines 共线合并回归测试。

背景：曾引入"角度桶 + 法向偏移桶"二维分桶，用角度桶中心方向的法向
计算中点法向偏移。桶中心法向不严格垂直于线段，沿线方向坐标泄漏进
法向偏移（≈ 中点坐标 × sin(角度误差)），大坐标/长线段时远超候选
搜索窗口，共线段被分到不同偏移桶而漏合并（20 段共线墙体仍为 20 条）。
已回退为仅按角度分桶；本文件锁定该行为，防止同类"伪优化"再流入。
"""
import math
import unittest

from pdf2cad.core.contour import merge_collinear_lines


def _line(x1, y1, x2, y2, layer="0", aci=7):
    return (layer, aci, (float(x1), float(y1)), (float(x2), float(y2)))


def _span(out):
    """合并结果的端点集合（排序后），便于断言完整跨度。"""
    pts = []
    for _layer, _aci, p1, p2 in out:
        pts.extend([p1, p2])
    return sorted(pts)


class TestCollinearMergeLongSegments(unittest.TestCase):
    """长线段 / 大坐标下必须合并（二维分桶 bug 的直接复现）。"""

    def test_long_pair_large_y(self):
        out = merge_collinear_lines([
            _line(100, 2000, 1000, 2000),
            _line(1000, 2000, 1500, 2000),
        ])
        self.assertEqual(len(out), 1)
        self.assertEqual(_span(out), [(100.0, 2000.0), (1500.0, 2000.0)])

    def test_long_pair_small_y(self):
        out = merge_collinear_lines([
            _line(100, 5, 1000, 5),
            _line(1000, 5, 1500, 5),
        ])
        self.assertEqual(len(out), 1)
        self.assertEqual(_span(out), [(100.0, 5.0), (1500.0, 5.0)])

    def test_long_pair_vertical_large_x(self):
        out = merge_collinear_lines([
            _line(2000, 100, 2000, 1000),
            _line(2000, 1000, 2000, 1500),
        ])
        self.assertEqual(len(out), 1)
        self.assertEqual(_span(out), [(2000.0, 100.0), (2000.0, 1500.0)])

    def test_overlapping_long_pair(self):
        out = merge_collinear_lines([
            _line(100, 3000, 1000, 3000),
            _line(500, 3000, 1500, 3000),
        ])
        self.assertEqual(len(out), 1)
        self.assertEqual(_span(out), [(100.0, 3000.0), (1500.0, 3000.0)])

    def test_twenty_segment_wall(self):
        segs = [_line(i * 500, 2000, (i + 1) * 500, 2000) for i in range(20)]
        out = merge_collinear_lines(segs)
        self.assertEqual(len(out), 1)
        self.assertEqual(_span(out), [(0.0, 2000.0), (10000.0, 2000.0)])

    def test_diagonal_long_pair_large_coords(self):
        ux, uy = math.cos(math.radians(30)), math.sin(math.radians(30))
        base = (5000.0, 4000.0)
        p = lambda t: (base[0] + t * ux, base[1] + t * uy)
        out = merge_collinear_lines([
            ("0", 7, p(0), p(900)),
            ("0", 7, p(900), p(1400)),
        ])
        self.assertEqual(len(out), 1)

    def test_reversed_direction_and_negative_coords(self):
        out = merge_collinear_lines([
            _line(-1000, -2000, -100, -2000),
            _line(400, -2000, -100, -2000),  # 反向
        ])
        self.assertEqual(len(out), 1)
        self.assertEqual(_span(out), [(-1000.0, -2000.0), (400.0, -2000.0)])


class TestCollinearMergeGuards(unittest.TestCase):
    """不应合并的情形保持不合并（回退不能引入误合并）。"""

    def test_parallel_distinct_lines_not_merged(self):
        out = merge_collinear_lines([
            _line(100, 2000, 1000, 2000),
            _line(100, 2100, 1000, 2100),
        ])
        self.assertEqual(len(out), 2)

    def test_gap_beyond_tol_not_merged(self):
        out = merge_collinear_lines([
            _line(100, 2000, 1000, 2000),
            _line(1100, 2000, 1500, 2000),
        ])
        self.assertEqual(len(out), 2)

    def test_small_gap_within_tol_merged(self):
        out = merge_collinear_lines([
            _line(100, 2000, 1000, 2000),
            _line(1000.1, 2000, 1500, 2000),
        ])
        self.assertEqual(len(out), 1)

    def test_perp_offset_within_tol_merged_beyond_not(self):
        within = merge_collinear_lines([
            _line(100, 2000, 1000, 2000),
            _line(1000, 2000.05, 1500, 2000.05),
        ])
        self.assertEqual(len(within), 1)
        beyond = merge_collinear_lines([
            _line(100, 2000, 1000, 2000),
            _line(1000, 2000.2, 1500, 2000.2),
        ])
        self.assertEqual(len(beyond), 2)

    def test_different_layer_not_merged(self):
        out = merge_collinear_lines([
            _line(100, 2000, 1000, 2000, layer="WALL"),
            _line(1000, 2000, 1500, 2000, layer="DIM"),
        ])
        self.assertEqual(len(out), 2)

    def test_perpendicular_not_merged(self):
        out = merge_collinear_lines([
            _line(100, 2000, 1000, 2000),
            _line(1000, 2000, 1000, 2900),
        ])
        self.assertEqual(len(out), 2)


if __name__ == "__main__":
    unittest.main()
