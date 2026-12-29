# -*- coding: utf-8 -*-
"""平行四边形实心斜线（天正报建图）回归：郑州厂房实测长边约5pt短边约1.4pt。"""
import unittest

from pdf2cad.core.annotations import _parallelogram_tick_axis, _layers_compatible_for_tick


class TestParallelogramTick(unittest.TestCase):
    def test_factory_tick(self):
        pts = [(1614.528, 1398.960), (1610.928, 1395.504),
               (1609.920, 1396.512), (1613.520, 1399.968)]
        res = _parallelogram_tick_axis(pts)
        self.assertIsNotNone(res)
        self.assertAlmostEqual(res[2], 5.0, delta=0.2)

    def test_square_rejected(self):
        self.assertIsNone(_parallelogram_tick_axis(
            [(0, 0), (5, 0), (5, 5), (0, 5)]))

    def test_axis_aligned_rejected(self):
        # 水平细长矩形不是斜线
        self.assertIsNone(_parallelogram_tick_axis(
            [(0, 0), (10, 0), (10, 1), (0, 1)]))

    def test_cross_annotation_layers_compatible(self):
        self.assertTrue(_layers_compatible_for_tick('DIM_SYMB', 'PUB_DIM'))
        self.assertTrue(_layers_compatible_for_tick('0', 'PUB_DIM'))
        self.assertFalse(_layers_compatible_for_tick('WALL', 'PUB_DIM'))


if __name__ == '__main__':
    unittest.main()
