"""Source-backed Unicode / PDF literal escape regressions."""
import io
import os
import struct
import tempfile
import unittest

import ezdxf
from fontTools.ttLib import TTFont

from pdf2cad.core.cid_font_fallback import recover_embedded_cid_unicode_map
from pdf2cad.core.text_extract import _extract_page_chars_fast, _prune_content_stream_for_text
from pdf2cad import EngineConfig, convert_any_to_dxf
from test_batch5_cid_and_arch_scale import _build_minimal_subset_ttf_bytes, _build_pdf_with_objects


def _font_with_cmap():
    with TTFont(io.BytesIO(_build_minimal_subset_ttf_bytes())) as font:
        for table in font["cmap"].tables:
            if table.isUnicode():
                table.cmap = {0x4E2D: "g1", 0x6587: "g2", 0x0041: "g3", 0x0042: "g3"}
        stream = io.BytesIO()
        font.save(stream)
    return stream.getvalue()


def _write_pdf(path, non_identity=False, explicit_tounicode=False):
    font = _font_with_cmap()
    cid_bytes = b"\x00\x00\x00\x02\x00\x01" if non_identity else None
    cidmap = b" /CIDToGIDMap 9 0 R" if non_identity else b""
    to_unicode = b" /ToUnicode 10 0 R" if explicit_tounicode else b""
    key = b"00020001" if non_identity else b"00010002"
    content = (
        b"1 1 500 300 re S\n"
        b"BT /F1 12 Tf 1 0 0 1 100 220 Tm <" + key + b"> Tj ET\n"
        b"BT /F2 12 Tf 1 0 0 1 100 170 Tm (YJV22-8.7\\/15kV-3*95) Tj ET\n"
        b"BT /F2 12 Tf 1 0 0 1 100 110 Tm [(MCCB-1000) -10 (\\/4340)] TJ ET\n"
        b"BT /F2 12 Tf 1 0 0 1 100 60 Tm (A (B\\/C) D) Tj ET\n"
    )
    def stream(data):
        return b"<< /Length %d >>\nstream\n" % len(data) + data + b"\nendstream"
    cmap = (b"/CIDInit /ProcSet findresource begin\n12 dict begin\nbegincmap\n"
            b"/CIDSystemInfo << /Registry (Adobe) /Ordering (UCS) /Supplement 0 >> def\n"
            b"/CMapName /Adobe-Identity-UCS def\n/CMapType 2 def\n"
            b"1 begincodespacerange\n<0000> <FFFF>\nendcodespacerange\n"
            b"2 beginbfchar\n<0001> <6D4B>\n<0002> <8BD5>\nendbfchar\n"
            b"endcmap\nCMapName currentdict /CMap defineresource pop\nend\nend\n")
    objs = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 600 400] /Resources << /Font << /F1 5 0 R /F2 8 0 R >> >> /Contents 4 0 R >>",
        stream(content),
        b"<< /Type /Font /Subtype /Type0 /BaseFont /Test /Encoding /Identity-H /DescendantFonts [6 0 R]" + to_unicode + b" >>",
        b"<< /Type /Font /Subtype /CIDFontType2 /BaseFont /Test /CIDSystemInfo << /Registry (TEST) /Ordering (Identity0) /Supplement 0 >> /FontDescriptor 7 0 R /DW 1000" + cidmap + b" >>",
        b"<< /Type /FontDescriptor /FontName /Test /Flags 4 /FontBBox [0 -150 1000 850] /Ascent 850 /Descent -150 /FontFile2 11 0 R >>",
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
        stream(cid_bytes or b""),
        stream(cmap),
        stream(font),
    ]
    with open(path, "wb") as out:
        out.write(_build_pdf_with_objects(objs))


class TestSourceCmap(unittest.TestCase):
    def test_conflicts_and_nonidentity_maps(self):
        font = _font_with_cmap()
        self.assertEqual(recover_embedded_cid_unicode_map(font), {1: "中", 2: "文"})
        self.assertEqual(recover_embedded_cid_unicode_map(font, struct.pack(">4H", 0, 2, 1, 3)), {1: "文", 2: "中"})
        self.assertEqual(recover_embedded_cid_unicode_map(font, b"\x00"), {})

    def test_raw_extraction_source_cmap_and_slash(self):
        with tempfile.TemporaryDirectory() as tmp:
            for remap in (False, True):
                src = os.path.join(tmp, "source.pdf")
                _write_pdf(src, remap)
                all_text = "".join(c["text"] for c in _extract_page_chars_fast(src))
                self.assertIn("中文", all_text)
                self.assertIn("YJV22-8.7/15kV-3*95", all_text)
                self.assertIn("MCCB-1000/4340", all_text)
                self.assertIn("A (B/C) D", all_text)

    def test_explicit_tounicode_preserved(self):
        with tempfile.TemporaryDirectory() as tmp:
            src = os.path.join(tmp, "source.pdf")
            _write_pdf(src, explicit_tounicode=True)
            all_text = "".join(c["text"] for c in _extract_page_chars_fast(src))
            self.assertIn("测试", all_text)
            self.assertNotIn("中文", all_text)

    def test_end_to_end_saved_dxf(self):
        with tempfile.TemporaryDirectory() as tmp:
            src, dst = os.path.join(tmp, "source.pdf"), os.path.join(tmp, "out.dxf")
            _write_pdf(src)
            stats = convert_any_to_dxf(src, dst, config=EngineConfig(shx_text_fidelity="exact", cid_ocr_fallback=False))
            doc = ezdxf.readfile(dst)
            self.assertEqual(len(doc.audit().errors), 0)
            texts = [e.dxf.text for e in doc.modelspace().query("TEXT")]
            self.assertIn("中文", texts)
            self.assertIn("YJV22-8.7/15kV-3*95", texts)
            self.assertIn("MCCB-1000/4340", texts)
            self.assertEqual(stats["corrupted_cid_groups_fallback"], 0)


class TestLiteralPruning(unittest.TestCase):
    def test_multiline_nested_literal_not_pruned_as_paths(self):
        raw = b"BT (A (B)\n1 2 l\nC\\/D) Tj ET\n3 4 l\nS"
        out = _prune_content_stream_for_text(raw)
        self.assertIn(b"(A (B)\n1 2 l\nC\\057D)", out)
        self.assertNotIn(b"3 4 l", out)

    def test_escape_forms(self):
        raw = rb"BT (a\/b\057c\\d\(e\)f\zg) Tj ET"
        out = _prune_content_stream_for_text(raw)
        self.assertEqual(out, rb"BT (a\057b\057c\\d\(e\)f\172g) Tj ET")


if __name__ == "__main__":
    unittest.main()
