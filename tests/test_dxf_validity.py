# -*- coding: utf-8 -*-
"""DXF 结构合法性测试：验证默认 DXF 2018 (AC1032/UTF-8)、R2000 (AC1015) 与 R12 (AC1009) 均严格符合 AutoCAD 规范。"""
import os
import tempfile
import unittest

try:
    import ezdxf
except ImportError:
    ezdxf = None

from pdf2cad.core.dxf_writer import resolve_dxf_version, write_standard_dxf, DEFAULT_TEXT_FONT, DEFAULT_TEXT_BIGFONT
from pdf2cad.core.encoding import format_cad_text, sanitize_block_name, sanitize_layer_name, with_style


def _sample_scene(include_all_dim_kinds=False):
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
        ("文字", 3, "沉孔©与中文UTF8兼容测试", 10.0, 70.0, 3.5, 0.0),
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
    if include_all_dim_kinds:
        dimensions_out.extend([
            {
                "kind": "ALIGNED",
                "block_name": "*D2",
                "layer": "标注",
                "aci": 2,
                "t1": (0.0, 10.0),
                "t2": (30.0, 50.0),
                "defpoint1": (0.0, 0.0),
                "defpoint2": (30.0, 40.0),
                "text_mid": (15.0, 33.0),
                "text_ins": (12.0, 31.0),
                "text_height": 3.5,
                "arrow_len": 2.5,
                "text": "50",
                "dim_angle_deg": 53.13,
                "angle_deg": 53.13,
                "arrow1_pts": [(0.0, 10.0), (1.5, 12.0), (2.3, 11.4)],
                "arrow2_pts": [(30.0, 50.0), (28.5, 48.0), (27.7, 48.6)],
                "dim_lines": [((0.0, 10.0), (30.0, 50.0))],
                "ext_lines": [((0.0, 0.0), (0.0, 10.0)), ((30.0, 40.0), (30.0, 50.0))],
                "arcs": [],
                "extra_texts": [],
            },
            {
                "kind": "ANGULAR",
                "block_name": "*D3",
                "layer": "标注",
                "aci": 2,
                "t1": (20.0, 0.0),
                "t2": (14.1421, 14.1421),
                "defpoint1": (20.0, 0.0),
                "defpoint2": (14.1421, 14.1421),
                "text_mid": (21.0, 9.0),
                "text_ins": (19.0, 8.0),
                "text_height": 3.5,
                "arrow_len": 2.5,
                "text": "45°",
                "dim_angle_deg": 0.0,
                "angle_deg": 0.0,
                "arrow1_pts": [(20.0, 0.0), (19.5, 2.5), (20.5, 2.5)],
                "arrow2_pts": [(14.1421, 14.1421), (15.8, 12.2), (16.4, 12.9)],
                "dim_lines": [],
                "ext_lines": [((0.0, 0.0), (22.0, 0.0)), ((0.0, 0.0), (16.0, 16.0))],
                "arcs": [(0.0, 0.0, 20.0, 0.0, 45.0)],
                "extra_texts": [],
            },
            {
                "kind": "DIAMETER",
                "block_name": "*D4",
                "layer": "标注",
                "aci": 2,
                "t1": (40.0, 25.0),
                "t2": (60.0, 25.0),
                "defpoint1": (40.0, 25.0),
                "defpoint2": (60.0, 25.0),
                "text_mid": (50.0, 27.0),
                "text_ins": (46.0, 26.0),
                "text_height": 3.5,
                "arrow_len": 2.5,
                "text": "Ø20",
                "dim_angle_deg": 0.0,
                "angle_deg": 0.0,
                "arrow1_pts": [(40.0, 25.0), (42.5, 25.5), (42.5, 24.5)],
                "arrow2_pts": [(60.0, 25.0), (57.5, 25.5), (57.5, 24.5)],
                "dim_lines": [((40.0, 25.0), (60.0, 25.0))],
                "ext_lines": [],
                "arcs": [],
                "extra_texts": [],
            },
            {
                "kind": "RADIUS",
                "block_name": "*D5",
                "layer": "标注",
                "aci": 2,
                "t1": (50.0, 25.0),
                "t2": (57.0711, 32.0711),
                "defpoint1": (50.0, 25.0),
                "defpoint2": (57.0711, 32.0711),
                "text_mid": (54.0, 30.0),
                "text_ins": (53.0, 29.0),
                "text_height": 3.5,
                "arrow_len": 2.5,
                "text": "R10",
                "dim_angle_deg": 45.0,
                "angle_deg": 0.0,
                "arrow1_pts": [],
                "arrow2_pts": [(57.0711, 32.0711), (55.0, 30.7), (55.7, 30.0)],
                "dim_lines": [((50.0, 25.0), (57.0711, 32.0711))],
                "ext_lines": [],
                "arcs": [],
                "extra_texts": [],
            },
        ])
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


def _parse_dxf_pairs(path, encoding="utf-8"):
    with open(path, "r", encoding=encoding) as f:
        lines = [line.rstrip("\r\n") for line in f]
    pairs = []
    for i in range(0, len(lines) - 1, 2):
        pairs.append((int(lines[i].strip()), lines[i + 1]))
    return pairs


class TestDXFValidity(unittest.TestCase):
    def test_resolve_dxf_version_defaults_and_compat(self):
        self.assertEqual(resolve_dxf_version(), ("AC1032", True))
        self.assertEqual(resolve_dxf_version(dxf_version="AC1032"), ("AC1032", True))
        self.assertEqual(resolve_dxf_version(dxf_version="AC1015"), ("AC1015", True))
        self.assertEqual(resolve_dxf_version(dxf_version="AC1009"), ("AC1009", False))
        # 向后兼容仅传 use_lwpolyline 的旧调用
        self.assertEqual(resolve_dxf_version(use_lwpolyline=False), ("AC1009", False))
        self.assertEqual(resolve_dxf_version(use_lwpolyline=True), ("AC1032", True))
        with self.assertRaises(ValueError):
            resolve_dxf_version(dxf_version="INVALID_VER")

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

    def test_default_ac1032_utf8_structure_and_audit(self):
        """默认输出应为 AutoCAD 2018 (AC1032) UTF-8，完整结构且 ezdxf audit 0/0。"""
        with tempfile.TemporaryDirectory() as td:
            out = os.path.join(td, "test_ac1032.dxf")
            ver = write_standard_dxf(out, *_sample_scene(include_all_dim_kinds=True))
            self.assertEqual(ver, "AC1032")

            # 必须可严格按 UTF-8 解码，无乱码
            raw_bytes = open(out, "rb").read()
            decoded_text = raw_bytes.decode("utf-8", errors="strict")
            self.assertIn("技术要求", decoded_text)
            self.assertIn("\\U+00A9", decoded_text)

            pairs = _parse_dxf_pairs(out, encoding="utf-8")
            self.assertIn((1, "AC1032"), pairs)
            self.assertIn((9, "$ACADMAINTVER"), pairs)
            self.assertIn((9, "$HANDSEED"), pairs)
            self.assertIn((9, "$TEXTSTYLE"), pairs)
            self.assertIn((9, "$DIMSTYLE"), pairs)
            self.assertIn((2, "CLASSES"), pairs)
            self.assertIn((2, "BLOCK_RECORD"), pairs)
            self.assertIn((2, "OBJECTS"), pairs)
            self.assertIn((0, "LWPOLYLINE"), pairs)
            self.assertIn((100, "AcDbPolyline"), pairs)
            self.assertIn((2, "块内文字层"), pairs)

            # 校验五类标注子类标记均正确写出
            self.assertIn((100, "AcDbRotatedDimension"), pairs)
            self.assertIn((100, "AcDbAlignedDimension"), pairs)
            self.assertIn((100, "AcDb3PointAngularDimension"), pairs)
            self.assertIn((100, "AcDbDiametricDimension"), pairs)
            self.assertIn((100, "AcDbRadialDimension"), pairs)

            # 校验 TEXT 规范：AcDbEntity -> AcDbText -> STANDARD / 0.78 -> AcDbText
            text_indices = [i for i, p in enumerate(pairs) if p == (0, "TEXT")]
            self.assertGreaterEqual(len(text_indices), 2)
            t0_slice = pairs[text_indices[0]:text_indices[0] + 22]
            acdb_text_positions = [k for k, p in enumerate(t0_slice) if p == (100, "AcDbText")]
            self.assertEqual(len(acdb_text_positions), 2, f"TEXT 应包含两个 AcDbText 子类标记: {t0_slice}")
            self.assertIn((7, "STANDARD"), t0_slice)
            self.assertIn((41, "0.78"), t0_slice)

            if ezdxf is not None:
                doc = ezdxf.readfile(out)
                auditor = doc.audit()
                self.assertEqual(doc.dxfversion, "AC1032")
                self.assertEqual(len(auditor.errors), 0, f"AC1032 audit errors: {auditor.errors}")
                self.assertEqual(len(auditor.fixes), 0, f"AC1032 audit fixes: {auditor.fixes}")

                # 字体样式与宽比校验（默认 TrueType 中文字体，TEXT_FONT 可回退 SHX）
                std_style = doc.styles.get("STANDARD")
                self.assertEqual(std_style.dxf.font, DEFAULT_TEXT_FONT)
                self.assertEqual(std_style.dxf.bigfont, DEFAULT_TEXT_BIGFONT)
                self.assertAlmostEqual(std_style.dxf.width, 0.78, places=2)

                # 中文 TEXT 与 \U+XXXX 兼容校验
                texts = list(doc.modelspace().query("TEXT"))
                self.assertEqual(len(texts), 2)
                self.assertIn("技术要求", texts[0].dxf.text)
                self.assertIn("Φ50±0.2 45°", texts[0].dxf.text)
                self.assertNotIn("%%", texts[0].dxf.text)
                self.assertEqual(texts[0].dxf.style, "STANDARD")
                self.assertAlmostEqual(texts[0].dxf.width, 0.78, places=2)
                self.assertIn("沉孔", texts[1].dxf.text)
                self.assertIn("\\U+00A9", texts[1].dxf.text)

                # 匿名标注块 *D{k} 与 5 类 DIMENSION 类型校验
                dims = list(doc.modelspace().query("DIMENSION"))
                self.assertEqual(len(dims), 5)
                expected_dimtypes = [32, 33, 37, 35, 36]
                for idx, (dim, exp_dt) in enumerate(zip(dims, expected_dimtypes), start=1):
                    self.assertEqual(dim.dxf.geometry, f"*D{idx}")
                    self.assertEqual(dim.dxf.dimtype, exp_dt)
                    self.assertEqual(dim.dxf.dimstyle, "STANDARD")
                    blk = doc.blocks.get(f"*D{idx}")
                    self.assertIsNotNone(blk)
                    self.assertTrue(blk.block.dxf.flags & 1)
                    self.assertGreaterEqual(len(list(blk)), 2)

                # 所有实体引用图层必须已在 LAYER 表定义
                defined_layers = {l.dxf.name for l in doc.layers}
                for blk in doc.blocks:
                    for e in blk:
                        self.assertIn(e.dxf.get("layer", "0"), defined_layers)
                for e in doc.modelspace():
                    self.assertIn(e.dxf.get("layer", "0"), defined_layers)

    def test_r12_dxf_structure_and_audit(self):
        with tempfile.TemporaryDirectory() as td:
            out = os.path.join(td, "test_r12.dxf")
            ver = write_standard_dxf(out, *_sample_scene(), dxf_version="AC1009")
            self.assertEqual(ver, "AC1009")
            pairs = _parse_dxf_pairs(out, encoding="gbk")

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
            ver = write_standard_dxf(out, *_sample_scene(include_all_dim_kinds=True), dxf_version="AC1015")
            self.assertEqual(ver, "AC1015")
            pairs = _parse_dxf_pairs(out, encoding="gbk")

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
                self.assertEqual(len(dims), 5)
                self.assertEqual(dims[0].dxf.geometry, "*D1")
                self.assertEqual(dims[0].dxf.dimstyle, "STANDARD")

    def test_format_cad_text_preserves_double_digit_dimensions(self):
        """回归测试：88/66/55/11/2200/mm 等真实工程尺寸与单位不得被重影去重误删为单字符。"""
        for exact in ("88", "66", "55", "11", "2200", "1100", "mm", "AA"):
            self.assertEqual(format_cad_text(exact), exact)
        # 真实多字中文重影与长英文重影仍应正常去重
        self.assertEqual(format_cad_text("制制图图"), "制图")
        self.assertEqual(format_cad_text("DDAATTEE"), "DATE")


    def test_hatch_and_style_dxf_validity_ac1032_and_ac1015(self):
        """严格校验 AcDbHatch 组码顺序/环闭合与方向、扩展 LTYPE 表、$LTSCALE 及实体 6/48/370 属性。"""
        all_layers = ["0", "轮廓", "标注", "填充"]
        lines_out = [
            with_style(("轮廓", 1, (0.0, 0.0), (100.0, 0.0)), ltype="DASHED", ltscale=1.5, lineweight=35),
            with_style(("轮廓", 3, (0.0, 20.0), (100.0, 20.0)), ltype="CENTER", ltscale=2.0, lineweight=18),
            with_style(("轮廓", 5, (0.0, 40.0), (100.0, 40.0)), ltype="HIDDEN", ltscale=1.0, lineweight=25),
            with_style(("轮廓", 4, (0.0, 60.0), (100.0, 60.0)), ltype="DASHDOT", ltscale=1.25, lineweight=50),
            with_style(("轮廓", 6, (0.0, 80.0), (100.0, 80.0)), ltype="PHANTOM", ltscale=0.8, lineweight=70),
        ]
        circles_out = [
            with_style(("轮廓", 7, 50.0, 50.0, 12.0), ltype="DASHED", ltscale=1.2, lineweight=30),
        ]
        arcs_out = [
            with_style(("轮廓", 2, 50.0, 50.0, 20.0, 0.0, 90.0), ltype="CENTER", ltscale=1.0, lineweight=18),
        ]
        polylines_out = [
            with_style(("轮廓", 7, [(0.0, 0.0), (30.0, 0.0), (30.0, 15.0), (0.0, 15.0)], True), ltype="HIDDEN", ltscale=1.1, lineweight=25),
        ]
        # 故意传入顺时针外环与逆时针内孔，验证写入器自动归一化为外环 CCW (92=3) + 内孔 CW (92=18)
        hatches_out = [
            {
                "layer": "填充",
                "aci": 8,
                "loops": [
                    [(0.0, 0.0), (0.0, 40.0), (40.0, 40.0), (40.0, 0.0)],
                    [(10.0, 10.0), (30.0, 10.0), (30.0, 30.0), (10.0, 30.0)],
                ],
                "lineweight": 25,
            },
            {
                "layer": "轮廓",
                "aci": 7,
                "loops": [
                    [(60.0, 0.0), (80.0, 0.0), (90.0, 10.0), (80.0, 20.0), (60.0, 20.0), (50.0, 10.0)],
                ],
            },
        ]

        for dxf_ver, enc in (("AC1032", "utf-8"), ("AC1015", "gbk")):
            with tempfile.TemporaryDirectory() as td:
                out = os.path.join(td, f"hatch_style_{dxf_ver}.dxf")
                ver = write_standard_dxf(
                    out, all_layers, lines_out, circles_out, arcs_out, polylines_out,
                    [], [], [], [],
                    dxf_version=dxf_ver, hatches_out=hatches_out, ltscale=2.5,
                )
                self.assertEqual(ver, dxf_ver)
                pairs = _parse_dxf_pairs(out, encoding=enc)

                # HEADER $LTSCALE 与扩展 LTYPE 表
                ltscale_idx = pairs.index((9, "$LTSCALE"))
                self.assertAlmostEqual(float(pairs[ltscale_idx + 1][1]), 2.5, places=3)
                for lt_name in ("CONTINUOUS", "CENTER", "DASHED", "HIDDEN", "DASHDOT", "PHANTOM"):
                    self.assertIn((2, lt_name), pairs, f"{dxf_ver} 缺少 LTYPE 定义: {lt_name}")

                # 实体组码 6 / 48 / 370
                self.assertIn((6, "DASHED"), pairs)
                self.assertIn((6, "PHANTOM"), pairs)
                self.assertIn((370, "35"), pairs)
                self.assertIn((370, "70"), pairs)
                self.assertTrue(any(code == 48 and abs(float(val) - 1.5) < 1e-3 for code, val in pairs))

                # 严格校验 HATCH 组码顺序与闭合环字段
                hatch_starts = [i for i, p in enumerate(pairs) if p == (0, "HATCH")]
                self.assertEqual(len(hatch_starts), 2)
                for h_idx, h_start in enumerate(hatch_starts):
                    # 截取到下一个 0 组码
                    h_end = h_start + 1
                    while h_end < len(pairs) and pairs[h_end][0] != 0:
                        h_end += 1
                    chunk = pairs[h_start:h_end]
                    codes = [c for c, _ in chunk]
                    # 必须按顺序出现：0 -> 5 -> 330 -> 100(AcDbEntity) -> 100(AcDbHatch) -> 2(SOLID) -> 70(1) -> 71(0) -> 91 -> 92 -> 72 -> 73 -> 93 -> 97 -> 75 -> 76 -> 98
                    pos_ent = chunk.index((100, "AcDbEntity"))
                    pos_hatch = chunk.index((100, "AcDbHatch"))
                    pos_solid = chunk.index((2, "SOLID"))
                    pos_70 = chunk.index((70, "1"))
                    pos_71 = chunk.index((71, "0"))
                    pos_91 = codes.index(91)
                    pos_75 = codes.index(75)
                    pos_76 = codes.index(76)
                    pos_98 = codes.index(98)
                    self.assertLess(pos_ent, pos_hatch)
                    self.assertLess(pos_hatch, pos_solid)
                    self.assertLess(pos_solid, pos_70)
                    self.assertLess(pos_70, pos_71)
                    self.assertLess(pos_71, pos_91)
                    self.assertLess(pos_91, pos_75)
                    self.assertLess(pos_75, pos_76)
                    self.assertLess(pos_76, pos_98)
                    n_loops = int(chunk[pos_91][1])
                    expected_loops = 2 if h_idx == 0 else 1
                    self.assertEqual(n_loops, expected_loops)
                    loop_flags = [int(v) for c, v in chunk if c == 92]
                    if h_idx == 0:
                        self.assertEqual(loop_flags, [3, 18])
                    else:
                        self.assertEqual(loop_flags, [3])
                    closed_flags = [int(v) for c, v in chunk if c == 73]
                    self.assertEqual(closed_flags, [1] * expected_loops)

                if ezdxf is not None:
                    doc = ezdxf.readfile(out)
                    auditor = doc.audit()
                    self.assertEqual(len(auditor.errors), 0, f"{dxf_ver} HATCH audit errors: {auditor.errors}")
                    self.assertEqual(len(auditor.fixes), 0, f"{dxf_ver} HATCH audit fixes: {auditor.fixes}")
                    self.assertAlmostEqual(doc.header["$LTSCALE"], 2.5, places=3)
                    hatches = list(doc.modelspace().query("HATCH"))
                    self.assertEqual(len(hatches), 2)
                    self.assertEqual(hatches[0].dxf.pattern_name, "SOLID")
                    self.assertEqual(hatches[0].dxf.solid_fill, 1)
                    self.assertEqual(len(hatches[0].paths), 2)
                    self.assertEqual(hatches[0].paths[0].path_type_flags, 3)
                    self.assertEqual(hatches[0].paths[1].path_type_flags, 18)
                    self.assertEqual(len(hatches[1].paths), 1)
                    self.assertEqual(len(hatches[1].paths[0].vertices), 6)
                    msp_lines = list(doc.modelspace().query("LINE"))
                    self.assertEqual(msp_lines[0].dxf.linetype, "DASHED")
                    self.assertAlmostEqual(msp_lines[0].dxf.ltscale, 1.5, places=3)
                    self.assertEqual(msp_lines[0].dxf.lineweight, 35)

    def test_hatch_and_style_r12_fallback_audit(self):
        """R12 (AC1009) 不支持 HATCH 与组码 370，应干净降级为闭合 POLYLINE 且 audit 0/0。"""
        all_layers = ["0", "轮廓", "填充"]
        lines_out = [
            with_style(("轮廓", 1, (0.0, 0.0), (100.0, 0.0)), ltype="DASHED", ltscale=1.5, lineweight=35),
        ]
        hatches_out = [
            {
                "layer": "填充",
                "aci": 8,
                "loops": [[(0.0, 0.0), (40.0, 0.0), (40.0, 40.0), (0.0, 40.0), (20.0, 50.0)]],
            }
        ]
        with tempfile.TemporaryDirectory() as td:
            out = os.path.join(td, "hatch_r12.dxf")
            ver = write_standard_dxf(
                out, all_layers, lines_out, [], [], [], [], [], [], [],
                dxf_version="AC1009", hatches_out=hatches_out, ltscale=2.0,
            )
            self.assertEqual(ver, "AC1009")
            pairs = _parse_dxf_pairs(out, encoding="gbk")
            self.assertNotIn((0, "HATCH"), pairs)
            self.assertFalse(any(c == 370 for c, _ in pairs))
            self.assertIn((0, "POLYLINE"), pairs)
            self.assertIn((6, "DASHED"), pairs)
            if ezdxf is not None:
                doc = ezdxf.readfile(out)
                auditor = doc.audit()
                self.assertEqual(len(auditor.errors), 0, f"R12 fallback audit errors: {auditor.errors}")
                self.assertEqual(len(auditor.fixes), 0, f"R12 fallback audit fixes: {auditor.fixes}")

if __name__ == "__main__":
    unittest.main()
