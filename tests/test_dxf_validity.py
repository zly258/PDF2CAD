# -*- coding: utf-8 -*-
"""DXF 结构合法性测试：验证 R12 (AC1009) 与 R2000 (AC1015/LWPOLYLINE) 均严格符合 AutoCAD 规范。"""
import os
import tempfile
import unittest

try:
    import ezdxf
except ImportError:
    ezdxf = None

from pdf2cad.core.dxf_writer import write_standard_dxf
from pdf2cad.core.encoding import format_cad_text, sanitize_block_name, sanitize_layer_name


def _sample_scene():
    all_layers = ["0", "轮廓", "标注", "Layer (illegal)*\\name", "图框"]
    lines_out = [
        ("轮廓", 7, (0.0, 0.0), (100.0, 0.0)),
        ("轮廓", 7, (100.0, 0.0), (100.0, 50.0)),
        # 退化零长度线段（写入器应安全跳过）
        ("轮廓", 7, (10.0, 10.0), (10.0, 10.0)),
        ("Layer (illegal)*\\name", 1, (0.0, 50.0), (100.0, 50.0)),
    ]
    circles_out = [
        ("轮廓", 7, 50.0, 25.0, 10.0),
        # 退化零半径圆（应安全跳过）
        ("轮廓", 7, 10.0, 10.0, 0.0),
    ]
    arcs_out = [("轮廓", 7, 50.0, 25.0, 15.0, 0.0, 180.0)]
    polylines_out = [
        ("轮廓", 7, [(0.0, 0.0), (100.0, 0.0), (100.0, 50.0), (0.0, 50.0)], True),
        ("标注", 2, [(10.0, 10.0), (20.0, 20.0), (40.0, 20.0)], False),
    ]
    solids_out = [
        ("标注", 2, [(0.0, 0.0), (2.5, 0.5), (2.5, -0.5)]),
    ]
    texts_out = [
        ("文字", 3, "技术要求\n调质处理 Ø50±0.2 45°", 10.0, 60.0, 3.5, 0.0),
    ]
    dimensions_out = [
        {
            "kind": "LINEAR",
            "block_name": "*D1",
            "layer": "标注",
            "aci": 2,
            "t1": (0.0, 55.0),
            "t2": (100.0, 55.0),
            "defpoint1": (0.0, 50.0),
            "defpoint2": (100.0, 50.0),
            "text_mid": (50.0, 58.0),
            "text_ins": (45.0, 57.0),
            "text_height": 3.5,
            "arrow_len": 2.5,
            "text": "100",
            "dim_angle_deg": 0.0,
            "angle_deg": 0.0,
            "arrow1_pts": [(0.0, 55.0), (2.5, 55.5), (2.5, 54.5)],
            "arrow2_pts": [(100.0, 55.0), (97.5, 55.5), (97.5, 54.5)],
            "dim_lines": [((0.0, 55.0), (100.0, 55.0))],
            "ext_lines": [((0.0, 50.0), (0.0, 57.0)), ((100.0, 50.0), (100.0, 57.0))],
            "arcs": [],
            "extra_texts": [],
        }
    ]
    sym_blocks_out = [
        {
            "block_name": "TITLE_TABLE_1",
            "layer": "图框",
            "ins_pt": (120.0, 0.0),
            "polylines": [("图框", 7, [(0.0, 0.0), (60.0, 0.0), (60.0, 20.0), (0.0, 20.0)], True)],
            "lines": [("图框", 7, (0.0, 10.0), (60.0, 10.0))],
            "solids": [],
            "circles": [],
            "arcs": [],
            # 块内部子实体使用未在顶层出现的图层，验证 LAYER 表是否自动补齐
            "texts": [("块内文字层", 3, "滚轮支架", (5.0, 5.0), 3.5, 0.0)],
        }
    ]
    return (
        all_layers, lines_out, circles_out, arcs_out, polylines_out,
        solids_out, texts_out, dimensions_out, sym_blocks_out,
    )


def _parse_dxf_pairs(path):
    with open(path, "r", encoding="gbk") as f:
        lines = [line.rstrip("\r\n") for line in f]
    pairs = []
    for i in range(0, len(lines) - 1, 2):
        pairs.append((int(lines[i].strip()), lines[i + 1]))
    return pairs


class TestDXFValidity(unittest.TestCase):
    def test_sanitize_symbol_names(self):
        self.assertEqual(sanitize_block_name("*D1", allow_anonymous=True), "*D1")
        self.assertEqual(sanitize_block_name("*D12", allow_anonymous=True), "*D12")
        self.assertFalse(sanitize_block_name("*D1", allow_anonymous=False).startswith("*"))
        cleaned = sanitize_layer_name("Layer (1)\\test*<>:?|")
        for bad in '<>/\\":;*|,=`()[]{}':
            self.assertNotIn(bad, cleaned)
        # 生僻 Unicode 字符在图层名中不得产生反斜杠 \U+XXXX
        rare = sanitize_layer_name("层\u2334名")
        self.assertNotIn("\\", rare)
        # 单行 TEXT 中换行符必须被清除
        txt = format_cad_text("第一行\n第二行\r\n第三行")
        self.assertNotIn("\n", txt)
        self.assertNotIn("\r", txt)

    def test_r12_dxf_structure_and_audit(self):
        with tempfile.TemporaryDirectory() as td:
            out = os.path.join(td, "test_r12.dxf")
            write_standard_dxf(out, *_sample_scene(), use_lwpolyline=False)
            pairs = _parse_dxf_pairs(out)

            # 版本与表结构校验
            self.assertIn((1, "AC1009"), pairs)
            self.assertNotIn((9, "$INSUNITS"), pairs)
            self.assertIn((2, "DIMSTYLE"), pairs)
            self.assertIn((2, "*D1"), pairs)
            self.assertIn((3, "STANDARD"), pairs)
            # 块内文字层自动加入 LAYER 表
            self.assertIn((2, "块内文字层"), pairs)

            if ezdxf is not None:
                doc = ezdxf.readfile(out)
                auditor = doc.audit()
                self.assertEqual(doc.dxfversion, "AC1009")
                self.assertEqual(len(auditor.errors), 0, f"R12 audit errors: {auditor.errors}")
                self.assertEqual(len(auditor.fixes), 0, f"R12 audit fixes: {auditor.fixes}")
                # 所有匿名块必须以 '*' 开头
                for blk in doc.blocks:
                    if blk.block.dxf.flags & 1:
                        self.assertTrue(blk.name.startswith("*"), f"Bad anonymous block name: {blk.name}")
                # 所有实体引用图层必须已在 LAYER 表定义
                defined_layers = {l.dxf.name for l in doc.layers}
                for blk in doc.blocks:
                    for e in blk:
                        self.assertIn(e.dxf.get("layer", "0"), defined_layers)
                for e in doc.modelspace():
                    self.assertIn(e.dxf.get("layer", "0"), defined_layers)

    def test_r2000_lwpolyline_dxf_structure_and_audit(self):
        with tempfile.TemporaryDirectory() as td:
            out = os.path.join(td, "test_r2000.dxf")
            write_standard_dxf(out, *_sample_scene(), use_lwpolyline=True)
            pairs = _parse_dxf_pairs(out)

            self.assertIn((1, "AC1015"), pairs)
            self.assertIn((9, "$HANDSEED"), pairs)
            self.assertIn((2, "BLOCK_RECORD"), pairs)
            self.assertIn((2, "OBJECTS"), pairs)
            self.assertIn((0, "LWPOLYLINE"), pairs)
            self.assertIn((100, "AcDbPolyline"), pairs)
            self.assertIn((2, "*D1"), pairs)

            if ezdxf is not None:
                doc = ezdxf.readfile(out)
                auditor = doc.audit()
                self.assertEqual(doc.dxfversion, "AC1015")
                self.assertEqual(len(auditor.errors), 0, f"R2000 audit errors: {auditor.errors}")
                self.assertEqual(len(auditor.fixes), 0, f"R2000 audit fixes: {auditor.fixes}")
                lwps = list(doc.modelspace().query("LWPOLYLINE"))
                self.assertGreaterEqual(len(lwps), 2)
                dims = list(doc.modelspace().query("DIMENSION"))
                self.assertEqual(len(dims), 1)
                self.assertEqual(dims[0].dxf.geometry, "*D1")
                self.assertEqual(dims[0].dxf.dimstyle, "STANDARD")



    def test_format_cad_text_preserves_double_digit_dimensions(self):
        """回归测试：88/66/55/11/2200/mm 等真实工程尺寸与单位不得被重影去重误删为单字符。"""
        for exact in ("88", "66", "55", "11", "2200", "1100", "mm", "AA"):
            self.assertEqual(format_cad_text(exact), exact)
        # 真实多字中文重影与长英文重影仍应正常去重
        self.assertEqual(format_cad_text("制制图图"), "制图")
        self.assertEqual(format_cad_text("DDAATTEE"), "DATE")


if __name__ == "__main__":
    unittest.main()
