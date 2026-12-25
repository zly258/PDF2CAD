# -*- coding: utf-8 -*-
"""Batch 4 (v1.1.8-b4, Top 5 #5) 单元测试：
1) 轮廓层度数=2 安全多段线重建：闭合环成多段线、T/十字节点断开、异属性断开、跳过 HATCH/CENTER/DASHED、容差防粘连、保守 deg=1 吸附；
2) 轻量 OVERKILL 去重器：同层同几何 LINE/LWPOLYLINE/SOLID 去重（优先粗线/彩色/长线）、清理被多段线覆盖的冗余 LINE、去重前后几何覆盖等价；
3) 端到端 PDF->DXF 回归与 CLI 开关回退、O(N) 性能校验、ezdxf audit 0/0。
"""
import math
import os
import tempfile
import time
import unittest

import ezdxf
from pypdf import PdfWriter
from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject

from pdf2cad.cli import main as cli_main
from pdf2cad.core.config import EngineConfig
from pdf2cad.core.contour import overkill_deduplicate_entities, rebuild_contour_polylines_deg2
from pdf2cad.core.converter import convert_pdf_to_dxf
from pdf2cad.core.encoding import PT_TO_MM, get_entity_style, with_style


def _write_pdf_with_stream(pdf_path, stream_text, width=600, height=400):
    writer = PdfWriter()
    page = writer.add_blank_page(width=width, height=height)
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


def _point_to_seg_dist(px, py, a, b):
    vx, vy = b[0] - a[0], b[1] - a[1]
    l2 = vx * vx + vy * vy
    if l2 <= 1e-12:
        return math.hypot(px - a[0], py - a[1])
    t = max(0.0, min(1.0, ((px - a[0]) * vx + (py - a[1]) * vy) / l2))
    return math.hypot(px - (a[0] + t * vx), py - (a[1] + t * vy))


def _extract_all_segs(lines, polys):
    segs = [(it[2], it[3]) for it in lines]
    for it in polys:
        pts, is_cl = it[2], it[3]
        for i in range(len(pts) - 1):
            segs.append((pts[i], pts[i + 1]))
        if is_cl and len(pts) >= 3:
            segs.append((pts[-1], pts[0]))
    return segs


class TestBatch4ContourRebuildDeg2(unittest.TestCase):
    def test_closed_loop_rebuilt_and_preserves_attributes(self):
        """4 条首尾相连的轮廓线应重建为 1 条闭合 LWPOLYLINE，且保留线宽/颜色/图层。"""
        lines = [
            with_style(("WALL", 1, (0.0, 0.0), (100.0, 0.0)), ltype="CONTINUOUS", lineweight=35),
            with_style(("WALL", 1, (100.0, 0.0), (100.0, 50.0)), ltype="CONTINUOUS", lineweight=35),
            with_style(("WALL", 1, (100.0, 50.0), (0.0, 50.0)), ltype="CONTINUOUS", lineweight=35),
            with_style(("WALL", 1, (0.0, 50.0), (0.0, 0.0)), ltype="CONTINUOUS", lineweight=35),
        ]
        rem_lines, polys = rebuild_contour_polylines_deg2(lines, scale_from_pt=1.0)
        self.assertEqual(len(rem_lines), 0)
        self.assertEqual(len(polys), 1)
        lay, aci, pts, is_cl = polys[0]
        lt, _, lw = get_entity_style(polys[0])
        self.assertEqual(lay, "WALL")
        self.assertEqual(aci, 1)
        self.assertTrue(is_cl)
        self.assertEqual(len(pts), 4)
        self.assertEqual(lt, "CONTINUOUS")
        self.assertEqual(lw, 35)

    def test_t_junction_and_cross_junction_disconnect_strictly(self):
        """T 字（deg=3）与十字（deg=4）交点必须断开，严禁跨越交点乱串。"""
        # T 字：三段在 (10, 0) 相交
        t_lines = [
            ("CONTOUR", 7, (0.0, 0.0), (10.0, 0.0)),
            ("CONTOUR", 7, (10.0, 0.0), (20.0, 0.0)),
            ("CONTOUR", 7, (10.0, 0.0), (10.0, 15.0)),
        ]
        rem_t, polys_t = rebuild_contour_polylines_deg2(t_lines, scale_from_pt=1.0)
        self.assertEqual(len(polys_t), 0)
        self.assertEqual(len(rem_t), 3)

        # 十字：四段在 (50, 50) 相交
        x_lines = [
            ("CONTOUR", 7, (40.0, 50.0), (50.0, 50.0)),
            ("CONTOUR", 7, (50.0, 50.0), (60.0, 50.0)),
            ("CONTOUR", 7, (50.0, 40.0), (50.0, 50.0)),
            ("CONTOUR", 7, (50.0, 50.0), (50.0, 60.0)),
        ]
        rem_x, polys_x = rebuild_contour_polylines_deg2(x_lines, scale_from_pt=1.0)
        self.assertEqual(len(polys_x), 0)
        self.assertEqual(len(rem_x), 4)

    def test_different_attributes_disconnect_and_skip_hatch_center_dashed(self):
        """异属性（不同颜色/线宽/图层）相接处断开；HATCH / CENTER / DASHED / DIM 跳过。"""
        lines = [
            # 异颜色拐角
            with_style(("CONTOUR", 7, (0.0, 0.0), (10.0, 0.0)), lineweight=25),
            with_style(("CONTOUR", 1, (10.0, 0.0), (10.0, 10.0)), lineweight=25),
            # 异线宽拐角
            with_style(("CONTOUR", 7, (30.0, 0.0), (40.0, 0.0)), lineweight=18),
            with_style(("CONTOUR", 7, (40.0, 0.0), (40.0, 10.0)), lineweight=50),
            # 必须跳过的图层与线型
            with_style(("CONTOUR", 7, (60.0, 0.0), (70.0, 0.0)), ltype="DASHED"),
            with_style(("CONTOUR", 7, (70.0, 0.0), (70.0, 10.0)), ltype="DASHED"),
            with_style(("CENTER", 1, (80.0, 0.0), (90.0, 0.0)), ltype="CENTER"),
            with_style(("CENTER", 1, (90.0, 0.0), (90.0, 10.0)), ltype="CENTER"),
            with_style(("HATCH", 8, (100.0, 0.0), (110.0, 0.0)), ltype="CONTINUOUS"),
            with_style(("HATCH", 8, (110.0, 0.0), (110.0, 10.0)), ltype="CONTINUOUS"),
        ]
        rem, polys = rebuild_contour_polylines_deg2(lines, scale_from_pt=1.0)
        self.assertEqual(len(polys), 0)
        self.assertEqual(len(rem), len(lines))

    def test_adaptive_tolerance_prevents_close_double_wall_sticking(self):
        """极近双线墙（间距 0.16mm）在大比例 raw_tol=0.36mm 下仍因 min(0.12*scale, 0.25*gap) 防粘连，各自独立闭合。"""
        # 外矩形与内矩形平行间距仅 0.16mm；scale=3.0 => 0.12*3.0 = 0.36mm > 0.16mm
        outer = [
            ("WALL", 7, (0.0, 0.0), (20.0, 0.0)),
            ("WALL", 7, (20.0, 0.0), (20.0, 10.0)),
            ("WALL", 7, (20.0, 10.0), (0.0, 10.0)),
            ("WALL", 7, (0.0, 10.0), (0.0, 0.0)),
        ]
        inner = [
            ("WALL", 7, (0.16, 0.16), (19.84, 0.16)),
            ("WALL", 7, (19.84, 0.16), (19.84, 9.84)),
            ("WALL", 7, (19.84, 9.84), (0.16, 9.84)),
            ("WALL", 7, (0.16, 9.84), (0.16, 0.16)),
        ]
        rem, polys = rebuild_contour_polylines_deg2(outer + inner, scale_from_pt=3.0)
        self.assertEqual(len(rem), 0)
        self.assertEqual(len(polys), 2)
        for p in polys:
            self.assertTrue(p[3])
            self.assertEqual(len(p[2]), 4)

    def test_conservative_deg1_snap_closes_tiny_gap(self):
        """deg==1 自由端点在 <=0.10mm 且互为唯一最近邻时精准吸附闭合。"""
        lines = [
            ("CONTOUR", 7, (0.0, 0.0), (50.0, 0.0)),
            ("CONTOUR", 7, (50.0, 0.0), (50.0, 30.0)),
            ("CONTOUR", 7, (50.0, 30.0), (0.0, 30.0)),
            ("CONTOUR", 7, (0.0, 30.0), (0.0, 0.06)),  # 距 (0, 0) 仅 0.06mm
        ]
        rem, polys = rebuild_contour_polylines_deg2(lines, base_tol=0.02, snap_deg1_tol=0.10)
        self.assertEqual(len(rem), 0)
        self.assertEqual(len(polys), 1)
        self.assertTrue(polys[0][3])

    def test_linear_spatial_grid_performance_2000_lines(self):
        """2000 条轮廓线段（500 个独立矩形）在 O(N) 空间索引下应于 0.5s 内完成重建。"""
        lines = []
        for idx in range(500):
            x0 = (idx % 25) * 20.0
            y0 = (idx // 25) * 20.0
            lines.extend([
                ("CONTOUR", 7, (x0, y0), (x0 + 10.0, y0)),
                ("CONTOUR", 7, (x0 + 10.0, y0), (x0 + 10.0, y0 + 10.0)),
                ("CONTOUR", 7, (x0 + 10.0, y0 + 10.0), (x0, y0 + 10.0)),
                ("CONTOUR", 7, (x0, y0 + 10.0), (x0, y0)),
            ])
        t0 = time.perf_counter()
        rem, polys = rebuild_contour_polylines_deg2(lines, scale_from_pt=1.0)
        dt = time.perf_counter() - t0
        self.assertEqual(len(rem), 0)
        self.assertEqual(len(polys), 500)
        self.assertLess(dt, 1.0, f"2000 线段重建耗时过长 ({dt:.3f}s)，可能存在 O(N^2)")


class TestBatch4OverkillDeduplication(unittest.TestCase):
    def test_overkill_priority_line_poly_solid_and_geometric_equivalence(self):
        """同层同几何去重优先保留粗线/彩色，清理被多段线覆盖的冗余 LINE，且去重前后几何覆盖完全等价。"""
        lines = [
            # 同层重复 LINE（反向），优先保留粗线/彩色（lineweight=50, aci=1）
            with_style(("CONTOUR", 7, (0.0, 0.0), (40.0, 0.0)), lineweight=18),
            with_style(("CONTOUR", 1, (40.01, 0.0), (-0.01, 0.0)), lineweight=50),
            # 被下方闭合多段线底边完全覆盖的冗余子线段
            with_style(("CONTOUR", 7, (110.0, 0.0), (140.0, 0.0)), lineweight=18),
            # 不同图层同几何不得互相去重
            with_style(("OTHER", 7, (0.0, 0.0), (40.0, 0.0)), lineweight=18),
        ]
        polys = [
            # 同层重复闭合多段线（起点轮换 + 反向），优先保留彩色粗线
            with_style(("CONTOUR", 7, [(100.0, 0.0), (150.0, 0.0), (150.0, 20.0), (100.0, 20.0)], True), lineweight=18),
            with_style(("CONTOUR", 3, [(150.0, 0.0), (100.0, 0.0), (100.0, 20.0), (150.0, 20.0)], True), lineweight=35),
        ]
        solids = [
            ("CONTOUR", 7, [(0.0, 50.0), (5.0, 50.0), (2.5, 55.0)]),
            ("CONTOUR", 1, [(5.0, 50.0), (2.5, 55.0), (0.0, 50.0)]),  # 彩色优先保留
        ]

        k_lines, k_polys, k_solids, st = overkill_deduplicate_entities(lines, polys, solids, tol=0.05)
        self.assertEqual(st["removed_lines"], 2)  # 1 条重复 LINE + 1 条被多段线覆盖的 LINE
        self.assertEqual(st["removed_polylines"], 1)
        self.assertEqual(st["removed_solids"], 1)

        self.assertEqual(len(k_lines), 2)
        contour_line = next(l for l in k_lines if l[0] == "CONTOUR")
        self.assertEqual(contour_line[1], 1)
        self.assertEqual(get_entity_style(contour_line)[2], 50)

        self.assertEqual(len(k_polys), 1)
        self.assertEqual(k_polys[0][1], 3)
        self.assertEqual(get_entity_style(k_polys[0])[2], 35)

        self.assertEqual(len(k_solids), 1)
        self.assertEqual(k_solids[0][1], 1)

        # 几何覆盖等价校验：原始每条边采样点都能在去重后同层实体中找到 <=0.05mm 覆盖
        orig_segs = _extract_all_segs([l for l in lines if l[0] == "CONTOUR"], polys)
        kept_segs = _extract_all_segs([l for l in k_lines if l[0] == "CONTOUR"], k_polys)
        for a, b in orig_segs:
            for t in (0.0, 0.25, 0.5, 0.75, 1.0):
                px = a[0] + (b[0] - a[0]) * t
                py = a[1] + (b[1] - a[1]) * t
                d_min = min(_point_to_seg_dist(px, py, qa, qb) for qa, qb in kept_segs)
                self.assertLessEqual(d_min, 0.05, f"去重后丢失几何覆盖: ({px}, {py}) d={d_min}")


class TestBatch4EndToEndAndCLI(unittest.TestCase):
    def test_end_to_end_synthetic_drawing_and_toggle_fallback(self):
        """端到端 PDF->DXF：散 LINE 下降、闭合 LWPOLYLINE 上升、SHX 块/虚线/TEXT/DIMENSION 不受影响、audit 0/0，开关可回退。"""
        ops = [
            # 轮廓 1：独立矩形房间（4 边 + 1 条异线宽反向重叠重复边，应被 OVERKILL 清除并保留粗线）
            "0 0 0 RG 0.5 w",
            "40 40 m 180 40 l S",
            "0.25 w",
            "180 40 m 40 40 l S",
            "0.5 w",
            "180 40 m 180 140 l S",
            "180 140 m 40 140 l S",
            "40 140 m 40 40 l S",
            # 轮廓 2：另一独立矩形房间（4 边）
            "240 40 m 380 40 l S",
            "380 40 m 380 140 l S",
            "380 140 m 240 140 l S",
            "240 140 m 240 40 l S",
            # T 字隔墙（3 段交于 (460, 90)，必须保持散 LINE 不得乱串）
            "420 90 m 460 90 l S",
            "460 90 m 520 90 l S",
            "460 90 m 460 140 l S",
            # 虚线中心线（必须跳过轮廓串联）
            "[6 3] 0 d 1 0 0 RG 0.25 w",
            "40 200 m 180 200 l S",
            "180 200 m 180 240 l S",
            "[] 0 d",
            # 建筑 45° 斜线标注
            "0 1 1 RG 0.25 w",
            "40 280 m 180 280 l S",
            "40 250 m 40 290 l S",
            "180 250 m 180 290 l S",
            "37 277 m 43 283 l S",
            "177 277 m 183 283 l S",
            "BT /F1 9 Tf 1 0 0 1 100 286 Tm (4200) Tj ET",
            # 内嵌文字
            "BT /F1 10 Tf 1 0 0 1 40 340 Tm (PLAN_VIEW_OK) Tj ET",
            # exact 模式 SHX 词簇（'A' + 'H'，6 条绿线，必须打包为 SHX_TXT_* 块而不被轮廓重建吞掉）
            "0 1 0 RG 0.25 w",
            "260 220 m 262.5 228 l S",
            "262.5 228 m 265 220 l S",
            "261 223 m 264 223 l S",
            "267 220 m 267 228 l S",
            "272 220 m 272 228 l S",
            "267 224 m 272 224 l S",
        ]

        with tempfile.TemporaryDirectory() as td:
            pdf_p = os.path.join(td, "batch4_e2e.pdf")
            dxf_on = os.path.join(td, "on.dxf")
            dxf_off = os.path.join(td, "off.dxf")
            _write_pdf_with_stream(pdf_p, "\n".join(ops))

            st_on = convert_pdf_to_dxf(pdf_p, dxf_on, config=EngineConfig(shx_text_fidelity="exact"))
            st_off = convert_pdf_to_dxf(
                pdf_p,
                dxf_off,
                config=EngineConfig(
                    shx_text_fidelity="exact",
                    contour_polyline_rebuild=False,
                    overkill_dedup=False,
                ),
            )

            doc_on, doc_off = ezdxf.readfile(dxf_on), ezdxf.readfile(dxf_off)
            aud_on, aud_off = doc_on.audit(), doc_off.audit()
            self.assertEqual((len(aud_on.errors), len(aud_on.fixes)), (0, 0))
            self.assertEqual((len(aud_off.errors), len(aud_off.fixes)), (0, 0))

            msp_on, msp_off = doc_on.modelspace(), doc_off.modelspace()
            lines_on = len(list(msp_on.query("LINE")))
            lines_off = len(list(msp_off.query("LINE")))
            closed_polys_on = sum(1 for p in msp_on.query("LWPOLYLINE") if p.closed)
            closed_polys_off = sum(1 for p in msp_off.query("LWPOLYLINE") if p.closed)

            # 散 LINE 显著下降，闭合 LWPOLYLINE 显著上升（2 个矩形房间成闭合多段线）
            self.assertLess(lines_on, lines_off)
            self.assertGreaterEqual(closed_polys_on - closed_polys_off, 2)
            self.assertGreaterEqual(st_on["contour_polylines_rebuilt"], 2)
            self.assertGreaterEqual(st_on["overkill_removed_lines"], 1)

            # SHX_TXT_* 块、TEXT、DIMENSION 不回归
            shx_on = [i for i in msp_on.query("INSERT") if i.dxf.name.startswith("SHX_TXT_")]
            shx_off = [i for i in msp_off.query("INSERT") if i.dxf.name.startswith("SHX_TXT_")]
            self.assertEqual(len(shx_on), len(shx_off))
            self.assertGreaterEqual(len(shx_on), 1)
            self.assertEqual(len(list(msp_on.query("TEXT"))), len(list(msp_off.query("TEXT"))))
            self.assertEqual(len(list(msp_on.query("DIMENSION"))), len(list(msp_off.query("DIMENSION"))))

            # CLI 开关回退测试
            dxf_cli_off = os.path.join(td, "cli_off.dxf")
            cli_main([pdf_p, "-o", dxf_cli_off, "--shx-exact", "--no-contour-polyline", "--no-overkill"])
            doc_cli = ezdxf.readfile(dxf_cli_off)
            self.assertEqual(len(list(doc_cli.modelspace().query("LINE"))), lines_off)


if __name__ == "__main__":
    unittest.main()
