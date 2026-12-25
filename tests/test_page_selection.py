# -*- coding: utf-8 -*-
"""多页 PDF 指定页转换功能测试（--pages / EngineConfig.pages）。"""
import os
import subprocess
import sys
import tempfile
import unittest

from pypdf import PdfWriter
from pypdf.generic import DecodedStreamObject, NameObject

from pdf2cad.core.config import EngineConfig, parse_page_selection
from pdf2cad.core.converter import convert_any_to_dxf

try:
    import ezdxf
except ImportError:
    ezdxf = None


def _create_multipage_vector_pdf(path, streams):
    writer = PdfWriter()
    for stream_bytes in streams:
        page = writer.add_blank_page(width=595, height=842)
        stream = DecodedStreamObject()
        stream.set_data(stream_bytes)
        page[NameObject("/Contents")] = writer._add_object(stream)
    with open(path, "wb") as f:
        writer.write(f)


def _page_stream(x0, y0, x1, y1):
    """生成含 6 条线段的矢量页面；坐标范围由 (x0,y0)-(x1,y1) 决定，便于区分页。"""
    segs = [
        f"{x0} {y0} m {x1} {y0} l S",
        f"{x1} {y0} m {x1} {y1} l S",
        f"{x1} {y1} m {x0} {y1} l S",
        f"{x0} {y1} m {x0} {y0} l S",
        f"{x0} {y0} m {x1} {y1} l S",
        f"{x0} {y1} m {x1} {y0} l S",
    ]
    return ("0 0 0 RG\n" + "\n".join(segs) + "\n").encode()


class TestPageSelectionParsing(unittest.TestCase):
    def test_none_or_empty_means_all_pages(self):
        self.assertEqual(parse_page_selection(None, 3), [0, 1, 2])
        self.assertEqual(parse_page_selection("", 3), [0, 1, 2])
        self.assertEqual(parse_page_selection("   ", 2), [0, 1])

    def test_single_list_range_and_dedup(self):
        self.assertEqual(parse_page_selection("2", 5), [1])
        self.assertEqual(parse_page_selection("1,3", 5), [0, 2])
        self.assertEqual(parse_page_selection("1,3-5", 5), [0, 2, 3, 4])
        self.assertEqual(parse_page_selection("3-1", 5), [0, 1, 2])
        self.assertEqual(parse_page_selection("2, 2, 1-2", 5), [0, 1])
        self.assertEqual(parse_page_selection("2，4", 5), [1, 3])

    def test_invalid_spec_raises(self):
        for bad in ("0", "6", "2-9", "abc", "1,,", "1-a", "-2"):
            with self.assertRaises(ValueError, msg=bad):
                parse_page_selection(bad, 5)


class TestMultiPageSelection(unittest.TestCase):
    def test_only_selected_page_is_converted(self):
        page1 = _page_stream(10, 10, 100, 100)
        page2 = _page_stream(200, 200, 500, 500)
        with tempfile.TemporaryDirectory() as td:
            pdf_path = os.path.join(td, "multi.pdf")
            _create_multipage_vector_pdf(pdf_path, [page1, page2])

            out_p2 = os.path.join(td, "p2.dxf")
            res2 = convert_any_to_dxf(pdf_path, out_p2, config=EngineConfig(pages="2"))
            self.assertEqual(res2["pages_processed"], 1)
            self.assertEqual(res2["pages_total"], 2)
            self.assertEqual(res2["pages_selected"], [2])
            self.assertTrue(os.path.isfile(out_p2))

            out_all = os.path.join(td, "all.dxf")
            res_all = convert_any_to_dxf(pdf_path, out_all, config=EngineConfig())
            self.assertEqual(res_all["pages_processed"], 2)
            self.assertEqual(res_all["pages_selected"], [1, 2])

            if ezdxf is not None:
                d2 = ezdxf.readfile(out_p2)
                self.assertEqual(len(d2.audit().errors), 0)
                xs = []
                for e in d2.modelspace().query("LINE"):
                    xs.extend([e.dxf.start.x, e.dxf.end.x])
                for e in d2.modelspace().query("LWPOLYLINE"):
                    xs.extend([p[0] for p in e.get_points("xy")])
                # 第 2 页 x=200..500pt * 0.3528 ≈ 70.6..176.4mm；只含第 2 页，不应出现第 1 页
                self.assertGreater(max(xs), 150.0)
                self.assertLess(min(xs), 75.0)

    def test_invalid_page_on_real_pdf_raises(self):
        page1 = _page_stream(10, 10, 100, 100)
        with tempfile.TemporaryDirectory() as td:
            pdf_path = os.path.join(td, "one.pdf")
            _create_multipage_vector_pdf(pdf_path, [page1])
            with self.assertRaises(ValueError):
                convert_any_to_dxf(pdf_path, os.path.join(td, "x.dxf"), config=EngineConfig(pages="2"))

    def test_cli_pages_option(self):
        page1 = _page_stream(10, 10, 100, 100)
        page2 = _page_stream(10, 10, 120, 80)
        with tempfile.TemporaryDirectory() as td:
            pdf_path = os.path.join(td, "multi.pdf")
            _create_multipage_vector_pdf(pdf_path, [page1, page2])
            out_path = os.path.join(td, "out.dxf")
            proc = subprocess.run(
                [sys.executable, "-m", "pdf2cad", pdf_path, "-o", out_path, "--pages", "2"],
                capture_output=True, text=True, check=True,
            )
            self.assertIn('"pages_selected"', proc.stdout)
            # 多页 PDF 指定页输出加 _pN 后缀，其余页不转换
            self.assertTrue(os.path.isfile(os.path.join(td, "out_p2.dxf")))
            self.assertFalse(os.path.isfile(out_path))
            self.assertFalse(os.path.isfile(os.path.join(td, "out_p1.dxf")))

    def test_cli_all_pages_split_into_one_file_per_page(self):
        page1 = _page_stream(10, 10, 100, 100)
        page2 = _page_stream(10, 10, 120, 80)
        with tempfile.TemporaryDirectory() as td:
            pdf_path = os.path.join(td, "multi.pdf")
            _create_multipage_vector_pdf(pdf_path, [page1, page2])
            out_path = os.path.join(td, "out.dxf")
            subprocess.run(
                [sys.executable, "-m", "pdf2cad", pdf_path, "-o", out_path],
                capture_output=True, text=True, check=True,
            )
            self.assertTrue(os.path.isfile(os.path.join(td, "out_p1.dxf")))
            self.assertTrue(os.path.isfile(os.path.join(td, "out_p2.dxf")))
            self.assertFalse(os.path.isfile(out_path))

    def test_gui_page_count_and_pages_column(self):
        page1 = _page_stream(10, 10, 100, 100)
        page2 = _page_stream(10, 10, 120, 80)
        with tempfile.TemporaryDirectory() as td:
            pdf_path = os.path.join(td, "multi.pdf")
            _create_multipage_vector_pdf(pdf_path, [page1, page2])
            from pdf2cad.core.config import get_pdf_page_count
            from pdf2cad.ui.helpers import generate_timestamped_dxf_path, add_page_suffix
            self.assertEqual(get_pdf_page_count(pdf_path), 2)
            self.assertTrue(add_page_suffix("a/b/out.dxf", 2).endswith("out_p2.dxf"))
            p = generate_timestamped_dxf_path(pdf_path, batch_ts="20261225_090000", page_no=2)
            self.assertIn("multi_p2_20261225_090000.dxf", p.replace("\\", "/"))


if __name__ == "__main__":
    unittest.main()
