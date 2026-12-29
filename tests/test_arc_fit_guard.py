"""fit_circle_or_arc 防误判：矩形折线不得拟合为异常大弧，真圆弧不受影响。"""
import math
import unittest

from pdf2cad.core.geometry import fit_circle_or_arc


class TestArcFitGuard(unittest.TestCase):
    def test_rectangle_polyline_not_arc(self):
        # 龙蟠寺配殿 p7 真实误判样本：5 点矩形图框折线曾拟合出 r=13909 的大弧
        pts = [(34232.4, 33866.7), (34232.4, 42269.0), (8734.2, 42269.0),
               (8734.2, 29369.2), (9184.6, 29369.2)]
        res = fit_circle_or_arc(pts, rel_tol=0.036, layer_name="PUB_TITLE",
                                scale_Hint=102.95, is_closed_hint=False)
        self.assertIsNone(res)

    def test_real_arc_still_fits(self):
        pts = [(1000 + 500 * math.cos(math.radians(a)),
                2000 + 500 * math.sin(math.radians(a)))
               for a in range(0, 91, 10)]
        res = fit_circle_or_arc(pts, rel_tol=0.036, layer_name="轮廓")
        self.assertIsNotNone(res)
        self.assertEqual(res[0], "ARC")
        self.assertAlmostEqual(res[3], 500, delta=2)

    def test_coarse_five_point_arc_still_fits(self):
        pts = [(500 * math.cos(math.radians(a)), 500 * math.sin(math.radians(a)))
               for a in (0, 22.5, 45, 67.5, 90)]
        res = fit_circle_or_arc(pts, rel_tol=0.036, layer_name="0")
        self.assertIsNotNone(res)
        self.assertEqual(res[0], "ARC")


if __name__ == "__main__":
    unittest.main()
