# -*- coding: utf-8 -*-
"""常用建筑符号识别集成测试（轴线编号 / 标高 / 剖切标签）。

背景：原型在 22 页中文建筑样本上验证了图层无关、按文字高度归一化的
规则（轴线 312 / 标高 252 / 剖切 12），而旧 blocks.py 因图层门控
只认英文 DIM/TXT 层、标高只认带符号文字，几乎全部漏检。
本文件锁定集成后的行为：中文图层放行、无符号正标高 + 三角判定、
块文字改 ATTDEF/ATTRIB 属性、剖切标签需剖切线证据。
"""
import os
import tempfile
import unittest

from pdf2cad.core.blocks import (
    assemble_annotation_blocks,
    deduplicate_and_instantiate_block_references,
)
from pdf2cad.core.dxf_writer import write_standard_dxf


def _assemble(lines=None, polys=None, texts=None, circles=None,
              solids=None, arrows=None):
    circles = list(circles or [])
    used_solids = set()
    rem_lines, rem_polys, rem_texts, blocks = assemble_annotation_blocks(
        list(lines or []), list(polys or []), list(solids or []),
        list(texts or []), list(arrows or []), used_solids, 1.0, 3.0,
        circles_out=circles, dimensions_out=[],
    )
    return rem_lines, rem_polys, rem_texts, blocks, circles


def _axis_scene():
    circles = [("轮廓", 7, float(x), 0.0, 4.0) for x in (0, 100, 200)]
    texts = [
        ("文字", 7, label, x - len(label) * 4.0 * 0.3, -4.0 * 0.35, 4.0, 0.0)
        for x, label in ((0, "1"), (100, "2"), (200, "A"))
    ]
    return texts, circles


class TestAxisBubbleChineseLayers(unittest.TestCase):
    def test_aligned_axis_on_contour_layer_becomes_attribute_block(self):
        texts, circles = _axis_scene()
        _, _, rem_texts, blocks, rem_circles = _assemble(texts=texts, circles=circles)
        axis = [b for b in blocks if b["block_name"].startswith("AXIS_BUBBLE")]
        self.assertEqual(len(axis), 3)
        self.assertEqual(
            sorted(b["attributes"][0]["value"] for b in axis), ["1", "2", "A"])
        self.assertTrue(all(b["attributes"][0]["tag"] == "LABEL" for b in axis))
        self.assertTrue(all(b["texts"] == [] for b in axis))
        self.assertEqual(rem_texts, [])
        self.assertEqual(rem_circles, [])
        # 不同轴号共享同一块定义（属性值由 ATTRIB 携带）
        deduped, n_defs = deduplicate_and_instantiate_block_references(axis)
        self.assertEqual(n_defs, 1)
        self.assertEqual(len({b["block_name"] for b in deduped}), 1)

    def test_isolated_circle_label_not_axis(self):
        circles = [("轮廓", 7, 0.0, 500.0, 4.0)]
        texts = [("文字", 7, "9", -1.2, 500.0 - 1.4, 4.0, 0.0)]
        _, _, rem_texts, blocks, rem_circles = _assemble(texts=texts, circles=circles)
        self.assertEqual([b for b in blocks if b["block_name"].startswith("AXIS")], [])
        self.assertEqual(len(rem_texts), 1)
        self.assertEqual(len(rem_circles), 1)


class TestElevationMark(unittest.TestCase):
    def test_unsigned_value_with_tianzheng_long_triangle(self):
        # 天正画法：长横线 + 右端三角，文字基线贴上边，图层为中文层
        texts = [("文字", 7, "4.550", 10.0, 10.0, 4.0, 0.0)]
        polys = [("轮廓", 7, [(-20.0, 10.0), (16.0, 10.0), (10.0, 4.0), (-20.0, 10.0)], True)]
        _, rem_polys, rem_texts, blocks, _ = _assemble(texts=texts, polys=polys)
        elev = [b for b in blocks if b["block_name"].startswith("ELEV_MARK")]
        self.assertEqual(len(elev), 1)
        self.assertEqual(elev[0]["attributes"][0]["tag"], "VALUE")
        self.assertEqual(elev[0]["attributes"][0]["value"], "4.550")
        self.assertEqual(elev[0]["ins_pt"], (10.0, 4.0))
        self.assertEqual(rem_texts, [])
        self.assertEqual(rem_polys, [])

    def test_unsigned_value_with_line_triangle(self):
        # 流水线阶段三角是三条独立 LINE（天正报建图），同样应检出
        texts = [("文字", 7, "14.100", 10.0, 10.0, 4.0, 0.0)]
        lines = [
            ("轮廓", 7, (-20.0, 10.0), (16.0, 10.0)),
            ("轮廓", 7, (16.0, 10.0), (10.0, 4.0)),
            ("轮廓", 7, (10.0, 4.0), (4.0, 10.0)),
        ]
        rem_lines, _, rem_texts, blocks, _ = _assemble(texts=texts, lines=lines)
        elev = [b for b in blocks if b["block_name"].startswith("ELEV_MARK")]
        self.assertEqual(len(elev), 1)
        self.assertEqual(elev[0]["attributes"][0]["value"], "14.100")
        self.assertEqual(len(elev[0]["lines"]), 3)
        self.assertEqual(rem_lines, [])
        self.assertEqual(rem_texts, [])

    def test_unsigned_value_without_triangle_not_elevation(self):
        texts = [("文字", 7, "7.200", 10.0, 10.0, 4.0, 0.0)]
        lines = [("轮廓", 7, (0.0, 0.0), (50.0, 0.0))]
        _, _, rem_texts, blocks, _ = _assemble(texts=texts, lines=lines)
        self.assertEqual([b for b in blocks if b["block_name"].startswith("ELEV")], [])
        self.assertEqual(len(rem_texts), 1)

    def test_tier2_leader_rescues_value_without_triangle(self):
        # 三角被 HATCH 吞掉：数值下方水平引线（厂房立面页形态，
        # 引线长 6.5h、基线下 0.36h、起点在文字左侧 0.45h）
        texts = [("文字", 7, "6.350", 10.0, 10.0, 4.0, 0.0)]
        lines = [("09-天正标高", 7, (10.0 - 0.45 * 4, 10.0 - 0.36 * 4),
                  (10.0 + 6.08 * 4, 10.0 - 0.36 * 4))]
        rem_lines, _, rem_texts, blocks, _ = _assemble(texts=texts, lines=lines)
        elev = [b for b in blocks if b["block_name"].startswith("ELEV_MARK")]
        self.assertEqual(len(elev), 1)
        self.assertEqual(elev[0]["attributes"][0]["value"], "6.350")
        self.assertEqual(len(elev[0]["lines"]), 1)  # 引线吸收进块
        self.assertEqual(rem_lines, [])
        self.assertEqual(rem_texts, [])

    def test_tier2_table_cell_value_not_elevation(self):
        # 表格数值：单元格底边满足引线形态，但两端有竖边、上方有
        # 对齐顶边、同行等距数值列 → 不得误检为标高
        texts = [("文字", 7, v, x, 10.0, 4.0, 0.0)
                 for v, x in (("1.250", 2.0), ("2.500", 26.0),
                              ("3.750", 50.0), ("5.000", 74.0))]
        lines = []
        for x0 in (0.0, 24.0, 48.0, 72.0):
            lines.append(("轮廓", 7, (x0, 8.6), (x0 + 20.0, 8.6)))    # 底边
            lines.append(("轮廓", 7, (x0, 15.4), (x0 + 20.0, 15.4)))  # 顶边
            lines.append(("轮廓", 7, (x0, 8.6), (x0, 15.4)))          # 左竖边
            lines.append(("轮廓", 7, (x0 + 20.0, 8.6), (x0 + 20.0, 15.4)))
        _, _, rem_texts, blocks, _ = _assemble(texts=texts, lines=lines)
        self.assertEqual([b for b in blocks if b["block_name"].startswith("ELEV")], [])
        self.assertEqual(len(rem_texts), 4)

    def test_tier2_dimension_line_not_elevation(self):
        # 尺寸线：数值下方水平线但端点有箭头尖端 → 不误检
        texts = [("文字", 7, "3.600", 10.0, 10.0, 4.0, 0.0)]
        lines = [("标注", 7, (8.0, 8.6), (34.0, 8.6))]
        arrows = [{"solid_id": 0, "layer": "标注", "aci": 7, "tip": (34.0, 8.6),
                   "base_mid": (31.0, 8.6), "dir": (1.0, 0.0),
                   "pts": [(34.0, 8.6), (31.0, 9.4), (31.0, 7.8)]}]
        _, _, rem_texts, blocks, _ = _assemble(
            texts=texts, lines=lines, arrows=arrows)
        self.assertEqual([b for b in blocks if b["block_name"].startswith("ELEV")], [])
        self.assertEqual(len(rem_texts), 1)

    def test_signed_value_fallback_kept(self):
        texts = [("标注", 7, "+3.600", 0.0, 2.0, 4.0, 0.0)]
        polys = [("标注", 7, [(0.0, 0.0), (8.0, 0.0), (8.0, -4.0), (0.0, -4.0)], True)]
        _, _, _, blocks, _ = _assemble(texts=texts, polys=polys)
        elev = [b for b in blocks if b["block_name"].startswith("ELEV_MARK")]
        self.assertEqual(len(elev), 1)
        self.assertEqual(elev[0]["attributes"][0]["value"], "+3.600")


class TestSectionLabel(unittest.TestCase):
    def test_label_with_cut_line_evidence(self):
        texts = [("文字", 7, "1-1", 0.0, 0.0, 4.0, 0.0)]
        lines = [("轮廓", 7, (10.0, 0.0), (100.0, 0.0))]
        rem_lines, _, rem_texts, blocks, _ = _assemble(texts=texts, lines=lines)
        section = [b for b in blocks if b["block_name"].startswith("SECTION_MARK")]
        self.assertEqual(len(section), 1)
        self.assertEqual(section[0]["attributes"][0]["value"], "1-1")
        self.assertEqual(rem_texts, [])
        self.assertEqual(len(rem_lines), 1)  # 剖切线不吸收，留在模型空间

    def test_arrow_and_cut_end_segment_absorbed(self):
        # 天正剖切符号（h=4 缩放实测相对坐标）：右向 chevron 箭头 +
        # 方向线 + 剖切位置线端段 + 箭头带填充碎片，完整吸收进块；
        # 相接的 WALL 墙线与轴线不吞，几何不丢失。
        h = 4.0
        def P(x, y):
            return (x * h, y * h)
        texts = [("文字", 7, "1-1", 0.0, 0.0, h, 0.0)]
        polys = [
            ("0", 7, [P(0.77, 1.28), P(0.77, 1.93), P(2.99, -0.28),
                      P(0.77, -2.49), P(0.77, -1.85)], False),      # chevron
            ("0", 7, [P(0.77, 1.93), P(1.42, 1.28), P(0.77, 1.28)], True),  # 碎片
        ]
        lines = [
            ("0", 7, P(-2.32, -0.28), P(2.99, -0.28)),   # 方向线
            ("0", 7, P(-2.32, -0.28), P(-2.32, 8.73)),   # 位置线端段
            ("WALL", 7, P(-2.32, 8.73), P(-2.32, 12.0)),  # 墙线不吞
            ("0", 7, P(3.2, -6.87), P(3.2, 8.47)),       # 轴线不吞
        ]
        solids = [("0", 7, [P(2.99, -0.28), P(2.34, -0.93), P(2.34, -0.28)], 0)]
        rem_lines, rem_polys, rem_texts, blocks, _ = _assemble(
            texts=texts, lines=lines, polys=polys, solids=solids)
        section = [b for b in blocks if b["block_name"].startswith("SECTION_MARK")]
        self.assertEqual(len(section), 1)
        blk = section[0]
        self.assertEqual(blk["attributes"][0]["value"], "1-1")
        self.assertEqual(len(blk["polylines"]), 2)   # chevron + 碎片
        self.assertEqual(len(blk["lines"]), 2)       # 方向线 + 位置端段
        self.assertEqual(len(blk["solids"]), 1)      # 填充碎片
        self.assertEqual(rem_polys, [])
        self.assertEqual(rem_texts, [])
        self.assertEqual(sorted(l[0] for l in rem_lines), ["0", "WALL"])

    def test_down_arrow_position_line_absorbed_wall_kept(self):
        h = 4.0
        def P(x, y):
            return (x * h, y * h)
        texts = [("文字", 7, "4-4", 0.0, 0.0, h, 0.0)]
        polys = [("0", 7, [P(2.34, -0.28), P(2.99, -0.28), P(0.77, -2.49),
                           P(-1.44, -0.28), P(-0.79, -0.28)], True)]
        lines = [
            ("0", 7, P(-6.9, -0.28), P(2.99, -0.28)),        # 位置线
            ("WALL", 7, P(-6.9, -0.48), P(-5.21, -0.48)),    # 墙碎片不吞
        ]
        rem_lines, rem_polys, _, blocks, _ = _assemble(
            texts=texts, lines=lines, polys=polys)
        section = [b for b in blocks if b["block_name"].startswith("SECTION_MARK")]
        self.assertEqual(len(section), 1)
        self.assertEqual(len(section[0]["polylines"]), 1)
        self.assertEqual(len(section[0]["lines"]), 1)
        self.assertEqual(rem_polys, [])
        self.assertEqual([l[0] for l in rem_lines], ["WALL"])

    def test_long_cut_line_split_geometry_preserved(self):
        # 超长剖切线只吸收界内端段，界外余段留回模型空间，总长不变
        h = 4.0
        def P(x, y):
            return (x * h, y * h)
        texts = [("文字", 7, "3-3", 0.0, 0.0, h, 0.0)]
        polys = [("0", 7, [P(2.34, -0.28), P(2.99, -0.28), P(0.77, -2.49),
                           P(-1.44, -0.28), P(-0.79, -0.28)], True)]
        lines = [("0", 7, P(-40.0, -0.28), P(2.99, -0.28))]
        rem_lines, _, _, blocks, _ = _assemble(
            texts=texts, lines=lines, polys=polys)
        section = [b for b in blocks if b["block_name"].startswith("SECTION_MARK")]
        self.assertEqual(len(section), 1)
        self.assertEqual(len(section[0]["lines"]), 1)
        absorbed_len = abs(section[0]["lines"][0][3][0]
                           - section[0]["lines"][0][2][0])
        self.assertEqual(len(rem_lines), 1)
        rem_len = abs(rem_lines[0][3][0] - rem_lines[0][2][0])
        self.assertAlmostEqual(absorbed_len + rem_len, 42.99 * h, places=5)

    def test_label_without_evidence_not_section(self):
        texts = [("文字", 7, "2-2", 0.0, 0.0, 4.0, 0.0)]
        _, _, rem_texts, blocks, _ = _assemble(texts=texts)
        self.assertEqual([b for b in blocks if b["block_name"].startswith("SECTION")], [])
        self.assertEqual(len(rem_texts), 1)


class TestAttributeDxfRoundTrip(unittest.TestCase):
    def _scene_blocks(self):
        texts, circles = _axis_scene()
        texts.append(("文字", 7, "4.550", 10.0, 110.0, 4.0, 0.0))
        texts.append(("文字", 7, "1-1", 300.0, 0.0, 4.0, 0.0))
        polys = [("轮廓", 7, [(-20.0, 110.0), (16.0, 110.0), (10.0, 104.0), (-20.0, 110.0)], True)]
        lines = [("轮廓", 7, (310.0, 0.0), (400.0, 0.0))]
        rem_lines, rem_polys, rem_texts, blocks, rem_circles = _assemble(
            lines=lines, polys=polys, texts=texts, circles=circles)
        blocks, _ = deduplicate_and_instantiate_block_references(blocks)
        return rem_lines, rem_polys, rem_texts, blocks, rem_circles

    def test_attdef_attrib_round_trip_modern_and_r12(self):
        try:
            import ezdxf
        except ImportError:
            self.skipTest("ezdxf not available")
        rem_lines, rem_polys, rem_texts, blocks, rem_circles = self._scene_blocks()
        for version in ("AC1032", "AC1009"):
            with tempfile.TemporaryDirectory() as tmp:
                out = os.path.join(tmp, f"sym-{version}.dxf")
                write_standard_dxf(
                    out, ["0", "文字", "标注", "轮廓"], rem_lines, rem_circles,
                    [], rem_polys, [], rem_texts, [], blocks, dxf_version=version,
                )
                doc = ezdxf.readfile(out)
                auditor = doc.audit()
                self.assertEqual(len(auditor.errors), 0, f"{version}: {auditor.errors}")
                inserts = list(doc.modelspace().query("INSERT"))
                values = sorted(
                    attrib.dxf.text
                    for ins in inserts for attrib in ins.attribs
                )
                self.assertEqual(values, ["1", "1-1", "2", "4.550", "A"], version)
                tags = sorted(
                    attdef.dxf.tag
                    for blk in doc.blocks for attdef in blk.query("ATTDEF")
                )
                self.assertEqual(tags, ["LABEL", "LABEL", "VALUE"], version)


if __name__ == "__main__":
    unittest.main()
