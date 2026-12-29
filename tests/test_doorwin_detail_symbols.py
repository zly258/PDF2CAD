# -*- coding: utf-8 -*-
"""门窗编号 / 详图索引符号识别测试。

真实样本依据：甘肃住宅平面 M0824/C0615 等编号贴洞口无引线；
厂房 C09505/MLC4657；详图索引为圆圈+横线+上下编号。
"""
import unittest

from pdf2cad.core.blocks import assemble_annotation_blocks


def _assemble(lines=None, polys=None, texts=None, circles=None):
    circles = list(circles or [])
    rem_lines, rem_polys, rem_texts, blocks = assemble_annotation_blocks(
        list(lines or []), list(polys or []), [], list(texts or []),
        [], set(), 1.0, 3.0, circles_out=circles, dimensions_out=[],
    )
    return rem_lines, rem_polys, rem_texts, blocks, circles


class TestDoorWinMark(unittest.TestCase):
    def test_label_near_geometry_becomes_attribute_block(self):
        texts = [("文字", 7, "M1021", 0.0, 0.0, 4.0, 0.0),
                 ("文字", 7, "C0615", 100.0, 0.0, 4.0, 0.0)]
        lines = [("轮廓", 7, (-10.0, -6.0), (30.0, -6.0)),
                 ("轮廓", 7, (90.0, -6.0), (130.0, -6.0))]
        rem_lines, _, rem_texts, blocks, _ = _assemble(texts=texts, lines=lines)
        dw = [b for b in blocks if b["block_name"].startswith("DOORWIN_MARK")]
        self.assertEqual(sorted(b["attributes"][0]["value"] for b in dw),
                         ["C0615", "M1021"])
        self.assertEqual(rem_texts, [])
        self.assertEqual(len(rem_lines), 2)  # 洞口几何不吸收

    def test_label_without_geometry_not_marked(self):
        texts = [("文字", 7, "M1021", 0.0, 0.0, 4.0, 0.0)]
        _, _, rem_texts, blocks, _ = _assemble(texts=texts)
        self.assertEqual([b for b in blocks if "DOORWIN" in b["block_name"]], [])
        self.assertEqual(len(rem_texts), 1)

    def test_schedule_column_not_marked(self):
        # 门窗表列：同 x、等距小行距
        texts = [("文字", 7, v, 0.0, y, 4.0, 0.0)
                 for v, y in (("M1021", 0.0), ("M0921", 8.0),
                              ("C1515", 16.0), ("C0615", 24.0))]
        lines = [("轮廓", 7, (-5.0, -5.0), (-5.0, 35.0)),
                 ("轮廓", 7, (25.0, -5.0), (25.0, 35.0))]
        _, _, rem_texts, blocks, _ = _assemble(texts=texts, lines=lines)
        self.assertEqual([b for b in blocks if "DOORWIN" in b["block_name"]], [])
        self.assertEqual(len(rem_texts), 4)

    def test_table_cell_not_marked(self):
        texts = [("文字", 7, "M1021", 2.0, 2.0, 4.0, 0.0)]
        lines = [("轮廓", 7, (0.0, 0.0), (0.0, 10.0)),
                 ("轮廓", 7, (16.0, 0.0), (16.0, 10.0)),
                 ("轮廓", 7, (0.0, 0.0), (16.0, 0.0)),
                 ("轮廓", 7, (0.0, 10.0), (16.0, 10.0))]
        _, _, rem_texts, blocks, _ = _assemble(texts=texts, lines=lines)
        self.assertEqual([b for b in blocks if "DOORWIN" in b["block_name"]], [])
        self.assertEqual(len(rem_texts), 1)

    def test_invalid_code_not_marked(self):
        texts = [("文字", 7, "C000", 0.0, 0.0, 4.0, 0.0)]
        lines = [("轮廓", 7, (-10.0, -6.0), (30.0, -6.0))]
        _, _, rem_texts, blocks, _ = _assemble(texts=texts, lines=lines)
        self.assertEqual([b for b in blocks if "DOORWIN" in b["block_name"]], [])
        self.assertEqual(len(rem_texts), 1)


class TestDetailMark(unittest.TestCase):
    def _scene(self, with_diameter=True):
        circles = [("轮廓", 7, 0.0, 0.0, 10.0)]
        texts = [("文字", 7, "3", -1.2, 2.0, 4.0, 0.0),
                 ("文字", 7, "12", -2.4, -6.0, 4.0, 0.0)]
        lines = [("轮廓", 7, (-10.0, 0.0), (10.0, 0.0))] if with_diameter else []
        return texts, circles, lines

    def test_index_circle_becomes_detail_block(self):
        texts, circles, lines = self._scene()
        rem_lines, _, rem_texts, blocks, rem_circles = _assemble(
            texts=texts, circles=circles, lines=lines)
        det = [b for b in blocks if b["block_name"].startswith("DETAIL_MARK")]
        self.assertEqual(len(det), 1)
        attrs = {a["tag"]: a["value"] for a in det[0]["attributes"]}
        self.assertEqual(attrs, {"DETAIL_NO": "3", "SHEET_NO": "12"})
        self.assertEqual(rem_texts, [])
        self.assertEqual(rem_circles, [])
        self.assertEqual(rem_lines, [])

    def test_circle_without_diameter_not_detail(self):
        texts, circles, lines = self._scene(with_diameter=False)
        _, _, rem_texts, blocks, _ = _assemble(
            texts=texts, circles=circles, lines=lines)
        self.assertEqual([b for b in blocks if "DETAIL" in b["block_name"]], [])


if __name__ == "__main__":
    unittest.main()


class TestDetailMarkSameSheet(unittest.TestCase):
    def test_upper_number_with_lower_dash_line(self):
        circles = [("轮廓", 7, 0.0, 0.0, 10.0)]
        texts = [("文字", 7, "5", -1.2, 2.0, 4.0, 0.0)]
        lines = [("轮廓", 7, (-10.0, 0.0), (10.0, 0.0)),
                 ("轮廓", 7, (-3.0, -4.5), (3.0, -4.5))]
        rem_lines, _, rem_texts, blocks, _ = _assemble(
            texts=texts, circles=circles, lines=lines)
        det = [b for b in blocks if b["block_name"].startswith("DETAIL_MARK")]
        self.assertEqual(len(det), 1)
        attrs = {a["tag"]: a["value"] for a in det[0]["attributes"]}
        self.assertEqual(attrs, {"DETAIL_NO": "5", "SHEET_NO": "-"})
        self.assertEqual(rem_lines, [])
        self.assertEqual(rem_texts, [])
