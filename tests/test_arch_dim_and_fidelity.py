# -*- coding: utf-8 -*-
"""建筑斜线尺寸端点、假标注过滤与 SHX 文字保真/精确排版回归测试。"""
import os
import tempfile
import unittest

try:
    import ezdxf
except ImportError:
    ezdxf = None

from pdf2cad.core.annotations import _resolve_safe_auto_scale, assemble_all_annotations
from pdf2cad.core.config import EngineConfig
from pdf2cad.core.dxf_writer import write_standard_dxf
from pdf2cad.ocr.recognizer import UniversalTextRecognizer


class _MockBoxOCR:
    """支持自定义检测框与置信度的离线 Mock RapidOCR。"""

    def __init__(self, entries):
        # entries: list of (box_or_None, text, score)
        self.entries = entries
        self.call_count = 0

    def __call__(self, img):
        self.call_count += 1
        return (self.entries, None)


def _make_shx_glyph_strokes(x0, y0, char_w=6.0, char_h=8.0, layer="hz", aci=7):
    return [
        {"layer": layer, "aci": aci, "pts": [(x0, y0 + char_h), (x0 + char_w, y0 + char_h)], "closed": False, "has_bezier": False},
        {"layer": layer, "aci": aci, "pts": [(x0 + 0.5 * char_w, y0), (x0 + 0.5 * char_w, y0 + char_h)], "closed": False, "has_bezier": False},
        {"layer": layer, "aci": aci, "pts": [(x0, y0), (x0 + char_w, y0)], "closed": False, "has_bezier": False},
    ]


class TestArchTicksAndTextFidelity(unittest.TestCase):
    def test_architectural_slash_tick_horizontal_and_vertical_dimensions(self):
        """45°/135° 建筑斜线尺寸端点（位于 0 层，尺寸线与界线在 7标注层）应组装为原生 DIMENSION 且 DXF 审计 0/0。"""
        strokes = [
            # 水平尺寸：ext1, ext2, dim_line, 两条 45° 斜线（在 '0' 层同色 aci=4）
            {"layer": "7标注层", "aci": 4, "pts": [(100.0, 200.0), (100.0, 240.0)], "closed": False, "has_bezier": False},
            {"layer": "7标注层", "aci": 4, "pts": [(180.0, 200.0), (180.0, 240.0)], "closed": False, "has_bezier": False},
            {"layer": "7标注层", "aci": 4, "pts": [(97.4, 237.4), (182.6, 237.4)], "closed": False, "has_bezier": False},
            {"layer": "0", "aci": 4, "pts": [(97.4, 234.8), (102.6, 240.0)], "closed": False, "has_bezier": False},
            {"layer": "0", "aci": 4, "pts": [(177.4, 234.8), (182.6, 240.0)], "closed": False, "has_bezier": False},
            # 竖直尺寸：ext1, ext2, dim_line, 两条 135° 斜线
            {"layer": "7标注层", "aci": 4, "pts": [(300.0, 100.0), (340.0, 100.0)], "closed": False, "has_bezier": False},
            {"layer": "7标注层", "aci": 4, "pts": [(300.0, 185.5), (340.0, 185.5)], "closed": False, "has_bezier": False},
            {"layer": "7标注层", "aci": 4, "pts": [(337.4, 97.4), (337.4, 188.1)], "closed": False, "has_bezier": False},
            {"layer": "0", "aci": 4, "pts": [(334.8, 102.6), (340.0, 97.4)], "closed": False, "has_bezier": False},
            {"layer": "0", "aci": 4, "pts": [(334.8, 188.1), (340.0, 182.9)], "closed": False, "has_bezier": False},
        ]
        pdf_texts = [
            {"text": "800", "x": 135.0, "y": 240.0, "end_x": 148.0, "end_y": 240.0,
             "cx": 141.5, "cy": 243.0, "font_h": 6.0, "angle": 0.0, "layer": "7标注层", "aci": 4, "stream_pos": 3},
            {"text": "855", "x": 334.0, "y": 138.0, "end_x": 334.0, "end_y": 152.0,
             "cx": 331.0, "cy": 145.0, "font_h": 6.0, "angle": 90.0, "layer": "7标注层", "aci": 4, "stream_pos": 8},
        ]
        rec = UniversalTextRecognizer(EngineConfig())
        used_strokes, _, _, dims, _, _, _, auto_scale = assemble_all_annotations([], strokes, pdf_texts, rec)

        self.assertEqual(len(dims), 2, "水平与竖直建筑斜线尺寸均应组装为原生 DIMENSION")
        texts = sorted(d["text"] for d in dims)
        self.assertEqual(texts, ["800", "855"])
        self.assertEqual(len(used_strokes), len(strokes), "尺寸线、界线与斜线端点应全部被标注吸收")
        for d in dims:
            self.assertEqual(d["layer"], "7标注层")
            self.assertEqual(len(d["arrow1_pts"]), 2)
            self.assertEqual(len(d["arrow2_pts"]), 2)

        # 验证写出 AC1032 DXF 且 ezdxf 审计 0/0，匿名块内包含斜线 LINE
        if ezdxf is not None:
            with tempfile.TemporaryDirectory() as td:
                out_dxf = os.path.join(td, "arch_ticks.dxf")
                dims_out = []
                for k, d in enumerate(dims, start=1):
                    tx0, ty0, tx1, ty1 = d["text_bbox"]
                    dims_out.append({
                        "kind": d["kind"],
                        "block_name": f"*D{k}",
                        "layer": "标注",
                        "aci": d["aci"],
                        "t1": d["t1"],
                        "t2": d["t2"],
                        "defpoint1": d["defpoint1"],
                        "defpoint2": d["defpoint2"],
                        "text_mid": (0.5 * (tx0 + tx1), 0.5 * (ty0 + ty1)),
                        "text_ins": (tx0, ty0),
                        "text_height": 6.0,
                        "arrow_len": d["arrow_len_pt"],
                        "text": d["text"],
                        "dim_angle_deg": d["dim_angle_deg"],
                        "angle_deg": d["angle_deg"],
                        "arrow1_pts": d["arrow1_pts"],
                        "arrow2_pts": d["arrow2_pts"],
                        "dim_lines": d["dim_lines"],
                        "ext_lines": d["ext_lines"],
                        "arcs": [],
                        "extra_texts": [],
                    })
                write_standard_dxf(out_dxf, ["0", "标注"], [], [], [], [], [], [], dims_out, [])
                doc = ezdxf.readfile(out_dxf)
                aud = doc.audit()
                self.assertEqual(len(aud.errors), 0)
                self.assertEqual(len(aud.fixes), 0)
                self.assertEqual(len(list(doc.modelspace().query("DIMENSION"))), 2)
                blk_lines = list(doc.blocks["*D1"].query("LINE"))
                self.assertGreaterEqual(len(blk_lines), 5, "匿名标注块应包含尺寸线、界线与两条 45° 斜线")

    def test_false_positive_dimensions_rejected(self):
        """标题栏 Logo 实心三角（如程俊杰附近）、剖面线 45° 短划、孤立无界线斜线均不得组装为假 DIMENSION。"""
        # 1) 标题栏 TC_ATTRIB 上的小三角 + 人名“程俊杰”
        logo_solids = [
            ("TC_ATTRIB", 7, [(100.0, 50.0), (106.0, 51.0), (106.0, 49.0)], 0),
            ("TC_ATTRIB", 7, [(117.0, 50.0), (111.0, 51.0), (111.0, 49.0)], 1),
        ]
        name_texts = [
            {"text": "程俊杰", "x": 102.0, "y": 52.0, "end_x": 115.0, "end_y": 52.0,
             "cx": 108.5, "cy": 54.0, "font_h": 5.0, "angle": 0.0, "layer": "TC_ATTRIB", "aci": 7, "stream_pos": 2}
        ]
        # 2) 剖面线层上的平行 45° 线 + 横线
        hatch_strokes = [
            {"layer": "5剖面线层", "aci": 6, "pts": [(10.0, 10.0), (90.0, 10.0)], "closed": False, "has_bezier": False},
            {"layer": "5剖面线层", "aci": 6, "pts": [(12.0, 7.0), (18.0, 13.0)], "closed": False, "has_bezier": False},
            {"layer": "5剖面线层", "aci": 6, "pts": [(82.0, 7.0), (88.0, 13.0)], "closed": False, "has_bezier": False},
        ]
        # 3) 孤立 45° 短划（只有 1 条连接横线，无尺寸界线、无尺寸数值）
        orphan_ticks = [
            {"layer": "0", "aci": 4, "pts": [(200.0, 100.0), (260.0, 100.0)], "closed": False, "has_bezier": False},
            {"layer": "0", "aci": 4, "pts": [(202.0, 97.0), (208.0, 103.0)], "closed": False, "has_bezier": False},
            {"layer": "0", "aci": 4, "pts": [(252.0, 97.0), (258.0, 103.0)], "closed": False, "has_bezier": False},
        ]
        rec = UniversalTextRecognizer(EngineConfig())
        _, _, _, dims, _, _, _, _ = assemble_all_annotations(
            logo_solids, hatch_strokes + orphan_ticks, name_texts, rec
        )
        self.assertEqual(len(dims), 0, f"不应产生任何假阳性 DIMENSION，实际产出: {dims}")

    def test_multiline_shx_paragraph_preserved_in_balanced_mode(self):
        """多行长段中文 SHX 施工说明在默认 balanced 模式下应整体保留原始 SHX 笔画，杜绝大片空白与标点漂移。"""
        strokes = []
        # 构造 5 行左对齐的长段中文说明（每行 14 个字形，行高 10pt，行距 18pt）
        for row in range(5):
            by = 400.0 - row * 18.0
            for col in range(14):
                strokes.extend(_make_shx_glyph_strokes(100.0 + col * 11.0, by, char_w=8.0, char_h=10.0, layer="hz"))

        # 默认 balanced 模式：保留原始笔画，不调用 OCR 强行重写
        rec_bal = UniversalTextRecognizer(EngineConfig(shx_text_fidelity="balanced"))
        mock_bal = _MockBoxOCR([(None, "管道安装完毕应按规范执行", 0.95)])
        rec_bal.get_rapid_ocr = lambda: mock_bal
        used_bal, _, _, _, shx_bal, _, _, _ = assemble_all_annotations([], strokes, [], rec_bal)
        self.assertEqual(len(shx_bal), 0, "balanced 模式下多行长段说明应保留原始 SHX 笔画")
        self.assertEqual(len(used_bal), 0)
        self.assertEqual(mock_bal.call_count, 0)

        # keep_shx_strokes=True 同样保留全部笔画
        rec_keep = UniversalTextRecognizer(EngineConfig(keep_shx_strokes=True))
        rec_keep.get_rapid_ocr = lambda: _MockBoxOCR([(None, "任意文本", 0.99)])
        _, _, _, _, shx_keep, _, _, _ = assemble_all_annotations([], strokes, [], rec_keep)
        self.assertEqual(len(shx_keep), 0)

    def test_low_confidence_and_width_mismatch_fallback_to_strokes(self):
        """OCR 低置信度或中长句字宽严重偏差时应回退保留原始 SHX 笔画，避免排版失真。"""
        strokes = []
        for col in range(9):
            strokes.extend(_make_shx_glyph_strokes(100.0 + col * 10.0, 200.0, char_w=8.0, char_h=10.0, layer="hz"))

        # 1) 低置信度 (< 0.78) 回退
        rec_low = UniversalTextRecognizer(EngineConfig(shx_text_fidelity="balanced"))
        rec_low.get_rapid_ocr = lambda: _MockBoxOCR([(None, "管道试压规范说明项", 0.55)])
        used_low, _, _, _, shx_low, _, _, _ = assemble_all_annotations([], strokes, [], rec_low)
        self.assertEqual(len(shx_low), 0, "低置信度 OCR 不应替换原始 SHX 笔画")
        self.assertEqual(len(used_low), 0)

        # 2) 字宽偏差过大（9 字宽仅识别出 3 字，宽度比远低于 0.72）回退
        rec_mis = UniversalTextRecognizer(EngineConfig(shx_text_fidelity="balanced"))
        rec_mis.get_rapid_ocr = lambda: _MockBoxOCR([(None, "试压项", 0.96)])
        used_mis, _, _, _, shx_mis, _, _, _ = assemble_all_annotations([], strokes, [], rec_mis)
        self.assertEqual(len(shx_mis), 0, "字宽偏差过大的 OCR 结果应回退保留原始 SHX 笔画")
        self.assertEqual(len(used_mis), 0)

    def test_shx_digit_1_vs_7_topology_distinction(self):
        """窄长竖直主干的 3 点 SHX '1' 与宽顶横杠的 3 点 SHX '7' 应准确区分。"""
        rec = UniversalTextRecognizer(EngineConfig())
        glyph_1 = [[(10.0, 14.7), (11.1, 16.1), (11.1, 10.0)]]
        glyph_7 = [[(10.0, 16.1), (13.2, 16.1), (10.9, 10.0)]]
        self.assertEqual(rec.classify_single_shx_glyph_topology(glyph_1), "1")
        self.assertEqual(rec.classify_single_shx_glyph_topology(glyph_7), "7")

    def test_gapped_ocr_segments_emit_per_segment_positions(self):
        """当 RapidOCR 在同一短簇中返回带明显空隙的多个检测框时，应按各自反投影 PDF 坐标分段输出 TEXT。"""
        strokes = []
        # 左侧 2 字 + 右侧 2 字（同一簇内，中间留小空隙）
        for x in (100.0, 110.0, 125.0, 135.0):
            strokes.extend(_make_shx_glyph_strokes(x, 200.0, char_w=8.0, char_h=10.0, layer="0"))

        # 目标高度 80px, rh=10pt => scale=8.0, pad=20px
        # 左段 x=0..18pt -> px 20..164; 右段 x=25..43pt -> px 220..364（间隙 56px = 7pt < 7.5pt，放大至 90px = 11.25pt）
        box1 = [[20.0, 20.0], [164.0, 20.0], [164.0, 100.0], [20.0, 100.0]]
        box2 = [[260.0, 20.0], [364.0, 20.0], [364.0, 100.0], [260.0, 100.0]]
        rec = UniversalTextRecognizer(EngineConfig(shx_text_fidelity="balanced"))
        rec.get_rapid_ocr = lambda: _MockBoxOCR([(box1, "进水", 0.98), (box2, "DN80", 0.97)])

        _, _, _, _, shx_texts, _, _, auto_scale = assemble_all_annotations([], strokes, [], rec)
        self.assertEqual(len(shx_texts), 2, "带明显空隙的双箱 OCR 结果应按各自坐标分段输出")
        self.assertEqual(shx_texts[0][2], "进水")
        self.assertEqual(shx_texts[1][2], "DN80")
        self.assertAlmostEqual(shx_texts[0][3], 100.0 * auto_scale, places=2)
        self.assertAlmostEqual(shx_texts[1][3], (100.0 + 30.0) * auto_scale, places=2)
        # 真实字高输出，不再被 0.72 压缩
        self.assertAlmostEqual(shx_texts[0][5], 10.0 * auto_scale, places=2)



    def test_safe_auto_scale_prevents_arch_scale_explosion_and_keeps_mechanical_scale(self):
        """1:40 大比例建筑图（中位数 15.35 + 异常离群值）不得把整图放大 43 倍，同时保持 1:1/1:2 机械图自动标定。"""
        # 1) 模拟 Model2 (1684x1191pt, 1:40 建筑斜线标注，含少数异常值)
        arch_ratios = [15.35] * 40 + [15.36] * 10 + [0.136, 0.186, 0.573, 0.651]
        auto_sc, dim_sc = _resolve_safe_auto_scale(arch_ratios, page_size_pt=(1684.0, 1191.0))
        self.assertAlmostEqual(auto_sc, 25.4 / 72.0, places=4)
        self.assertIsNotNone(dim_sc)
        self.assertAlmostEqual(dim_sc, 15.35, places=1)

        # 2) 常规 1:2 机械零件图（A3 1191x842pt, dim_scale≈0.7056）仍正常自动标定
        mech_ratios = [0.705, 0.706, 0.704, 0.707, 9.99]
        auto_m, dim_m = _resolve_safe_auto_scale(mech_ratios, page_size_pt=(1191.0, 842.0))
        self.assertAlmostEqual(auto_m, 0.7055, places=3)
        self.assertAlmostEqual(dim_m, 0.7055, places=3)

        # 3) 内嵌字高保护：字高 12pt * 2.5 = 30mm > 25mm 时回退 0.3528
        pdf_txts = [{"font_h": 12.0}] * 5
        auto_t, dim_t = _resolve_safe_auto_scale([2.5, 2.5, 2.5, 2.5], pdf_texts_pt=pdf_txts, page_size_pt=(842.0, 595.0))
        self.assertAlmostEqual(auto_t, 25.4 / 72.0, places=4)
        self.assertAlmostEqual(dim_t, 2.5, places=3)


if __name__ == "__main__":
    unittest.main()
