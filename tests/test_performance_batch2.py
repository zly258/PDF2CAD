# -*- coding: utf-8 -*-
"""v1.1.8-b2 性能优化等价性与正确性单元测试：
1. 三处 O(N^2) -> 空间索引重构的逐样本等价性校验；
2. 单次扫描 PDF 词法分析器坐标零漂移与 audit 0/0；
3. 进程级跨页 LRU OCR 缓存命中；
4. 多页拆分单次读盘（PdfReader 仅打开 1 次）；
5. 并发策略、子进程异常串行回退与 PyInstaller freeze_support() 校验。
"""
import math
import os
import tempfile
import unittest
from collections import defaultdict
from unittest import mock

import numpy as np
import pypdf
from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject, TextStringObject

try:
    import ezdxf
except ImportError:
    ezdxf = None

from pdf2cad.core.blocks import detect_and_assemble_tables
from pdf2cad.core.config import EngineConfig
from pdf2cad.core.contour import (
    chain_annotation_polylines,
    deduplicate_and_merge_circles_arcs,
)
from pdf2cad.core.converter import (
    convert_batch_to_dxf,
    convert_pdf_pages_to_dxfs,
    convert_pdf_to_dxf,
    resolve_default_workers,
)
from pdf2cad.core.encoding import (
    get_entity_style,
    is_pure_dim_or_text_layer,
    is_title_or_frame_layer,
    with_style,
)
from pdf2cad.core.geometry import simplify_collinear_pts
from pdf2cad.core import vector_pdf as vp_mod
from pdf2cad.ocr.recognizer import UniversalTextRecognizer


def _reference_chain_annotation_polylines_o2(lines_list, tol=0.05):
    """原 O(N^2) 参考实现，用于严格等价性回归比对。"""
    by_group = defaultdict(list)
    out_lines = []
    for item in lines_list:
        layer, aci, p1, p2 = item
        if is_pure_dim_or_text_layer(layer):
            ltype, ltscale, lineweight = get_entity_style(item)
            by_group[(layer, aci, ltype, ltscale, lineweight)].append([p1, p2])
        else:
            out_lines.append(item)

    out_polys = []
    for (layer, aci, ltype, ltscale, lineweight), segs in by_group.items():
        used = [False] * len(segs)
        for i in range(len(segs)):
            if used[i]:
                continue
            chain = list(segs[i])
            used[i] = True
            changed = True
            while changed:
                changed = False
                for j in range(len(segs)):
                    if used[j]:
                        continue
                    q0, q1 = segs[j]
                    if math.hypot(chain[-1][0] - q0[0], chain[-1][1] - q0[1]) < tol:
                        chain.append(q1)
                        used[j] = True
                        changed = True
                    elif math.hypot(chain[-1][0] - q1[0], chain[-1][1] - q1[1]) < tol:
                        chain.append(q0)
                        used[j] = True
                        changed = True
                    elif math.hypot(chain[0][0] - q1[0], chain[0][1] - q1[1]) < tol:
                        chain.insert(0, q0)
                        used[j] = True
                        changed = True
                    elif math.hypot(chain[0][0] - q0[0], chain[0][1] - q0[1]) < tol:
                        chain.insert(0, q1)
                        used[j] = True
                        changed = True
            chain = simplify_collinear_pts(chain, tol=tol * 0.5)
            if len(chain) == 2:
                out_lines.append(with_style((layer, aci, chain[0], chain[1]), ltype=ltype, ltscale=ltscale, lineweight=lineweight))
            elif len(chain) > 2:
                is_closed = math.hypot(chain[0][0] - chain[-1][0], chain[0][1] - chain[-1][1]) < tol
                if is_closed:
                    chain = chain[:-1]
                out_polys.append(with_style((layer, aci, chain, is_closed), ltype=ltype, ltscale=ltscale, lineweight=lineweight))
    return out_lines, out_polys


def _reference_dedup_circles_arcs_o2(circles_list, arcs_list, pos_tol=0.25, r_tol=0.22):
    """原 O(N^2) 参考实现，用于圆/圆弧去重与合并等价性校验。"""
    unique_circles = []
    for c_item in circles_list:
        lay, aci, cx, cy, r = c_item
        if not any(
            lay == olay and math.hypot(cx - ocx, cy - ocy) <= pos_tol and abs(r - orad) <= max(r_tol, 0.02 * r)
            for olay, _, ocx, ocy, orad in unique_circles
        ):
            unique_circles.append(c_item)

    arc_groups = []
    for a_item in arcs_list:
        lay, aci, cx, cy, r, a0, a1 = a_item
        lu_a = str(lay).upper()
        is_cd_a = ("DASH" in lu_a) or ("CENTER" in lu_a) or ("HIDE" in lu_a) or ("虚线" in lu_a) or ("中心" in lu_a)
        p_tol_a = max(pos_tol * 2.2, 0.55) if is_cd_a else pos_tol
        if any(
            lay == clay and math.hypot(cx - ccx, cy - ccy) <= p_tol_a and abs(r - crad) <= (max(r_tol * 1.8, 0.45, 0.12 * crad) if is_cd_a else max(r_tol, 0.025 * r))
            for clay, _, ccx, ccy, crad in unique_circles
        ):
            continue
        matched_g = None
        for g in arc_groups:
            if g['lay'] == lay and math.hypot(cx - g['cx'], cy - g['cy']) <= pos_tol and abs(r - g['r']) <= max(r_tol, 0.025 * r):
                matched_g = g
                break
        if matched_g is None:
            arc_groups.append({'lay': lay, 'aci': aci, 'cx': cx, 'cy': cy, 'r': r, 'src': a_item, 'intervals': [(a0 % 360.0, a1 % 360.0)]})
        else:
            matched_g['intervals'].append((a0 % 360.0, a1 % 360.0))

    merged_arcs = []
    for g in arc_groups:
        lay, aci, cx, cy, r = g['lay'], g['aci'], g['cx'], g['cy'], g['r']
        a_src = g['src']
        ivs = g['intervals']
        if len(ivs) == 1:
            a0, a1 = ivs[0]
            if (a1 - a0) % 360.0 >= 348.0:
                unique_circles.append(with_style((lay, aci, cx, cy, r), src=a_src))
            else:
                merged_arcs.append(with_style((lay, aci, cx, cy, r, a0, a1), src=a_src))
            continue
        n_bins = 720
        covered = np.zeros(n_bins, dtype=bool)
        for a0, a1 in ivs:
            sweep = (a1 - a0) % 360.0
            if sweep < 0.5:
                continue
            steps = max(2, int(math.ceil(sweep * 2.0)))
            for s_i in range(steps + 1):
                ang = (a0 + sweep * (s_i / steps)) % 360.0
                covered[int(round(ang * 2.0)) % n_bins] = True
        for k_b in range(n_bins):
            if covered[k_b]:
                for gap in range(1, 25):
                    if covered[(k_b + gap) % n_bins]:
                        for fill_i in range(1, gap):
                            covered[(k_b + fill_i) % n_bins] = True
                        break
        total_deg = float(np.sum(covered)) * 0.5
        if total_deg >= 345.0:
            unique_circles.append(with_style((lay, aci, cx, cy, r), src=a_src))
        else:
            runs = []
            in_run = False
            start_b = 0
            start_scan = int(np.argmin(covered))
            for offset in range(n_bins):
                idx_b = (start_scan + offset) % n_bins
                if covered[idx_b] and not in_run:
                    in_run = True
                    start_b = idx_b
                elif not covered[idx_b] and in_run:
                    in_run = False
                    runs.append((start_b * 0.5, idx_b * 0.5))
            if in_run:
                runs.append((start_b * 0.5, ((start_scan + n_bins) % n_bins) * 0.5))
            for ra0, ra1 in runs:
                if (ra1 - ra0) % 360.0 >= 2.0:
                    merged_arcs.append(with_style((lay, aci, cx, cy, r, ra0 % 360.0, ra1 % 360.0), src=a_src))
    return unique_circles, merged_arcs


def _build_multipage_pdf(streams, ocg_map=None):
    writer = pypdf.PdfWriter()
    for st in streams:
        page = writer.add_blank_page(width=400.0, height=300.0)
        if ocg_map:
            props = DictionaryObject()
            for key, layer_name in ocg_map.items():
                ocg = DictionaryObject()
                ocg[NameObject("/Type")] = NameObject("/OCG")
                ocg[NameObject("/Name")] = TextStringObject(layer_name)
                props[NameObject(f"/{key}")] = writer._add_object(ocg)
            res = DictionaryObject()
            res[NameObject("/Properties")] = props
            page[NameObject("/Resources")] = res
        so = DecodedStreamObject()
        so.set_data(st.encode("latin-1"))
        page[NameObject("/Contents")] = writer._add_object(so)
    tf = tempfile.NamedTemporaryFile(suffix=".pdf", delete=False)
    writer.write(tf)
    tf.close()
    return tf.name


class TestSpatialIndexEquivalence(unittest.TestCase):
    def test_chain_annotation_polylines_matches_reference(self):
        lines = [
            # 折线 1：3 段正序 + 逆序混合
            with_style(("DIM", 2, (0.0, 0.0), (10.0, 5.0)), ltype="CONTINUOUS", lineweight=18),
            with_style(("DIM", 2, (20.0, 5.0), (10.0, 5.0)), ltype="CONTINUOUS", lineweight=18),
            with_style(("DIM", 2, (20.0, 5.0), (25.0, 12.0)), ltype="CONTINUOUS", lineweight=18),
            # 折线 2：闭合三角形
            ("DIM-IN", 3, (50.0, 50.0), (60.0, 50.0)),
            ("DIM-IN", 3, (60.0, 50.0), (55.0, 58.0)),
            ("DIM-IN", 3, (55.0, 58.0), (50.0, 50.0)),
            # 孤立线段（保持 LINE）
            ("DIM", 2, (100.0, 100.0), (120.0, 100.0)),
            # 非标注层线段（直接透传）
            with_style(("OUTLINE", 7, (0.0, 0.0), (100.0, 0.0)), ltype="DASHED", lineweight=35),
        ]
        ref_lines, ref_polys = _reference_chain_annotation_polylines_o2(lines, tol=0.05)
        opt_lines, opt_polys = chain_annotation_polylines(lines, tol=0.05)
        self.assertEqual(opt_lines, ref_lines)
        self.assertEqual(opt_polys, ref_polys)
        self.assertEqual([get_entity_style(x) for x in opt_lines], [get_entity_style(x) for x in ref_lines])
        self.assertEqual([get_entity_style(x) for x in opt_polys], [get_entity_style(x) for x in ref_polys])

    def test_deduplicate_and_merge_circles_arcs_matches_reference(self):
        circles = [
            with_style(("OUTLINE", 7, 10.0, 10.0, 5.0), lineweight=25),
            with_style(("OUTLINE", 7, 10.05, 10.02, 5.02), lineweight=25),  # 重复圆
            with_style(("OUTLINE", 7, 50.0, 50.0, 12.0), lineweight=35),
            with_style(("DASHED", 1, 80.0, 20.0, 8.0), ltype="DASHED", lineweight=18),
        ]
        arcs = [
            # 被 (10,10,5) 圆覆盖的冗余弧
            ("OUTLINE", 7, 10.01, 10.01, 5.0, 0.0, 180.0),
            # 跨 0/360 边界的两段半圆 -> 合并升级为 CIRCLE
            with_style(("OUTLINE", 7, 30.0, 30.0, 6.0, 350.0, 180.0), lineweight=25),
            with_style(("OUTLINE", 7, 30.02, 29.98, 6.01, 175.0, 355.0), lineweight=25),
            # 局部两段相邻圆弧 -> 合并为单段弧
            ("OUTLINE", 7, 100.0, 100.0, 15.0, 10.0, 90.0),
            ("OUTLINE", 7, 100.0, 100.0, 15.0, 85.0, 170.0),
            # 虚线层被虚线圆覆盖
            ("DASHED", 1, 80.2, 20.1, 8.1, 0.0, 90.0),
        ]
        ref_c, ref_a = _reference_dedup_circles_arcs_o2(circles, arcs)
        opt_c, opt_a = deduplicate_and_merge_circles_arcs(circles, arcs)
        self.assertEqual(opt_c, ref_c)
        self.assertEqual(opt_a, ref_a)

    def test_detect_and_assemble_tables_spatial_index_exact(self):
        lines = []
        polys = []
        texts = []
        # 大图幅外框（应被排除）
        polys.append(("FRAME", 7, [(0.0, 0.0), (1000.0, 0.0), (1000.0, 700.0), (0.0, 700.0)], True))
        # 有效参数表
        tx0, ty0 = 50.0, 50.0
        polys.append(("OUTLINE", 7, [(tx0, ty0), (tx0 + 120, ty0), (tx0 + 120, ty0 + 60), (tx0, ty0 + 60)], True))
        for r in range(1, 4):
            lines.append(("OUTLINE", 7, (tx0, ty0 + r * 15.0), (tx0 + 120, ty0 + r * 15.0)))
        for c in range(1, 4):
            lines.append(("OUTLINE", 7, (tx0 + c * 30.0, ty0), (tx0 + c * 30.0, ty0 + 60.0)))
        for k in range(6):
            texts.append(("TEXT", 3, f"项{k}", tx0 + 8.0 + (k % 3) * 30.0, ty0 + 6.0 + (k // 3) * 20.0, 3.5, 0.0))
        texts.append(("TEXT", 3, "主要参数表", tx0 + 40.0, ty0 + 65.0, 4.0, 0.0))
        # 若干干扰空矩形
        for i in range(40):
            x = 250.0 + (i % 8) * 50.0
            y = 100.0 + (i // 8) * 40.0
            polys.append(("OUTLINE", 7, [(x, y), (x + 30, y), (x + 30, y + 20), (x, y + 20)], True))

        rem_l, rem_p, rem_t, tbls = detect_and_assemble_tables(lines, polys, texts, 2.5)
        self.assertEqual(len(tbls), 1)
        self.assertEqual(tbls[0]["block_name"], "TABLE_BLOCK_1")
        self.assertEqual(len(tbls[0]["lines"]), 6)
        self.assertEqual(len(tbls[0]["texts"]), 7)
        self.assertEqual(len(rem_l), 0)
        self.assertEqual(len(rem_t), 0)


class TestTokenizerCacheSingleReadAndConcurrency(unittest.TestCase):
    def test_single_pass_tokenizer_complex_stream_zero_drift(self):
        stream = "\n".join([
            "% header comment to ignore",
            "/OC /oc1 BDC",
            "q 1 0 0 1 10 20 cm 0 1 1 0 K 1.0 w [6 3] 0 d 0 0 m 100 0 l S Q",
            "0.4 g 50 50 m 90 50 l 105 70 l 90 90 l 50 90 l 35 70 l h f",
            "EMC",
        ])
        pdf_path = _build_multipage_pdf([stream], ocg_map={"oc1": "PIPE"})
        try:
            with tempfile.TemporaryDirectory() as td:
                out_dxf = os.path.join(td, "tok.dxf")
                stats = convert_pdf_to_dxf(
                    pdf_path, out_dxf, config=EngineConfig(standard_layers=False, shx_text_fidelity="exact")
                )
                self.assertEqual(stats["solid_hatches"], 1)
                if ezdxf is not None:
                    doc = ezdxf.readfile(out_dxf)
                    aud = doc.audit()
                    self.assertEqual(len(aud.errors), 0)
                    self.assertEqual(len(aud.fixes), 0)
                    lines = list(doc.modelspace().query("LINE"))
                    self.assertEqual(len(lines), 1)
                    # 验证 cm (10, 20) 平移零漂移：起点 (10,20)*sc，终点 (110,20)*sc
                    sc = 25.4 / 72.0
                    self.assertAlmostEqual(lines[0].dxf.start.x, 10.0 * sc, places=3)
                    self.assertAlmostEqual(lines[0].dxf.start.y, 20.0 * sc, places=3)
                    self.assertAlmostEqual(lines[0].dxf.end.x, 110.0 * sc, places=3)
                    self.assertEqual(lines[0].dxf.linetype, "DASHED")
                    self.assertEqual(lines[0].dxf.lineweight, 35)
                    self.assertEqual(lines[0].dxf.color, 1)
        finally:
            if os.path.exists(pdf_path):
                os.remove(pdf_path)

    def test_cross_page_lru_ocr_cache_hit(self):
        UniversalTextRecognizer.clear_shared_cache()

        class _CountingMockOCR:
            def __init__(self):
                self.calls = 0

            def __call__(self, img):
                self.calls += 1
                return [([[[0, 0], [30, 0], [30, 15], [0, 15]]], "铅堵", 0.96)], None

        mock_ocr = _CountingMockOCR()
        # 构造相同 SHX 笔画簇（汉字复杂笔画，拓扑无法纯 ASCII 解码 -> 走 OCR）
        glyph_strokes = [
            [(0.0, 0.0), (0.0, 10.0)],
            [(0.0, 10.0), (8.0, 10.0)],
            [(4.0, 0.0), (4.0, 10.0)],
            [(1.0, 5.0), (7.0, 5.0)],
            [(1.0, 2.0), (7.0, 8.0)],
            [(7.0, 2.0), (1.0, 8.0)],
        ]
        rec1 = UniversalTextRecognizer.get_shared(EngineConfig(shx_text_fidelity="balanced"))
        rec1.get_rapid_ocr = lambda: mock_ocr
        res1 = rec1.recognize_cluster_with_fidelity(glyph_strokes, angle_deg=0.0, allow_ocr=True)
        self.assertEqual(res1["text"], "铅堵")
        self.assertEqual(mock_ocr.calls, 1)

        # 模拟下一页再次获取共享识别器，对平移后的相同字形簇应直接命中进程级 LRU 缓存
        shifted = [[(x + 120.0, y + 60.0) for x, y in s] for s in glyph_strokes]
        rec2 = UniversalTextRecognizer.get_shared(EngineConfig(shx_text_fidelity="balanced"))
        self.assertIs(rec1, rec2)
        res2 = rec2.recognize_cluster_with_fidelity(shifted, angle_deg=0.0, allow_ocr=True)
        self.assertEqual(res2["text"], "铅堵")
        self.assertEqual(mock_ocr.calls, 1, "跨页相同字形簇未命中进程级 LRU 缓存")
        self.assertGreaterEqual(rec2.cache_hits, 1)
        UniversalTextRecognizer.clear_shared_cache()

    def test_multipage_single_read_pdfreader_called_once(self):
        streams = [
            f"0 0 0 RG 0.5 w 10 {20 + i * 10} m 200 {20 + i * 10} l S "
            f"10 80 m 200 80 l S 10 100 m 200 100 l S 10 120 m 200 120 l S 10 140 m 200 140 l S"
            for i in range(4)
        ]
        pdf_path = _build_multipage_pdf(streams)
        try:
            with tempfile.TemporaryDirectory() as td:
                tasks = [(pdf_path, os.path.join(td, f"out_p{i+1}.dxf"), str(i + 1)) for i in range(4)]
                orig_reader = vp_mod.PdfReader
                open_count = {"n": 0}

                def _counting_reader(*args, **kwargs):
                    open_count["n"] += 1
                    return orig_reader(*args, **kwargs)

                with mock.patch.object(vp_mod, "PdfReader", side_effect=_counting_reader):
                    res = convert_batch_to_dxf(tasks, config=EngineConfig(shx_text_fidelity="exact"), workers=1)

                self.assertEqual(open_count["n"], 1, f"4 页拆分应仅打开 PdfReader 1 次，实际 {open_count['n']} 次")
                self.assertEqual(len(res), 4)
                for idx, item in enumerate(res):
                    self.assertTrue(os.path.exists(item["output"]))
                    self.assertEqual(item["stats"]["pages_selected"], [idx + 1])
                    self.assertEqual(item["stats"]["pages_total"], 4)
                    if ezdxf is not None:
                        doc = ezdxf.readfile(item["output"])
                        aud = doc.audit()
                        self.assertEqual(len(aud.errors), 0)
                        self.assertEqual(len(aud.fixes), 0)
        finally:
            if os.path.exists(pdf_path):
                os.remove(pdf_path)

    def test_default_workers_policy_and_serial_fallback(self):
        self.assertEqual(resolve_default_workers("exact", cpu_count=8), 8)
        self.assertEqual(resolve_default_workers("strokes", cpu_count=6), 6)
        self.assertEqual(resolve_default_workers("balanced", cpu_count=8), 4)
        self.assertEqual(resolve_default_workers("balanced", cpu_count=4), 2)
        self.assertEqual(resolve_default_workers("ocr", cpu_count=16), 4)
        self.assertEqual(resolve_default_workers("balanced", cpu_count=1), 1)

        # 验证子进程池启动异常时安全回退串行执行
        streams = [
            "0 0 0 RG 10 20 m 200 20 l S 10 40 m 200 40 l S 10 60 m 200 60 l S 10 80 m 200 80 l S 10 100 m 200 100 l S",
            "0 0 0 RG 10 25 m 200 25 l S 10 45 m 200 45 l S 10 65 m 200 65 l S 10 85 m 200 85 l S 10 105 m 200 105 l S",
        ]
        pdf_path = _build_multipage_pdf(streams)
        try:
            with tempfile.TemporaryDirectory() as td:
                tasks = [
                    (pdf_path, os.path.join(td, "fb_p1.dxf"), "1"),
                    (pdf_path, os.path.join(td, "fb_p2.dxf"), "2"),
                ]
                with mock.patch("concurrent.futures.ProcessPoolExecutor", side_effect=PermissionError("frozen spawn blocked")):
                    res = convert_batch_to_dxf(tasks, config=EngineConfig(shx_text_fidelity="exact"), workers=2)
                self.assertEqual(len(res), 2)
                self.assertTrue(all(os.path.exists(r["output"]) for r in res))
        finally:
            if os.path.exists(pdf_path):
                os.remove(pdf_path)

    def test_entry_points_have_freeze_support(self):
        root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        for rel in ("app.py", "pdf2cad/__main__.py", "pdf2cad/cli.py", "pdf2cad/core/converter.py"):
            content = open(os.path.join(root, rel), "r", encoding="utf-8").read()
            self.assertIn("freeze_support()", content, f"{rel} 缺少 multiprocessing.freeze_support()")


if __name__ == "__main__":
    unittest.main()
