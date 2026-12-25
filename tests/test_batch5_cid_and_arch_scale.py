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
    detect_untrusted_cid_fonts,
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
        "g4": _tri_glyph((100, 800), (850, 800), (475, 100)),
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


if __name__ == "__main__":
    unittest.main()
