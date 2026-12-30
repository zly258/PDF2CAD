# -*- coding: utf-8 -*-
"""建筑图 DIMENSION 重建回归测试（第四轮）。

国内建筑图实测形态（僧寮/配殿/易门）：
1) 斜线端点是闭合细长三角形轮廓（非 2 点直线）；
2) 尺寸线+界线是 U 形 4 点折线，或一条多点共线链式尺寸线串联全部轴线
   （相邻段共享同一条斜线，易门在 AXIS 层）；
3) 跨段误配/文字截断的假尺寸按主导比例一致性过滤，几何释放不丢失。
"""
import math
import unittest

from pdf2cad.core.annotations import _thin_triangle_tick_axis, assemble_all_annotations
from pdf2cad.core.config import EngineConfig
from pdf2cad.ocr.recognizer import UniversalTextRecognizer


def _tick_triangle(cx, cy, length=5.0, base=1.2, angle_deg=37.0):
    """以 (cx, cy) 为轴线中点构造闭合细长三角形斜线轮廓。"""
    ux, uy = math.cos(math.radians(angle_deg)), math.sin(math.radians(angle_deg))
    nx, ny = -uy, ux
    apex = (cx - 0.5 * length * ux, cy - 0.5 * length * uy)
    base_mid = (cx + 0.5 * length * ux, cy + 0.5 * length * uy)
    b1 = (base_mid[0] + 0.5 * base * nx, base_mid[1] + 0.5 * base * ny)
    b2 = (base_mid[0] - 0.5 * base * nx, base_mid[1] - 0.5 * base * ny)
    return [b1, b2, apex]


def _stroke(pts, layer="0", aci=7, closed=False):
    return {"layer": layer, "aci": aci, "pts": pts, "closed": closed, "has_bezier": False}


def _pdf_text(text, cx, cy, layer, stream_pos, angle=0.0):
    return {
        "text": text, "x": cx - 6.0, "y": cy - 3.0,
        "end_x": cx + 6.0, "end_y": cy - 3.0,
        "cx": cx, "cy": cy, "font_h": 6.0, "angle": angle,
        "layer": layer, "aci": 7, "stream_pos": stream_pos,
    }


class TestArchDimRebuild(unittest.TestCase):
    def setUp(self):
        self.rec = UniversalTextRecognizer(EngineConfig(shx_text_fidelity="exact"))

    def test_thin_triangle_tick_axis(self):
        axis = _thin_triangle_tick_axis(_tick_triangle(100.0, 100.0))
        self.assertIsNotNone(axis)
        apex, base_mid, axis_len = axis
        self.assertAlmostEqual(axis_len, 5.0, places=5)
        self.assertAlmostEqual(0.5 * (apex[0] + base_mid[0]), 100.0, places=5)
        # 宽底箭头三角与水平轴线三角不是建筑斜线
        self.assertIsNone(_thin_triangle_tick_axis([(0.0, 0.0), (4.0, 0.0), (2.0, 5.0)]))
        self.assertIsNone(_thin_triangle_tick_axis(_tick_triangle(0.0, 0.0, angle_deg=0.0)))

    def test_u_polyline_with_triangle_ticks(self):
        """U 形折线（界线+尺寸线+界线）+ 两端三角斜线 → 可编辑 DIMENSION。"""
        strokes = [
            _stroke([(100.0, 240.0), (100.0, 200.0), (180.0, 200.0), (180.0, 240.0)]),
            _stroke(_tick_triangle(100.0, 200.0), closed=True),
            _stroke(_tick_triangle(180.0, 200.0), closed=True),
        ]
        texts = [_pdf_text("800", 140.0, 206.0, "0", stream_pos=1)]
        used, _, _, dims, _, _, _, _ = assemble_all_annotations([], strokes, texts, self.rec)
        self.assertEqual(len(dims), 1)
        d = dims[0]
        self.assertEqual(d["text"], "800")
        self.assertTrue(d["is_arch_tick"])
        self.assertAlmostEqual(d["dist_pt"], 80.0, places=4)
        # 原始三角轮廓保留（写回匿名块为 SOLID），U 折线整笔吸收
        self.assertEqual(len(d["arrow1_pts"]), 3)
        self.assertEqual(len(d["arrow2_pts"]), 3)
        self.assertEqual(used, {0, 1, 2})
        self.assertTrue(d["dim_lines"])
        self.assertTrue(d["ext_lines"])

    def test_chain_dimension_axis_layer_shared_ticks(self):
        """AXIS 层链式尺寸线：4 条轴线、共享斜线 → 3 段 DIMENSION 全保留。"""
        xs = [100.0, 180.0, 260.0, 340.0]
        strokes = [
            # 多点共线链式尺寸线（一条折线串联全部轴线）
            _stroke([(x, 200.0) for x in xs], layer="AXIS", aci=3),
        ]
        for x in xs:
            strokes.append(_stroke(_tick_triangle(x, 200.0, length=2.0, base=0.55),
                                   layer="AXIS", aci=3, closed=True))
            strokes.append(_stroke([(x, 160.0), (x, 210.0)], layer="AXIS", aci=3))
        texts = [
            _pdf_text("800", 0.5 * (xs[i] + xs[i + 1]), 204.0, "AXIS",
                      stream_pos=1 + 2 * i)
            for i in range(3)
        ]
        _, _, _, dims, _, _, _, _ = assemble_all_annotations([], strokes, texts, self.rec)
        self.assertEqual(len(dims), 3, f"链式三段应全部重建，实际 {len(dims)}")
        self.assertEqual(sorted(d["text"] for d in dims), ["800", "800", "800"])
        for d in dims:
            self.assertEqual(d["layer"], "AXIS")
            self.assertAlmostEqual(d["dist_pt"], 80.0, places=4)

    def test_ratio_inconsistent_tick_dim_preserves_original_label(self):
        """比例冲突：原始可见文字应保留，不猜测测量值覆盖文字。"""
        xs = [100.0 + 80.0 * i for i in range(11)]  # 10 段
        strokes = [_stroke([(x, 200.0) for x in xs], layer="AXIS", aci=3)]
        for x in xs:
            strokes.append(_stroke(_tick_triangle(x, 200.0, length=2.0, base=0.55),
                                   layer="AXIS", aci=3, closed=True))
            strokes.append(_stroke([(x, 160.0), (x, 210.0)], layer="AXIS", aci=3))
        texts = []
        for i in range(10):
            # 第 5 段文字截断为 '80'（真实应为 800），比例偏离 90%
            txt = "80" if i == 4 else "800"
            texts.append(_pdf_text(txt, 0.5 * (xs[i] + xs[i + 1]), 204.0, "AXIS",
                                   stream_pos=1 + 2 * i))
        used, _, used_texts, dims, _, _, _, _ = assemble_all_annotations([], strokes, texts, self.rec)
        self.assertEqual(len(dims), 9)
        self.assertTrue(all(d["text"] == "800" for d in dims))
        self.assertNotIn(4, used_texts)  # the source label 80 stays independent


if __name__ == "__main__":
    unittest.main()
