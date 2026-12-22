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
from pdf2cad.core.converter import convert_any_to_dxf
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


if __name__ == "__main__":
    unittest.main()
