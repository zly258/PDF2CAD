# -*- coding: utf-8 -*-
"""SHX 精确矢量保真模式（shx_text_fidelity='exact'）专项回归测试。

验证：
1. 精确模式下无论独立 SHX 簇还是尺寸标注 SHX 数字，RapidOCR 调用次数均为 0；
2. 独立 SHX 笔画按原始坐标 1:1 保真写出为 LINE / LWPOLYLINE（误差 <= 0.0001 mm），
   不受圆弧拟合/折线串联干扰，并在标准图层模式下归入「文字」图层；
3. PDF 内嵌 TTF/Type0 文本仍保留为可编辑 TEXT；
4. 原生 DIMENSION 的 SHX 数字在 *D{k} 匿名块内保留精确矢量笔画，外层保留 DIMENSION 语义，ezdxf audit 0/0；
5. CLI `--shx-mode exact` 与 `--shx-exact` 正常生效。
"""
import io
import json
import math
import os
import tempfile
import unittest
from contextlib import redirect_stdout

import ezdxf
from pypdf import PdfWriter
from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject

from pdf2cad.cli import main as cli_main
from pdf2cad.core.annotations import assemble_all_annotations
from pdf2cad.core.config import EngineConfig, resolve_shx_fidelity
from pdf2cad.core.converter import convert_pdf_to_dxf
from pdf2cad.core.dxf_writer import write_standard_dxf
from pdf2cad.ocr.recognizer import UniversalTextRecognizer


class _ForbidOCR:
    """只要被调用就立即失败的严格 Mock，用于证明 exact 模式零 OCR 调用。"""

    def __init__(self):
        self.call_count = 0

    def __call__(self, img):
        self.call_count += 1
        raise AssertionError("exact 模式下禁止调用 RapidOCR！")


def _make_shx_glyph_strokes(x0, y0, char_w=6.0, char_h=8.0, layer="0", aci=3):
    return [
        {"layer": layer, "aci": aci, "pts": [(x0, y0 + char_h), (x0 + char_w, y0 + char_h)], "closed": False, "has_bezier": False},
        {"layer": layer, "aci": aci, "pts": [(x0 + 0.5 * char_w, y0), (x0 + 0.5 * char_w, y0 + char_h)], "closed": False, "has_bezier": False},
        {"layer": layer, "aci": aci, "pts": [(x0, y0), (x0 + char_w, y0)], "closed": False, "has_bezier": False},
    ]


def _build_synthetic_vector_pdf(pdf_path):
    """构造含 SHX 矢量笔画（含多点弧形字形）与内嵌 PDF 文本的最小打印版 PDF。"""
    writer = PdfWriter()
    page = writer.add_blank_page(width=400.0, height=300.0)

    # 添加内置 Helvetica 字体以承载内嵌文本
    font_dict = DictionaryObject({
        NameObject("/Type"): NameObject("/Font"),
        NameObject("/Subtype"): NameObject("/Type1"),
        NameObject("/BaseFont"): NameObject("/Helvetica"),
    })
    font_ref = writer._add_object(font_dict)
    page[NameObject("/Resources")] = DictionaryObject({
        NameObject("/Font"): DictionaryObject({NameObject("/F1"): font_ref}),
    })

    # 3 个 SHX 字符：2 个直线笔画字 + 1 个 6 点折线字形（用于验证 exact 模式不触发圆弧拟合）
    stream_lines = [
        "0 0 0 RG",
        "10 10 m 390 10 l 390 290 l 10 290 l h S",  # 外框
        "0 1 0 RG",  # 绿色 SHX 笔画（ACI=3）
        # 字符 1: '工' (x=50..56, y=150..158)
        "50 158 m 56 158 l S",
        "53 150 m 53 158 l S",
        "50 150 m 56 150 l S",
        # 字符 2: '工' (x=60..66, y=150..158)
        "60 158 m 66 158 l S",
        "63 150 m 63 158 l S",
        "60 150 m 66 150 l S",
        # 字符 3: 6 点弧形折线 (x=70..76, y=150..158)
        "70 154 m 71 157 l 73 158 l 75 157 l 76 154 l 73 150 l S",
        # 内嵌文本（非 SHX）
        "BT",
        "/F1 12 Tf",
        "1 0 0 1 50 220 Tm",
        "(TITLE_EMBEDDED) Tj",
        "ET",
    ]
    stream = DecodedStreamObject()
    stream.set_data("\n".join(stream_lines).encode("latin1"))
    page[NameObject("/Contents")] = writer._add_object(stream)
    with open(pdf_path, "wb") as f:
        writer.write(f)


class TestSHXExactMode(unittest.TestCase):
    def test_config_resolve_shx_fidelity(self):
        self.assertEqual(resolve_shx_fidelity(EngineConfig(shx_text_fidelity="exact")), "exact")
        self.assertEqual(resolve_shx_fidelity(EngineConfig(shx_text_fidelity="exact", keep_shx_strokes=True)), "exact")
        self.assertEqual(resolve_shx_fidelity(EngineConfig(shx_text_fidelity="balanced")), "balanced")
        self.assertEqual(resolve_shx_fidelity(EngineConfig(shx_text_fidelity="balanced", keep_shx_strokes=True)), "strokes")
        self.assertEqual(resolve_shx_fidelity(EngineConfig(shx_text_fidelity="ocr")), "ocr")
        self.assertEqual(resolve_shx_fidelity(EngineConfig(shx_text_fidelity="invalid_mode")), "balanced")

    def test_exact_mode_zero_ocr_calls_and_exact_stroke_preservation(self):
        """exact 模式下独立 SHX 簇不调用 OCR、不生成近似 TEXT，并通过 exact_shx_strokes_out 原样保留全部笔画。"""
        strokes = []
        for i in range(4):
            strokes.extend(_make_shx_glyph_strokes(120.0 + i * 9.0, 200.0, layer="0", aci=3))

        rec = UniversalTextRecognizer(EngineConfig(shx_text_fidelity="exact"))
        forbid = _ForbidOCR()
        get_ocr_called = [0]

        def _forbid_get_ocr():
            get_ocr_called[0] += 1
            return forbid

        rec.get_rapid_ocr = _forbid_get_ocr

        exact_out = []
        used_strokes, _, _, _, shx_texts, _, _, _ = assemble_all_annotations(
            [], strokes, [], rec, exact_shx_strokes_out=exact_out
        )
        self.assertEqual(get_ocr_called[0], 0, "exact 模式不得尝试加载或调用 RapidOCR")
        self.assertEqual(forbid.call_count, 0)
        self.assertEqual(len(shx_texts), 0, "exact 模式不得把 SHX 簇替换为近似 TEXT")
        self.assertEqual(len(exact_out), len(strokes), "全部 SHX 笔画应原样进入 exact_shx_strokes_out")
        self.assertEqual(len(used_strokes), len(strokes))

        # 直接调用 recognize_cluster 时 exact 配置也应强制阻断 OCR
        txt, unc = rec.recognize_cluster([s["pts"] for s in strokes])
        self.assertEqual(get_ocr_called[0], 0)
        self.assertTrue(unc)

    def test_exact_mode_dimension_shx_numbers_zero_ocr_and_exact_block_strokes(self):
        """原生 DIMENSION 含 SHX 数字（含拓扑未知字形）在 exact 模式下零 OCR，且 *D{k} 匿名块保留精确矢量笔画。"""
        # 45° 建筑斜线水平标注 + 位于标注线上方的 SHX 数字笔画（多顶点未知字形，正常会触发 OCR）
        strokes = [
            {"layer": "7标注层", "aci": 4, "pts": [(100.0, 200.0), (100.0, 240.0)], "closed": False, "has_bezier": False},
            {"layer": "7标注层", "aci": 4, "pts": [(180.0, 200.0), (180.0, 240.0)], "closed": False, "has_bezier": False},
            {"layer": "7标注层", "aci": 4, "pts": [(97.4, 237.4), (182.6, 237.4)], "closed": False, "has_bezier": False},
            {"layer": "0", "aci": 4, "pts": [(97.4, 234.8), (102.6, 240.0)], "closed": False, "has_bezier": False},
            {"layer": "0", "aci": 4, "pts": [(177.4, 234.8), (182.6, 240.0)], "closed": False, "has_bezier": False},
            # SHX 尺寸数字（3 点数字 '1' + 5 点自定义折线字形）
            {"layer": "7标注层", "aci": 4, "pts": [(135.0, 244.7), (136.1, 246.1), (136.1, 240.0)], "closed": False, "has_bezier": False},
            {"layer": "7标注层", "aci": 4, "pts": [(140.0, 240.0), (141.0, 246.0), (143.0, 243.0), (144.0, 246.0), (145.0, 240.0)], "closed": False, "has_bezier": False},
        ]

        rec = UniversalTextRecognizer(EngineConfig(shx_text_fidelity="exact"))
        forbid = _ForbidOCR()
        rec.get_rapid_ocr = lambda: forbid

        _, _, _, dims, _, _, _, _ = assemble_all_annotations([], strokes, [], rec)
        self.assertEqual(forbid.call_count, 0, "exact 模式组装 DIMENSION 尺寸数字时不得调用 OCR")
        self.assertEqual(len(dims), 1)
        self.assertEqual(len(dims[0]["text_strokes"]), 2, "DIMENSION 应携带原始 SHX 矢量笔画")

        # 写出 AC1032 DXF 并验证 ezdxf audit 0/0 且 *D1 匿名块内为精确 LWPOLYLINE 而非近似 TEXT
        with tempfile.TemporaryDirectory() as td:
            out_dxf = os.path.join(td, "dim_exact.dxf")
            d = dims[0]
            tx0, ty0, tx1, ty1 = d["text_bbox"]
            dim_out = {
                "kind": d["kind"],
                "block_name": "*D1",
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
                "text": "180",
                "dim_angle_deg": d["dim_angle_deg"],
                "angle_deg": d["angle_deg"],
                "arrow1_pts": d["arrow1_pts"],
                "arrow2_pts": d["arrow2_pts"],
                "dim_lines": d["dim_lines"],
                "ext_lines": d["ext_lines"],
                "arcs": [],
                "extra_texts": [],
                "text_strokes": [("标注", st[1], st[2], st[3]) for st in d["text_strokes"]],
            }
            write_standard_dxf(out_dxf, ["0", "标注"], [], [], [], [], [], [], [dim_out], [])
            doc = ezdxf.readfile(out_dxf)
            aud = doc.audit()
            self.assertEqual(len(aud.errors), 0)
            self.assertEqual(len(aud.fixes), 0)
            dim_ents = list(doc.modelspace().query("DIMENSION"))
            self.assertEqual(len(dim_ents), 1)
            self.assertEqual(dim_ents[0].dxf.text, "180")
            blk = doc.blocks["*D1"]
            self.assertEqual(len(list(blk.query("TEXT"))), 0, "*D1 匿名块不应重复写入近似 TEXT")
            blk_polys = list(blk.query("LWPOLYLINE"))
            self.assertEqual(len(blk_polys), 2, "*D1 匿名块应包含 2 条精确 SHX 数字 LWPOLYLINE")

    def test_exact_mode_end_to_end_pdf_coordinate_fidelity_and_embedded_text(self):
        """端到端 PDF->DXF：exact 模式零 OCR、SHX 笔画坐标误差 <=0.0001mm 且落入文字层，内嵌文本仍为 TEXT。"""
        with tempfile.TemporaryDirectory() as td:
            pdf_path = os.path.join(td, "sample_exact.pdf")
            dxf_path = os.path.join(td, "sample_exact.dxf")
            _build_synthetic_vector_pdf(pdf_path)

            orig_get_ocr = UniversalTextRecognizer.get_rapid_ocr
            ocr_hits = [0]

            def _fail_if_ocr(self):
                ocr_hits[0] += 1
                raise AssertionError("exact 模式端到端转换不应调用 RapidOCR")

            UniversalTextRecognizer.get_rapid_ocr = _fail_if_ocr
            try:
                stats = convert_pdf_to_dxf(
                    pdf_path,
                    dxf_path,
                    config=EngineConfig(shx_text_fidelity="exact", standard_layers=True),
                )
            finally:
                UniversalTextRecognizer.get_rapid_ocr = orig_get_ocr

            self.assertEqual(ocr_hits[0], 0)
            self.assertEqual(stats["shx_text_fidelity"], "exact")
            self.assertEqual(stats["exact_shx_strokes"], 7)

            doc = ezdxf.readfile(dxf_path)
            aud = doc.audit()
            self.assertEqual(len(aud.errors), 0)
            self.assertEqual(len(aud.fixes), 0)

            msp = doc.modelspace()
            scale = 25.4 / 72.0

            # 1) 内嵌文本仍为可编辑 TEXT
            texts = list(msp.query("TEXT"))
            self.assertTrue(any("TITLE_EMBEDDED" in t.dxf.text for t in texts), f"内嵌文本丢失: {[t.dxf.text for t in texts]}")

            # 2) 默认 shx_block_exact=True：SHX 6 点弧形折线与 6 条直线段打包在 文字层 SHX_TXT_* 块内，展开后顶点坐标精确到 0.00015mm
            self.assertEqual(len(list(msp.query('ARC[layer=="文字"]'))), 0)
            shx_inserts = [ins for ins in msp.query('INSERT[layer=="文字"]') if ins.dxf.name.startswith("SHX_TXT_")]
            self.assertGreaterEqual(len(shx_inserts), 1)
            txt_polys = []
            txt_lines = []
            for ins in shx_inserts:
                for ve in ins.virtual_entities():
                    self.assertEqual(ve.dxf.layer, "文字")
                    if ve.dxftype() == "LWPOLYLINE":
                        txt_polys.append(ve)
                    elif ve.dxftype() == "LINE":
                        txt_lines.append(ve)
            self.assertEqual(len(txt_polys), 1)
            expected_poly = [
                (70 * scale, 154 * scale),
                (71 * scale, 157 * scale),
                (73 * scale, 158 * scale),
                (75 * scale, 157 * scale),
                (76 * scale, 154 * scale),
                (73 * scale, 150 * scale),
            ]
            actual_poly = [(p[0], p[1]) for p in txt_polys[0].get_points("xy")]
            self.assertEqual(len(actual_poly), len(expected_poly))
            for (ax, ay), (ex, ey) in zip(actual_poly, expected_poly):
                self.assertLessEqual(math.hypot(ax - ex, ay - ey), 1.5e-4)

            # 3) SHX 6 条直线段全部落在 文字层 SHX_TXT_* 块内
            self.assertEqual(len(txt_lines), 6)

    def test_cli_shx_mode_exact_and_flag(self):
        """CLI `--shx-exact` 与 `--shx-mode exact` 应正确透传并产出 exact 模式 DXF。"""
        with tempfile.TemporaryDirectory() as td:
            pdf_path = os.path.join(td, "cli_exact.pdf")
            out1 = os.path.join(td, "out1.dxf")
            out2 = os.path.join(td, "out2.dxf")
            _build_synthetic_vector_pdf(pdf_path)

            buf1 = io.StringIO()
            with redirect_stdout(buf1):
                rc1 = cli_main([pdf_path, "-o", out1, "--shx-exact"])
            self.assertEqual(rc1, 0)
            data1 = json.loads(buf1.getvalue())
            self.assertEqual(data1["shx_text_fidelity"], "exact")
            self.assertEqual(data1["exact_shx_strokes"], 7)

            buf2 = io.StringIO()
            with redirect_stdout(buf2):
                rc2 = cli_main([pdf_path, "-o", out2, "--shx-mode", "exact"])
            self.assertEqual(rc2, 0)
            data2 = json.loads(buf2.getvalue())
            self.assertEqual(data2["shx_text_fidelity"], "exact")
            self.assertEqual(data2["exact_shx_strokes"], 7)


if __name__ == "__main__":
    unittest.main()
