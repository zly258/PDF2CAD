# -*- coding: utf-8 -*-
"""v1.1.8 视觉保真单元测试：线型/线宽/颜色空间直通 (#1) 与原生 DXF SOLID HATCH (#2)。"""
import os
import tempfile
import unittest

import pypdf
from pypdf.generic import (
    DecodedStreamObject,
    DictionaryObject,
    NameObject,
    TextStringObject,
)

try:
    import ezdxf
except ImportError:
    ezdxf = None

from pdf2cad.core.config import EngineConfig
from pdf2cad.core.converter import convert_pdf_to_dxf
from pdf2cad.core.encoding import (
    classify_pdf_dash_pattern,
    cmyk_to_rgb,
    gray_to_rgb,
    rgb_to_aci,
    snap_lineweight_pt_to_acad,
)


def _build_pdf_with_stream(stream_text, ocg_map=None, width=400.0, height=300.0):
    """构造带可选 OC 图层属性字典的矢量测试 PDF，返回字节流。"""
    writer = pypdf.PdfWriter()
    page = writer.add_blank_page(width=width, height=height)

    if ocg_map:
        props = DictionaryObject()
        for key, layer_name in ocg_map.items():
            ocg = DictionaryObject()
            ocg[NameObject("/Type")] = NameObject("/OCG")
            ocg[NameObject("/Name")] = TextStringObject(layer_name)
            ocg_ref = writer._add_object(ocg)
            props[NameObject(f"/{key}")] = ocg_ref
        res = page.get("/Resources")
        if res is None:
            res = DictionaryObject()
            page[NameObject("/Resources")] = res
        res[NameObject("/Properties")] = props

    stream = DecodedStreamObject()
    stream.set_data(stream_text.encode("latin-1"))
    page[NameObject("/Contents")] = writer._add_object(stream)

    with tempfile.NamedTemporaryFile(suffix=".pdf", delete=False) as tf:
        writer.write(tf)
        return tf.name


class TestVisualFidelityHelpers(unittest.TestCase):
    def test_dash_pattern_classification(self):
        self.assertEqual(classify_pdf_dash_pattern([]), ("CONTINUOUS", 0.0))
        lt, period = classify_pdf_dash_pattern([6.0, 3.0])
        self.assertEqual(lt, "DASHED")
        self.assertAlmostEqual(period, 9.0, places=3)

        lt, period = classify_pdf_dash_pattern([2.0, 2.0])
        self.assertEqual(lt, "HIDDEN")
        self.assertAlmostEqual(period, 4.0, places=3)

        lt, period = classify_pdf_dash_pattern([12.0, 3.0, 3.0, 3.0])
        self.assertEqual(lt, "CENTER")
        self.assertAlmostEqual(period, 21.0, places=3)

        lt, period = classify_pdf_dash_pattern([10.0, 2.0, 0.5, 2.0])
        self.assertEqual(lt, "DASHDOT")
        self.assertAlmostEqual(period, 14.5, places=3)

        lt, period = classify_pdf_dash_pattern([14.0, 2.5, 2.5, 2.5, 2.5, 2.5])
        self.assertEqual(lt, "PHANTOM")
        self.assertAlmostEqual(period, 26.5, places=3)

    def test_lineweight_snapping(self):
        # 1.0 pt ≈ 0.3528 mm -> 35 (0.35 mm)
        self.assertEqual(snap_lineweight_pt_to_acad(1.0), 35)
        # 0.5 pt ≈ 0.1764 mm -> 18 (0.18 mm)
        self.assertEqual(snap_lineweight_pt_to_acad(0.5), 18)
        # 2.0 pt ≈ 0.7056 mm -> 70 (0.70 mm)
        self.assertEqual(snap_lineweight_pt_to_acad(2.0), 70)
        # 0.0 pt -> 0 (hairline)
        self.assertEqual(snap_lineweight_pt_to_acad(0.0), 0)
        self.assertIsNone(snap_lineweight_pt_to_acad(-1.0))

    def test_gray_and_cmyk_conversion(self):
        self.assertEqual(gray_to_rgb(0.5), (0.5, 0.5, 0.5))
        self.assertEqual(rgb_to_aci(gray_to_rgb(0.5)), 8)
        # CMYK 纯红 (0, 1, 1, 0) -> RGB (1, 0, 0) -> ACI 1
        r, g, b = cmyk_to_rgb(0.0, 1.0, 1.0, 0.0)
        self.assertAlmostEqual(r, 1.0)
        self.assertAlmostEqual(g, 0.0)
        self.assertAlmostEqual(b, 0.0)
        self.assertEqual(rgb_to_aci((r, g, b)), 1)
        # CMYK 纯青 (1, 0, 0, 0) -> RGB (0, 1, 1) -> ACI 4
        self.assertEqual(rgb_to_aci(cmyk_to_rgb(1.0, 0.0, 0.0, 0.0)), 4)
        # CMYK 纯黑 (0, 0, 0, 1) -> RGB (0, 0, 0) -> ACI 7
        self.assertEqual(rgb_to_aci(cmyk_to_rgb(0.0, 0.0, 0.0, 1.0)), 7)


class TestTaskALinetypeLineweightColor(unittest.TestCase):
    def test_ltype_lineweight_and_colorspace_passthrough_both_layer_modes(self):
        """在非 '0' 的命名 OC 图层下，线型/线宽/灰度/CMYK 均应在默认模式与 --keep-layers 模式下直通。"""
        stream = "\n".join([
            "/OC /oc1 BDC",
            # CMYK 红色 + 1.0pt (35) + DASHED
            "0 1 1 0 K 1.0 w [6 3] 0 d 20 20 m 220 20 l S",
            # CMYK 青色 + 0.5pt (18) + CENTER
            "1 0 0 0 K 0.5 w [12 3 3 3] 0 d 20 50 m 220 50 l S",
            # 灰度 0.5 (ACI 8) + 2.0pt (70) + PHANTOM
            "0.5 G 2.0 w [14 2.5 2.5 2.5 2.5 2.5] 0 d 20 80 m 220 80 l S",
            # 嵌套子图层 + EMC 恢复测试
            "q /OC /oc2 BDC 0 0 1 0 K 0.7 w [2 2] 0 d 20 110 m 220 110 l S EMC Q",
            # 回到 oc1 图层（验证 EMC 恢复了 oc1）+ 恢复实线
            "[] 0 d 1.0 w 0 0 0 1 K 20 140 m 220 140 l S",
            "EMC",
        ])
        pdf_path = _build_pdf_with_stream(stream, ocg_map={"oc1": "PIPE_MAIN", "oc2": "PIPE_SUB"})
        try:
            for standard_layers in (True, False):
                with tempfile.TemporaryDirectory() as td:
                    out_dxf = os.path.join(td, f"style_std_{standard_layers}.dxf")
                    cfg = EngineConfig(standard_layers=standard_layers, shx_text_fidelity="exact")
                    stats = convert_pdf_to_dxf(pdf_path, out_dxf, config=cfg)
                    self.assertTrue(os.path.exists(out_dxf))
                    if ezdxf is not None:
                        doc = ezdxf.readfile(out_dxf)
                        auditor = doc.audit()
                        self.assertEqual(len(auditor.errors), 0, f"audit errors: {auditor.errors}")
                        self.assertEqual(len(auditor.fixes), 0, f"audit fixes: {auditor.fixes}")

                        # $LTSCALE 必须为正数
                        self.assertGreater(doc.header["$LTSCALE"], 0.0)
                        for lt in ("CONTINUOUS", "DASHED", "CENTER", "HIDDEN", "DASHDOT", "PHANTOM"):
                            self.assertIn(lt, doc.linetypes)

                        lines = list(doc.modelspace().query("LINE"))
                        self.assertGreaterEqual(len(lines), 5)

                        # 按 Y 坐标升序对应 5 条测试线
                        lines.sort(key=lambda e: e.dxf.start.y)
                        ltypes = [e.dxf.get("linetype", "BYLAYER").upper() for e in lines]
                        lweights = [e.dxf.get("lineweight", -1) for e in lines]
                        colors = [e.dxf.color for e in lines]
                        layers = [e.dxf.layer for e in lines]

                        self.assertIn("DASHED", ltypes)
                        self.assertIn("CENTER", ltypes)
                        self.assertIn("PHANTOM", ltypes)
                        self.assertIn("HIDDEN", ltypes)

                        # 线宽映射校验 (1.0pt->35, 0.5pt->18, 2.0pt->70, 0.7pt->25)
                        self.assertIn(35, lweights)
                        self.assertIn(18, lweights)
                        self.assertIn(70, lweights)
                        self.assertIn(25, lweights)

                        # 颜色直通校验：CMYK 红=1, CMYK 青=4, 灰度 0.5=8, CMYK 黄=2
                        self.assertIn(1, colors)
                        self.assertIn(4, colors)
                        self.assertIn(8, colors)
                        self.assertIn(2, colors)

                        if standard_layers:
                            # 默认模式下所有线归入标准层，但线型/线宽不被 CONTINUOUS 覆盖
                            self.assertTrue(all(ly in ("轮廓", "标注", "图框", "文字") for ly in layers))
                        else:
                            # --keep-layers 保留 OC 图层名，且最后一条线通过 EMC 恢复到了 PIPE_MAIN
                            self.assertEqual(layers[0], "PIPE_MAIN")
                            self.assertEqual(layers[3], "PIPE_SUB")
                            self.assertEqual(layers[4], "PIPE_MAIN")
        finally:
            if os.path.exists(pdf_path):
                os.remove(pdf_path)


class TestTaskBSolidHatch(unittest.TestCase):
    def test_multivertex_compound_and_fillstroke_hatch_exact_mode(self):
        """验证 >=5 顶点填充、外环+内孔复合填充、B 填充加描边与 3 顶点 SOLID 箭头共存，且 exact 模式 audit 0/0。"""
        stream = "\n".join([
            "/OC /oc_wall BDC",
            # 1) 6 顶点实心六边形 (f) -> 应生成原生 SOLID HATCH (1 环)
            "0.4 g 40 40 m 80 40 l 95 60 l 80 80 l 40 80 l 25 60 l h f",
            # 2) 外环矩形 + 内孔矩形 (f*) -> 应生成多边界环 SOLID HATCH (91=2)
            "0.2 0.2 0.2 rg 130 30 m 230 30 l 230 110 l 130 110 l h "
            "155 55 m 205 55 l 205 85 l 155 85 l h f*",
            # 3) 5 顶点填充+描边 (B) -> 应同时产出 HATCH (填充色红) 与闭合外框描边 (描边色蓝, 1.0pt->35)
            "1 0 0 rg 0 0 1 RG 1.0 w 260 30 m 320 30 l 340 60 l 300 95 l 260 75 l h B",
            # 4) 3 顶点实心三角形 (f) -> 保留为 SOLID，不误转为 HATCH
            "0 0 0 rg 40 160 m 52 163 l 52 157 l h f",
            "EMC",
        ])
        pdf_path = _build_pdf_with_stream(stream, ocg_map={"oc_wall": "WALL_FILL"})
        try:
            with tempfile.TemporaryDirectory() as td:
                out_dxf = os.path.join(td, "hatch_exact.dxf")
                cfg = EngineConfig(standard_layers=True, shx_text_fidelity="exact")
                stats = convert_pdf_to_dxf(pdf_path, out_dxf, config=cfg)
                self.assertGreaterEqual(stats.get("solid_hatches", 0), 3)

                if ezdxf is not None:
                    doc = ezdxf.readfile(out_dxf)
                    auditor = doc.audit()
                    self.assertEqual(len(auditor.errors), 0, f"HATCH exact audit errors: {auditor.errors}")
                    self.assertEqual(len(auditor.fixes), 0, f"HATCH exact audit fixes: {auditor.fixes}")

                    hatches = list(doc.modelspace().query("HATCH"))
                    self.assertEqual(len(hatches), 3)
                    for h in hatches:
                        self.assertEqual(h.dxf.pattern_name, "SOLID")
                        self.assertEqual(h.dxf.solid_fill, 1)

                    loop_counts = sorted(len(h.paths) for h in hatches)
                    self.assertEqual(loop_counts, [1, 1, 2])

                    # 校验双环 HATCH 的外环/内孔标志位
                    compound = [h for h in hatches if len(h.paths) == 2][0]
                    self.assertEqual(compound.paths[0].path_type_flags, 3)
                    self.assertEqual(compound.paths[1].path_type_flags, 18)

                    # 校验 B 算子既产出了红色 HATCH (ACI 1)，又保留了蓝色外框描边 (ACI 5, 线宽 35)
                    hatch_colors = [h.dxf.color for h in hatches]
                    self.assertIn(1, hatch_colors)
                    stroke_entities = list(doc.modelspace().query("LINE LWPOLYLINE"))
                    blue_strokes = [e for e in stroke_entities if e.dxf.color == 5]
                    self.assertGreaterEqual(len(blue_strokes), 1)
                    self.assertTrue(any(e.dxf.get("lineweight") == 35 for e in blue_strokes))

                    # 校验 3 顶点三角形仍保留为 SOLID（模型空间或 HATCH_REGION 块内），未被误转为 HATCH
                    solids = list(doc.modelspace().query("SOLID"))
                    for blk in doc.blocks:
                        if not blk.name.startswith("*"):
                            solids.extend(list(blk.query("SOLID")))
                    self.assertGreaterEqual(len(solids), 1)
        finally:
            if os.path.exists(pdf_path):
                os.remove(pdf_path)


if __name__ == "__main__":
    unittest.main()
