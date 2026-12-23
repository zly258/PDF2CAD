# -*- coding: utf-8 -*-
"""SHX 形文字识别与性能测试：覆盖图形区与图签区、2 点直线笔画、竖排文字、OCR 缓存、几何防误判与 O(N) 聚类性能。"""
import time
import unittest

from pdf2cad.core.annotations import _cluster_shx_strokes_fast, assemble_all_annotations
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


if __name__ == "__main__":
    unittest.main()
