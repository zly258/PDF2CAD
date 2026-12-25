# -*- coding: utf-8 -*-
# PDF2CAD — 打印 PDF 图纸转 DXF
# Copyright (C) 2026 zhangly1403 <zhangly1403@gmail.com>
#
# 本程序为自由软件：您可依据 GNU 通用公共许可证（GPL）第 3 版或您选择的
# 任何更新版本条款重新分发和/或修改它。
#
# 本程序基于“有用”之目的分发，但不提供任何担保，甚至不含适销性或
# 特定用途适用性的默示担保。详见 GNU 通用公共许可证。
#
# 您应已随本程序收到 GNU 通用公共许可证副本；若无，请见
# <https://www.gnu.org/licenses/>。
"""矢量 PDF 解析与重绘主流程：内容流算子、Form XObject、虚线图层推断与多页平铺（参考脚本 §7）。"""
import math
import re

import pdfplumber
from pypdf import PdfReader

from .annotations import assemble_all_annotations
from .blocks import assemble_annotation_blocks, detect_and_assemble_hatch_regions, deduplicate_and_instantiate_block_references
from .contour import chain_annotation_polylines, reconstruct_dashed_and_center_entities
from .dxf_writer import write_standard_dxf
from .encoding import (
    LTYPE_PATTERN_LENGTHS,
    PT_TO_MM,
    apply_mat,
    classify_pdf_dash_pattern,
    cmyk_to_rgb,
    get_entity_style,
    gray_to_rgb,
    is_title_or_frame_layer,
    mat_mul,
    remap_to_standard_layer,
    rgb_to_aci,
    sanitize_layer_name,
    snap_lineweight_pt_to_acad,
    with_style,
)
from .geometry import cubic_bezier, fit_circle_or_arc, merge_split_arrow_subpaths, simplify_collinear_pts
from .text_extract import extract_sorted_pdf_texts
from ..ocr.recognizer import UniversalTextRecognizer
from .config import EngineConfig, parse_page_selection, resolve_shx_fidelity
from ..version import __version__, __copyright__


# 预编译内容流解析正则，消除数十万次动态正则查找开销
_RE_NORM_1 = re.compile(
    r'(?<!\S)(m|l|re|c|v|y|h|S|s|f|F|f\*|B|B\*|b|b\*|n|q|Q|cm|BT|ET|Tm|RG|rg|G|g|K|k|w|d|BDC|BMC|EMC|Do)\s+(?=[-\d\[/qQBTE])'
)
_RE_NORM_2 = re.compile(r'\s+(S|s|f|F|f\*|B|B\*|b|b\*)\s*$', flags=re.MULTILINE)
_RE_OC = re.compile(r'/OC\s+(/oc\d+)\s+BDC')
_RE_DASH = re.compile(r'^\[([^\]]*)\]\s*[\d.\-]+\s+d$')
_RE_NUM = re.compile(r'^-?[\d.]+$')
_RE_TF = re.compile(r'/F\d+\s+([\d.]+)\s+Tf')

_PAINT_OPS = frozenset(('S', 's', 'f', 'F', 'f*', 'b', 'b*', 'B', 'B*'))
_FILL_OPS = frozenset(('f', 'F', 'f*', 'b', 'B', 'b*', 'B*'))
_FILL_AND_STROKE_OPS = frozenset(('b', 'b*', 'B', 'B*'))
_CLOSE_PAINT_OPS = frozenset(('s', 'b', 'b*', 'f', 'F', 'f*'))
_CURVE_END_OPS = frozenset(('S', 's', 'f', 'F', 'f*', 'b', 'b*', 'B', 'B*'))


def _clean_loop_pts_pt(pts):
    if not pts:
        return []
    out = [pts[0]]
    for p in pts[1:]:
        if math.hypot(p[0] - out[-1][0], p[1] - out[-1][1]) > 1e-4:
            out.append(p)
    if len(out) >= 2 and math.hypot(out[0][0] - out[-1][0], out[0][1] - out[-1][1]) <= 1e-4:
        out.pop()
    return out


def _signed_area_pt(pts):
    n = len(pts)
    if n < 3:
        return 0.0
    a2 = 0.0
    for i in range(n):
        x0, y0 = pts[i]
        x1, y1 = pts[(i + 1) % n]
        a2 += x0 * y1 - x1 * y0
    return 0.5 * a2


def _pt_in_poly_pt(pt, poly):
    px, py = pt
    inside = False
    n = len(poly)
    j = n - 1
    for i in range(n):
        xi, yi = poly[i]
        xj, yj = poly[j]
        if ((yi > py) != (yj > py)) and (px < (xj - xi) * (py - yi) / ((yj - yi) or 1e-12) + xi):
            inside = not inside
        j = i
    return inside


def _has_nested_loop_pt(loops):
    if len(loops) < 2:
        return False
    for i, lp in enumerate(loops):
        test_pt = lp[0]
        for j, other in enumerate(loops):
            if i != j and _pt_in_poly_pt(test_pt, other):
                return True
    return False


def _infer_layer_default_ltype(layer_name):
    lu = str(layer_name).upper()
    if "CENTER" in lu or "中心" in lu:
        return "CENTER"
    if "HIDE" in lu or "DASH" in lu or "虚线" in lu:
        return "DASHED"
    return None


def _collect_block_sub_layers(sym_blocks_out):
    out = []
    for sb in sym_blocks_out:
        out.append(sb["layer"])
        for key in ("polylines", "lines", "solids", "circles", "arcs", "texts"):
            for item in sb.get(key, []):
                if item:
                    out.append(item[0])
    return out


def _extract_single_pdf_page_entities(pdf_path, reader, page_index: int, cfg: EngineConfig, plumber_doc=None):
    page = reader.pages[page_index]
    rotate = int(page.get('/Rotate') or 0) % 360
    mediabox = [float(v) for v in page.mediabox]
    mb_w, mb_h = mediabox[2] - mediabox[0], mediabox[3] - mediabox[1]

    oc_map = {}
    res = page.get('/Resources', {})
    if hasattr(res, "get_object"):
        res = res.get_object()
    if '/Properties' in res:
        props = res['/Properties'].get_object()
        for k, v in props.items():
            obj = v.get_object()
            if '/Name' in obj:
                oc_map[k] = sanitize_layer_name(obj['/Name'])

    form_xobjects = {}
    if '/XObject' in res:
        try:
            xobjs = res['/XObject'].get_object()
            for xk, xv in xobjs.items():
                xobj = xv.get_object()
                if xobj.get('/Subtype') == '/Form':
                    fmat = tuple(float(v) for v in xobj.get('/Matrix', [1, 0, 0, 1, 0, 0]))
                    fdata = xobj.get_data().decode('latin1', errors='replace')
                    form_xobjects[xk] = (fmat, fdata)
        except Exception:
            pass

    def page_pt_to_upright(x_pt, y_pt):
        if rotate == 90:
            return (y_pt, mb_w - x_pt)
        if rotate == 180:
            return (mb_w - x_pt, mb_h - y_pt)
        if rotate == 270:
            return (mb_h - y_pt, x_pt)
        return (x_pt, y_pt)

    contents = page.get_contents()
    if contents is None:
        return None
    if hasattr(contents, "get_data"):
        raw_bytes = contents.get_data()
    elif isinstance(contents, (list, tuple)) or hasattr(contents, "__iter__"):
        parts = []
        for c_obj in contents:
            if hasattr(c_obj, "get_data"):
                parts.append(c_obj.get_data())
            elif hasattr(c_obj, "get_object"):
                resolved = c_obj.get_object()
                if hasattr(resolved, "get_data"):
                    parts.append(resolved.get_data())
        raw_bytes = b"\n".join(parts)
    else:
        raw_bytes = b""
    data = raw_bytes.decode('latin1', errors='replace')

    ctm = (1.0, 0.0, 0.0, 1.0, 0.0, 0.0)
    ctm_stack = []
    oc_layer_stack = []
    current_layer = "0"
    stroke_rgb = (1.0, 1.0, 1.0)
    fill_rgb = (1.0, 1.0, 1.0)
    dash_ltype = "CONTINUOUS"
    dash_period_pt = 0.0
    lineweight_pt = None
    in_bt = False
    has_bt_block = False
    last_tf_size = 12.0
    last_tm_info = (0.0, 0.0, 0.0, 12.0)

    all_strokes_pt = []
    solids_pt = []
    hatches_pt = []
    bt_records = []
    escaped_slashes = []

    curr_subpath = []
    curr_has_bezier = False
    subpaths = []

    def transform_pt(xr, yr):
        xp, yp = apply_mat(xr, yr, ctm)
        return page_pt_to_upright(xp, yp)

    def effective_layer():
        if current_layer == "0" and dash_ltype in ("DASHED", "CENTER"):
            return dash_ltype
        return current_layer

    def normalize_pdf_stream(s_text):
        # 将同一行内连续排列的多个 PDF 算子拆分为独立行，兼容紧凑型 PDF 生成器
        s_norm = _RE_NORM_1.sub(r'\1\n', s_text)
        # 紧凑型 PDF（pymupdf 等）会把颜色算子与描边算子并置一行（如 "0 0 0 RG S"）
        s_norm = _RE_NORM_2.sub(r'\n\1', s_norm)
        return s_norm.splitlines()

    def _emit_painted_subpaths(paint_op, raw_subpaths):
        eff_lay = effective_layer()
        stroke_aci = rgb_to_aci(stroke_rgb)
        fill_aci = rgb_to_aci(fill_rgb)
        lw_enum = snap_lineweight_pt_to_acad(lineweight_pt)
        cur_lt = dash_ltype
        cur_dp = dash_period_pt

        def _append_stroke(sp_pts, is_closed, has_bez, aci_val):
            all_strokes_pt.append({
                'layer': eff_lay,
                'aci': aci_val,
                'pts': sp_pts,
                'closed': is_closed,
                'has_bezier': has_bez,
                'ltype': cur_lt,
                'dash_period_pt': cur_dp,
                'lineweight': lw_enum,
            })

        if paint_op not in _FILL_OPS:
            for sp_pts, is_closed, has_bez in raw_subpaths:
                _append_stroke(sp_pts, is_closed, has_bez, stroke_aci)
            return

        merged = merge_split_arrow_subpaths(raw_subpaths)
        is_fill_and_stroke = paint_op in _FILL_AND_STROKE_OPS
        fill_rule = 'evenodd' if paint_op in ('f*', 'b*', 'B*') else 'nonzero'

        # 检测是否包含外环+内孔复合填充区域（即使每环仅 4 顶点，如空心墙框）
        cleaned_loops = [_clean_loop_pts_pt(sp_pts) for sp_pts, _, _ in merged]
        valid_area_loops = [lp for lp in cleaned_loops if len(lp) >= 3 and abs(_signed_area_pt(lp)) > 1e-4]
        if len(valid_area_loops) >= 2 and _has_nested_loop_pt(valid_area_loops):
            hatches_pt.append({
                'layer': eff_lay,
                'aci': fill_aci,
                'loops': valid_area_loops,
                'fill_rule': fill_rule,
                'lineweight': lw_enum,
            })
            if is_fill_and_stroke:
                for sp_pts, _, has_bez in merged:
                    _append_stroke(sp_pts, True, has_bez, stroke_aci)
            return

        for (sp_pts, is_closed, has_bez), u_pts in zip(merged, cleaned_loops):
            if 3 <= len(u_pts) <= 4:
                solids_pt.append((eff_lay, fill_aci, u_pts, len(all_strokes_pt)))
                if is_fill_and_stroke:
                    _append_stroke(sp_pts, True, has_bez, stroke_aci)
            elif len(u_pts) >= 5 and abs(_signed_area_pt(u_pts)) > 1e-4:
                hatches_pt.append({
                    'layer': eff_lay,
                    'aci': fill_aci,
                    'loops': [u_pts],
                    'fill_rule': fill_rule,
                    'lineweight': lw_enum,
                })
                if is_fill_and_stroke:
                    _append_stroke(sp_pts, True, has_bez, stroke_aci)
            else:
                _append_stroke(sp_pts, is_closed, has_bez, stroke_aci if is_fill_and_stroke else fill_aci)

    def parse_stream_lines(stream_text):
        nonlocal ctm, current_layer, stroke_rgb, fill_rgb, dash_ltype, dash_period_pt, lineweight_pt
        nonlocal in_bt, has_bt_block, last_tf_size, last_tm_info
        nonlocal curr_subpath, curr_has_bezier, subpaths

        for raw_line in normalize_pdf_stream(stream_text):
            line = raw_line.strip()
            if not line:
                continue

            parts = line.split()
            n_parts = len(parts)
            op_first = parts[0]
            op_last = parts[-1]

            if not in_bt and op_first in _PAINT_OPS:
                if len(curr_subpath) >= 2:
                    subpaths.append((curr_subpath, op_first in _CLOSE_PAINT_OPS, curr_has_bezier))
                curr_subpath = []
                curr_has_bezier = False
                _emit_painted_subpaths(op_first, subpaths)
                subpaths = []
                if 'EMC' in parts:
                    if oc_layer_stack:
                        current_layer = oc_layer_stack.pop()
                if '/OC' in line and 'BDC' in line:
                    m_oc = _RE_OC.search(line)
                    if m_oc:
                        oc_layer_stack.append(current_layer)
                        current_layer = oc_map.get(m_oc.group(1), "0")
                continue

            if op_first == 'EMC':
                if oc_layer_stack:
                    current_layer = oc_layer_stack.pop()
                if '/OC' in line and 'BDC' in line:
                    m_oc = _RE_OC.search(line)
                    if m_oc:
                        oc_layer_stack.append(current_layer)
                        current_layer = oc_map.get(m_oc.group(1), "0")
                continue

            if '/OC' in line and 'BDC' in line:
                m_oc = _RE_OC.search(line)
                if m_oc:
                    oc_layer_stack.append(current_layer)
                    current_layer = oc_map.get(m_oc.group(1), "0")
                continue
            elif op_last in ('BDC', 'BMC'):
                oc_layer_stack.append(current_layer)
                continue

            if op_last == 'Do' and n_parts == 2 and op_first in form_xobjects:
                fmat, fdata = form_xobjects[op_first]
                saved_state = (ctm, stroke_rgb, fill_rgb, dash_ltype, dash_period_pt, lineweight_pt)
                ctm = mat_mul(fmat, ctm)
                parse_stream_lines(fdata)
                ctm, stroke_rgb, fill_rgb, dash_ltype, dash_period_pt, lineweight_pt = saved_state
                continue

            if op_last == 'd' and line[0] == '[':
                m_dash = _RE_DASH.match(line)
                if m_dash:
                    nums = [float(x) for x in m_dash.group(1).split() if _RE_NUM.match(x)]
                    ctm_sc = math.hypot(ctm[0], ctm[1]) or 1.0
                    dash_ltype, dash_period_pt = classify_pdf_dash_pattern(nums, ctm_scale=ctm_sc)
                    continue

            if 'Tf' in line:
                m_tf = _RE_TF.search(line)
                if m_tf:
                    last_tf_size = float(m_tf.group(1))

            if op_last == 'Tm' and n_parts == 7:
                try:
                    ta, tb, tc, td, te, tf_val = (float(parts[0]), float(parts[1]), float(parts[2]),
                                                  float(parts[3]), float(parts[4]), float(parts[5]))
                    ux, uy = transform_pt(te, tf_val)
                    bt_records.append((ux, uy, effective_layer(), len(all_strokes_pt)))
                    t_scale = math.hypot(ta, tb) * math.hypot(ctm[0], ctm[1])
                    ang = math.degrees(math.atan2(tb, ta))
                    if rotate == 270:
                        ang = (ang + 90.0) % 360.0
                    if abs(ang) < 1.5 or abs(ang - 360.0) < 1.5:
                        ang = 0.0
                    elif abs(ang - 90.0) < 1.5 or abs(ang - 270.0) < 1.5:
                        ang = 90.0
                    last_tm_info = (ux, uy, ang, max(last_tf_size * t_scale, 4.0))
                    continue
                except ValueError:
                    pass

            if line == r'(\/) Tj':
                escaped_slashes.append(last_tm_info)
                continue

            if op_first == 'BT':
                in_bt = True
                has_bt_block = True
                continue
            if op_first == 'ET':
                in_bt = False
                continue
            if in_bt:
                continue

            if op_first == 'q':
                ctm_stack.append((ctm, stroke_rgb, fill_rgb, dash_ltype, dash_period_pt, lineweight_pt))
                continue
            if op_first == 'Q':
                if ctm_stack:
                    ctm, stroke_rgb, fill_rgb, dash_ltype, dash_period_pt, lineweight_pt = ctm_stack.pop()
                continue

            if op_last == 'l' and n_parts == 3:
                try:
                    curr_subpath.append(transform_pt(float(parts[0]), float(parts[1])))
                    continue
                except ValueError:
                    pass
            elif op_last == 'h' and n_parts == 4 and parts[2] == 'l':
                try:
                    curr_subpath.append(transform_pt(float(parts[0]), float(parts[1])))
                    if len(curr_subpath) >= 2:
                        subpaths.append((curr_subpath, True, curr_has_bezier))
                        curr_subpath = []
                        curr_has_bezier = False
                    continue
                except ValueError:
                    pass

            if op_last == 'm' and n_parts == 3:
                try:
                    if len(curr_subpath) >= 2:
                        subpaths.append((curr_subpath, False, curr_has_bezier))
                    curr_subpath = [transform_pt(float(parts[0]), float(parts[1]))]
                    curr_has_bezier = False
                    continue
                except ValueError:
                    pass

            if op_last == 'cm' and n_parts == 7:
                try:
                    new_m = (float(parts[0]), float(parts[1]), float(parts[2]),
                             float(parts[3]), float(parts[4]), float(parts[5]))
                    ctm = mat_mul(new_m, ctm)
                    continue
                except ValueError:
                    pass

            if op_last == 'RG' and n_parts == 4:
                try:
                    stroke_rgb = (float(parts[0]), float(parts[1]), float(parts[2]))
                    continue
                except ValueError:
                    pass
            if op_last == 'rg' and n_parts == 4:
                try:
                    fill_rgb = (float(parts[0]), float(parts[1]), float(parts[2]))
                    continue
                except ValueError:
                    pass
            if op_last == 'G' and n_parts == 2:
                try:
                    stroke_rgb = gray_to_rgb(float(parts[0]))
                    continue
                except ValueError:
                    pass
            if op_last == 'g' and n_parts == 2:
                try:
                    fill_rgb = gray_to_rgb(float(parts[0]))
                    continue
                except ValueError:
                    pass
            if op_last == 'K' and n_parts == 5:
                try:
                    stroke_rgb = cmyk_to_rgb(float(parts[0]), float(parts[1]), float(parts[2]), float(parts[3]))
                    continue
                except ValueError:
                    pass
            if op_last == 'k' and n_parts == 5:
                try:
                    fill_rgb = cmyk_to_rgb(float(parts[0]), float(parts[1]), float(parts[2]), float(parts[3]))
                    continue
                except ValueError:
                    pass
            if op_last == 'w' and n_parts == 2:
                try:
                    ctm_sc = math.hypot(ctm[0], ctm[1]) or 1.0
                    lineweight_pt = max(0.0, float(parts[0])) * ctm_sc
                    continue
                except ValueError:
                    pass

            if line == 'n' or 'W n' in line or 'W* n' in line:
                curr_subpath = []
                curr_has_bezier = False
                subpaths = []
                continue

            if op_last == 're' and n_parts == 5:
                try:
                    if len(curr_subpath) >= 2:
                        subpaths.append((curr_subpath, False, curr_has_bezier))
                        curr_subpath = []
                        curr_has_bezier = False
                    rx, ry, rw, rh = float(parts[0]), float(parts[1]), float(parts[2]), float(parts[3])
                    r_pts = [
                        transform_pt(rx, ry),
                        transform_pt(rx + rw, ry),
                        transform_pt(rx + rw, ry + rh),
                        transform_pt(rx, ry + rh),
                    ]
                    subpaths.append((r_pts, True, False))
                    continue
                except ValueError:
                    pass

            if curr_subpath and ((op_last == 'c' and n_parts == 7) or (n_parts == 8 and parts[6] == 'c' and op_last in _CURVE_END_OPS)):
                try:
                    p0 = curr_subpath[-1]
                    p1 = transform_pt(float(parts[0]), float(parts[1]))
                    p2 = transform_pt(float(parts[2]), float(parts[3]))
                    p3 = transform_pt(float(parts[4]), float(parts[5]))
                    curr_subpath.extend(cubic_bezier(p0, p1, p2, p3, steps=12)[1:])
                    curr_has_bezier = True
                    if n_parts == 8:
                        op2 = op_last
                        subpaths.append((curr_subpath, op2 in _CLOSE_PAINT_OPS, curr_has_bezier))
                        curr_subpath = []
                        curr_has_bezier = False
                        _emit_painted_subpaths(op2, subpaths)
                        subpaths = []
                    continue
                except ValueError:
                    pass

            if curr_subpath and n_parts == 5 and op_last in ('v', 'y'):
                try:
                    p0 = curr_subpath[-1]
                    pa = transform_pt(float(parts[0]), float(parts[1]))
                    pb = transform_pt(float(parts[2]), float(parts[3]))
                    if op_last == 'v':
                        curr_subpath.extend(cubic_bezier(p0, p0, pa, pb, steps=12)[1:])
                    else:
                        curr_subpath.extend(cubic_bezier(p0, pa, pb, pb, steps=12)[1:])
                    curr_has_bezier = True
                    continue
                except ValueError:
                    pass

            if line == 'h':
                if len(curr_subpath) >= 2:
                    subpaths.append((curr_subpath, True, curr_has_bezier))
                    curr_subpath = []
                    curr_has_bezier = False
                continue

    parse_stream_lines(data)

    # 若页面无任何 BT/ET 内嵌文本块（纯 SHX 矢量图纸），直接跳过耗时的 pdfplumber 全页解析
    if has_bt_block or bt_records or escaped_slashes:
        pdf_texts_pt = extract_sorted_pdf_texts(
            pdf_path, bt_records, escaped_slashes, all_strokes_pt, page_index=page_index, plumber_doc=plumber_doc
        )
    else:
        pdf_texts_pt = []

    # 若当前页为纯扫描件（无矢量笔画、无填充且无内嵌文字），返回 None 由上层触发光栅回退
    if len(all_strokes_pt) < 5 and len(pdf_texts_pt) == 0 and len(hatches_pt) == 0:
        return None

    recognizer = UniversalTextRecognizer(cfg)

    exact_shx_strokes_pt = []
    (
        used_stroke_indices,
        used_solid_indices,
        used_pdf_text_indices,
        native_dims_pt,
        standalone_shx_texts,
        single_arrows_pt,
        typical_arrow_len_pt,
        auto_scale,
    ) = assemble_all_annotations(
        solids_pt,
        all_strokes_pt,
        pdf_texts_pt,
        recognizer,
        page_size_pt=(mb_w, mb_h),
        exact_shx_strokes_out=exact_shx_strokes_pt,
    )

    scale_from_pt = cfg.user_scale if cfg.user_scale is not None else auto_scale
    global_ltscale = round(max(0.1, min(1000.0, scale_from_pt / PT_TO_MM)), 4)

    def _compute_ent_ltscale(lt_name, dp_pt):
        base_len = LTYPE_PATTERN_LENGTHS.get(lt_name or "", 0.0)
        if base_len <= 0.0 or not dp_pt or dp_pt <= 1e-6:
            return None
        period_mm = dp_pt * scale_from_pt
        return round(max(0.01, min(1000.0, period_mm / (base_len * global_ltscale))), 4)

    raw_lines_out, circles_out, arcs_out, polylines_out = [], [], [], []
    for s_idx, s_info in enumerate(all_strokes_pt):
        if s_idx in used_stroke_indices:
            continue
        layer = s_info['layer']
        aci = s_info['aci']
        st_ltype = s_info.get('ltype')
        st_ltscale = _compute_ent_ltscale(st_ltype, s_info.get('dash_period_pt', 0.0))
        st_lw = s_info.get('lineweight')
        sp_pts = [(p[0] * scale_from_pt, p[1] * scale_from_pt) for p in s_info['pts']]
        is_closed = s_info['closed']

        if s_info['has_bezier'] or len(sp_pts) >= 5:
            fit_res = fit_circle_or_arc(sp_pts, layer_name=layer, scale_Hint=scale_from_pt)
            if fit_res is not None:
                kind, cx, cy, r, a0, a1 = fit_res
                if kind == 'CIRCLE':
                    circles_out.append(with_style((layer, aci, cx, cy, r), ltype=st_ltype, ltscale=st_ltscale, lineweight=st_lw))
                else:
                    arcs_out.append(with_style((layer, aci, cx, cy, r, a0, a1), ltype=st_ltype, ltscale=st_ltscale, lineweight=st_lw))
                continue

        if not is_closed:
            sp_pts = simplify_collinear_pts(sp_pts, tol=0.015 * scale_from_pt)

        if len(sp_pts) == 2 and not is_closed:
            if math.hypot(sp_pts[0][0] - sp_pts[1][0], sp_pts[0][1] - sp_pts[1][1]) > 1e-4:
                raw_lines_out.append(with_style((layer, aci, sp_pts[0], sp_pts[1]), ltype=st_ltype, ltscale=st_ltscale, lineweight=st_lw))
        elif len(sp_pts) >= 2:
            polylines_out.append(with_style((layer, aci, sp_pts, is_closed), ltype=st_ltype, ltscale=st_ltscale, lineweight=st_lw))

    # 1) 先执行退化闭合共线环还原、中心线十字交点虚线圆孔重构与共线合并，使 DIM/TXT 层上的退化环先还原为 LINE
    raw_lines_out, circles_out, arcs_out, polylines_out = reconstruct_dashed_and_center_entities(
        raw_lines_out, circles_out, arcs_out, polylines_out, typical_arrow_len_pt * scale_from_pt
    )
    # 2) 再串联标注层的引线折线，避免将外形轮廓在线端交点处串联成畸形折线
    lines_out, merged_dim_polys = chain_annotation_polylines(raw_lines_out, tol=0.12 * scale_from_pt)
    polylines_out.extend(merged_dim_polys)

    dimensions_out = []
    for k, d in enumerate(native_dims_pt, start=1):
        sc = scale_from_pt
        tx0, ty0, tx1, ty1 = [v * sc for v in d['text_bbox']]
        if d['text_pos_direct'] is not None:
            t_ins = (d['text_pos_direct'][0] * sc, d['text_pos_direct'][1] * sc)
            h_mm = max(2.0 * sc, d['text_pos_direct'][2] * sc)
            t_mid = (0.5 * (tx0 + tx1), 0.5 * (ty0 + ty1))
        else:
            t_ins = (tx0, ty0) if d['is_horiz'] else (tx1, ty0)
            t_mid = (0.5 * (tx0 + tx1), 0.5 * (ty0 + ty1))
            h_mm = max(2.5 * sc, (ty1 - ty0) if d['is_horiz'] else (tx1 - tx0))

        extra_txts_mm = []
        for et in d.get('extra_texts', []):
            extra_txts_mm.append((
                et['text'],
                (et['x'] * sc, et['y'] * sc),
                max(1.5 * sc, et['font_h'] * 0.65 * sc),
                et['angle'],
            ))

        dimensions_out.append({
            'kind': d['kind'],
            'block_name': f"*D{k}",
            'layer': d['layer'],
            'aci': d['aci'],
            't1': (d['t1'][0] * sc, d['t1'][1] * sc),
            't2': (d['t2'][0] * sc, d['t2'][1] * sc),
            'defpoint1': (d['defpoint1'][0] * sc, d['defpoint1'][1] * sc),
            'defpoint2': (d['defpoint2'][0] * sc, d['defpoint2'][1] * sc),
            'text_mid': t_mid,
            'text_ins': t_ins,
            'text_height': h_mm,
            'arrow_len': d['arrow_len_pt'] * sc,
            'text': d['text'],
            'dim_angle_deg': d['dim_angle_deg'],
            'angle_deg': d['angle_deg'],
            'arrow1_pts': [(p[0] * sc, p[1] * sc) for p in d['arrow1_pts']],
            'arrow2_pts': [(p[0] * sc, p[1] * sc) for p in d['arrow2_pts']],
            'dim_lines': [((p0[0] * sc, p0[1] * sc), (p1[0] * sc, p1[1] * sc)) for p0, p1 in d['dim_lines']],
            'ext_lines': [((p0[0] * sc, p0[1] * sc), (p1[0] * sc, p1[1] * sc)) for p0, p1 in d['ext_lines']],
            'arcs': [(cx * sc, cy * sc, r * sc, a0, a1_ang) for cx, cy, r, a0, a1_ang in d.get('arcs', [])],
            'extra_texts': extra_txts_mm,
            'text_strokes': [
                (st_lay, st_aci, [(p[0] * sc, p[1] * sc) for p in st_pts], st_closed)
                for st_lay, st_aci, st_pts, st_closed in d.get('text_strokes', [])
            ],
        })

    texts_out = list(standalone_shx_texts)
    seen_texts = set()
    for t_idx, pt_item in enumerate(pdf_texts_pt):
        if t_idx in used_pdf_text_indices:
            continue
        txt = pt_item['text']
        key = (txt, round(pt_item['x'], 1), round(pt_item['y'], 1))
        if key in seen_texts:
            continue
        seen_texts.add(key)
        x_mm = pt_item['x'] * scale_from_pt
        y_mm = pt_item['y'] * scale_from_pt
        # 标题栏/表格内嵌 TTF 字高按 0.62 校准为 CAD SHX 标准字高，避免溢出单元格
        h_factor = 0.62 if is_title_or_frame_layer(pt_item['layer']) else 0.70
        h_mm = pt_item['font_h'] * scale_from_pt * h_factor
        texts_out.append((pt_item['layer'], pt_item['aci'], txt, x_mm, y_mm, h_mm, pt_item['angle']))

    lines_out, polylines_out, texts_out, sym_blocks_out = assemble_annotation_blocks(
        lines_out, polylines_out, solids_pt, texts_out, single_arrows_pt, used_solid_indices, scale_from_pt, typical_arrow_len_pt,
        circles_out=circles_out, dimensions_out=dimensions_out
    )

    solids_out = [
        (layer, aci, [(p[0] * scale_from_pt, p[1] * scale_from_pt) for p in pts])
        for idx, (layer, aci, pts, _) in enumerate(solids_pt)
        if idx not in used_solid_indices
    ]

    lines_out, polylines_out, solids_out, hatch_blocks = detect_and_assemble_hatch_regions(
        lines_out, polylines_out, solids_out, typical_arrow_len_pt * scale_from_pt
    )
    sym_blocks_out.extend(hatch_blocks)
    sym_blocks_out, _ = deduplicate_and_instantiate_block_references(sym_blocks_out)

    hatches_out = [
        {
            "layer": h["layer"],
            "aci": h["aci"],
            "loops": [
                [(p[0] * scale_from_pt, p[1] * scale_from_pt) for p in lp]
                for lp in h["loops"]
            ],
            "fill_rule": h.get("fill_rule", "nonzero"),
            "lineweight": h.get("lineweight"),
        }
        for h in hatches_pt
    ]

    exact_shx_lines_out = []
    exact_shx_polylines_out = []
    for s_info in exact_shx_strokes_pt:
        layer = s_info['layer']
        aci = s_info['aci']
        st_lw = s_info.get('lineweight')
        sp_pts = [(p[0] * scale_from_pt, p[1] * scale_from_pt) for p in s_info['pts']]
        is_closed = bool(s_info['closed'])
        if len(sp_pts) == 2 and not is_closed:
            if math.hypot(sp_pts[0][0] - sp_pts[1][0], sp_pts[0][1] - sp_pts[1][1]) > 1e-6:
                exact_shx_lines_out.append(with_style((layer, aci, sp_pts[0], sp_pts[1]), lineweight=st_lw))
        elif len(sp_pts) >= 2:
            exact_shx_polylines_out.append(with_style((layer, aci, sp_pts, is_closed), lineweight=st_lw))

    return {
        "oc_layers": list(oc_map.values()),
        "scale_from_pt": scale_from_pt,
        "ltscale": global_ltscale,
        "lines_out": lines_out,
        "exact_shx_lines_out": exact_shx_lines_out,
        "circles_out": circles_out,
        "arcs_out": arcs_out,
        "polylines_out": polylines_out,
        "exact_shx_polylines_out": exact_shx_polylines_out,
        "solids_out": solids_out,
        "hatches_out": hatches_out,
        "texts_out": texts_out,
        "dimensions_out": dimensions_out,
        "sym_blocks_out": sym_blocks_out,
        "absorbed": len(used_stroke_indices) + len(used_solid_indices),
    }


def convert_vector_pdf_to_dxf(pdf_path, out_dxf_path, config: EngineConfig = None):
    """支持单页及多页打印版（矢量）PDF 自动横向平铺转换（自动为跨页块名编号）。不支持扫描版。"""
    cfg = config or EngineConfig()
    reader = PdfReader(pdf_path)
    num_pages = len(reader.pages)
    selected_pages = parse_page_selection(getattr(cfg, "pages", None), num_pages)

    all_oc_layers = []
    lines_out, circles_out, arcs_out, polylines_out = [], [], [], []
    exact_shx_lines_out, exact_shx_polylines_out = [], []
    solids_out, hatches_out, texts_out, dimensions_out, sym_blocks_out = [], [], [], [], []
    total_absorbed = 0
    scale_from_pt = cfg.user_scale or 1.0
    global_ltscale = round(max(0.1, min(1000.0, scale_from_pt / PT_TO_MM)), 4)
    offset_x_mm = 0.0

    # 延迟按需使用轻量文本专用提取器（无 BT 块页面零开销；仅在异常回退时才按需打开 pdfplumber）
    plumber_doc = None

    try:
        for p_idx in selected_pages:
            page_res = _extract_single_pdf_page_entities(pdf_path, reader, p_idx, cfg, plumber_doc=plumber_doc)
            if page_res is None:
                # 打印版 PDF 每页均应含矢量路径或内嵌文字；无任何矢量内容视为扫描版，明确报错
                raise ValueError(
                    f"第 {p_idx + 1} 页未检测到任何矢量内容，可能是扫描版 PDF。"
                    f"本程序仅支持打印版（矢量）PDF，不支持扫描版图纸。"
                )

            scale_from_pt = page_res["scale_from_pt"]
            global_ltscale = page_res.get("ltscale", global_ltscale)
            all_oc_layers.extend(page_res["oc_layers"])
            total_absorbed += page_res["absorbed"]

            dx = offset_x_mm
            for l_item in page_res["lines_out"]:
                lay, aci, p0, p1 = l_item
                lines_out.append(with_style((lay, aci, (p0[0] + dx, p0[1]), (p1[0] + dx, p1[1])), src=l_item))
            for l_item in page_res.get("exact_shx_lines_out", []):
                lay, aci, p0, p1 = l_item
                exact_shx_lines_out.append(with_style((lay, aci, (p0[0] + dx, p0[1]), (p1[0] + dx, p1[1])), src=l_item))
            for c_item in page_res["circles_out"]:
                lay, aci, cx, cy, r = c_item
                circles_out.append(with_style((lay, aci, cx + dx, cy, r), src=c_item))
            for a_item in page_res["arcs_out"]:
                lay, aci, cx, cy, r, a0, a1 = a_item
                arcs_out.append(with_style((lay, aci, cx + dx, cy, r, a0, a1), src=a_item))
            for p_item in page_res["polylines_out"]:
                lay, aci, pts, is_cl = p_item
                polylines_out.append(with_style((lay, aci, [(p[0] + dx, p[1]) for p in pts], is_cl), src=p_item))
            for p_item in page_res.get("exact_shx_polylines_out", []):
                lay, aci, pts, is_cl = p_item
                exact_shx_polylines_out.append(with_style((lay, aci, [(p[0] + dx, p[1]) for p in pts], is_cl), src=p_item))
            for lay, aci, pts in page_res["solids_out"]:
                solids_out.append((lay, aci, [(p[0] + dx, p[1]) for p in pts]))
            for h in page_res.get("hatches_out", []):
                hatches_out.append({
                    "layer": h["layer"],
                    "aci": h["aci"],
                    "loops": [[(p[0] + dx, p[1]) for p in lp] for lp in h["loops"]],
                    "fill_rule": h.get("fill_rule", "nonzero"),
                    "lineweight": h.get("lineweight"),
                })
            for lay, aci, txt, tx, ty, th, tang in page_res["texts_out"]:
                texts_out.append((lay, aci, txt, tx + dx, ty, th, tang))

            for d in page_res["dimensions_out"]:
                d_copy = dict(d)
                d_copy["block_name"] = f"*D{len(dimensions_out) + 1}"
                d_copy["t1"] = (d["t1"][0] + dx, d["t1"][1])
                d_copy["t2"] = (d["t2"][0] + dx, d["t2"][1])
                d_copy["defpoint1"] = (d["defpoint1"][0] + dx, d["defpoint1"][1])
                d_copy["defpoint2"] = (d["defpoint2"][0] + dx, d["defpoint2"][1])
                d_copy["text_mid"] = (d["text_mid"][0] + dx, d["text_mid"][1])
                d_copy["text_ins"] = (d["text_ins"][0] + dx, d["text_ins"][1])
                d_copy["arrow1_pts"] = [(p[0] + dx, p[1]) for p in d["arrow1_pts"]]
                d_copy["arrow2_pts"] = [(p[0] + dx, p[1]) for p in d["arrow2_pts"]]
                d_copy["dim_lines"] = [((p0[0] + dx, p0[1]), (p1[0] + dx, p1[1])) for p0, p1 in d["dim_lines"]]
                d_copy["ext_lines"] = [((p0[0] + dx, p0[1]), (p1[0] + dx, p1[1])) for p0, p1 in d["ext_lines"]]
                d_copy["arcs"] = [(acx + dx, acy, ar, aa0, aa1) for acx, acy, ar, aa0, aa1 in d.get("arcs", [])]
                d_copy["extra_texts"] = [(et_t, (et_p[0] + dx, et_p[1]), et_h, et_a) for et_t, et_p, et_h, et_a in d.get("extra_texts", [])]
                d_copy["text_strokes"] = [
                    (st_lay, st_aci, [(p[0] + dx, p[1]) for p in st_pts], st_cl)
                    for st_lay, st_aci, st_pts, st_cl in d.get("text_strokes", [])
                ]
                dimensions_out.append(d_copy)

            for sb in page_res["sym_blocks_out"]:
                sb_copy = dict(sb)
                sb_copy["ins_pt"] = (sb["ins_pt"][0] + dx, sb["ins_pt"][1])
                sym_blocks_out.append(sb_copy)

            page_xs = (
                [p[0] for _, _, p0, p1 in lines_out for p in (p0, p1)]
                + [p[0] for _, _, p0, p1 in exact_shx_lines_out for p in (p0, p1)]
                + [p[0] for _, _, pts, _ in polylines_out for p in pts]
                + [p[0] for _, _, pts, _ in exact_shx_polylines_out for p in pts]
                + [p[0] for h in hatches_out for lp in h["loops"] for p in lp]
            )
            if page_xs:
                offset_x_mm = max(page_xs) + 150.0
    finally:
        if plumber_doc is not None:
            try:
                plumber_doc.close()
            except Exception:
                pass

    if not lines_out and not exact_shx_lines_out and not circles_out and not polylines_out and not exact_shx_polylines_out and not texts_out and not hatches_out:
        raise ValueError(
            "整份 PDF 未提取到任何矢量图元或文字，可能是扫描版 PDF。"
            "本程序仅支持打印版（矢量）PDF，不支持扫描版图纸。"
        )

    all_layers = sorted(set(
        all_oc_layers
        + [l[0] for l in lines_out]
        + [c[0] for c in circles_out]
        + [a[0] for a in arcs_out]
        + [p[0] for p in polylines_out]
        + [t[0] for t in texts_out]
        + [h["layer"] for h in hatches_out]
        + [d["layer"] for d in dimensions_out]
        + _collect_block_sub_layers(sym_blocks_out)
        + ["0"]
    ))
    sym_blocks_out, unique_blk_defs = deduplicate_and_instantiate_block_references(sym_blocks_out)

    # 标准图层分层：把所有实体归入 文字/标注/轮廓/图框 四层（standard_layers=False 时保留原图层名）
    unrecognized_texts = sum(1 for t in texts_out if "?" in str(t[2]))
    if getattr(cfg, "standard_layers", True):
        naming = getattr(cfg, "layer_naming", "zh")

        def _remap_styled(item, new_lay):
            old_lay = item[0]
            lt, sc, lw = get_entity_style(item)
            if not lt or lt == "CONTINUOUS":
                inferred_lt = _infer_layer_default_ltype(old_lay)
                if inferred_lt:
                    lt = inferred_lt
            return with_style((new_lay,) + tuple(item[1:]), ltype=lt, ltscale=sc, lineweight=lw)

        lines_out = [_remap_styled(it, remap_to_standard_layer(it[0], naming)) for it in lines_out]
        exact_shx_lines_out = [_remap_styled(it, remap_to_standard_layer(it[0], naming, is_text=True)) for it in exact_shx_lines_out]
        circles_out = [_remap_styled(it, remap_to_standard_layer(it[0], naming)) for it in circles_out]
        arcs_out = [_remap_styled(it, remap_to_standard_layer(it[0], naming)) for it in arcs_out]
        polylines_out = [_remap_styled(it, remap_to_standard_layer(it[0], naming)) for it in polylines_out]
        exact_shx_polylines_out = [_remap_styled(it, remap_to_standard_layer(it[0], naming, is_text=True)) for it in exact_shx_polylines_out]
        solids_out = [(remap_to_standard_layer(lay, naming), aci, pts) for lay, aci, pts in solids_out]
        for h in hatches_out:
            h["layer"] = remap_to_standard_layer(h["layer"], naming)
        texts_out = [(remap_to_standard_layer(lay, naming, is_text=True), aci, txt, x, y, h, ang) for lay, aci, txt, x, y, h, ang in texts_out]
        for d in dimensions_out:
            d["layer"] = remap_to_standard_layer(d["layer"], naming, is_dimension=True)
            if d.get("text_strokes"):
                d["text_strokes"] = [
                    (d["layer"], st_aci, st_pts, st_cl)
                    for _, st_aci, st_pts, st_cl in d["text_strokes"]
                ]
        for sb in sym_blocks_out:
            sb["layer"] = remap_to_standard_layer(sb["layer"], naming)
            for key, is_txt in (("polylines", False), ("lines", False), ("solids", False), ("circles", False), ("arcs", False), ("texts", True)):
                remapped = []
                for item in sb.get(key, []):
                    new_lay = remap_to_standard_layer(item[0], naming, is_text=is_txt)
                    remapped.append(_remap_styled(item, new_lay) if not is_txt else (new_lay,) + tuple(item[1:]))
                sb[key] = remapped
        all_layers = sorted(set(
            [l[0] for l in lines_out]
            + [c[0] for c in circles_out]
            + [a[0] for a in arcs_out]
            + [p[0] for p in polylines_out]
            + [t[0] for t in texts_out]
            + [h["layer"] for h in hatches_out]
            + [d["layer"] for d in dimensions_out]
            + _collect_block_sub_layers(sym_blocks_out)
            + ["0"]
        ))

    exact_shx_stroke_cnt = len(exact_shx_lines_out) + len(exact_shx_polylines_out)
    if exact_shx_lines_out:
        lines_out.extend(exact_shx_lines_out)
    if exact_shx_polylines_out:
        polylines_out.extend(exact_shx_polylines_out)
    if exact_shx_stroke_cnt:
        all_layers = sorted(set(
            all_layers
            + [l[0] for l in exact_shx_lines_out]
            + [p[0] for p in exact_shx_polylines_out]
        ))

    dxf_ver = getattr(cfg, "dxf_version", "AC1032")
    use_lw = getattr(cfg, "use_lwpolyline", True)
    resolved_ver = write_standard_dxf(
        out_dxf_path, all_layers, lines_out, circles_out, arcs_out, polylines_out,
        solids_out, texts_out, dimensions_out, sym_blocks_out,
        use_lwpolyline=use_lw, dxf_version=dxf_ver,
        hatches_out=hatches_out, ltscale=global_ltscale
    )

    leaders_cnt = sum(1 for sb in sym_blocks_out if sb["block_name"].startswith(("LEADER_MARK", "CALLOUT_MARK", "WELD_MARK")))
    tables_cnt = sum(1 for sb in sym_blocks_out if sb["block_name"].startswith(("TABLE_BLOCK", "TITLE_TABLE")))
    hatches_cnt = sum(1 for sb in sym_blocks_out if sb["block_name"].startswith("HATCH_REGION"))

    return {
        "version": __version__,
        "copyright": __copyright__,
        "dxf_version": resolved_ver,
        "mode": "vector_pdf",
        "pages_processed": len(selected_pages),
        "pages_total": num_pages,
        "pages_selected": [i + 1 for i in selected_pages],
        "auto_scale_mm_per_pt": round(scale_from_pt, 4),
        "standard_layers": bool(getattr(cfg, "standard_layers", True)),
        "shx_text_fidelity": resolve_shx_fidelity(cfg),
        "exact_shx_strokes": exact_shx_stroke_cnt,
        "unrecognized_texts": unrecognized_texts,
        "layers": all_layers,
        "native_dimensions_assembled": len(dimensions_out),
        "annotation_blocks_assembled": len(sym_blocks_out),
        "unique_block_definitions": unique_blk_defs,
        "block_insert_references": len(sym_blocks_out),
        "leaders_recognized": leaders_cnt,
        "tables_recognized": tables_cnt,
        "hatch_regions_recognized": hatches_cnt,
        "lines": len(lines_out),
        "circles": len(circles_out),
        "arcs": len(arcs_out),
        "polylines": len(polylines_out),
        "loose_solids_remaining": len(solids_out),
        "solid_hatches": len(hatches_out),
        "standalone_editable_texts": len(texts_out),
        "total_scattered_entities_absorbed": total_absorbed,
    }
