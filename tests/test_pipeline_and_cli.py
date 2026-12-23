# -*- coding: utf-8 -*-
"""端到端管线、CLI 参数、图层命名与扫描版 PDF 拒绝逻辑测试。"""
import io
import os
import subprocess
import sys
import tempfile
import unittest

from pypdf import PdfWriter
from pypdf.generic import DecodedStreamObject, NameObject

from pdf2cad.core.config import EngineConfig
import math
from pdf2cad.core.annotations import assemble_all_annotations
from pdf2cad.core.converter import convert_any_to_dxf, convert_batch_to_dxf
from pdf2cad.core.geometry import fit_circle_or_arc, is_degenerate_collinear_loop
from pdf2cad.ocr.recognizer import UniversalTextRecognizer
from pdf2cad.version import __version__


def _create_minimal_vector_pdf(path, stream_bytes: bytes):
    writer = PdfWriter()
    page = writer.add_blank_page(width=595, height=842)
    stream = DecodedStreamObject()
    stream.set_data(stream_bytes)
    page[NameObject("/Contents")] = writer._add_object(stream)
    with open(path, "wb") as f:
        writer.write(f)


class TestPipelineAndCLI(unittest.TestCase):
    def test_scanned_or_empty_pdf_rejected(self):
        with tempfile.TemporaryDirectory() as td:
            pdf_path = os.path.join(td, "empty.pdf")
            out_path = os.path.join(td, "empty.dxf")
            _create_minimal_vector_pdf(pdf_path, b"")
            with self.assertRaises(ValueError):
                convert_any_to_dxf(pdf_path, out_path, config=EngineConfig())

    def test_non_pdf_rejected(self):
        with tempfile.TemporaryDirectory() as td:
            img_path = os.path.join(td, "scan.png")
            with open(img_path, "wb") as f:
                f.write(b"\x89PNG\r\n\x1a\n")
            with self.assertRaises(ValueError):
                convert_any_to_dxf(img_path, os.path.join(td, "out.dxf"), config=EngineConfig())

    def test_end_to_end_vector_pdf_r12_and_r2000(self):
        # 构造一个纯矢量 PDF（矩形 + 若干线段，无 BT 文本，同时覆盖跳过 pdfplumber 的快路径）
        content = (
            b"0 0 0 RG\n"
            b"10 10 200 100 re S\n"
            b"10 10 m 210 110 l S\n"
            b"10 110 m 210 10 l S\n"
            b"50 50 m 150 50 l S\n"
            b"50 80 m 150 80 l S\n"
            b"50 50 m 50 80 l S\n"
        )
        with tempfile.TemporaryDirectory() as td:
            pdf_path = os.path.join(td, "vec.pdf")
            _create_minimal_vector_pdf(pdf_path, content)
            for lw, naming in ((False, "zh"), (True, "en"), (False, "bilingual")):
                out_path = os.path.join(td, f"out_{lw}_{naming}.dxf")
                res = convert_any_to_dxf(
                    pdf_path,
                    out_path,
                    config=EngineConfig(use_lwpolyline=lw, standard_layers=True, layer_naming=naming),
                )
                self.assertEqual(res["version"], __version__)
                self.assertEqual(res["pages_processed"], 1)
                self.assertTrue(os.path.isfile(out_path))
                self.assertGreater(os.path.getsize(out_path), 100)

    def test_cli_version_and_conversion(self):
        proc = subprocess.run(
            [sys.executable, "-m", "pdf2cad", "--version"],
            capture_output=True,
            text=True,
            check=True,
        )
        self.assertIn(__version__, proc.stdout)

    def test_cli_dxf_version_default_and_overrides(self):
        content = (
            b"0 0 0 RG\n"
            b"10 10 200 100 re S\n"
            b"10 10 m 210 110 l S\n"
            b"10 110 m 210 10 l S\n"
            b"50 50 m 150 50 l S\n"
            b"50 80 m 150 80 l S\n"
            b"50 50 m 50 80 l S\n"
        )
        with tempfile.TemporaryDirectory() as td:
            pdf_path = os.path.join(td, "sample.pdf")
            _create_minimal_vector_pdf(pdf_path, content)

            # 默认输出应为 AC1032 (UTF-8)
            out_default = os.path.join(td, "out_default.dxf")
            proc_def = subprocess.run(
                [sys.executable, "-m", "pdf2cad", pdf_path, "-o", out_default],
                capture_output=True,
                text=True,
                check=True,
            )
            self.assertIn('"dxf_version": "AC1032"', proc_def.stdout)
            self.assertIn("AC1032", open(out_default, "r", encoding="utf-8").read())

            # 显式 AC1015 与旧 --lwpolyline 兼容
            out_r2000 = os.path.join(td, "out_r2000.dxf")
            proc_r2000 = subprocess.run(
                [sys.executable, "-m", "pdf2cad", pdf_path, "-o", out_r2000, "--dxf-version", "AC1015", "--lwpolyline"],
                capture_output=True,
                text=True,
                check=True,
            )
            self.assertIn('"dxf_version": "AC1015"', proc_r2000.stdout)

            # 显式 AC1009 应提示旧格式兼容性风险
            out_r12 = os.path.join(td, "out_r12.dxf")
            proc_r12 = subprocess.run(
                [sys.executable, "-m", "pdf2cad", pdf_path, "-o", out_r12, "--dxf-version", "AC1009"],
                capture_output=True,
                text=True,
                check=True,
            )
            self.assertIn('"dxf_version": "AC1009"', proc_r12.stdout)
            self.assertIn("AC1009", proc_r12.stderr)



    def test_triangulated_thin_rect_solids_rejected_as_arrows(self):
        """回归测试：细长直角三角形（表格边框/粗线三角剖分）不得被误判为尺寸箭头并组装假 DIMENSION。"""
        # 构造一对相向的 40x1pt 细长直角三角形（模拟 Drawing1.pdf 边框剖分）
        fake_solids = [
            ("0", 7, [(0.0, 0.0), (40.0, 0.0), (40.0, 1.0)], 0),
            ("0", 7, [(100.0, 0.0), (60.0, 0.0), (60.0, 1.0)], 1),
        ]
        # 同时构造一对合法的 3:1 等腰尺寸箭头（长度 9pt，底宽 3pt）
        real_solids = [
            ("DIM", 2, [(10.0, 50.0), (19.0, 51.5), (19.0, 48.5)], 10),
            ("DIM", 2, [(90.0, 50.0), (81.0, 51.5), (81.0, 48.5)], 11),
        ]
        rec = UniversalTextRecognizer(EngineConfig())
        _, _, _, dims_fake, _, _, _, _ = assemble_all_annotations(fake_solids, [], [], rec)
        self.assertEqual(len(dims_fake), 0, "细长直角三角形不应被组装为假 DIMENSION")
        _, _, _, dims_real, _, _, _, _ = assemble_all_annotations(real_solids, [], [], rec)
        self.assertEqual(len(dims_real), 1, "合法 3:1 等腰箭头应正常组装为原生 DIMENSION")

    def test_geometry_collinear_and_closed_form_circle_fit(self):
        """验证 O(N) 共线环检测与闭式 2x2 圆拟合的精度。"""
        pts_line = [(float(i), 2.0 * i + 1.0) for i in range(200)] + [(float(199 - i), 2.0 * (199 - i) + 1.0) for i in range(200)]
        pair = is_degenerate_collinear_loop(pts_line, tol=1e-2)
        self.assertIsNotNone(pair)
        d = math.hypot(pair[1][0] - pair[0][0], pair[1][1] - pair[0][1])
        self.assertAlmostEqual(d, math.hypot(199.0, 398.0), places=3)

        cx0, cy0, r0 = 35.5, -12.25, 18.0
        circle_pts = [
            (cx0 + r0 * math.cos(2.0 * math.pi * k / 24), cy0 + r0 * math.sin(2.0 * math.pi * k / 24))
            for k in range(25)
        ]
        fit = fit_circle_or_arc(circle_pts, layer_name="轮廓", is_closed_hint=True)
        self.assertIsNotNone(fit)
        self.assertEqual(fit[0], "CIRCLE")
        self.assertAlmostEqual(fit[1], cx0, places=3)
        self.assertAlmostEqual(fit[2], cy0, places=3)
        self.assertAlmostEqual(fit[3], r0, places=3)

    def test_batch_parallel_conversion_and_cli_jobs(self):
        """验证多文件批量并行转换（convert_batch_to_dxf 与 CLI --jobs）输出完整且与顺序一致。"""
        content = (
            b"0 0 0 RG\n"
            b"10 10 200 100 re S\n"
            b"10 10 m 210 110 l S\n"
            b"10 110 m 210 10 l S\n"
            b"50 50 m 150 50 l S\n"
            b"50 80 m 150 80 l S\n"
            b"50 50 m 50 80 l S\n"
        )
        with tempfile.TemporaryDirectory() as td:
            p1 = os.path.join(td, "a.pdf")
            p2 = os.path.join(td, "b.pdf")
            _create_minimal_vector_pdf(p1, content)
            _create_minimal_vector_pdf(p2, content)
            o1 = os.path.join(td, "a.dxf")
            o2 = os.path.join(td, "b.dxf")
            res = convert_batch_to_dxf([(p1, o1), (p2, o2)], config=EngineConfig(), workers=2)
            self.assertEqual(len(res), 2)
            self.assertTrue(os.path.isfile(o1) and os.path.isfile(o2))
            self.assertEqual(res[0]["stats"]["lines"], res[1]["stats"]["lines"])

            out_dir = os.path.join(td, "cli_out")
            os.makedirs(out_dir, exist_ok=True)
            proc = subprocess.run(
                [sys.executable, "-m", "pdf2cad", p1, p2, "-o", out_dir, "--jobs", "2"],
                capture_output=True,
                text=True,
                check=True,
            )
            self.assertIn('"batch_count": 2', proc.stdout)


if __name__ == "__main__":
    unittest.main()
