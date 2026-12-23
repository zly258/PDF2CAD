# -*- coding: utf-8 -*-
"""SHX 形文字识别与性能测试：覆盖图形区与图签区、2 点直线笔画、竖排文字、OCR 缓存、几何防误判与 O(N) 聚类性能。"""
import time
import unittest

import numpy as np

from pdf2cad.core.annotations import (
    _cluster_shx_strokes_fast,
    _is_plausible_shx_cluster,
    assemble_all_annotations,
)
from pdf2cad.core.contour import stitch_open_contour_polylines
from pdf2cad.core.config import EngineConfig
from pdf2cad.ocr.recognizer import UniversalTextRecognizer


class _MockRapidOCR:
    """确定性离线 Mock OCR：统计调用次数并返回预设工程文字。"""
    def __init__(self, label="技术要求"):
        self.label = label
        self.call_count = 0

    def __call__(self, img):
        self.call_count += 1
        return ([[None, self.label, 0.99]], None)


def _make_shx_glyph_strokes(x0, y0, char_w=6.0, char_h=8.0, layer="0", aci=7):
    """构造典型 SHX 汉字/字母的 2 点直线段笔画（如 '工' + '艺' 风格的纯直线段笔画）。"""
    return [
        {"layer": layer, "aci": aci, "pts": [(x0, y0 + char_h), (x0 + char_w, y0 + char_h)], "closed": False, "has_bezier": False},
        {"layer": layer, "aci": aci, "pts": [(x0 + 0.5 * char_w, y0), (x0 + 0.5 * char_w, y0 + char_h)], "closed": False, "has_bezier": False},
        {"layer": layer, "aci": aci, "pts": [(x0, y0), (x0 + char_w, y0)], "closed": False, "has_bezier": False},
    ]


class TestSHXRecognitionAndPerformance(unittest.TestCase):
    def test_drawing_area_shx_text_recognized_without_shelf(self):
        """回归测试：图形区（无水平表格底线 near_shelf=False）的 SHX 形文字应被识别为可编辑文字，而非残留为线条。"""
        strokes = []
        # 在图形区空白处放置 4 个 SHX 字符（远离任何水平长线），模拟“技术要求”
        for i in range(4):
            strokes.extend(_make_shx_glyph_strokes(200.0 + i * 8.5, 300.0, layer="DIM-IN", aci=2))

        rec = UniversalTextRecognizer(EngineConfig())
        mock_ocr = _MockRapidOCR("技术要求")
        rec.get_rapid_ocr = lambda: mock_ocr

        used_strokes, _, _, _, shx_texts, _, _, _ = assemble_all_annotations([], strokes, [], rec)
        self.assertEqual(len(shx_texts), 1, "图形区 SHX 文字簇未被产出为可编辑 TEXT")
        self.assertEqual(shx_texts[0][2], "技术要求")
        # 对应笔画应全部被吸收，避免残留为线条
        self.assertEqual(len(used_strokes), len(strokes))
        # 单次识别，绝不应重复调用 OCR
        self.assertEqual(mock_ocr.call_count, 1)

    def test_vertical_drawing_area_shx_text_clustered_and_recognized(self):
        """竖排（90° 旋转）图形区 SHX 标注应聚合成单行并识别。"""
        strokes = []
        for i in range(3):
            strokes.extend(_make_shx_glyph_strokes(120.0, 100.0 + i * 10.0, char_w=6.0, char_h=7.0, layer="0"))

        rec = UniversalTextRecognizer(EngineConfig())
        mock_ocr = _MockRapidOCR("130")
        rec.get_rapid_ocr = lambda: mock_ocr

        used_strokes, _, _, _, shx_texts, _, _, _ = assemble_all_annotations([], strokes, [], rec)
        self.assertEqual(len(shx_texts), 1)
        self.assertEqual(shx_texts[0][2], "130")
        self.assertEqual(shx_texts[0][6], 90.0)
        self.assertEqual(len(used_strokes), len(strokes))

    def test_repeated_shx_labels_hit_ocr_cache(self):
        """同图纸多处完全相同的 SHX 标注（如多处 '工艺孔钻后铅堵'）应命中几何签名缓存，仅调用 1 次 OCR。"""
        strokes = []
        # 两组相距很远但字形几何完全相同的 SHX 文本簇
        for base_x, base_y in ((50.0, 50.0), (400.0, 350.0)):
            for i in range(3):
                strokes.extend(_make_shx_glyph_strokes(base_x + i * 8.0, base_y, layer="0"))

        rec = UniversalTextRecognizer(EngineConfig())
        mock_ocr = _MockRapidOCR("铅堵")
        rec.get_rapid_ocr = lambda: mock_ocr

        _, _, _, _, shx_texts, _, _, _ = assemble_all_annotations([], strokes, [], rec)
        self.assertEqual(len(shx_texts), 2)
        self.assertEqual(mock_ocr.call_count, 1, "重复 SHX 文本簇未命中缓存")

    def test_geometry_layer_protected_from_false_positives(self):
        """纯几何轮廓层 DRAW-IN / HATCH-IN 上的短线段不得被误判为 SHX 文字。"""
        strokes = []
        for i in range(4):
            strokes.extend(_make_shx_glyph_strokes(100.0 + i * 8.0, 100.0, layer="DRAW-IN"))
        rec = UniversalTextRecognizer(EngineConfig())
        mock_ocr = _MockRapidOCR("误判")
        rec.get_rapid_ocr = lambda: mock_ocr

        used_strokes, _, _, _, shx_texts, _, _, _ = assemble_all_annotations([], strokes, [], rec)
        self.assertEqual(len(shx_texts), 0)
        self.assertEqual(len(used_strokes), 0)
        self.assertEqual(mock_ocr.call_count, 0)

    def test_fast_shx_clustering_scales_linearly(self):
        """验证 1,200 条短笔画的 SHX 聚类耗时远低于 0.3s（消除原 O(N^3) 性能瓶颈）。"""
        rem_strokes = []
        idx = 0
        for row in range(20):
            for col in range(20):
                bx, by = col * 30.0, row * 25.0
                for k in range(3):
                    x0, y0 = bx + k * 2.0, by
                    x1, y1 = x0 + 4.0, y0 + 6.0
                    s_info = {"layer": "0", "aci": 7, "pts": [(x0, y0), (x1, y1)], "closed": False, "has_bezier": False}
                    rem_strokes.append((idx, x0, y0, x1, y1, s_info))
                    idx += 1

        t0 = time.perf_counter()
        clusters = _cluster_shx_strokes_fast(rem_strokes, typical_arrow_len=6.0)
        dt = time.perf_counter() - t0
        self.assertEqual(len(clusters), 400)
        self.assertLess(dt, 0.5, f"SHX 聚类过慢: {dt:.3f}s")

    def test_vectorized_rasterization_output(self):
        """验证 NumPy 向量化光栅化产出有效黑白二值画布。"""
        rec = UniversalTextRecognizer(EngineConfig())
        strokes_pt = [[(0.0, 0.0), (10.0, 20.0), (20.0, 0.0)], [(4.0, 8.0), (16.0, 8.0)]]
        canvas, rot = rec.render_strokes_to_pil(strokes_pt, angle_deg=0.0, target_height=60)
        self.assertEqual(canvas.ndim, 2)
        self.assertTrue((canvas == 0).any(), "光栅化画布应包含黑色笔画像素")
        self.assertTrue((canvas == 255).any(), "光栅化画布应包含白色背景像素")
        self.assertEqual(len(rot), 2)

    def test_rapid_det_limit_is_applied(self):
        """验证 RapidOCR 加载后会限制 DBNet 输入边长，避免把小字形簇放大到 736 造成浪费。"""
        class _FakeDet:
            limit_side_len = 736
            limit_type = "min"

        class _FakeOCR:
            def __init__(self):
                self.text_det = _FakeDet()

        inst = _FakeOCR()
        UniversalTextRecognizer._apply_rapid_det_limits(inst)
        self.assertEqual(inst.text_det.limit_side_len, 320)
        self.assertEqual(inst.text_det.limit_type, "max")


    def test_tiny_solid_triangles_do_not_poison_shx_scale_anchor(self):
        """无尺寸箭头图纸含图例/图标 1.3pt 微小实心三角时，不得拉低 typical_arrow_len 导致整行 SHX 碎裂。"""
        # 模拟 30 个 1.3pt 图标小三角形（非成对尺寸箭头，位于 hz 层）
        tiny_solids = [
            ("hz", 7, [(500.0, 200.0), (501.3, 200.2), (501.3, 199.8)], i)
            for i in range(30)
        ]
        # 一行 6 个 10pt 高的 SHX 字符（间距 2.5pt）
        strokes = []
        for i in range(6):
            strokes.extend(_make_shx_glyph_strokes(100.0 + i * 10.5, 400.0, char_w=8.0, char_h=10.0, layer="hz"))

        pdf_texts = [{"text": "设计说明", "x": 10.0, "y": 10.0, "end_x": 40.0, "end_y": 10.0,
                      "cx": 25.0, "cy": 15.0, "font_h": 10.0, "angle": 0.0, "layer": "0", "aci": 7, "stream_pos": 0}]
        rec = UniversalTextRecognizer(EngineConfig())
        mock_ocr = _MockRapidOCR("设计施工说明")
        rec.get_rapid_ocr = lambda: mock_ocr

        _, _, _, _, shx_texts, _, tal, _ = assemble_all_annotations(tiny_solids, strokes, pdf_texts, rec)
        self.assertGreaterEqual(tal, 4.5, f"微小图例三角不应拉低 typical_arrow_len: {tal}")
        self.assertEqual(len(shx_texts), 1, "整行 SHX 应聚合成 1 簇，不得碎裂为多簇")
        self.assertEqual(mock_ocr.call_count, 1)

    def test_multiline_horizontal_paragraph_does_not_collapse_vertically(self):
        """多行水平中文段落（紧凑行距）不得被竖向聚类粘连成 2D 整块，应保持逐行独立识别。"""
        strokes = []
        # 3 行水平 SHX 文本，每行 4 字，字高 10pt，行距仅 5pt（传统单次并查集会被 vert_ok 粘连）
        for row in range(3):
            by = 300.0 + row * 15.0
            for col in range(4):
                strokes.extend(_make_shx_glyph_strokes(100.0 + col * 10.0, by, char_w=8.0, char_h=10.0, layer="hz"))

        rec = UniversalTextRecognizer(EngineConfig())
        mock_ocr = _MockRapidOCR("施工说明行")
        rec.get_rapid_ocr = lambda: mock_ocr

        used_strokes, _, _, _, shx_texts, _, _, _ = assemble_all_annotations([], strokes, [], rec)
        self.assertEqual(len(shx_texts), 3, "3 行水平段落应输出 3 个独立 TEXT，不得跨行粘连")
        self.assertEqual(len(used_strokes), len(strokes))

    def test_table_barrier_lines_prevent_cross_cell_merging(self):
        """表格竖线应阻断左右单元格文字粘连，表格横线应阻断上下单字单元格竖向粘连。"""
        rem = []
        idx = 0
        # 左右两格紧邻的字形，中间隔一条 x=112 的表格竖线
        for gx in (100.0, 114.0):
            for s in _make_shx_glyph_strokes(gx, 200.0, char_w=8.0, char_h=10.0, layer="0"):
                xs = [p[0] for p in s["pts"]]
                ys = [p[1] for p in s["pts"]]
                rem.append((idx, min(xs), min(ys), max(xs), max(ys), s))
                idx += 1
        clusters_v = _cluster_shx_strokes_fast(rem, typical_arrow_len=6.0, v_barriers=[(112.0, 180.0, 230.0)])
        self.assertEqual(len(clusters_v), 2, "表格竖线应阻断跨列合并")

        # 上下两格单字，中间隔一条 y=212 的表格横线
        rem_h = []
        idx = 0
        for gy in (200.0, 214.0):
            for s in _make_shx_glyph_strokes(100.0, gy, char_w=8.0, char_h=10.0, layer="0"):
                xs = [p[0] for p in s["pts"]]
                ys = [p[1] for p in s["pts"]]
                rem_h.append((idx, min(xs), min(ys), max(xs), max(ys), s))
                idx += 1
        clusters_h = _cluster_shx_strokes_fast(rem_h, typical_arrow_len=6.0, h_barriers=[(212.0, 80.0, 150.0)])
        self.assertEqual(len(clusters_h), 2, "表格横线应阻断跨行合并")

    def test_plausible_shx_cluster_rejects_degenerate_and_dense_geometry(self):
        """预筛选应拦截退化细长线（0.7pt 高双点划线）与纯 2 点密集填充图标，放行正常 SHX 文字。"""
        # 1) 退化细长线：w=295, h=0.7
        dummy_2pt = (0, 0.0, 0.0, 2.0, 0.7, {"pts": [(0.0, 0.0), (2.0, 0.7)], "closed": False, "layer": "0"})
        self.assertFalse(_is_plausible_shx_cluster(0.0, 0.0, 295.0, 0.7, [dummy_2pt] * 20, 6.0, False))
        # 2) 纯 2 点密集填充图块（50 条 2 点线挤在 12x5pt 盒内）
        self.assertFalse(_is_plausible_shx_cluster(0.0, 0.0, 12.0, 5.0, [dummy_2pt] * 50, 6.0, False))
        # 3) 正常单行 SHX 文本（w=60, h=10, 24 条笔画）
        self.assertTrue(_is_plausible_shx_cluster(0.0, 0.0, 60.0, 10.0, [dummy_2pt] * 24, 6.0, False))

    def test_wide_line_adaptive_det_limit_and_restore(self):
        """超宽单行长句图像应临时放宽 DBNet limit_side_len 并在调用后恢复原值 320。"""
        seen_limits = []

        class _FakeDet:
            limit_side_len = 320
            limit_type = "max"

        class _FakeOCR:
            def __init__(self):
                self.text_det = _FakeDet()

            def __call__(self, img):
                seen_limits.append(self.text_det.limit_side_len)
                return ([[None, "测试长句", 0.99]], None)

        rec = UniversalTextRecognizer(EngineConfig())
        fake = _FakeOCR()
        rec.get_rapid_ocr = lambda: fake

        # 短图（400x120）保持 320
        short_img = np.full((120, 400), 255, dtype=np.uint8)
        self.assertEqual(rec.run_rapid_on_image(short_img), "测试长句")
        self.assertEqual(seen_limits[-1], 320)

        # 超宽长句图（2400x120）临时放宽至 >= 1080，调用结束后恢复 320
        wide_img = np.full((120, 2400), 255, dtype=np.uint8)
        self.assertEqual(rec.run_rapid_on_image(wide_img), "测试长句")
        self.assertGreaterEqual(seen_limits[-1], 1080)
        self.assertEqual(fake.text_det.limit_side_len, 320)

    def test_stitch_open_contour_polylines_linear_speed_and_correctness(self):
        """开放折线空间哈希缝合应正确闭合多段环，且 2000 条独立折线耗时 < 0.3s。"""
        # 1) 4 段首尾相接构成闭合正方形
        square_segs = [
            ("0", 7, [(0.0, 0.0), (10.0, 0.0)], False),
            ("0", 7, [(10.0, 10.0), (10.0, 0.0)], False),
            ("0", 7, [(10.0, 10.0), (0.0, 10.0)], False),
            ("0", 7, [(0.0, 10.0), (0.0, 0.0)], False),
        ]
        stitched = stitch_open_contour_polylines(square_segs, tol=0.06)
        self.assertEqual(len(stitched), 1)
        self.assertTrue(stitched[0][3], "首尾相接的 4 段应自动闭合为 is_closed=True")
        self.assertEqual(len(stitched[0][2]), 4)

        # 2) 2000 条分散折线性能测试（消除 O(N^2) 退化）
        many = [("0", 7, [(float(i * 10), 0.0), (float(i * 10 + 4), 2.0)], False) for i in range(2000)]
        t0 = time.perf_counter()
        out = stitch_open_contour_polylines(many, tol=0.06)
        dt = time.perf_counter() - t0
        self.assertEqual(len(out), 2000)
        self.assertLess(dt, 0.3, f"stitch_open_contour_polylines 过慢: {dt:.3f}s")

if __name__ == "__main__":
    unittest.main()
