"""文字方向回归：-90° 竖排不得归一为 +90°（差180°翻转）。"""
import os
import tempfile
import unittest

from pdf2cad.core.text_extract import extract_sorted_pdf_texts


def _make_pdf(path):
    # 三组文字：-90°(自上而下) / +90°(自下而上) / -45° 斜向
    content = (
        b"BT /F1 12 Tf 0 -1 1 0 500 700 Tm (16A) Tj ET\n"
        b"BT /F1 12 Tf 0 1 -1 0 100 100 Tm (UP90) Tj ET\n"
        b"BT /F1 12 Tf 0.7071 -0.7071 0.7071 0.7071 200 600 Tm (XYZ) Tj ET\n"
    )
    objs = []
    objs.append(b"<< /Type /Catalog /Pages 2 0 R >>")
    objs.append(b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>")
    objs.append(b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] "
                b"/Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >>")
    objs.append(b"<< /Length %d >>\nstream\n%s\nendstream" % (len(content), content))
    objs.append(b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>")
    out = bytearray(b"%PDF-1.4\n")
    offsets = []
    for i, body in enumerate(objs, 1):
        offsets.append(len(out))
        out += b"%d 0 obj\n%s\nendobj\n" % (i, body)
    xref = len(out)
    out += b"xref\n0 %d\n0000000000 65535 f \n" % (len(objs) + 1)
    for off in offsets:
        out += b"%010d 00000 n \n" % off
    out += b"trailer\n<< /Size %d /Root 1 0 R >>\nstartxref\n%d\n%%%%EOF\n" % (len(objs) + 1, xref)
    with open(path, "wb") as f:
        f.write(bytes(out))


class TestTextDirection(unittest.TestCase):
    def test_minus90_preserved(self):
        with tempfile.TemporaryDirectory() as td:
            pdf = os.path.join(td, "t.pdf")
            _make_pdf(pdf)
            groups = extract_sorted_pdf_texts(pdf, [], [], [])
            by_text = {g["text"].replace(" ", ""): g for g in groups}
            self.assertIn("16A", by_text, by_text)
            self.assertAlmostEqual(by_text["16A"]["angle"], -90.0, delta=1.5)
            # 插入点在首字（上端），串向向下延伸
            self.assertLess(by_text["16A"]["end_y"], by_text["16A"]["y"])
            self.assertIn("UP90", by_text, by_text)
            self.assertAlmostEqual(by_text["UP90"]["angle"], 90.0, delta=1.5)
            self.assertGreater(by_text["UP90"]["end_y"], by_text["UP90"]["y"])
            self.assertIn("XYZ", by_text, by_text)
            self.assertAlmostEqual(by_text["XYZ"]["angle"], -45.0, delta=2.0)


if __name__ == "__main__":
    unittest.main()
