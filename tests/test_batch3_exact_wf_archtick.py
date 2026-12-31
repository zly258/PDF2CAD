# -*- coding: utf-8 -*-
"""Batch 3 (v1.1.8-b3) 单元测试：
1) exact 模式 SHX 词簇 BLOCK + INSERT 打包、重复词簇 deduplicate 复用、展开零坐标漂移与 --no-shx-block-exact 回退；
2) PDF 内嵌文字自适应 width_factor（DXF 组码 41）区间钳位与单字/窄符号保护；
3) 建筑 45° 斜线标注专用 ARCH_TICK DIMSTYLE 声明、DIMENSION 绑定与三版本 ezdxf audit 0/0。
"""
import math
import os
import tempfile
import unittest

import ezdxf
from pypdf import PdfWriter
from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject

from pdf2cad.cli import main as cli_main
from pdf2cad.core.config import EngineConfig
from pdf2cad.core.converter import convert_pdf_to_dxf
from pdf2cad.core.dxf_writer import write_standard_dxf
from pdf2cad.core.encoding import PT_TO_MM, get_text_width_factor, with_style
from pdf2cad.core.text_extract import compute_adaptive_width_factor


def _write_pdf_with_stream(pdf_path, stream_text, width=600, height=400, add_font=True):
    writer = PdfWriter()
    page = writer.add_blank_page(width=width, height=height)
    if add_font:
        font_dict = DictionaryObject({
            NameObject("/Type"): NameObject("/Font"),
            NameObject("/Subtype"): NameObject("/Type1"),
            NameObject("/BaseFont"): NameObject("/Helvetica"),
        })
        page[NameObject("/Resources")] = DictionaryObject({
            NameObject("/Font"): DictionaryObject({NameObject("/F1"): writer._add_object(font_dict)}),
        })
    stream = DecodedStreamObject()
    stream.set_data(stream_text.encode("latin-1"))
    page[NameObject("/Contents")] = writer._add_object(stream)
    with open(pdf_path, "wb") as f:
        writer.write(f)


def _shx_word_ab_ops(x0, y0):
    """在 (x0, y0) 处绘制一个 2 字符（6 条直线段）SHX 词簇（'A' + 'H'），字高 8pt。"""
    ops = [
        # 'A' (3 strokes)
        f"{x0:.4f} {y0:.4f} m {x0 + 2.5:.4f} {y0 + 8.0:.4f} l S",
        f"{x0 + 2.5:.4f} {y0 + 8.0:.4f} m {x0 + 5.0:.4f} {y0:.4f} l S",
        f"{x0 + 1.0:.4f} {y0 + 3.0:.4f} m {x0 + 4.0:.4f} {y0 + 3.0:.4f} l S",
        # 'H' (3 strokes)
        f"{x0 + 7.0:.4f} {y0:.4f} m {x0 + 7.0:.4f} {y0 + 8.0:.4f} l S",
        f"{x0 + 12.0:.4f} {y0:.4f} m {x0 + 12.0:.4f} {y0 + 8.0:.4f} l S",
        f"{x0 + 7.0:.4f} {y0 + 4.0:.4f} m {x0 + 12.0:.4f} {y0 + 4.0:.4f} l S",
    ]
    expected_segs = [
        ((x0, y0), (x0 + 2.5, y0 + 8.0)),
        ((x0 + 2.5, y0 + 8.0), (x0 + 5.0, y0)),
        ((x0 + 1.0, y0 + 3.0), (x0 + 4.0, y0 + 3.0)),
        ((x0 + 7.0, y0), (x0 + 7.0, y0 + 8.0)),
        ((x0 + 12.0, y0), (x0 + 12.0, y0 + 8.0)),
        ((x0 + 7.0, y0 + 4.0), (x0 + 12.0, y0 + 4.0)),
    ]
    return ops, expected_segs


def _shx_word_ef_ops(x0, y0):
    """在 (x0, y0) 处绘制一个不同拓扑的 2 字符（6 条直线段）SHX 词簇（'E' + 'T'），字高 8pt。"""
    ops = [
        # 'E' (4 strokes)
        f"{x0:.4f} {y0:.4f} m {x0:.4f} {y0 + 8.0:.4f} l S",
        f"{x0:.4f} {y0 + 8.0:.4f} m {x0 + 4.5:.4f} {y0 + 8.0:.4f} l S",
        f"{x0:.4f} {y0 + 4.0:.4f} m {x0 + 3.5:.4f} {y0 + 4.0:.4f} l S",
        f"{x0:.4f} {y0:.4f} m {x0 + 4.5:.4f} {y0:.4f} l S",
        # 'T' (2 strokes)
        f"{x0 + 6.5:.4f} {y0 + 8.0:.4f} m {x0 + 11.5:.4f} {y0 + 8.0:.4f} l S",
        f"{x0 + 9.0:.4f} {y0:.4f} m {x0 + 9.0:.4f} {y0 + 8.0:.4f} l S",
    ]
    expected_segs = [
        ((x0, y0), (x0, y0 + 8.0)),
        ((x0, y0 + 8.0), (x0 + 4.5, y0 + 8.0)),
        ((x0, y0 + 4.0), (x0 + 3.5, y0 + 4.0)),
        ((x0, y0), (x0 + 4.5, y0)),
        ((x0 + 6.5, y0 + 8.0), (x0 + 11.5, y0 + 8.0)),
        ((x0 + 9.0, y0), (x0 + 9.0, y0 + 8.0)),
    ]
    return ops, expected_segs


class TestBatch3ExactShxBlocks(unittest.TestCase):
    def test_exact_shx_block_grouping_dedup_zero_drift_and_fallback(self):
        """exact 模式默认打包 SHX_TXT_* BLOCK + INSERT，重复词簇复用定义、展开坐标零漂移，关闭开关时回退散线。"""
        ops = [
            # 外框轮廓（4 条边）
            "0 0 0 RG 0.5 w",
            "20 20 m 560 20 l S",
            "560 20 m 560 360 l S",
            "560 360 m 20 360 l S",
            "20 360 m 20 20 l S",
            # 内嵌文字（确认不回归）
            "BT /F1 10 Tf 1 0 0 1 40 330 Tm (EMBEDDED_OK) Tj ET",
            "0 1 0 RG 0.25 w",
        ]
        # 3 个词簇：前 2 个完全相同（'AH' 在两处重复），第 3 个不同（'ET'）
        ops1, segs1 = _shx_word_ab_ops(60.0, 220.0)
        ops2, segs2 = _shx_word_ab_ops(260.0, 220.0)
        ops3, segs3 = _shx_word_ef_ops(60.0, 120.0)
        ops.extend(ops1 + ops2 + ops3)
        all_expected_mm = [
            ((p0[0] * PT_TO_MM, p0[1] * PT_TO_MM), (p1[0] * PT_TO_MM, p1[1] * PT_TO_MM))
            for p0, p1 in (segs1 + segs2 + segs3)
        ]

        with tempfile.TemporaryDirectory() as td:
            pdf_path = os.path.join(td, "shx_blocks.pdf")
            dxf_blk = os.path.join(td, "out_blk.dxf")
            dxf_loose = os.path.join(td, "out_loose.dxf")
            _write_pdf_with_stream(pdf_path, "\n".join(ops))

            # 1) 默认 shx_block_exact=True
            stats_blk = convert_pdf_to_dxf(
                pdf_path, dxf_blk, config=EngineConfig(shx_text_fidelity="exact", standard_layers=True)
            )
            self.assertTrue(stats_blk["shx_block_exact"])
            self.assertEqual(stats_blk["exact_shx_strokes"], 18)
            self.assertEqual(stats_blk["exact_shx_blocks"], 3)
            rep = stats_blk["quality"]["text_representation"]
            self.assertEqual(rep["candidate_outline_strokes_preserved"], 18)
            self.assertEqual(rep["outline_block_references"], 3)
            self.assertTrue(rep["outline_is_not_recognized_text"])
            self.assertTrue(any("不是已识别的可编辑文字" in w for w in stats_blk["warnings"]))

            doc_blk = ezdxf.readfile(dxf_blk)
            aud_blk = doc_blk.audit()
            self.assertEqual(len(aud_blk.errors), 0)
            self.assertEqual(len(aud_blk.fixes), 0)

            msp_blk = doc_blk.modelspace()
            shx_inserts = [ins for ins in msp_blk.query("INSERT") if ins.dxf.name.startswith("SHX_TXT_")]
            self.assertEqual(len(shx_inserts), 3)
            # 重复的 2 个 'AH' 词簇必须共享同一个块定义，3 个 INSERT 只对应 2 个唯一 BLOCK 定义
            unique_names = {ins.dxf.name for ins in shx_inserts}
            self.assertEqual(len(unique_names), 2, f"重复 SHX 词簇未 deduplicate: {[i.dxf.name for i in shx_inserts]}")
            for ins in shx_inserts:
                self.assertEqual(ins.dxf.layer, "文字")

            # 模型空间散线数量不包含 SHX 笔画（仅剩外框等非文字线段）
            loose_lines_blk = len(list(msp_blk.query("LINE")))
            self.assertEqual(len(list(msp_blk.query('LINE[layer=="文字"]'))), 0)

            # 展开全部 SHX_TXT_* INSERT，验证坐标零漂移（<= 1e-4 mm）
            unpacked_segs = []
            for ins in shx_inserts:
                for ve in ins.virtual_entities():
                    self.assertEqual(ve.dxftype(), "LINE")
                    self.assertEqual(ve.dxf.layer, "文字")
                    unpacked_segs.append(
                        ((float(ve.dxf.start.x), float(ve.dxf.start.y)), (float(ve.dxf.end.x), float(ve.dxf.end.y)))
                    )
            self.assertEqual(len(unpacked_segs), len(all_expected_mm))

            max_drift = 0.0
            for exp_a, exp_b in all_expected_mm:
                best = min(
                    min(
                        max(math.hypot(exp_a[0] - ua[0], exp_a[1] - ua[1]), math.hypot(exp_b[0] - ub[0], exp_b[1] - ub[1])),
                        max(math.hypot(exp_a[0] - ub[0], exp_a[1] - ub[1]), math.hypot(exp_b[0] - ua[0], exp_b[1] - ua[1])),
                    )
                    for ua, ub in unpacked_segs
                )
                max_drift = max(max_drift, best)
            self.assertLessEqual(max_drift, 1e-4, f"SHX 块展开坐标漂移过大: {max_drift:.6f} mm")

            # 2) shx_block_exact=False 回退散线行为
            stats_loose = convert_pdf_to_dxf(
                pdf_path,
                dxf_loose,
                config=EngineConfig(shx_text_fidelity="exact", shx_block_exact=False, standard_layers=True),
            )
            self.assertFalse(stats_loose["shx_block_exact"])
            self.assertEqual(stats_loose["exact_shx_strokes"], 18)
            self.assertEqual(stats_loose["exact_shx_blocks"], 0)

            doc_loose = ezdxf.readfile(dxf_loose)
            msp_loose = doc_loose.modelspace()
            loose_lines_old = len(list(msp_loose.query("LINE")))
            self.assertEqual(len(list(msp_loose.query('LINE[layer=="文字"]'))), 18)
            # 开启块打包后，散线数量显著下降（减少 18 条）
            self.assertEqual(loose_lines_old - loose_lines_blk, 18)
            # TEXT 数量不回归
            self.assertEqual(len(list(msp_blk.query("TEXT"))), len(list(msp_loose.query("TEXT"))))

    def test_cli_no_shx_block_exact_flag(self):
        """CLI `--no-shx-block-exact` 应关闭 exact 块打包并输出散线。"""
        ops = [
            "0 0 0 RG 0.5 w",
            "20 20 m 300 20 l S",
            "300 20 m 300 200 l S",
            "300 200 m 20 200 l S",
            "20 200 m 20 20 l S",
            "0 1 0 RG 0.25 w",
        ]
        ops1, _ = _shx_word_ab_ops(80.0, 100.0)
        ops.extend(ops1)

        with tempfile.TemporaryDirectory() as td:
            pdf_path = os.path.join(td, "cli_blk.pdf")
            dxf_path = os.path.join(td, "cli_loose.dxf")
            _write_pdf_with_stream(pdf_path, "\n".join(ops), add_font=False)

            cli_main([pdf_path, "-o", dxf_path, "--shx-exact", "--no-shx-block-exact"])
            doc = ezdxf.readfile(dxf_path)
            msp = doc.modelspace()
            shx_inserts = [ins for ins in msp.query("INSERT") if ins.dxf.name.startswith("SHX_TXT_")]
            self.assertEqual(len(shx_inserts), 0)
            self.assertEqual(len(list(msp.query('LINE[layer=="文字"]'))), 6)


class TestBatch3AdaptiveWidthFactor(unittest.TestCase):
    def test_compute_adaptive_width_factor_clamping_and_narrow_protection(self):
        # 压缩文字 -> 低于 0.78，极度压缩钳位在 0.55
        wf_condensed = compute_adaptive_width_factor("施工图设计总说明", actual_span=32.0, h_eff=6.2)
        self.assertGreaterEqual(wf_condensed, 0.55)
        self.assertLess(wf_condensed, 0.78)

        wf_ultra_narrow = compute_adaptive_width_factor("施工图设计总说明", actual_span=10.0, h_eff=6.2)
        self.assertAlmostEqual(wf_ultra_narrow, 0.55, places=4)

        # 宽间距文字 -> 高于 0.78，极宽钳位在 1.05
        wf_wide = compute_adaptive_width_factor("ABCDEFGH", actual_span=80.0, h_eff=5.0)
        self.assertAlmostEqual(wf_wide, 1.05, places=4)

        # 单字符 / 极窄符号保护 -> 始终回退 0.78
        for ch in ("1", "I", ".", "A", "层", "1.", "I1", "||"):
            self.assertAlmostEqual(
                compute_adaptive_width_factor(ch, actual_span=1.0, h_eff=5.0),
                0.78,
                places=4,
                msg=f"窄字符/单字 {ch!r} 未受保护",
            )

    def test_embedded_pdf_text_width_factor_end_to_end(self):
        """端到端 PDF->DXF：水平压缩文本应写入较小的组码 41（[0.55, 1.05]），单字回退 0.78。"""
        ops = [
            "0 0 0 RG 0.5 w",
            "20 20 m 560 20 l S",
            "560 20 m 560 360 l S",
            "560 360 m 20 360 l S",
            "20 360 m 20 20 l S",
            # 水平压缩至 60% 的多字符文本（Tz = 60）
            "BT /F1 10 Tf 60 Tz 1 0 0 1 50 280 Tm (CONDENSED_LABEL) Tj ET",
            # 水平拉伸至 130% 的多字符文本（Tz = 130）
            "BT /F1 10 Tf 130 Tz 1 0 0 1 50 240 Tm (WIDE_LABEL_TEXT) Tj ET",
            # 单字窄字符 '1'（应受保护回退 0.78）
            "BT /F1 10 Tf 60 Tz 1 0 0 1 50 200 Tm (1) Tj ET",
        ]
        with tempfile.TemporaryDirectory() as td:
            pdf_path = os.path.join(td, "wf_sample.pdf")
            dxf_path = os.path.join(td, "wf_sample.dxf")
            _write_pdf_with_stream(pdf_path, "\n".join(ops))

            convert_pdf_to_dxf(pdf_path, dxf_path, config=EngineConfig(shx_text_fidelity="exact"))
            doc = ezdxf.readfile(dxf_path)
            aud = doc.audit()
            self.assertEqual(len(aud.errors), 0)
            self.assertEqual(len(aud.fixes), 0)

            by_txt = {t.dxf.text.strip(): float(t.dxf.width) for t in doc.modelspace().query("TEXT")}
            self.assertIn("CONDENSED_LABEL", by_txt)
            self.assertIn("WIDE_LABEL_TEXT", by_txt)
            self.assertIn("1", by_txt)

            self.assertGreaterEqual(by_txt["CONDENSED_LABEL"], 0.55)
            self.assertLessEqual(by_txt["CONDENSED_LABEL"], 1.05)
            self.assertGreaterEqual(by_txt["WIDE_LABEL_TEXT"], 0.55)
            self.assertLessEqual(by_txt["WIDE_LABEL_TEXT"], 1.05)
            self.assertLess(by_txt["CONDENSED_LABEL"], by_txt["WIDE_LABEL_TEXT"])
            self.assertAlmostEqual(by_txt["1"], 0.78, places=4)

    def test_dxf_writer_preserves_custom_and_default_width_factor(self):
        with tempfile.TemporaryDirectory() as td:
            dxf_path = os.path.join(td, "wf_direct.dxf")
            texts = [
                ("0", 7, "DEFAULT_WF", 10.0, 10.0, 3.5, 0.0),
                with_style(("0", 7, "CUSTOM_WF", 10.0, 20.0, 3.5, 0.0), width_factor=0.64),
            ]
            write_standard_dxf(dxf_path, ["0"], [], [], [], [], [], texts, dxf_version="AC1032")
            doc = ezdxf.readfile(dxf_path)
            aud = doc.audit()
            self.assertEqual(len(aud.errors), 0)
            self.assertEqual(len(aud.fixes), 0)
            by_txt = {t.dxf.text: float(t.dxf.width) for t in doc.modelspace().query("TEXT")}
            self.assertAlmostEqual(by_txt["DEFAULT_WF"], 0.78, places=4)
            self.assertAlmostEqual(by_txt["CUSTOM_WF"], 0.64, places=4)


class TestBatch3ArchTickDimstyle(unittest.TestCase):
    def test_arch_tick_dimstyle_all_dxf_versions_and_audit_zero(self):
        """AC1032 / AC1015 / AC1009 均需声明 ARCH_TICK DIMSTYLE 且斜线标注绑定到 ARCH_TICK，audit 0/0。"""
        dims = [
            {
                "kind": "LINEAR",
                "block_name": "*D1",
                "layer": "标注",
                "aci": 2,
                "t1": (10.0, 50.0),
                "t2": (110.0, 50.0),
                "defpoint1": (10.0, 20.0),
                "defpoint2": (110.0, 20.0),
                "text_mid": (60.0, 54.0),
                "text_ins": (56.0, 52.0),
                "text_height": 3.5,
                "arrow_len": 2.5,
                "text": "100",
                "dim_angle_deg": 0.0,
                "angle_deg": 0.0,
                "arrow1_pts": [(9.0, 49.0), (11.0, 51.0)],
                "arrow2_pts": [(109.0, 49.0), (111.0, 51.0)],
                "dim_lines": [((10.0, 50.0), (110.0, 50.0))],
                "ext_lines": [((10.0, 20.0), (10.0, 52.0)), ((110.0, 20.0), (110.0, 52.0))],
                "arcs": [],
                "extra_texts": [],
                "is_arch_tick": True,
                "dimstyle": "ARCH_TICK",
            },
            {
                "kind": "LINEAR",
                "block_name": "*D2",
                "layer": "标注",
                "aci": 2,
                "t1": (10.0, 80.0),
                "t2": (110.0, 80.0),
                "defpoint1": (10.0, 60.0),
                "defpoint2": (110.0, 60.0),
                "text_mid": (60.0, 84.0),
                "text_ins": (56.0, 82.0),
                "text_height": 3.5,
                "arrow_len": 2.5,
                "text": "100",
                "dim_angle_deg": 0.0,
                "angle_deg": 0.0,
                "arrow1_pts": [(10.0, 80.0), (12.5, 80.6), (12.5, 79.4)],
                "arrow2_pts": [(110.0, 80.0), (107.5, 80.6), (107.5, 79.4)],
                "dim_lines": [((10.0, 80.0), (110.0, 80.0))],
                "ext_lines": [((10.0, 60.0), (10.0, 82.0)), ((110.0, 60.0), (110.0, 82.0))],
                "arcs": [],
                "extra_texts": [],
                "is_arch_tick": False,
                "dimstyle": "STANDARD",
            },
        ]

        with tempfile.TemporaryDirectory() as td:
            for ver in ("AC1032", "AC1015", "AC1009"):
                dxf_path = os.path.join(td, f"dim_{ver}.dxf")
                write_standard_dxf(dxf_path, ["0", "标注"], [], [], [], [], [], [], dimensions_out=dims, dxf_version=ver)
                doc = ezdxf.readfile(dxf_path)
                aud = doc.audit()
                self.assertEqual(len(aud.errors), 0, f"{ver} audit errors: {aud.errors}")
                self.assertEqual(len(aud.fixes), 0, f"{ver} audit fixes: {aud.fixes}")
                self.assertIn("ARCH_TICK", doc.dimstyles, f"{ver} 缺少 ARCH_TICK DIMSTYLE")
                arch_ds = doc.dimstyles.get("ARCH_TICK")
                self.assertGreater(float(arch_ds.dxf.dimtsz), 0.0, f"{ver} ARCH_TICK 缺少正值 DIMTSZ")

                dim_ents = list(doc.modelspace().query("DIMENSION"))
                self.assertEqual(len(dim_ents), 2)
                styles = [de.dxf.dimstyle for de in dim_ents]
                self.assertIn("ARCH_TICK", styles)
                self.assertIn("STANDARD", styles)

    def test_end_to_end_architectural_45deg_tick_pdf_binds_arch_tick(self):
        """端到端建筑 45° 斜线标注 PDF -> DXF：原生 DIMENSION 自动绑定到 ARCH_TICK DIMSTYLE。"""
        ops = [
            "0 0 0 RG 0.5 w",
            # 外墙矩形轮廓
            "50 50 m 450 50 l S",
            "450 50 m 450 250 l S",
            "450 250 m 50 250 l S",
            "50 250 m 50 50 l S",
            # 建筑 45° 斜线标注（尺寸线 + 两条尺寸界线 + 两条 45° 斜线刻度 + 内嵌数值 3600）
            "0 1 1 RG 0.25 w",
            "100 280 m 300 280 l S",      # 尺寸线
            "100 250 m 100 290 l S",      # 左尺寸界线
            "300 250 m 300 290 l S",      # 右尺寸界线
            "97 277 m 103 283 l S",       # 左 45° 斜线刻度
            "297 277 m 303 283 l S",      # 右 45° 斜线刻度
            "BT /F1 9 Tf 1 0 0 1 188 286 Tm (3600) Tj ET",
        ]
        with tempfile.TemporaryDirectory() as td:
            pdf_path = os.path.join(td, "arch_tick_e2e.pdf")
            dxf_path = os.path.join(td, "arch_tick_e2e.dxf")
            _write_pdf_with_stream(pdf_path, "\n".join(ops))

            stats = convert_pdf_to_dxf(pdf_path, dxf_path, config=EngineConfig(shx_text_fidelity="exact"))
            self.assertGreaterEqual(stats["native_dimensions_assembled"], 1)

            doc = ezdxf.readfile(dxf_path)
            aud = doc.audit()
            self.assertEqual(len(aud.errors), 0)
            self.assertEqual(len(aud.fixes), 0)
            self.assertIn("ARCH_TICK", doc.dimstyles)

            dims = list(doc.modelspace().query("DIMENSION"))
            self.assertGreaterEqual(len(dims), 1)
            self.assertTrue(
                any(d.dxf.dimstyle == "ARCH_TICK" for d in dims),
                f"45° 建筑斜线标注未绑定 ARCH_TICK: {[d.dxf.dimstyle for d in dims]}",
            )


if __name__ == "__main__":
    unittest.main()
