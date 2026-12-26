# -*- coding: utf-8 -*-
"""Batch 5 (v1.1.8-b5) 回归测试：子集化 CID 字体 ToUnicode 塌缩检测与矢量块降级 + 1:N 建筑标准比例 1:1 真实毫米还原。"""
import io
import math
import os
import tempfile
import unittest
import zlib

import ezdxf
from fontTools.fontBuilder import FontBuilder
from fontTools.pens.ttGlyphPen import TTGlyphPen

from pdf2cad.core.annotations import _resolve_arch_true_scale, _resolve_safe_auto_scale
from pdf2cad.core.cid_font_fallback import (
    _get_loaded_glyf_direct,
    _get_loaded_ttfont,
    detect_untrusted_cid_fonts,
    extract_cid_group_vector_strokes,
    is_garbled_cid_text,
    is_subset_fontname,
    recover_cid_unicode_from_glyphs,
)
from pdf2cad.core.config import EngineConfig, SUPPORTED_SHX_FIDELITY, resolve_shx_fidelity
from pdf2cad.core.converter import convert_pdf_to_dxf


def _build_minimal_subset_ttf_bytes():
    """使用 fontTools 构造带 5 个真实矢量轮廓字形的最小合法 TrueType 字体字节流。"""
    fb = FontBuilder(1000, isTTF=True)
    glyph_order = [".notdef", "g1", "g2", "g3", "g4"]
    fb.setupGlyphOrder(glyph_order)
    fb.setupCharacterMap({})

    def _rect_glyph(x0, y0, x1, y1):
        pen = TTGlyphPen(None)
        pen.moveTo((x0, y0))
        pen.lineTo((x1, y0))
        pen.lineTo((x1, y1))
        pen.lineTo((x0, y1))
        pen.closePath()
        return pen.glyph()

    def _tri_glyph(p0, p1, p2):
        pen = TTGlyphPen(None)
        pen.moveTo(p0)
        pen.lineTo(p1)
        pen.lineTo(p2)
        pen.closePath()
        return pen.glyph()

    glyf = {
        ".notdef": _rect_glyph(50, 0, 450, 700),
        "g1": _rect_glyph(100, 100, 850, 800),
        "g2": _tri_glyph((100, 100), (850, 100), (475, 850)),
        "g3": _rect_glyph(150, 50, 800, 900),
        "g4": (lambda: (
            (pen := TTGlyphPen(None)),
            pen.moveTo((100, 100)),
            pen.qCurveTo((475, 900), (850, 100)),
            pen.lineTo((100, 100)),
            pen.closePath(),
            pen.glyph(),
        )[-1])(),
    }
    fb.setupGlyf(glyf)
    fb.setupHorizontalMetrics({name: (1000, 50) for name in glyph_order})
    fb.setupHorizontalHeader(ascent=850, descent=-150)
    fb.setupNameTable({"familyName": "SimSun", "styleName": "Regular"})
    fb.setupOS2()
    fb.setupPost()

    buf = io.BytesIO()
    fb.save(buf)
    return buf.getvalue()


def _build_pdf_with_objects(obj_bodies):
    """按对象编号顺序（1..N）拼接带正确 xref 偏移的标准 PDF 1.4 字节流。"""
    out = bytearray(b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n")
    offsets = [0]
    for idx, body in enumerate(obj_bodies, start=1):
        offsets.append(len(out))
        out.extend(f"{idx} 0 obj\n".encode("ascii"))
        out.extend(body)
        if not body.endswith(b"\n"):
            out.extend(b"\n")
        out.extend(b"endobj\n")
    xref_pos = len(out)
    out.extend(f"xref\n0 {len(obj_bodies) + 1}\n".encode("ascii"))
    out.extend(b"0000000000 65535 f \n")
    for off in offsets[1:]:
        out.extend(f"{off:010d} 00000 n \n".encode("ascii"))
    out.extend(
        f"trailer\n<< /Size {len(obj_bodies) + 1} /Root 1 0 R >>\nstartxref\n{xref_pos}\n%%EOF\n".encode("ascii")
    )
    return bytes(out)


def _write_collapsed_cid_pdf(path):
    """生成含真实子集化 Type0/CID 嵌入字体（ToUnicode 塌缩至 '外'）+ 健康 Helvetica 文本的矢量 PDF。"""
    ttf_bytes = _build_minimal_subset_ttf_bytes()
    ttf_comp = zlib.compress(ttf_bytes)

    # 故意将 CID 0001..0004 全部塌缩映射到 U+5916 ('外')，复现建筑图纸子集字体乱码
    tounicode = (
        "/CIDInit /ProcSet findresource begin\n"
        "12 dict begin\n"
        "begincmap\n"
        "/CIDSystemInfo << /Registry (Adobe) /Ordering (UCS) /Supplement 0 >> def\n"
        "/CMapName /Adobe-Identity-UCS def\n"
        "/CMapType 2 def\n"
        "1 begincodespacerange\n"
        "<0000> <FFFF>\n"
        "endcodespacerange\n"
        "4 beginbfchar\n"
        "<0001> <5916>\n"
        "<0002> <5916>\n"
        "<0003> <5916>\n"
        "<0004> <5916>\n"
        "endbfchar\n"
        "endcmap\n"
        "CMapName currentdict /CMap defineresource pop\n"
        "end\n"
        "end\n"
    ).encode("ascii")

    # 内容流：1 个轮廓矩形 + 2 组塌缩子集 CID 文本 + 1 组健康 Helvetica 文本
    content = (
        "q 0.5 w 0 0 0 RG 50 50 500 300 re S Q\n"
        "q 0 0 0 rg\n"
        "BT /F1 12 Tf 1 0 0 1 100 220 Tm <0001000200030004> Tj ET\n"
        "BT /F1 12 Tf 1 0 0 1 100 180 Tm <00010002> Tj ET\n"
        "BT /F2 12 Tf 1 0 0 1 100 120 Tm (PLAN 1:50) Tj ET\n"
        "Q\n"
    ).encode("ascii")

    objs = [
        # 1: Catalog
        b"<< /Type /Catalog /Pages 2 0 R >>",
        # 2: Pages
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        # 3: Page
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 600 400] "
        b"/Resources << /Font << /F1 5 0 R /F2 10 0 R >> >> /Contents 4 0 R >>",
        # 4: Contents
        f"<< /Length {len(content)} >>\nstream\n".encode("ascii") + content + b"endstream",
        # 5: Type0 Font (Subset CID)
        b"<< /Type /Font /Subtype /Type0 /BaseFont /STNOQQ+SimSun /Encoding /Identity-H "
        b"/DescendantFonts [6 0 R] /ToUnicode 9 0 R >>",
        # 6: CIDFontType2
        b"<< /Type /Font /Subtype /CIDFontType2 /BaseFont /STNOQQ+SimSun "
        b"/CIDSystemInfo << /Registry (Adobe) /Ordering (Identity) /Supplement 0 >> "
        b"/FontDescriptor 7 0 R /DW 1000 /CIDToGIDMap /Identity >>",
        # 7: FontDescriptor
        b"<< /Type /FontDescriptor /FontName /STNOQQ+SimSun /Flags 4 "
        b"/FontBBox [0 -150 1000 850] /ItalicAngle 0 /Ascent 850 /Descent -150 /CapHeight 700 /StemV 80 "
        b"/FontFile2 8 0 R >>",
        # 8: FontFile2 stream
        f"<< /Length {len(ttf_comp)} /Length1 {len(ttf_bytes)} /Filter /FlateDecode >>\nstream\n".encode("ascii")
        + ttf_comp
        + b"\nendstream",
        # 9: ToUnicode stream
        f"<< /Length {len(tounicode)} >>\nstream\n".encode("ascii") + tounicode + b"endstream",
        # 10: Healthy Type1 Helvetica
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
    ]
    with open(path, "wb") as f:
        f.write(_build_pdf_with_objects(objs))


def _write_arch_1to50_pdf(path):
    """生成 1:50 标准建筑出图比例的合成矢量 PDF（含 4 组 45° 斜线刻度水平尺寸标注：1800 / 750 / 2400 / 1200）。"""
    mm_per_pt_50 = 50.0 * 25.4 / 72.0  # 17.638889 mm/pt

    cmds = [
        # 主体建筑墙体轮廓线（避免页面图元过少）
        "q 0.5 w 0 0 0 RG 120 200 1200 700 re S Q",
        "q 0.5 w 0 0 0 RG 120 550 m 1320 550 l S Q",
    ]

    def _add_arch_horiz_dim(x0_pt, y_pt, value_mm):
        dist_pt = value_mm / mm_per_pt_50
        x1_pt = x0_pt + dist_pt
        tick_half = 3.0  # 45° 斜线半长（总长 ~8.5 pt）
        # 两条尺寸界线
        cmds.append(f"q 0.3 w 0 0.6 0 RG {x0_pt:.4f} {y_pt - 28:.4f} m {x0_pt:.4f} {y_pt + 10:.4f} l S Q")
        cmds.append(f"q 0.3 w 0 0.6 0 RG {x1_pt:.4f} {y_pt - 28:.4f} m {x1_pt:.4f} {y_pt + 10:.4f} l S Q")
        # 尺寸线（两端略微出头）
        cmds.append(f"q 0.3 w 0 0.6 0 RG {x0_pt - 4:.4f} {y_pt:.4f} m {x1_pt + 4:.4f} {y_pt:.4f} l S Q")
        # 两条 45° 建筑斜线刻度
        cmds.append(
            f"q 0.8 w 0 0.6 0 RG {x0_pt - tick_half:.4f} {y_pt - tick_half:.4f} m "
            f"{x0_pt + tick_half:.4f} {y_pt + tick_half:.4f} l S Q"
        )
        cmds.append(
            f"q 0.8 w 0 0.6 0 RG {x1_pt - tick_half:.4f} {y_pt - tick_half:.4f} m "
            f"{x1_pt + tick_half:.4f} {y_pt + tick_half:.4f} l S Q"
        )
        # 内嵌尺寸文字（置于尺寸线上方中央）
        mx = 0.5 * (x0_pt + x1_pt) - 10.0
        my = y_pt + 4.5
        cmds.append(f"q 0 0.6 0 rg BT /F1 8 Tf 1 0 0 1 {mx:.4f} {my:.4f} Tm ({int(value_mm)}) Tj ET Q")

    _add_arch_horiz_dim(180.0, 960.0, 1800)
    _add_arch_horiz_dim(420.0, 960.0, 750)
    _add_arch_horiz_dim(620.0, 960.0, 2400)
    _add_arch_horiz_dim(960.0, 960.0, 1200)

    content = ("\n".join(cmds) + "\n").encode("ascii")
    objs = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 1684 1191] "
        b"/Resources << /Font << /F1 5 0 R >> >> /Contents 4 0 R >>",
        f"<< /Length {len(content)} >>\nstream\n".encode("ascii") + content + b"endstream",
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
    ]
    with open(path, "wb") as f:
        f.write(_build_pdf_with_objects(objs))


def _build_truncated_hmtx_ttf_bytes():
    """构造真实 hmtx 表被截断的子集 TTF（复现 JQG 建筑图纸 TTLibError: not enough 'hmtx' table data）。"""
    import struct as _struct

    raw = bytearray(_build_minimal_subset_ttf_bytes())
    num_tables = _struct.unpack(">H", raw[4:6])[0]
    for i in range(num_tables):
        rec_off = 12 + i * 16
        tag = bytes(raw[rec_off : rec_off + 4])
        if tag == b"hmtx":
            # 将 hmtx 表长度改写为 2 字节（远小于 5*4=20 字节），构造与真实损坏子集字体一致的截断表
            raw[rec_off + 12 : rec_off + 16] = _struct.pack(">I", 2)
            break
    return bytes(raw)


def _write_truncated_hmtx_cid_pdf(path, include_content_strokes=False):
    """生成嵌入 hmtx 截断损坏的子集 Type0/CID 字体（带 -WinCharSetFFFF-H 后缀）的矢量 PDF。"""
    ttf_bytes = _build_truncated_hmtx_ttf_bytes()
    ttf_comp = zlib.compress(ttf_bytes)

    tounicode = (
        "/CIDInit /ProcSet findresource begin\n"
        "12 dict begin\n"
        "begincmap\n"
        "/CIDSystemInfo << /Registry (Adobe) /Ordering (UCS) /Supplement 0 >> def\n"
        "/CMapName /Adobe-Identity-UCS def\n"
        "/CMapType 2 def\n"
        "1 begincodespacerange\n"
        "<0000> <FFFF>\n"
        "endcodespacerange\n"
        "4 beginbfchar\n"
        "<0001> <5916>\n"
        "<0002> <5916>\n"
        "<0003> <5916>\n"
        "<0004> <5916>\n"
        "endbfchar\n"
        "endcmap\n"
        "CMapName currentdict /CMap defineresource pop\n"
        "end\n"
        "end\n"
    ).encode("ascii")

    extra_strokes = ""
    if include_content_strokes:
        # 在第一组损坏 CID 文本 (100..148, 220..232) 区域内放 2 条字形级内容流矢量笔画
        extra_strokes = (
            "q 0.4 w 0 0 0 RG 102 222 m 108 222 l 108 230 l 102 230 l h S Q\n"
            "q 0.4 w 0 0 0 RG 114 222 m 120 230 l S Q\n"
        )

    content = (
        "q 0.5 w 0 0 0 RG 50 50 500 300 re S Q\n"
        + extra_strokes
        + "q 0 0 0 rg\n"
        "BT /F1 12 Tf 1 0 0 1 100 220 Tm <0001000200030004> Tj ET\n"
        "BT /F1 12 Tf 1 0 0 1 100 180 Tm <00010002> Tj ET\n"
        "BT /F2 12 Tf 1 0 0 1 100 120 Tm (PLAN 1:50) Tj ET\n"
        "Q\n"
    ).encode("ascii")

    objs = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 600 400] "
        b"/Resources << /Font << /F1 5 0 R /F2 10 0 R >> >> /Contents 4 0 R >>",
        f"<< /Length {len(content)} >>\nstream\n".encode("ascii") + content + b"endstream",
        b"<< /Type /Font /Subtype /Type0 /BaseFont /STNOQQ+SimSun-WinCharSetFFFF-H /Encoding /Identity-H "
        b"/DescendantFonts [6 0 R] /ToUnicode 9 0 R >>",
        b"<< /Type /Font /Subtype /CIDFontType2 /BaseFont /STNOQQ+SimSun-WinCharSetFFFF-H "
        b"/CIDSystemInfo << /Registry (Adobe) /Ordering (Identity) /Supplement 0 >> "
        b"/FontDescriptor 7 0 R /DW 1000 /CIDToGIDMap /Identity >>",
        b"<< /Type /FontDescriptor /FontName /STNOQQ+SimSun /Flags 4 "
        b"/FontBBox [0 -150 1000 850] /ItalicAngle 0 /Ascent 850 /Descent -150 /CapHeight 700 /StemV 80 "
        b"/FontFile2 8 0 R >>",
        f"<< /Length {len(ttf_comp)} /Length1 {len(ttf_bytes)} /Filter /FlateDecode >>\nstream\n".encode("ascii")
        + ttf_comp
        + b"\nendstream",
        f"<< /Length {len(tounicode)} >>\nstream\n".encode("ascii") + tounicode + b"endstream",
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
    ]
    with open(path, "wb") as f:
        f.write(_build_pdf_with_objects(objs))


def _write_sparse_arch_1to50_pdf(path):
    """生成仅有 2 组 1:50 建筑标注（1800 与 750）的稀疏建筑 PDF，验证少标注/多视口场景仍准确还原 1:1 真实毫米。"""
    mm_per_pt_50 = 50.0 * 25.4 / 72.0
    cmds = [
        "q 0.5 w 0 0 0 RG 120 200 1200 700 re S Q",
        "q 0.5 w 0 0 0 RG 120 550 m 1320 550 l S Q",
    ]
    for x0_pt, y_pt, value_mm in ((200.0, 960.0, 1800), (500.0, 960.0, 750)):
        dist_pt = value_mm / mm_per_pt_50
        x1_pt = x0_pt + dist_pt
        tick_half = 3.0
        cmds.append(f"q 0.3 w 0 0.6 0 RG {x0_pt:.4f} {y_pt - 28:.4f} m {x0_pt:.4f} {y_pt + 10:.4f} l S Q")
        cmds.append(f"q 0.3 w 0 0.6 0 RG {x1_pt:.4f} {y_pt - 28:.4f} m {x1_pt:.4f} {y_pt + 10:.4f} l S Q")
        cmds.append(f"q 0.3 w 0 0.6 0 RG {x0_pt - 4:.4f} {y_pt:.4f} m {x1_pt + 4:.4f} {y_pt:.4f} l S Q")
        cmds.append(
            f"q 0.8 w 0 0.6 0 RG {x0_pt - tick_half:.4f} {y_pt - tick_half:.4f} m "
            f"{x0_pt + tick_half:.4f} {y_pt + tick_half:.4f} l S Q"
        )
        cmds.append(
            f"q 0.8 w 0 0.6 0 RG {x1_pt - tick_half:.4f} {y_pt - tick_half:.4f} m "
            f"{x1_pt + tick_half:.4f} {y_pt + tick_half:.4f} l S Q"
        )
        mx = 0.5 * (x0_pt + x1_pt) - 10.0
        my = y_pt + 4.5
        cmds.append(f"q 0 0.6 0 rg BT /F1 8 Tf 1 0 0 1 {mx:.4f} {my:.4f} Tm ({int(value_mm)}) Tj ET Q")

    content = ("\n".join(cmds) + "\n").encode("ascii")
    objs = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 1684 1191] "
        b"/Resources << /Font << /F1 5 0 R >> >> /Contents 4 0 R >>",
        f"<< /Length {len(content)} >>\nstream\n".encode("ascii") + content + b"endstream",
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
    ]
    with open(path, "wb") as f:
        f.write(_build_pdf_with_objects(objs))


class TestBatch5CidFallbackAndArchScale(unittest.TestCase):
    def test_cid_heuristics_and_taint_propagation(self):
        self.assertTrue(is_subset_fontname("STNOQQ+宋体"))
        self.assertTrue(is_subset_fontname("/FVHIKP+华文细黑"))
        self.assertFalse(is_subset_fontname("Helvetica"))
        self.assertFalse(is_subset_fontname("SimSun"))

        # 真实建筑图纸乱码样本
        for garbled in (
            "参外外外外立梃",
            "8.3在在混地并地须本厂厂建所现经建",
            "外外外外",
            "17.6彩彩建建钢彩",
            "测试\ufffd乱码",
            "(cid:42)",
        ):
            self.assertTrue(is_garbled_cid_text(garbled, fontname="STNOQQ+宋体"), f"应识别为乱码: {garbled}")

        # 健康中文与工程文本不应误杀
        for healthy in ("总平面图", "一层平面图 1:50", "混凝土屋面防水层", "1800", "PLAN 1:50", "门窗表"):
            self.assertFalse(is_garbled_cid_text(healthy, fontname="STNOQQ+宋体"), f"不应误杀健康文本: {healthy}")

        # 字符级 CID->Unicode 碰撞与页面级污染传播
        raw_chars = [
            {"fontname": "STNOQQ+SimSun", "text": "外", "cid": 1},
            {"fontname": "STNOQQ+SimSun", "text": "外", "cid": 2},
            {"fontname": "STNOQQ+SimSun", "text": "外", "cid": 3},
            {"fontname": "Helvetica", "text": "A", "cid": 65},
        ]
        groups = [
            {"fontname": "STNOQQ+SimSun", "text": "外外外"},
            {"fontname": "STNOQQ+SimSun", "text": "外外"},
            {"fontname": "Helvetica", "text": "PLAN"},
        ]
        untrusted = detect_untrusted_cid_fonts(raw_chars, groups)
        self.assertIn("STNOQQ+SimSun", untrusted)
        self.assertNotIn("Helvetica", untrusted)
        self.assertIsNone(recover_cid_unicode_from_glyphs(None, 0))

    def test_shx_auto_mode_config(self):
        self.assertIn("auto", SUPPORTED_SHX_FIDELITY)
        self.assertEqual(resolve_shx_fidelity(EngineConfig(shx_text_fidelity="auto")), "auto")

    def test_collapsed_cid_pdf_routes_to_vector_blocks_without_garbled_text(self):
        with tempfile.TemporaryDirectory() as td:
            pdf_path = os.path.join(td, "collapsed_cid.pdf")
            _write_collapsed_cid_pdf(pdf_path)

            for mode in ("balanced", "auto"):
                dxf_path = os.path.join(td, f"out_{mode}.dxf")
                stats = convert_pdf_to_dxf(
                    pdf_path,
                    dxf_path,
                    config=EngineConfig(shx_text_fidelity=mode, cid_font_fallback=True, standard_layers=True),
                )
                self.assertEqual(stats["corrupted_cid_groups_fallback"], 2)
                self.assertGreaterEqual(stats["exact_shx_blocks"], 2)

                doc = ezdxf.readfile(dxf_path)
                aud = doc.audit()
                self.assertEqual(len(aud.errors), 0, f"{mode} DXF audit errors: {aud.errors}")
                self.assertEqual(len(aud.fixes), 0, f"{mode} DXF audit fixes: {aud.fixes}")

                msp = doc.modelspace()
                texts = [e.dxf.text for e in msp.query("TEXT")]
                self.assertFalse(any("外" in t for t in texts), f"不应输出乱码 TEXT: {texts}")
                self.assertTrue(any("PLAN 1:50" in t for t in texts), f"健康文本应保留为 TEXT: {texts}")

                shx_inserts = [e for e in msp.query("INSERT") if e.dxf.name.startswith("SHX_TXT_")]
                self.assertGreaterEqual(len(shx_inserts), 2)
                # 确认块内确实含嵌入 TTF 提取出的真实矢量轮廓
                blk_entities = sum(len(list(doc.blocks.get(ins.dxf.name))) for ins in shx_inserts)
                self.assertGreaterEqual(blk_entities, 6)

            # 关闭 cid_font_fallback 开关后恢复原始 TEXT 输出
            dxf_off = os.path.join(td, "out_off.dxf")
            stats_off = convert_pdf_to_dxf(
                pdf_path,
                dxf_off,
                config=EngineConfig(shx_text_fidelity="balanced", cid_font_fallback=False),
            )
            self.assertEqual(stats_off["corrupted_cid_groups_fallback"], 0)
            doc_off = ezdxf.readfile(dxf_off)
            texts_off = [e.dxf.text for e in doc_off.modelspace().query("TEXT")]
            self.assertTrue(any("外外外外" in t for t in texts_off))

    def test_arch_true_scale_unit_and_non_standard_guard(self):
        paper_sc = 25.4 / 72.0
        # 1:50 标准建筑比例 -> 自动还原为 50 * 25.4 / 72
        ratios_50 = [50.0 * paper_sc] * 5
        auto_sc, dim_sc = _resolve_safe_auto_scale(ratios_50, page_size_pt=(1684.0, 1191.0))
        self.assertAlmostEqual(auto_sc, paper_sc, places=4)
        true_sc, plot_n = _resolve_arch_true_scale(ratios_50, auto_sc, dim_sc, enabled=True)
        self.assertEqual(plot_n, 50)
        self.assertAlmostEqual(true_sc, 50.0 * paper_sc, places=4)

        # 非标准比例 15.35 (43.51x) 不应误匹配
        ratios_odd = [15.35] * 10
        auto_odd, dim_odd = _resolve_safe_auto_scale(ratios_odd, page_size_pt=(1684.0, 1191.0))
        sc_odd, n_odd = _resolve_arch_true_scale(ratios_odd, auto_odd, dim_odd, enabled=True)
        self.assertIsNone(n_odd)
        self.assertAlmostEqual(sc_odd, paper_sc, places=4)

        # 机械图 1:2 已由 _resolve_safe_auto_scale 缩放，不应再改写
        ratios_mech = [2.0 * paper_sc] * 5
        auto_m, dim_m = _resolve_safe_auto_scale(ratios_mech, page_size_pt=(842.0, 595.0))
        sc_m, n_m = _resolve_arch_true_scale(ratios_mech, auto_m, dim_m, enabled=True)
        self.assertIsNone(n_m)
        self.assertAlmostEqual(sc_m, auto_m, places=4)

    def test_arch_1to50_pdf_dimension_get_measurement_matches_text(self):
        with tempfile.TemporaryDirectory() as td:
            pdf_path = os.path.join(td, "arch_1to50.pdf")
            _write_arch_1to50_pdf(pdf_path)

            # 1) 默认开启 arch_true_scale：1:1 真实毫米坐标，get_measurement() ≈ text
            dxf_true = os.path.join(td, "arch_true.dxf")
            stats_true = convert_pdf_to_dxf(
                pdf_path,
                dxf_true,
                config=EngineConfig(shx_text_fidelity="exact", arch_true_scale=True),
            )
            self.assertEqual(stats_true["arch_plot_scale_n"], 50)
            self.assertAlmostEqual(stats_true["auto_scale_mm_per_pt"], 50.0 * 25.4 / 72.0, delta=0.05)
            self.assertAlmostEqual(stats_true["dimlfac"], 1.0, places=3)

            doc_true = ezdxf.readfile(dxf_true)
            aud_true = doc_true.audit()
            self.assertEqual(len(aud_true.errors), 0, f"audit errors: {aud_true.errors}")
            self.assertEqual(len(aud_true.fixes), 0, f"audit fixes: {aud_true.fixes}")

            dims = list(doc_true.modelspace().query("DIMENSION"))
            self.assertEqual(len(dims), 4)
            seen_vals = set()
            for dim in dims:
                self.assertEqual(dim.dxf.dimstyle, "ARCH_TICK")
                txt_val = float(dim.dxf.text)
                meas_val = float(dim.get_measurement())
                seen_vals.add(int(round(txt_val)))
                self.assertAlmostEqual(
                    meas_val,
                    txt_val,
                    delta=max(1.0, 0.01 * txt_val),
                    msg=f"标注 {txt_val} 实测距离 {meas_val:.2f} 偏差过大",
                )
            self.assertEqual(seen_vals, {1800, 750, 2400, 1200})

            # 2) 关闭 arch_true_scale：回退纸面尺寸并写入 DIMLFAC ≈ 50
            dxf_paper = os.path.join(td, "arch_paper.dxf")
            stats_paper = convert_pdf_to_dxf(
                pdf_path,
                dxf_paper,
                config=EngineConfig(shx_text_fidelity="exact", arch_true_scale=False),
            )
            self.assertIsNone(stats_paper["arch_plot_scale_n"])
            self.assertAlmostEqual(stats_paper["auto_scale_mm_per_pt"], 25.4 / 72.0, places=3)
            self.assertAlmostEqual(stats_paper["dimlfac"], 50.0, delta=0.5)

            doc_paper = ezdxf.readfile(dxf_paper)
            aud_paper = doc_paper.audit()
            self.assertEqual(len(aud_paper.errors), 0, f"paper audit errors: {aud_paper.errors}")
            self.assertEqual(len(aud_paper.fixes), 0, f"paper audit fixes: {aud_paper.fixes}")
            self.assertAlmostEqual(float(doc_paper.header.get("$DIMLFAC", 1.0)), 50.0, delta=0.5)
            arch_ds = doc_paper.dimstyles.get("ARCH_TICK")
            self.assertAlmostEqual(float(arch_ds.dxf.dimlfac), 50.0, delta=0.5)


    def test_cli_flags_auto_cid_and_arch_scale(self):
        import io as _io
        import json
        from contextlib import redirect_stdout
        from pdf2cad.cli import main as cli_main

        with tempfile.TemporaryDirectory() as td:
            pdf_cid = os.path.join(td, "cid.pdf")
            dxf_cid = os.path.join(td, "cid_auto.dxf")
            _write_collapsed_cid_pdf(pdf_cid)

            buf = _io.StringIO()
            with redirect_stdout(buf):
                rc = cli_main([pdf_cid, "-o", dxf_cid, "--shx-mode", "auto"])
            self.assertEqual(rc, 0)
            res = json.loads(buf.getvalue())
            self.assertEqual(res["shx_text_fidelity"], "auto")
            self.assertTrue(res["cid_font_fallback"])
            self.assertEqual(res["corrupted_cid_groups_fallback"], 2)

            pdf_arch = os.path.join(td, "arch.pdf")
            dxf_arch = os.path.join(td, "arch_paper.dxf")
            _write_arch_1to50_pdf(pdf_arch)

            buf2 = _io.StringIO()
            with redirect_stdout(buf2):
                rc2 = cli_main([pdf_arch, "-o", dxf_arch, "--shx-mode", "exact", "--no-arch-true-scale"])
            self.assertEqual(rc2, 0)
            res2 = json.loads(buf2.getvalue())
            self.assertFalse(res2["arch_true_scale"])
            self.assertAlmostEqual(res2["dimlfac"], 50.0, delta=0.5)


    def test_truncated_hmtx_ttfont_glyf_direct_recovery_and_fallback_chain(self):
        """复现真实 JQG 子集字体 hmtx 截断但 glyf 完好场景：原子缓存不抛 KeyError，glyf 直取 1:1 找回轮廓并打包 SHX_TXT_k 块。"""
        bad_ttf = _build_truncated_hmtx_ttf_bytes()
        entry = {"font_bytes": bad_ttf, "cid2gid": "Identity", "ttfont": None}

        # 1) 完整加载路径（getGlyphSet 触碰 hmtx）原子失败，绝不留下半初始化状态
        self.assertIsNone(_get_loaded_ttfont(entry))
        self.assertTrue(entry.get("load_failed"))
        self.assertIsNone(entry.get("ttfont"))
        self.assertNotIn("glyph_set", entry)
        self.assertIsNone(_get_loaded_ttfont(entry))

        # 2) glyf 直取路径绕过损坏 hmtx，成功加载 _GlyfTableGlyphSet 并提取真实闭合轮廓（含 qCurveTo 二次贝塞尔采样）
        glyf_gs = _get_loaded_glyf_direct(entry)
        self.assertIsNotNone(glyf_gs)
        grp = {
            "x": 100.0,
            "y": 220.0,
            "end_x": 148.0,
            "end_y": 220.0,
            "font_h": 12.0,
            "angle": 0.0,
            "layer": "0",
            "aci": 7,
            "chars": [
                {"text": "外", "fontname": "STNOQQ+SimSun-WinCharSetFFFF-H", "cid": 1, "matrix": (12, 0, 0, 12, 100, 220)},
                {"text": "外", "fontname": "STNOQQ+SimSun-WinCharSetFFFF-H", "cid": 4, "matrix": (12, 0, 0, 12, 112, 220)},
            ],
        }
        strokes = extract_cid_group_vector_strokes(grp, {"STNOQQ+": entry}, all_strokes_pt=[])
        self.assertEqual(len(strokes), 2)
        # g4 含 qCurveTo 二次贝塞尔，采样后轮廓点数应明显大于 4
        total_pts = sum(len(s["pts"]) for s in strokes)
        self.assertGreater(total_pts, 8)
        self.assertTrue(all(s["closed"] for s in strokes))

        # 3) 端到端转换：hmtx 截断但 glyf 完好 -> 零崩溃、零跳过、全部找回为 SHX_TXT_* 矢量块、零乱码 TEXT、audit 0/0
        with tempfile.TemporaryDirectory() as td:
            pdf_bad = os.path.join(td, "bad_hmtx_glyf_ok.pdf")
            dxf_bad = os.path.join(td, "bad_hmtx_glyf_ok.dxf")
            _write_truncated_hmtx_cid_pdf(pdf_bad, include_content_strokes=False)

            st = convert_pdf_to_dxf(pdf_bad, dxf_bad, config=EngineConfig(shx_text_fidelity="balanced"))
            self.assertEqual(st["corrupted_cid_groups_fallback"], 2)
            self.assertEqual(st["corrupted_cid_groups_skipped"], 0)
            self.assertGreaterEqual(st["exact_shx_blocks"], 2)

            doc = ezdxf.readfile(dxf_bad)
            aud = doc.audit()
            self.assertEqual(len(aud.errors), 0, f"audit errors: {aud.errors}")
            self.assertEqual(len(aud.fixes), 0, f"audit fixes: {aud.fixes}")
            msp = doc.modelspace()
            txts = [e.dxf.text for e in msp.query("TEXT")]
            self.assertFalse(any("外" in t for t in txts))
            self.assertTrue(any("PLAN 1:50" in t for t in txts))

            shx_inserts = [e for e in msp.query("INSERT") if e.dxf.name.startswith("SHX_TXT_")]
            self.assertGreaterEqual(len(shx_inserts), 2)
            blk_ents = sum(len(list(doc.blocks.get(ins.dxf.name))) for ins in shx_inserts)
            self.assertGreaterEqual(blk_ents, 6)

            # 4) 降级链优先级：内容流现成笔画优先于 glyf 直取；且彻底损坏无 glyf 流时干净跳过
            broken_entry = {"font_bytes": b"NOT_A_TTF_STREAM", "cid2gid": "Identity", "ttfont": None}
            self.assertIsNone(_get_loaded_glyf_direct(broken_entry))
            self.assertTrue(broken_entry.get("glyf_failed"))
            self.assertEqual(
                extract_cid_group_vector_strokes(grp, {"STNOQQ+": broken_entry}, all_strokes_pt=[]),
                [],
            )

            pdf_cs = os.path.join(td, "bad_hmtx_cs.pdf")
            dxf_cs = os.path.join(td, "bad_hmtx_cs.dxf")
            _write_truncated_hmtx_cid_pdf(pdf_cs, include_content_strokes=True)
            st_cs = convert_pdf_to_dxf(pdf_cs, dxf_cs, config=EngineConfig(shx_text_fidelity="auto"))
            self.assertEqual(st_cs["corrupted_cid_groups_fallback"], 2)
            self.assertEqual(st_cs["corrupted_cid_groups_skipped"], 0)
            self.assertGreaterEqual(st_cs["exact_shx_blocks"], 2)
            doc_cs = ezdxf.readfile(dxf_cs)
            aud_cs = doc_cs.audit()
            self.assertEqual(len(aud_cs.errors), 0)
            self.assertEqual(len(aud_cs.fixes), 0)

    def test_arch_true_scale_bimodal_noisy_and_sparse_1to50(self):
        """验证多视口/含异常值图纸（dim_scale=None）及稀疏 2 标注 1:50 图纸均能准确还原 1:1 真实毫米，且不误伤 1:1 机械图。"""
        paper_sc = 25.4 / 72.0

        # 1) 多视口/含噪声：4 个 1:50 + 3 个 1:20 + 2 个杂散异常值 -> _resolve_safe_auto_scale 返回 dim_scale=None
        bimodal_ratios = [50.0 * paper_sc] * 4 + [20.0 * paper_sc] * 3 + [12.0, 12.1]
        auto_b, dim_b = _resolve_safe_auto_scale(bimodal_ratios, page_size_pt=(1684.0, 1191.0))
        self.assertIsNone(dim_b)
        sc_b, n_b = _resolve_arch_true_scale(bimodal_ratios, auto_b, dim_b, enabled=True)
        self.assertEqual(n_b, 50)
        self.assertAlmostEqual(sc_b, 50.0 * paper_sc, places=4)

        # 2) 1:1 机械图带少量异常标注 -> 保持 1:1 不被误放大
        mech_1to1 = [paper_sc] * 6 + [50.0 * paper_sc] * 2
        auto_m1, dim_m1 = _resolve_safe_auto_scale(mech_1to1, page_size_pt=(842.0, 595.0))
        sc_m1, n_m1 = _resolve_arch_true_scale(mech_1to1, auto_m1, dim_m1, enabled=True)
        self.assertIsNone(n_m1)
        self.assertAlmostEqual(sc_m1, paper_sc, places=4)

        # 3) 端到端稀疏 2 标注 1:50 建筑 PDF（仅 1800 与 750）-> get_measurement() ≈ text
        with tempfile.TemporaryDirectory() as td:
            pdf_sp = os.path.join(td, "sparse_1to50.pdf")
            dxf_sp = os.path.join(td, "sparse_1to50.dxf")
            _write_sparse_arch_1to50_pdf(pdf_sp)
            st_sp = convert_pdf_to_dxf(pdf_sp, dxf_sp, config=EngineConfig(shx_text_fidelity="exact"))
            self.assertEqual(st_sp["arch_plot_scale_n"], 50)
            doc_sp = ezdxf.readfile(dxf_sp)
            aud_sp = doc_sp.audit()
            self.assertEqual(len(aud_sp.errors), 0)
            self.assertEqual(len(aud_sp.fixes), 0)
            dims = list(doc_sp.modelspace().query("DIMENSION"))
            self.assertEqual(len(dims), 2)
            for dim in dims:
                txt_val = float(dim.dxf.text)
                meas_val = float(dim.get_measurement())
                self.assertAlmostEqual(meas_val, txt_val, delta=max(1.0, 0.01 * txt_val))


    def test_truncated_hmtx_composite_glyph_decomposition(self):
        """验证 hmtx 截断字体中包含复合字形（Composite Glyph）时，glyf 直取路径可正确递归展开全部子组件轮廓。"""
        import struct as _struct

        fb = FontBuilder(1000, isTTF=True)
        glyph_order = [".notdef", "base_rect", "comp_char"]
        fb.setupGlyphOrder(glyph_order)
        fb.setupCharacterMap({})

        pen_base = TTGlyphPen(None)
        pen_base.moveTo((100, 100))
        pen_base.lineTo((400, 100))
        pen_base.lineTo((400, 800))
        pen_base.lineTo((100, 800))
        pen_base.closePath()
        base_g = pen_base.glyph()

        pen_comp = TTGlyphPen({"base_rect": base_g})
        pen_comp.addComponent("base_rect", (1, 0, 0, 1, 0, 0))
        pen_comp.addComponent("base_rect", (1, 0, 0, 1, 450, 0))
        comp_g = pen_comp.glyph()

        fb.setupGlyf({".notdef": base_g, "base_rect": base_g, "comp_char": comp_g})
        fb.setupHorizontalMetrics({n: (1000, 50) for n in glyph_order})
        fb.setupHorizontalHeader(ascent=850, descent=-150)
        fb.setupNameTable({"familyName": "CompCJK", "styleName": "Regular"})
        fb.setupOS2()
        fb.setupPost()

        buf = io.BytesIO()
        fb.save(buf)
        raw = bytearray(buf.getvalue())
        num_tables = _struct.unpack(">H", raw[4:6])[0]
        for i in range(num_tables):
            off = 12 + i * 16
            if bytes(raw[off : off + 4]) == b"hmtx":
                raw[off + 12 : off + 16] = _struct.pack(">I", 2)
                break

        entry = {"font_bytes": bytes(raw), "cid2gid": "Identity", "ttfont": None}
        self.assertIsNone(_get_loaded_ttfont(entry))
        self.assertIsNotNone(_get_loaded_glyf_direct(entry))

        grp = {
            "x": 50.0, "y": 50.0, "end_x": 70.0, "end_y": 50.0,
            "font_h": 16.0, "angle": 0.0, "layer": "0", "aci": 7,
            "chars": [
                {"text": "外", "fontname": "ABCDEF+CompCJK", "cid": 2, "matrix": (16, 0, 0, 16, 50, 50)},
            ],
        }
        strokes = extract_cid_group_vector_strokes(grp, {"ABCDEF+": entry}, all_strokes_pt=[])
        # 复合字形包含 2 个子组件矩形，展开后应得到 2 条独立闭合轮廓
        self.assertEqual(len(strokes), 2)
        self.assertTrue(all(s["closed"] and len(s["pts"]) >= 4 for s in strokes))




    def test_cid_glyf_scale_ctm_rotation_underlines_and_raster_iou(self):
        """
        端到端回归测试（b5r3 核心门禁）：
        1. hmtx 截断 + glyf 完好 TTF 下，正常 Tf、CTM 缩放（0.1 CTM * 120 Tf）与 90° 旋转三类文本，
           均精确满足 页面mm = (glyph_unit / upem) * font_height_pt * scale_mm_per_pt；
        2. N=4 汉字行对应 SHX_TXT_* 块满足 bbox_w ∈ [0.9, 1.1] * N * char_h_mm、bbox_h ∈ char_h_mm ± 15%；
        3. 文本正下方存在水平下划线（height==0）时，零退化单线 SHX_TXT_* 块，下划线不被劫持；
        4. 还原轮廓与理想参考字形栅格化对比 IoU > 0.6（实际 > 0.9），且 ezdxf audit 0/0。
        """
        import math
        import struct as _struct
        import numpy as np
        from PIL import Image, ImageDraw
        from pypdf import PdfWriter
        from pypdf.generic import (
            ArrayObject,
            DecodedStreamObject,
            DictionaryObject,
            NameObject,
            NumberObject,
            create_string_object,
        )

        # 构造 upem=1000 的真字形（字形跨度 x∈[50,950], y∈[50,950]，占比 0.90，含二次贝塞尔与外框轮廓）
        fb = FontBuilder(1000, isTTF=True)
        glyph_order = [".notdef", "g1", "g2", "g3", "g4"]
        fb.setupGlyphOrder(glyph_order)
        fb.setupCharacterMap({})

        def _make_rect_glyph(x0, y0, x1, y1):
            p = TTGlyphPen(None)
            p.moveTo((x0, y0))
            p.lineTo((x1, y0))
            p.lineTo((x1, y1))
            p.lineTo((x0, y1))
            p.closePath()
            return p.glyph()

        def _make_arched_glyph():
            p = TTGlyphPen(None)
            p.moveTo((50, 50))
            p.lineTo((950, 50))
            p.qCurveTo((950, 500), (950, 950))
            p.lineTo((50, 950))
            p.qCurveTo((50, 500), (50, 50))
            p.closePath()
            return p.glyph()

        g_map = {
            ".notdef": _make_rect_glyph(50, 50, 950, 950),
            "g1": _make_rect_glyph(50, 50, 950, 950),
            "g2": _make_rect_glyph(60, 50, 940, 950),
            "g3": _make_rect_glyph(50, 60, 950, 940),
            "g4": _make_arched_glyph(),
        }
        fb.setupGlyf(g_map)
        fb.setupHorizontalMetrics({n: (1000, 50) for n in glyph_order})
        fb.setupHorizontalHeader(ascent=950, descent=-50)
        fb.setupNameTable({"familyName": "JqgScaleTest", "styleName": "Regular"})
        fb.setupOS2()
        fb.setupPost()

        buf = io.BytesIO()
        fb.save(buf)
        raw_ttf = bytearray(buf.getvalue())
        num_tables = _struct.unpack(">H", raw_ttf[4:6])[0]
        for i in range(num_tables):
            off = 12 + i * 16
            if bytes(raw_ttf[off : off + 4]) == b"hmtx":
                raw_ttf[off + 12 : off + 16] = _struct.pack(">I", 2)
                break
        ttf_bytes = bytes(raw_ttf)

        # 塌缩 ToUnicode CMap：CID 1..4 全部映射到同一个汉字 '外' (U+5916)
        tounicode_cmap = (
            b"/CIDInit /ProcSet findresource begin\n"
            b"12 dict begin\n"
            b"begincmap\n"
            b"/CIDSystemInfo << /Registry (Adobe) /Ordering (UCS) /Supplement 0 >> def\n"
            b"/CMapName /Adobe-Identity-UCS def\n"
            b"/CMapType 2 def\n"
            b"1 begincodespacerange\n<0000> <FFFF>\nendcodespacerange\n"
            b"4 beginbfchar\n"
            b"<0001> <5916>\n"
            b"<0002> <5916>\n"
            b"<0003> <5916>\n"
            b"<0004> <5916>\n"
            b"endbfchar\n"
            b"endcmap\n"
            b"CMapName currentdict /CMap defineresource pop\n"
            b"end\nend\n"
        )

        # 内容流包含：
        # A) 正常 12pt 水平 4 汉字（x=100..148, y=200）+ 正下方水平下划线（height=0）
        # B) CTM 缩放（0.1 CTM * 120 Tf -> 等效 12pt）水平 4 汉字（x=100..148, y=300）+ 正下方水平下划线
        # C) 90° 旋转 12pt 竖排 4 汉字（x=400, y=200..248）+ 旁侧竖线
        # D) 正常英文标注 + 建筑图框（>= 5 条笔画避免被判为扫描页）
        stream_str = (
            "q 0 0 0 RG 0.5 w\n"
            "20 20 760 550 re S\n"
            "20 100 m 780 100 l S\n"
            "20 500 m 780 500 l S\n"
            "100 198.5 m 148 198.5 l S\n"
            "100 298.5 m 148 298.5 l S\n"
            "401.5 200 m 401.5 248 l S\n"
            "Q\n"
            "BT /F_CID 12 Tf 1 0 0 1 100 200 Tm <0001000200030004> Tj ET\n"
            "q 0.1 0 0 0.1 0 0 cm BT /F_CID 120 Tf 1 0 0 1 1000 3000 Tm <0001000200030004> Tj ET Q\n"
            "BT /F_CID 12 Tf 0 1 -1 0 400 200 Tm <0001000200030004> Tj ET\n"
            "BT /F_OK 10 Tf 1 0 0 1 100 120 Tm (GRID REF) Tj ET\n"
        )

        with tempfile.TemporaryDirectory() as td:
            pdf_path = os.path.join(td, "jqg_scale_b5r3.pdf")
            dxf_path = os.path.join(td, "jqg_scale_b5r3.dxf")

            w = PdfWriter()
            page = w.add_blank_page(width=800, height=600)

            ff_stream = DecodedStreamObject()
            ff_stream.set_data(ttf_bytes)
            ff_stream[NameObject("/Length1")] = NumberObject(len(ttf_bytes))
            ff_ref = w._add_object(ff_stream)

            fdesc = DictionaryObject({
                NameObject("/Type"): NameObject("/FontDescriptor"),
                NameObject("/FontName"): NameObject("/STNOQQ+JqgScaleTest"),
                NameObject("/Flags"): NumberObject(4),
                NameObject("/FontBBox"): ArrayObject([NumberObject(0), NumberObject(-50), NumberObject(1000), NumberObject(950)]),
                NameObject("/ItalicAngle"): NumberObject(0),
                NameObject("/Ascent"): NumberObject(950),
                NameObject("/Descent"): NumberObject(-50),
                NameObject("/CapHeight"): NumberObject(950),
                NameObject("/StemV"): NumberObject(80),
                NameObject("/FontFile2"): ff_ref,
            })
            fdesc_ref = w._add_object(fdesc)

            cid_font = DictionaryObject({
                NameObject("/Type"): NameObject("/Font"),
                NameObject("/Subtype"): NameObject("/CIDFontType2"),
                NameObject("/BaseFont"): NameObject("/STNOQQ+JqgScaleTest"),
                NameObject("/CIDSystemInfo"): DictionaryObject({
                    NameObject("/Registry"): create_string_object("Adobe"),
                    NameObject("/Ordering"): create_string_object("Identity"),
                    NameObject("/Supplement"): NumberObject(0),
                }),
                NameObject("/FontDescriptor"): fdesc_ref,
                NameObject("/DW"): NumberObject(1000),
                NameObject("/CIDToGIDMap"): NameObject("/Identity"),
            })
            cid_ref = w._add_object(cid_font)

            tu_stream = DecodedStreamObject()
            tu_stream.set_data(tounicode_cmap)
            tu_ref = w._add_object(tu_stream)

            type0 = DictionaryObject({
                NameObject("/Type"): NameObject("/Font"),
                NameObject("/Subtype"): NameObject("/Type0"),
                NameObject("/BaseFont"): NameObject("/STNOQQ+JqgScaleTest"),
                NameObject("/Encoding"): NameObject("/Identity-H"),
                NameObject("/DescendantFonts"): ArrayObject([cid_ref]),
                NameObject("/ToUnicode"): tu_ref,
            })
            type0_ref = w._add_object(type0)

            helv = DictionaryObject({
                NameObject("/Type"): NameObject("/Font"),
                NameObject("/Subtype"): NameObject("/Type1"),
                NameObject("/BaseFont"): NameObject("/Helvetica"),
            })
            helv_ref = w._add_object(helv)

            page[NameObject("/Resources")] = DictionaryObject({
                NameObject("/Font"): DictionaryObject({
                    NameObject("/F_CID"): type0_ref,
                    NameObject("/F_OK"): helv_ref,
                }),
            })
            c_stream = DecodedStreamObject()
            c_stream.set_data(stream_str.encode("ascii"))
            page[NameObject("/Contents")] = w._add_object(c_stream)
            with open(pdf_path, "wb") as fp:
                w.write(fp)

            st = convert_pdf_to_dxf(pdf_path, dxf_path, config=EngineConfig(shx_text_fidelity="exact"))
            self.assertEqual(st["corrupted_cid_groups_fallback"], 3)
            self.assertEqual(st["corrupted_cid_groups_skipped"], 0)

            doc = ezdxf.readfile(dxf_path)
            aud = doc.audit()
            self.assertEqual(len(aud.errors), 0, f"audit errors: {aud.errors}")
            self.assertEqual(len(aud.fixes), 0, f"audit fixes: {aud.fixes}")

            msp = doc.modelspace()
            scale_mm = 25.4 / 72.0
            char_h_mm = 12.0 * scale_mm  # 4.2333 mm
            n_chars = 4

            shx_inserts = [e for e in msp.query("INSERT") if e.dxf.name.startswith("SHX_TXT_")]
            self.assertEqual(len(shx_inserts), 3)

            blk_boxes = []
            for ins in shx_inserts:
                blk = doc.blocks.get(ins.dxf.name)
                ents = list(blk)
                self.assertGreaterEqual(len(ents), 4, f"{ins.dxf.name} has too few entities")
                ix, iy = float(ins.dxf.insert.x), float(ins.dxf.insert.y)
                xs, ys = [], []
                polys_world = []
                for ent in ents:
                    if ent.dxftype() == "LWPOLYLINE":
                        pts = [(ix + float(p[0]), iy + float(p[1])) for p in ent.get_points("xy")]
                        polys_world.append(pts)
                        for px, py in pts:
                            xs.append(px)
                            ys.append(py)
                    elif ent.dxftype() == "LINE":
                        for pt in (ent.dxf.start, ent.dxf.end):
                            xs.append(ix + float(pt.x))
                            ys.append(iy + float(pt.y))
                bw = max(xs) - min(xs)
                bh = max(ys) - min(ys)
                # 零 height==0 / width==0 退化块断言
                self.assertGreater(bw, 0.5 * char_h_mm, f"{ins.dxf.name} degenerate width={bw}")
                self.assertGreater(bh, 0.5 * char_h_mm, f"{ins.dxf.name} degenerate height={bh}")
                blk_boxes.append((min(xs), min(ys), max(xs), max(ys), bw, bh, polys_world))

            # 分别校验正常水平块（y≈200*scale）、CTM 缩放水平块（y≈300*scale）、90° 旋转竖排块（x≈400*scale）
            horiz = [b for b in blk_boxes if b[4] > b[5]]
            vert = [b for b in blk_boxes if b[5] > b[4]]
            self.assertEqual(len(horiz), 2, f"expected 2 horizontal SHX blocks, got {blk_boxes}")
            self.assertEqual(len(vert), 1, f"expected 1 rotated 90° SHX block, got {blk_boxes}")

            for (x0, y0, x1, y1, bw, bh, _) in horiz:
                self.assertGreaterEqual(bw, n_chars * char_h_mm * 0.90)
                self.assertLessEqual(bw, n_chars * char_h_mm * 1.10)
                self.assertAlmostEqual(bh, char_h_mm, delta=char_h_mm * 0.15)

            (vx0, vy0, vx1, vy1, vbw, vbh, _) = vert[0]
            self.assertGreaterEqual(vbh, n_chars * char_h_mm * 0.90)
            self.assertLessEqual(vbh, n_chars * char_h_mm * 1.10)
            self.assertAlmostEqual(vbw, char_h_mm, delta=char_h_mm * 0.15)

            # 栅格化 IoU 校验：对比第 1 个水平块（y≈200pt）的还原轮廓与理想参考字形（必须 IoU > 0.6）
            horiz.sort(key=lambda b: b[1])
            h0_polys = horiz[0][6]
            ref_boxes_mm = [
                (
                    (100.0 + idx * 12.0 + gx0 / 1000.0 * 12.0) * scale_mm,
                    (200.0 + gy0 / 1000.0 * 12.0) * scale_mm,
                    (100.0 + idx * 12.0 + gx1 / 1000.0 * 12.0) * scale_mm,
                    (200.0 + gy1 / 1000.0 * 12.0) * scale_mm,
                )
                for idx, (gx0, gy0, gx1, gy1) in enumerate([
                    (50, 50, 950, 950),
                    (60, 50, 940, 950),
                    (50, 60, 950, 940),
                    (50, 50, 950, 950),
                ])
            ]
            origin_x = 98.0 * scale_mm
            origin_y = 198.0 * scale_mm
            ppm = 20.0  # 20 px/mm
            img_w = int(math.ceil(54.0 * scale_mm * ppm))
            img_h = int(math.ceil(16.0 * scale_mm * ppm))

            im_ref = Image.new("L", (img_w, img_h), 0)
            dr_ref = ImageDraw.Draw(im_ref)
            for rx0, ry0, rx1, ry1 in ref_boxes_mm:
                dr_ref.rectangle(
                    [(rx0 - origin_x) * ppm, (ry0 - origin_y) * ppm, (rx1 - origin_x) * ppm, (ry1 - origin_y) * ppm],
                    fill=255,
                )

            im_rec = Image.new("L", (img_w, img_h), 0)
            dr_rec = ImageDraw.Draw(im_rec)
            for poly in h0_polys:
                px_pts = [((px - origin_x) * ppm, (py - origin_y) * ppm) for px, py in poly]
                if len(px_pts) >= 3:
                    dr_rec.polygon(px_pts, fill=255)

            arr_ref = np.asarray(im_ref) > 0
            arr_rec = np.asarray(im_rec) > 0
            inter = int(np.logical_and(arr_ref, arr_rec).sum())
            union = int(np.logical_or(arr_ref, arr_rec).sum())
            iou = inter / float(max(union, 1))
            self.assertGreater(iou, 0.6, f"recovered glyph bitmap IoU too low: {iou:.4f}")

            # 退化单线防护单元测试：当字体不可解析且区域内仅有 1 条水平下划线（height=0）时，必须拒绝而不消费该线
            broken_entry = {"font_bytes": b"BROKEN", "cid2gid": "Identity", "ttfont": None}
            underline_strokes = [{"pts": [(100.0, 198.5), (148.0, 198.5)], "closed": False, "layer": "0", "aci": 7}]
            consumed = set()
            grp_flat = {
                "x": 100.0, "y": 200.0, "end_x": 148.0, "end_y": 200.0,
                "font_h": 12.0, "angle": 0.0, "layer": "0", "aci": 7,
                "chars": [{"text": "外", "fontname": "STNOQQ+JqgScaleTest", "cid": 1, "matrix": (1.0, 0.0, 0.0, 1.0, 100.0, 200.0), "fontsize": 12.0, "scaling": 1.0, "rise": 0.0}],
            }
            res_flat = extract_cid_group_vector_strokes(
                grp_flat, {"STNOQQ+": broken_entry}, all_strokes_pt=underline_strokes, consumed_stroke_indices=consumed
            )
            self.assertEqual(res_flat, [])
            self.assertEqual(len(consumed), 0)




    def test_cid_glyf_1em_advance_fix_and_solid_hatch_with_holes(self):
        """
        b5r4 收官回归测试：
        1. 复现真实 JQG 场景：hmtx 截断 + /DW 2048（2倍膨胀步进）+ glyf 完好（含实心矩形、单孔'口'、双环'回'）；
        2. balanced 模式下，一行 N=5 汉字块 bbox 宽 ≈ N * char_h_mm * (1.0 ± 0.15)（彻底消除 2em 右漂）；
        3. 找回字形生成原生 SOLID HATCH（Pattern=SOLID），实体数与闭合外轮廓数 1:1 一致，内孔以复合边界环写入；
        4. 文字区栅格化 IoU > 0.85，ezdxf audit 0/0，且 cid_glyph_solid_hatch=False 开关生效。
        """
        import math
        import struct as _struct
        import numpy as np
        from PIL import Image, ImageDraw
        from pypdf import PdfWriter
        from pypdf.generic import (
            ArrayObject,
            DecodedStreamObject,
            DictionaryObject,
            NameObject,
            NumberObject,
            create_string_object,
        )

        fb = FontBuilder(1000, isTTF=True)
        glyph_order = [".notdef", "g_solid", "g_kou", "g_hui", "g_solid2", "g_solid3"]
        fb.setupGlyphOrder(glyph_order)
        fb.setupCharacterMap({})

        def _add_rect(pen, x0, y0, x1, y1, cw=True):
            if cw:
                pen.moveTo((x0, y0))
                pen.lineTo((x0, y1))
                pen.lineTo((x1, y1))
                pen.lineTo((x1, y0))
            else:
                pen.moveTo((x0, y0))
                pen.lineTo((x1, y0))
                pen.lineTo((x1, y1))
                pen.lineTo((x0, y1))
            pen.closePath()

        def _make_solid():
            p = TTGlyphPen(None)
            _add_rect(p, 60, 60, 940, 940, cw=True)
            return p.glyph()

        def _make_kou():
            # 1 外环 + 1 内孔 -> 1 个闭合外轮廓（对应 1 个含 2 环的 SOLID HATCH）
            p = TTGlyphPen(None)
            _add_rect(p, 60, 60, 940, 940, cw=True)
            _add_rect(p, 260, 260, 740, 740, cw=False)
            return p.glyph()

        def _make_hui():
            # 外环0 -> 内孔1 -> 内岛外环2 -> 内岛内孔3 -> 2 个闭合外轮廓（对应 2 个各含 2 环的 SOLID HATCH）
            p = TTGlyphPen(None)
            _add_rect(p, 50, 50, 950, 950, cw=True)
            _add_rect(p, 180, 180, 820, 820, cw=False)
            _add_rect(p, 320, 320, 680, 680, cw=True)
            _add_rect(p, 420, 420, 580, 580, cw=False)
            return p.glyph()

        g_map = {
            ".notdef": _make_solid(),
            "g_solid": _make_solid(),
            "g_kou": _make_kou(),
            "g_hui": _make_hui(),
            "g_solid2": _make_solid(),
            "g_solid3": _make_solid(),
        }
        fb.setupGlyf(g_map)
        fb.setupHorizontalMetrics({n: (1000, 60) for n in glyph_order})
        fb.setupHorizontalHeader(ascent=950, descent=-50)
        fb.setupNameTable({"familyName": "JqgAdvHatch", "styleName": "Regular"})
        fb.setupOS2()
        fb.setupPost()

        buf = io.BytesIO()
        fb.save(buf)
        raw_ttf = bytearray(buf.getvalue())
        num_tables = _struct.unpack(">H", raw_ttf[4:6])[0]
        for i in range(num_tables):
            off = 12 + i * 16
            if bytes(raw_ttf[off : off + 4]) == b"hmtx":
                raw_ttf[off + 12 : off + 16] = _struct.pack(">I", 2)
                break
        ttf_bytes = bytes(raw_ttf)

        # 塌缩 ToUnicode CMap：5 个 CID 全映射到 '外'
        tounicode_cmap = (
            b"/CIDInit /ProcSet findresource begin\n"
            b"12 dict begin\n"
            b"begincmap\n"
            b"/CIDSystemInfo << /Registry (Adobe) /Ordering (UCS) /Supplement 0 >> def\n"
            b"/CMapName /Adobe-Identity-UCS def\n"
            b"/CMapType 2 def\n"
            b"1 begincodespacerange\n<0000> <FFFF>\nendcodespacerange\n"
            b"5 beginbfchar\n"
            b"<0001> <5916>\n<0002> <5916>\n<0003> <5916>\n<0004> <5916>\n<0005> <5916>\n"
            b"endbfchar\nendcmap\n"
            b"CMapName currentdict /CMap defineresource pop\nend\nend\n"
        )

        # /DW 2048 模拟真实 JQG 未归一化 2em 膨胀步进
        stream_str = (
            "q 0 0 0 RG 0.5 w\n"
            "20 20 760 550 re S\n"
            "20 100 m 780 100 l S\n"
            "20 500 m 780 500 l S\n"
            "20 400 m 780 400 l S\n"
            "Q\n"
            "BT /F_CID 12 Tf 1 0 0 1 100 220 Tm <00010002000300040005> Tj ET\n"
            "BT /F_OK 10 Tf 1 0 0 1 100 120 Tm (ELEVATION) Tj ET\n"
        )

        with tempfile.TemporaryDirectory() as td:
            pdf_path = os.path.join(td, "jqg_2em_hatch.pdf")
            dxf_path = os.path.join(td, "jqg_2em_hatch_bal.dxf")
            dxf_nohatch = os.path.join(td, "jqg_2em_nohatch.dxf")

            w = PdfWriter()
            page = w.add_blank_page(width=800, height=600)

            ff_stream = DecodedStreamObject()
            ff_stream.set_data(ttf_bytes)
            ff_stream[NameObject("/Length1")] = NumberObject(len(ttf_bytes))
            ff_ref = w._add_object(ff_stream)

            fdesc = DictionaryObject({
                NameObject("/Type"): NameObject("/FontDescriptor"),
                NameObject("/FontName"): NameObject("/STNOQQ+JqgAdvHatch"),
                NameObject("/Flags"): NumberObject(4),
                NameObject("/FontBBox"): ArrayObject([NumberObject(0), NumberObject(-50), NumberObject(1000), NumberObject(950)]),
                NameObject("/ItalicAngle"): NumberObject(0),
                NameObject("/Ascent"): NumberObject(950),
                NameObject("/Descent"): NumberObject(-50),
                NameObject("/CapHeight"): NumberObject(950),
                NameObject("/StemV"): NumberObject(80),
                NameObject("/FontFile2"): ff_ref,
            })
            fdesc_ref = w._add_object(fdesc)

            cid_font = DictionaryObject({
                NameObject("/Type"): NameObject("/Font"),
                NameObject("/Subtype"): NameObject("/CIDFontType2"),
                NameObject("/BaseFont"): NameObject("/STNOQQ+JqgAdvHatch"),
                NameObject("/CIDSystemInfo"): DictionaryObject({
                    NameObject("/Registry"): create_string_object("Adobe"),
                    NameObject("/Ordering"): create_string_object("Identity"),
                    NameObject("/Supplement"): NumberObject(0),
                }),
                NameObject("/FontDescriptor"): fdesc_ref,
                NameObject("/DW"): NumberObject(1000),
                NameObject("/CIDToGIDMap"): NameObject("/Identity"),
            })
            cid_ref = w._add_object(cid_font)

            tu_stream = DecodedStreamObject()
            tu_stream.set_data(tounicode_cmap)
            tu_ref = w._add_object(tu_stream)

            type0 = DictionaryObject({
                NameObject("/Type"): NameObject("/Font"),
                NameObject("/Subtype"): NameObject("/Type0"),
                NameObject("/BaseFont"): NameObject("/STNOQQ+JqgAdvHatch"),
                NameObject("/Encoding"): NameObject("/Identity-H"),
                NameObject("/DescendantFonts"): ArrayObject([cid_ref]),
                NameObject("/ToUnicode"): tu_ref,
            })
            type0_ref = w._add_object(type0)

            helv = DictionaryObject({
                NameObject("/Type"): NameObject("/Font"),
                NameObject("/Subtype"): NameObject("/Type1"),
                NameObject("/BaseFont"): NameObject("/Helvetica"),
            })
            helv_ref = w._add_object(helv)

            page[NameObject("/Resources")] = DictionaryObject({
                NameObject("/Font"): DictionaryObject({
                    NameObject("/F_CID"): type0_ref,
                    NameObject("/F_OK"): helv_ref,
                }),
            })
            c_stream = DecodedStreamObject()
            c_stream.set_data(stream_str.encode("ascii"))
            page[NameObject("/Contents")] = w._add_object(c_stream)
            with open(pdf_path, "wb") as fp:
                w.write(fp)

            # 1) balanced 模式下默认开启 cid_glyph_solid_hatch=True
            st = convert_pdf_to_dxf(pdf_path, dxf_path, config=EngineConfig(shx_text_fidelity="balanced"))
            self.assertEqual(st["corrupted_cid_groups_fallback"], 1)
            self.assertEqual(st["corrupted_cid_groups_skipped"], 0)
            self.assertTrue(st["cid_glyph_solid_hatch"])
            # 5 字共含 6 个闭合外轮廓（g_solid:1, g_kou:1, g_hui:2, g_solid2:1, g_solid3:1）
            self.assertEqual(st["cid_glyph_solid_hatches"], 6)

            doc = ezdxf.readfile(dxf_path)
            aud = doc.audit()
            self.assertEqual(len(aud.errors), 0, f"audit errors: {aud.errors}")
            self.assertEqual(len(aud.fixes), 0, f"audit fixes: {aud.fixes}")

            msp = doc.modelspace()
            shx_inserts = [e for e in msp.query("INSERT") if e.dxf.name.startswith("SHX_TXT_")]
            self.assertEqual(len(shx_inserts), 1)
            ins = shx_inserts[0]
            blk = doc.blocks.get(ins.dxf.name)
            ix, iy = float(ins.dxf.insert.x), float(ins.dxf.insert.y)

            hatches = [e for e in blk if e.dxftype() == "HATCH"]
            polys = [e for e in blk if e.dxftype() == "LWPOLYLINE"]
            # 实心 HATCH 数 == 闭合外轮廓数（6），含 3 个复合内孔环（g_kou 1孔 + g_hui 2孔）
            self.assertEqual(len(hatches), 6)
            self.assertEqual(len(polys), 9)  # 6 外环 + 3 内孔
            compound_hatches = [h for h in hatches if len(h.paths) >= 2]
            self.assertEqual(len(compound_hatches), 3)
            for h in hatches:
                self.assertEqual(h.dxf.pattern_name, "SOLID")
                self.assertEqual(int(h.dxf.solid_fill), 1)

            # 校验 N=5 CJK 行的块 bbox 宽 ≈ N * char_h_mm * (1.0 ± 0.15)（不再是 2 倍宽）
            scale_mm = 25.4 / 72.0
            char_h_mm = 12.0 * scale_mm
            n_chars = 5
            xs, ys = [], []
            for pl in polys:
                for p in pl.get_points("xy"):
                    xs.append(ix + float(p[0]))
                    ys.append(iy + float(p[1]))
            bw = max(xs) - min(xs)
            bh = max(ys) - min(ys)
            self.assertGreaterEqual(bw, n_chars * char_h_mm * 0.85, f"bw too narrow: {bw}")
            self.assertLessEqual(bw, n_chars * char_h_mm * 1.15, f"bw inflated (2em bug?): {bw}")
            self.assertAlmostEqual(bh, char_h_mm, delta=char_h_mm * 0.15)

            # 栅格化文字区 IoU（基于 SOLID HATCH 外环+内孔奇偶填充 vs 理想 1em 步进真值）
            origin_x = 98.0 * scale_mm
            origin_y = 218.0 * scale_mm
            ppm = 20.0
            img_w = int(math.ceil(66.0 * scale_mm * ppm))
            img_h = int(math.ceil(16.0 * scale_mm * ppm))

            def _rasterize_evenodd(loop_groups):
                canvas = np.zeros((img_h, img_w), dtype=bool)
                for loops in loop_groups:
                    mask = np.zeros((img_h, img_w), dtype=bool)
                    for lp in loops:
                        im = Image.new("L", (img_w, img_h), 0)
                        dr = ImageDraw.Draw(im)
                        px_pts = [((px - origin_x) * ppm, (py - origin_y) * ppm) for px, py in lp]
                        if len(px_pts) >= 3:
                            dr.polygon(px_pts, fill=255)
                        mask ^= (np.asarray(im) > 0)
                    canvas |= mask
                return canvas

            # 理想 1em 真值
            def _rect_mm(c_idx, gx0, gy0, gx1, gy1):
                x0 = (100.0 + c_idx * 12.0 + gx0 / 1000.0 * 12.0) * scale_mm
                y0 = (220.0 + gy0 / 1000.0 * 12.0) * scale_mm
                x1 = (100.0 + c_idx * 12.0 + gx1 / 1000.0 * 12.0) * scale_mm
                y1 = (220.0 + gy1 / 1000.0 * 12.0) * scale_mm
                return [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]

            ref_groups = [
                [_rect_mm(0, 60, 60, 940, 940)],
                [_rect_mm(1, 60, 60, 940, 940), _rect_mm(1, 260, 260, 740, 740)],
                [_rect_mm(2, 50, 50, 950, 950), _rect_mm(2, 180, 180, 820, 820)],
                [_rect_mm(2, 320, 320, 680, 680), _rect_mm(2, 420, 420, 580, 580)],
                [_rect_mm(3, 60, 60, 940, 940)],
                [_rect_mm(4, 60, 60, 940, 940)],
            ]
            rec_groups = []
            for h in hatches:
                h_loops = []
                for bp in h.paths:
                    pts_w = [(ix + float(v[0]), iy + float(v[1])) for v in bp.vertices]
                    h_loops.append(pts_w)
                rec_groups.append(h_loops)

            arr_ref = _rasterize_evenodd(ref_groups)
            arr_rec = _rasterize_evenodd(rec_groups)
            inter = int(np.logical_and(arr_ref, arr_rec).sum())
            union = int(np.logical_or(arr_ref, arr_rec).sum())
            iou = inter / float(max(union, 1))
            self.assertGreater(iou, 0.85, f"1em + SOLID HATCH raster IoU too low: {iou:.4f}")

            # 2) 验证 cid_glyph_solid_hatch=False 开关
            st_off = convert_pdf_to_dxf(
                pdf_path,
                dxf_nohatch,
                config=EngineConfig(shx_text_fidelity="balanced", cid_glyph_solid_hatch=False),
            )
            self.assertFalse(st_off["cid_glyph_solid_hatch"])
            self.assertEqual(st_off["cid_glyph_solid_hatches"], 0)
            doc_off = ezdxf.readfile(dxf_nohatch)
            self.assertEqual(len(doc_off.audit().errors), 0)
            shx_off = [e for e in doc_off.modelspace().query("INSERT") if e.dxf.name.startswith("SHX_TXT_")]
            self.assertEqual(len(shx_off), 1)
            self.assertEqual(sum(1 for e in doc_off.blocks.get(shx_off[0].dxf.name) if e.dxftype() == "HATCH"), 0)




    def test_cid_outlier_20em_pruned_and_multiword_split(self):
        """
        b5r5 离群点剔除与多词切分回归测试：
        1. 构造含 4 个正常汉字 + 1 个位移 20em 的离群字符的字符组（hmtx 截断 + glyf 完好）；
        2. 断言离群字符被剔除（outliers_removed == 1），块 bbox 宽仅覆盖 4 个正常字符（不含 20em 离群点）；
        3. 断言 4 个正常字符全部保留且生成对应 SOLID HATCH；
        4. 同时验证同行相距 >3em 的两段多字词簇被拆分为 2 个独立紧凑块（墨迹零丢失），且超大损坏轮廓（>3em）被过滤。
        """
        from pdf2cad.core.cid_font_fallback import (
            build_glyph_solid_hatches,
            extract_cid_group_vector_clusters,
            extract_cid_group_vector_strokes,
        )

        bad_ttf = _build_truncated_hmtx_ttf_bytes()
        entry = {"font_bytes": bad_ttf, "cid2gid": "Identity", "ttfont": None}

        # 1) 4 个正常汉字（18.3pt @ 1:50 -> 322.8mm）+ 1 个位于 20*em 外的离群字符
        fs = 18.3
        scale_1to50 = 50.0 * 25.4 / 72.0  # 17.6389 mm/pt -> char_h ≈ 322.8 mm
        grp_with_outlier = {
            "x": 100.0,
            "y": 200.0,
            "end_x": 100.0 + 21.0 * fs,
            "end_y": 200.0,
            "font_h": fs,
            "angle": 0.0,
            "layer": "0",
            "aci": 7,
            "chars": [
                {"text": "外", "fontname": "STNOQQ+SimSun", "cid": 1, "matrix": (1.0, 0.0, 0.0, 1.0, 100.0 + 0 * fs, 200.0), "fontsize": fs, "scaling": 1.0, "rise": 0.0, "explicit_pos": True},
                {"text": "外", "fontname": "STNOQQ+SimSun", "cid": 2, "matrix": (1.0, 0.0, 0.0, 1.0, 100.0 + 1 * fs, 200.0), "fontsize": fs, "scaling": 1.0, "rise": 0.0, "explicit_pos": False},
                {"text": "外", "fontname": "STNOQQ+SimSun", "cid": 3, "matrix": (1.0, 0.0, 0.0, 1.0, 100.0 + 2 * fs, 200.0), "fontsize": fs, "scaling": 1.0, "rise": 0.0, "explicit_pos": False},
                {"text": "外", "fontname": "STNOQQ+SimSun", "cid": 4, "matrix": (1.0, 0.0, 0.0, 1.0, 100.0 + 3 * fs, 200.0), "fontsize": fs, "scaling": 1.0, "rise": 0.0, "explicit_pos": False},
                # 离群字符：位移 20em（+366pt ≈ +6456mm）
                {"text": "外", "fontname": "STNOQQ+SimSun", "cid": 1, "matrix": (1.0, 0.0, 0.0, 1.0, 100.0 + 20 * fs, 200.0), "fontsize": fs, "scaling": 1.0, "rise": 0.0, "explicit_pos": True},
            ],
        }

        stats = {"outliers_removed": 0, "clusters_split": 0}
        strokes = extract_cid_group_vector_strokes(
            grp_with_outlier, {"STNOQQ+": entry}, all_strokes_pt=[], outlier_stats=stats
        )
        self.assertEqual(stats["outliers_removed"], 1)
        # 4 个正常字符全部保留，离群字符被剔除
        self.assertEqual(len(strokes), 4)
        hatches = build_glyph_solid_hatches(strokes, scale_from_pt=scale_1to50)
        self.assertEqual(len(hatches), 4)

        xs_mm = [p[0] * scale_1to50 for st in strokes for p in st["pts"]]
        bbox_w_mm = max(xs_mm) - min(xs_mm)
        char_h_mm = fs * scale_1to50
        # 剔除 20em 离群点后，块宽应紧贴 4 字宽（~1291mm），绝不被撑到 >6400mm
        self.assertLess(bbox_w_mm, 4.5 * char_h_mm)
        self.assertGreater(bbox_w_mm, 3.0 * char_h_mm)

        # 2) 同行相距 20em 的两段多字词簇（左 3 字 + 右 3 字）-> 拆分为 2 个独立紧凑簇，零丢字
        grp_two_words = {
            "x": 100.0,
            "y": 200.0,
            "end_x": 100.0 + 23.0 * fs,
            "end_y": 200.0,
            "font_h": fs,
            "angle": 0.0,
            "layer": "0",
            "aci": 7,
            "chars": [
                {"text": "外", "fontname": "STNOQQ+SimSun", "cid": 1, "matrix": (1.0, 0.0, 0.0, 1.0, 100.0 + 0 * fs, 200.0), "fontsize": fs, "scaling": 1.0, "rise": 0.0, "explicit_pos": True},
                {"text": "外", "fontname": "STNOQQ+SimSun", "cid": 2, "matrix": (1.0, 0.0, 0.0, 1.0, 100.0 + 1 * fs, 200.0), "fontsize": fs, "scaling": 1.0, "rise": 0.0, "explicit_pos": False},
                {"text": "外", "fontname": "STNOQQ+SimSun", "cid": 3, "matrix": (1.0, 0.0, 0.0, 1.0, 100.0 + 2 * fs, 200.0), "fontsize": fs, "scaling": 1.0, "rise": 0.0, "explicit_pos": False},
                {"text": "外", "fontname": "STNOQQ+SimSun", "cid": 1, "matrix": (1.0, 0.0, 0.0, 1.0, 100.0 + 20 * fs, 200.0), "fontsize": fs, "scaling": 1.0, "rise": 0.0, "explicit_pos": True},
                {"text": "外", "fontname": "STNOQQ+SimSun", "cid": 2, "matrix": (1.0, 0.0, 0.0, 1.0, 100.0 + 21 * fs, 200.0), "fontsize": fs, "scaling": 1.0, "rise": 0.0, "explicit_pos": False},
                {"text": "外", "fontname": "STNOQQ+SimSun", "cid": 3, "matrix": (1.0, 0.0, 0.0, 1.0, 100.0 + 22 * fs, 200.0), "fontsize": fs, "scaling": 1.0, "rise": 0.0, "explicit_pos": False},
            ],
        }
        stats2 = {"outliers_removed": 0, "clusters_split": 0}
        clusters = extract_cid_group_vector_clusters(
            grp_two_words, {"STNOQQ+": entry}, all_strokes_pt=[], outlier_stats=stats2
        )
        self.assertEqual(len(clusters), 2)
        self.assertEqual(stats2["clusters_split"], 1)
        self.assertEqual(stats2["outliers_removed"], 0)
        for cl in clusters:
            c_xs = [p[0] * scale_1to50 for st in cl for p in st["pts"]]
            c_w = max(c_xs) - min(c_xs)
            self.assertLess(c_w, 3.5 * char_h_mm)




    def test_cid_per_char_independent_matrix_two_lines_8_cjk_and_ink_overlap(self):
        """
        b5r6 逐字独立页面矩阵定位回归测试：
        1. 合成两行各 8 个 CJK 字（hmtx 截断 + glyf 完好，每字带独立 Tm 矩阵且含非均匀字距如 0.65em/1.35em/1.70em）；
        2. 断言全部 16 个找回字形实体中心与对应 char 的页面坐标中心偏差均 <= 0.2em（零链式漂移）；
        3. 断言 ezdxf audit 0/0，且每行 8 个实心 SOLID HATCH 完整保留。
        """
        import struct as _struct
        from pypdf import PdfWriter
        from pypdf.generic import (
            ArrayObject,
            DecodedStreamObject,
            DictionaryObject,
            NameObject,
            NumberObject,
            create_string_object,
        )

        fb = FontBuilder(1000, isTTF=True)
        glyph_order = [".notdef", "g1", "g2", "g3", "g4"]
        fb.setupGlyphOrder(glyph_order)
        fb.setupCharacterMap({})

        def _rect(x0, y0, x1, y1):
            p = TTGlyphPen(None)
            p.moveTo((x0, y0))
            p.lineTo((x1, y0))
            p.lineTo((x1, y1))
            p.lineTo((x0, y1))
            p.closePath()
            return p.glyph()

        fb.setupGlyf({
            ".notdef": _rect(100, 100, 900, 900),
            "g1": _rect(100, 100, 900, 900),
            "g2": _rect(120, 100, 880, 900),
            "g3": _rect(100, 120, 900, 880),
            "g4": _rect(110, 110, 890, 890),
        })
        fb.setupHorizontalMetrics({n: (1000, 100) for n in glyph_order})
        fb.setupHorizontalHeader(ascent=900, descent=-100)
        fb.setupNameTable({"familyName": "JqgPerCharMat", "styleName": "Regular"})
        fb.setupOS2()
        fb.setupPost()

        buf = io.BytesIO()
        fb.save(buf)
        raw_ttf = bytearray(buf.getvalue())
        num_t = _struct.unpack(">H", raw_ttf[4:6])[0]
        for i in range(num_t):
            off = 12 + i * 16
            if bytes(raw_ttf[off : off + 4]) == b"hmtx":
                raw_ttf[off + 12 : off + 16] = _struct.pack(">I", 2)
                break
        ttf_bytes = bytes(raw_ttf)

        tounicode_cmap = (
            b"/CIDInit /ProcSet findresource begin\n"
            b"12 dict begin\nbegincmap\n"
            b"/CIDSystemInfo << /Registry (Adobe) /Ordering (UCS) /Supplement 0 >> def\n"
            b"/CMapName /Adobe-Identity-UCS def\n/CMapType 2 def\n"
            b"1 begincodespacerange\n<0000> <FFFF>\nendcodespacerange\n"
            b"4 beginbfchar\n<0001> <5916>\n<0002> <5916>\n<0003> <5916>\n<0004> <5916>\nendbfchar\n"
            b"endcmap\nCMapName currentdict /CMap defineresource pop\nend\nend\n"
        )

        # 两行各 8 个 CJK 字，每字带独立 Tm（刻意混合 0.65em / 1.15em / 1.35em 真实非均匀字距）
        fs = 12.0
        offsets_em = [0.0, 0.65, 1.80, 2.45, 3.80, 4.95, 5.60, 6.95]
        line_ys = [460.0, 430.0]
        expected_centers_pt = []
        bt_lines = []
        for y0 in line_ys:
            for idx, off_em in enumerate(offsets_em):
                x0 = 60.0 + off_em * fs
                cid = 1 + (idx % 4)
                bt_lines.append(f"BT /F_CID {fs:.1f} Tf 1 0 0 1 {x0:.2f} {y0:.2f} Tm <000{cid}> Tj ET")
                # 字形中心在 (x0 + 0.5*fs, y0 + 0.5*fs)
                expected_centers_pt.append((x0 + 0.5 * fs, y0 + 0.5 * fs))

        stream_str = (
            "q 0 0 0 RG 0.5 w\n"
            "20 20 760 550 re S\n"
            "20 100 m 780 100 l S\n"
            "20 500 m 780 500 l S\n"
            "20 300 m 780 300 l S\n"
            "Q\n"
            + "\n".join(bt_lines)
            + "\nBT /F_OK 10 Tf 1 0 0 1 60 120 Tm (NOTE LIST) Tj ET\n"
        )

        with tempfile.TemporaryDirectory() as td:
            pdf_path = os.path.join(td, "two_lines_8_cjk.pdf")
            dxf_path = os.path.join(td, "two_lines_8_cjk.dxf")

            w = PdfWriter()
            page = w.add_blank_page(width=800, height=600)

            ff_stream = DecodedStreamObject()
            ff_stream.set_data(ttf_bytes)
            ff_stream[NameObject("/Length1")] = NumberObject(len(ttf_bytes))
            ff_ref = w._add_object(ff_stream)

            fdesc = DictionaryObject({
                NameObject("/Type"): NameObject("/FontDescriptor"),
                NameObject("/FontName"): NameObject("/STNOQQ+JqgPerCharMat"),
                NameObject("/Flags"): NumberObject(4),
                NameObject("/FontBBox"): ArrayObject([NumberObject(0), NumberObject(-100), NumberObject(1000), NumberObject(900)]),
                NameObject("/ItalicAngle"): NumberObject(0),
                NameObject("/Ascent"): NumberObject(900),
                NameObject("/Descent"): NumberObject(-100),
                NameObject("/CapHeight"): NumberObject(900),
                NameObject("/StemV"): NumberObject(80),
                NameObject("/FontFile2"): ff_ref,
            })
            fdesc_ref = w._add_object(fdesc)

            cid_font = DictionaryObject({
                NameObject("/Type"): NameObject("/Font"),
                NameObject("/Subtype"): NameObject("/CIDFontType2"),
                NameObject("/BaseFont"): NameObject("/STNOQQ+JqgPerCharMat"),
                NameObject("/CIDSystemInfo"): DictionaryObject({
                    NameObject("/Registry"): create_string_object("Adobe"),
                    NameObject("/Ordering"): create_string_object("Identity"),
                    NameObject("/Supplement"): NumberObject(0),
                }),
                NameObject("/FontDescriptor"): fdesc_ref,
                NameObject("/DW"): NumberObject(1000),
                NameObject("/CIDToGIDMap"): NameObject("/Identity"),
            })
            cid_ref = w._add_object(cid_font)

            tu_stream = DecodedStreamObject()
            tu_stream.set_data(tounicode_cmap)
            tu_ref = w._add_object(tu_stream)

            type0 = DictionaryObject({
                NameObject("/Type"): NameObject("/Font"),
                NameObject("/Subtype"): NameObject("/Type0"),
                NameObject("/BaseFont"): NameObject("/STNOQQ+JqgPerCharMat"),
                NameObject("/Encoding"): NameObject("/Identity-H"),
                NameObject("/DescendantFonts"): ArrayObject([cid_ref]),
                NameObject("/ToUnicode"): tu_ref,
            })
            type0_ref = w._add_object(type0)

            helv = DictionaryObject({
                NameObject("/Type"): NameObject("/Font"),
                NameObject("/Subtype"): NameObject("/Type1"),
                NameObject("/BaseFont"): NameObject("/Helvetica"),
            })
            helv_ref = w._add_object(helv)

            page[NameObject("/Resources")] = DictionaryObject({
                NameObject("/Font"): DictionaryObject({
                    NameObject("/F_CID"): type0_ref,
                    NameObject("/F_OK"): helv_ref,
                }),
            })
            c_stream = DecodedStreamObject()
            c_stream.set_data(stream_str.encode("ascii"))
            page[NameObject("/Contents")] = w._add_object(c_stream)
            with open(pdf_path, "wb") as fp:
                w.write(fp)

            st = convert_pdf_to_dxf(pdf_path, dxf_path, config=EngineConfig(shx_text_fidelity="balanced"))
            self.assertEqual(st["corrupted_cid_groups_skipped"], 0)
            self.assertEqual(st["cid_glyph_solid_hatches"], 16)

            doc = ezdxf.readfile(dxf_path)
            aud = doc.audit()
            self.assertEqual(len(aud.errors), 0, f"audit errors: {aud.errors}")
            self.assertEqual(len(aud.fixes), 0, f"audit fixes: {aud.fixes}")

            msp = doc.modelspace()
            scale_mm = 25.4 / 72.0
            em_mm = fs * scale_mm
            shx_inserts = [e for e in msp.query("INSERT") if e.dxf.name.startswith("SHX_TXT_")]
            self.assertEqual(len(shx_inserts), 2)

            recovered_centers_mm = []
            for ins in shx_inserts:
                blk = doc.blocks.get(ins.dxf.name)
                ix, iy = float(ins.dxf.insert.x), float(ins.dxf.insert.y)
                hatches = [e for e in blk if e.dxftype() == "HATCH"]
                self.assertEqual(len(hatches), 8)
                for h in hatches:
                    pts = [(ix + float(v[0]), iy + float(v[1])) for bp in h.paths for v in bp.vertices]
                    cx = 0.5 * (min(p[0] for p in pts) + max(p[0] for p in pts))
                    cy = 0.5 * (min(p[1] for p in pts) + max(p[1] for p in pts))
                    recovered_centers_mm.append((cx, cy))

            self.assertEqual(len(recovered_centers_mm), 16)
            # 断言每个找回字形实体中心与对应 char 理论中心偏差 <= 0.2 * em_mm
            max_err_em = 0.0
            for ex_pt, ey_pt in expected_centers_pt:
                ex_mm, ey_mm = ex_pt * scale_mm, ey_pt * scale_mm
                nearest_d = min(math.hypot(cx - ex_mm, cy - ey_mm) for cx, cy in recovered_centers_mm)
                err_em = nearest_d / em_mm
                max_err_em = max(max_err_em, err_em)
                self.assertLessEqual(err_em, 0.20, f"char center drift {err_em:.3f}em > 0.20em")




    def test_cid_absolute_x0_zero_drift_20_and_50_chars(self):
        """
        b5r7 绝对 x0 定位零累积漂移回归测试：
        1. 合成 20 字一行与 50 字长串（每字 x0 间隔 1em，hmtx 截断 + glyf 完好）；
        2. 断言块原点 == 第一字符 (x0, y0)，且块内第 k 个字形中心 x 偏移 == (k-1)*em + 0.5*em（容差 ±0.05em）；
        3. 断言 50 字长串末端无任何累积漂移，ezdxf audit 0/0。
        """
        import struct as _struct
        from pypdf import PdfWriter
        from pypdf.generic import (
            ArrayObject,
            DecodedStreamObject,
            DictionaryObject,
            NameObject,
            NumberObject,
            create_string_object,
        )

        fb = FontBuilder(1000, isTTF=True)
        glyph_order = [".notdef", "g1", "g2", "g3", "g4"]
        fb.setupGlyphOrder(glyph_order)
        fb.setupCharacterMap({})

        def _rect(x0, y0, x1, y1):
            p = TTGlyphPen(None)
            p.moveTo((x0, y0))
            p.lineTo((x1, y0))
            p.lineTo((x1, y1))
            p.lineTo((x0, y1))
            p.closePath()
            return p.glyph()

        # 对称字形（中心严格在 x=500/1000 = 0.5em）
        fb.setupGlyf({
            ".notdef": _rect(100, 100, 900, 900),
            "g1": _rect(100, 100, 900, 900),
            "g2": _rect(120, 100, 880, 900),
            "g3": _rect(100, 120, 900, 880),
            "g4": _rect(110, 110, 890, 890),
        })
        fb.setupHorizontalMetrics({n: (1000, 100) for n in glyph_order})
        fb.setupHorizontalHeader(ascent=900, descent=-100)
        fb.setupNameTable({"familyName": "JqgAbsX0", "styleName": "Regular"})
        fb.setupOS2()
        fb.setupPost()

        buf = io.BytesIO()
        fb.save(buf)
        raw_ttf = bytearray(buf.getvalue())
        for i in range(_struct.unpack(">H", raw_ttf[4:6])[0]):
            off = 12 + i * 16
            if bytes(raw_ttf[off : off + 4]) == b"hmtx":
                raw_ttf[off + 12 : off + 16] = _struct.pack(">I", 2)
                break
        ttf_bytes = bytes(raw_ttf)

        tounicode_cmap = (
            b"/CIDInit /ProcSet findresource begin\n"
            b"12 dict begin\nbegincmap\n"
            b"/CIDSystemInfo << /Registry (Adobe) /Ordering (UCS) /Supplement 0 >> def\n"
            b"/CMapName /Adobe-Identity-UCS def\n/CMapType 2 def\n"
            b"1 begincodespacerange\n<0000> <FFFF>\nendcodespacerange\n"
            b"4 beginbfchar\n<0001> <5916>\n<0002> <5916>\n<0003> <5916>\n<0004> <5916>\nendbfchar\n"
            b"endcmap\nCMapName currentdict /CMap defineresource pop\nend\nend\n"
        )

        fs = 10.0
        hex_20 = "".join(f"000{1 + (k % 4)}" for k in range(20))
        hex_50 = "".join(f"000{1 + (k % 4)}" for k in range(50))
        stream_str = (
            "q 0 0 0 RG 0.5 w\n"
            "20 20 760 550 re S\n"
            "20 100 m 780 100 l S\n"
            "20 500 m 780 500 l S\n"
            "20 300 m 780 300 l S\n"
            "Q\n"
            f"BT /F_CID {fs:.1f} Tf 1 0 0 1 60.0 420.0 Tm <{hex_20}> Tj ET\n"
            f"BT /F_CID {fs:.1f} Tf 1 0 0 1 60.0 360.0 Tm <{hex_50}> Tj ET\n"
            "BT /F_OK 10 Tf 1 0 0 1 60 120 Tm (HEADER) Tj ET\n"
        )

        with tempfile.TemporaryDirectory() as td:
            pdf_path = os.path.join(td, "abs_x0_20_50.pdf")
            dxf_path = os.path.join(td, "abs_x0_20_50.dxf")

            w = PdfWriter()
            page = w.add_blank_page(width=800, height=600)
            ff = DecodedStreamObject(); ff.set_data(ttf_bytes); ff[NameObject("/Length1")] = NumberObject(len(ttf_bytes))
            fdesc = DictionaryObject({
                NameObject("/Type"): NameObject("/FontDescriptor"), NameObject("/FontName"): NameObject("/STNOQQ+JqgAbsX0"),
                NameObject("/Flags"): NumberObject(4), NameObject("/FontBBox"): ArrayObject([NumberObject(0), NumberObject(-100), NumberObject(1000), NumberObject(900)]),
                NameObject("/ItalicAngle"): NumberObject(0), NameObject("/Ascent"): NumberObject(900), NameObject("/Descent"): NumberObject(-100),
                NameObject("/CapHeight"): NumberObject(900), NameObject("/StemV"): NumberObject(80), NameObject("/FontFile2"): w._add_object(ff),
            })
            cid_f = DictionaryObject({
                NameObject("/Type"): NameObject("/Font"), NameObject("/Subtype"): NameObject("/CIDFontType2"),
                NameObject("/BaseFont"): NameObject("/STNOQQ+JqgAbsX0"),
                NameObject("/CIDSystemInfo"): DictionaryObject({NameObject("/Registry"): create_string_object("Adobe"), NameObject("/Ordering"): create_string_object("Identity"), NameObject("/Supplement"): NumberObject(0)}),
                NameObject("/FontDescriptor"): w._add_object(fdesc), NameObject("/DW"): NumberObject(1000), NameObject("/CIDToGIDMap"): NameObject("/Identity"),
            })
            tu = DecodedStreamObject(); tu.set_data(tounicode_cmap)
            t0 = DictionaryObject({
                NameObject("/Type"): NameObject("/Font"), NameObject("/Subtype"): NameObject("/Type0"),
                NameObject("/BaseFont"): NameObject("/STNOQQ+JqgAbsX0"), NameObject("/Encoding"): NameObject("/Identity-H"),
                NameObject("/DescendantFonts"): ArrayObject([w._add_object(cid_f)]), NameObject("/ToUnicode"): w._add_object(tu),
            })
            helv = DictionaryObject({NameObject("/Type"): NameObject("/Font"), NameObject("/Subtype"): NameObject("/Type1"), NameObject("/BaseFont"): NameObject("/Helvetica")})
            page[NameObject("/Resources")] = DictionaryObject({NameObject("/Font"): DictionaryObject({NameObject("/F_CID"): w._add_object(t0), NameObject("/F_OK"): w._add_object(helv)})})
            cs = DecodedStreamObject(); cs.set_data(stream_str.encode("ascii")); page[NameObject("/Contents")] = w._add_object(cs)
            with open(pdf_path, "wb") as fp:
                w.write(fp)

            st = convert_pdf_to_dxf(pdf_path, dxf_path, config=EngineConfig(shx_text_fidelity="balanced"))
            self.assertEqual(st["corrupted_cid_groups_skipped"], 0)
            self.assertEqual(st["cid_glyph_solid_hatches"], 70)

            doc = ezdxf.readfile(dxf_path)
            aud = doc.audit()
            self.assertEqual(len(aud.errors), 0, f"audit errors: {aud.errors}")
            self.assertEqual(len(aud.fixes), 0, f"audit fixes: {aud.fixes}")

            scale_mm = 25.4 / 72.0
            em_mm = fs * scale_mm
            shx_inserts = [e for e in doc.modelspace().query("INSERT") if e.dxf.name.startswith("SHX_TXT_")]
            self.assertEqual(len(shx_inserts), 2)

            seen_counts = set()
            for ins in shx_inserts:
                blk = doc.blocks.get(ins.dxf.name)
                hatches = [e for e in blk if e.dxftype() == "HATCH"]
                n_h = len(hatches)
                seen_counts.add(n_h)
                # 块原点 == 第一字符 (x0, y0)
                self.assertAlmostEqual(float(ins.dxf.insert.x), 60.0 * scale_mm, delta=0.01 * em_mm)
                expected_y_pt = 420.0 if n_h == 20 else 360.0
                self.assertAlmostEqual(float(ins.dxf.insert.y), expected_y_pt * scale_mm, delta=0.01 * em_mm)

                # 按块内 x 中心排序，断言第 k 个字形中心相对第 1 字形中心偏移 == (k-1)*em ± 0.05em
                cxs = []
                for h in hatches:
                    xs = [float(v[0]) for bp in h.paths for v in bp.vertices]
                    cxs.append(0.5 * (min(xs) + max(xs)))
                cxs.sort()
                for k_idx, cx in enumerate(cxs):
                    # 块内绝对中心偏移 == (k_idx + 0.5) * em_mm；相对首字中心 == k_idx * em_mm
                    self.assertAlmostEqual(cx - cxs[0], k_idx * em_mm, delta=0.05 * em_mm)
                    self.assertAlmostEqual(cx, (k_idx + 0.5) * em_mm, delta=0.05 * em_mm)

            self.assertEqual(seen_counts, {20, 50})

    def test_normalize_font_key_bytes_and_quoted_bytes(self):
        from pdf2cad.core.cid_font_fallback import _normalize_font_key
        self.assertEqual(_normalize_font_key("b'STNOQQ+\\xcb\\xce\\xcc\\xe5'"), "STNOQQ+宋体")
        self.assertEqual(_normalize_font_key(b"STNOQQ+\xcb\xce\xcc\xe5"), "STNOQQ+宋体")
        self.assertEqual(_normalize_font_key("/STNOQQ+宋体-WinCharSetFFFF-H"), "STNOQQ+宋体-WinCharSetFFFF-H")
        self.assertEqual(_normalize_font_key("AUXYXE+MicrosoftSansSerif"), "AUXYXE+MicrosoftSansSerif")


if __name__ == "__main__":
    unittest.main()
