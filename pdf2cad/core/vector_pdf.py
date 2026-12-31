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
from collections import defaultdict
import math
import re

import pdfplumber
from pypdf import PdfReader

from .annotations import assemble_all_annotations
from .cid_font_fallback import _collect_page_font_dicts, build_glyph_solid_hatches, extract_cid_group_vector_clusters
from .blocks import assemble_annotation_blocks, detect_and_assemble_hatch_regions, deduplicate_and_instantiate_block_references
from .contour import (
    chain_annotation_polylines,
    overkill_deduplicate_entities,
    rebuild_contour_polylines_deg2,
    reconstruct_dashed_and_center_entities,
)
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
    pdf_rgb_to_color_token,
    sanitize_layer_name,
    snap_lineweight_pt_to_acad,
    with_style,
)
from .geometry import cubic_bezier, fit_circle_or_arc, merge_split_arrow_subpaths, simplify_collinear_pts
from .text_extract import compute_adaptive_width_factor, extract_sorted_pdf_texts
from ..ocr.recognizer import UniversalTextRecognizer
from .config import EngineConfig, parse_page_selection, resolve_shx_fidelity
from .preflight import preflight_pdf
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
# 单次扫描 PDF 内容流词法分析正则（纯标准库，C 层一次切分，消除全文正则替换与 splitlines/split 开销）
_RE_PDF_COMMENT = re.compile(r'%[^\r\n]*')
_RE_PDF_TOK = re.compile(
    r'\((?:\\.|[^\\()])*\)|<<|>>|<[0-9A-Fa-f\s]*>|\[|\]|/[^\s\[\]()<>/{}%]+|[^\s\[\]()<>/{}%]+'
)
_NUM_LEAD_CHARS = frozenset('0123456789-.+')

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
        for h_item in sb.get("hatches", []):
            if h_item:
                out.append(h_item.get("layer", "0"))
        for attr in sb.get("attributes", []):
            out.append(attr.get("layer", "0"))
    return out


def _extract_single_pdf_page_entities(pdf_path, reader, page_index: int, cfg: EngineConfig, plumber_doc=None, recognizer=None):
    page = reader.pages[page_index]
    rotate = int(page.get('/Rotate') or 0) % 360
    mediabox = [float(v) for v in page.mediabox]
    mb_w, mb_h = mediabox[2] - mediabox[0], mediabox[3] - mediabox[1]

    # Each Form XObject owns its resource dictionary. Resource names are
    # lexical, not page-global: nested /Fm0 can refer to a different form.
    # Cache decoded streams by object identity, while resolving Do in the
    # current scope. Repeated sibling invocations remain valid.
    scope_cache = {}
    form_cache = {}
    active_forms = set()

    def resource_scope(resources):
        res = resources.get_object() if hasattr(resources, "get_object") else resources
        key = id(res)
        if key in scope_cache:
            return scope_cache[key]
        layers, xobjects = {}, {}
        if '/Properties' in res:
            props = res['/Properties'].get_object()
            for k, v in props.items():
                obj = v.get_object()
                if '/Name' in obj:
                    layers[('/OC', k)] = sanitize_layer_name(obj['/Name'])
                # Adobe Illustrator marks named design layers with /Layer
                # BDC and a property /Title instead of an OCG /Name.
                # The tag must actually be /Layer to use this name.
                if '/Title' in obj:
                    layers[('/Layer', k)] = sanitize_layer_name(obj['/Title'])
        if '/XObject' in res:
            xobjects = res['/XObject'].get_object()
        color_spaces = res.get('/ColorSpace', {})
        if hasattr(color_spaces, 'get_object'):
            color_spaces = color_spaces.get_object()
        scope = (layers, xobjects, color_spaces)
        scope_cache[key] = scope
        return scope

    page_scope = resource_scope(page.get('/Resources', {}))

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
    # PDF graphics state initially uses DeviceGray black.
    stroke_rgb = fill_rgb = (0.0, 0.0, 0.0)
    stroke_cs = fill_cs = '/DeviceGray'
    unsupported_color_spaces = set()
    def device_color_space(name, spaces):
        if name in ('/DeviceGray', '/DeviceRGB', '/DeviceCMYK'):
            return name
        try:
            spec = spaces[name].get_object()
            if isinstance(spec, str):
                return spec if spec in ('/DeviceGray', '/DeviceRGB', '/DeviceCMYK') else None
            if spec[0] == '/ICCBased':
                profile = spec[1].get_object()
                n = int(profile.get('/N', 0))
                alternate = str(profile.get('/Alternate', ''))
                default = {1: '/DeviceGray', 3: '/DeviceRGB', 4: '/DeviceCMYK'}.get(n)
                # Use PDF alternate/device components. ICC profile transforms
                # are deliberately not advertised as color-managed accuracy.
                return default if alternate in ('', default) else None
            if spec[0] == '/CalGray':
                return '/DeviceGray'
            if spec[0] == '/CalRGB':
                return '/DeviceRGB'
        except (KeyError, IndexError, TypeError, ValueError, AttributeError):
            pass
        return None

    def device_components_to_rgb(space, values):
        n = {'/DeviceGray': 1, '/DeviceRGB': 3, '/DeviceCMYK': 4}.get(space)
        if n is None or len(values) != n:
            return None
        try:
            vals = [float(x) for x in values]
            if any(not math.isfinite(x) for x in vals):
                return None
            if n == 1:
                return gray_to_rgb(vals[0])
            if n == 3:
                return tuple(vals)
            return cmyk_to_rgb(*vals)
        except (TypeError, ValueError):
            return None
    dash_ltype = "CONTINUOUS"
    dash_period_pt = 0.0
    lineweight_pt = None
    in_bt = False
    has_bt_block = False
    image_drawn = False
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

    def _emit_painted_subpaths(paint_op, raw_subpaths):
        eff_lay = effective_layer()
        stroke_aci = pdf_rgb_to_color_token(stroke_rgb)
        fill_aci = pdf_rgb_to_color_token(fill_rgb)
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

    def parse_stream_lines(stream_text, scope):
        """单次扫描词法 tokenizer + 操作数栈状态机，替代全文正则替换与逐行 split，坐标零漂移。"""
        nonlocal ctm, current_layer, stroke_rgb, fill_rgb, stroke_cs, fill_cs, dash_ltype, dash_period_pt, lineweight_pt
        nonlocal in_bt, has_bt_block, last_tf_size, last_tm_info, image_drawn
        nonlocal curr_subpath, curr_has_bezier, subpaths

        oc_map, xobjects, color_spaces = scope
        if '%' in stream_text:
            stream_text = _RE_PDF_COMMENT.sub('', stream_text)
        tokens = _RE_PDF_TOK.findall(stream_text)

        # 缓存当前 CTM 分量与旋转模式，避免热路径逐顶点二次函数调用
        ca, cb, cc, cd, ce, cf = ctm
        rot = rotate
        w_mb, h_mb = mb_w, mb_h
        num_leads = _NUM_LEAD_CHARS
        paint_ops = _PAINT_OPS
        close_paint_ops = _CLOSE_PAINT_OPS
        _float = float
        _hypot = math.hypot

        def _xform(xr, yr):
            xp = ca * xr + cc * yr + ce
            yp = cb * xr + cd * yr + cf
            if rot == 0:
                return (xp, yp)
            if rot == 90:
                return (yp, w_mb - xp)
            if rot == 180:
                return (w_mb - xp, h_mb - yp)
            if rot == 270:
                return (h_mb - yp, xp)
            return (xp, yp)

        operands = []
        in_array = False
        array_buf = None

        for tok in tokens:
            c0 = tok[0]
            if c0 in num_leads:
                if in_array:
                    array_buf.append(tok)
                else:
                    operands.append(tok)
                continue
            if c0 == '[':
                in_array = True
                array_buf = []
                continue
            if c0 == ']':
                in_array = False
                operands.append(array_buf if array_buf is not None else [])
                array_buf = None
                continue
            if c0 == '/' or c0 == '(' or c0 == '<' or tok == '>>':
                if in_array:
                    array_buf.append(tok)
                else:
                    operands.append(tok)
                continue

            # 算子分发（按 CAD 图纸出现频率排序：l / m / c / S / f / h 优先）
            if tok == 'l':
                if not in_bt and len(operands) >= 2:
                    try:
                        curr_subpath.append(_xform(_float(operands[-2]), _float(operands[-1])))
                    except (ValueError, TypeError):
                        pass
                operands.clear()
                continue

            if tok == 'm':
                if not in_bt and len(operands) >= 2:
                    try:
                        if len(curr_subpath) >= 2:
                            subpaths.append((curr_subpath, False, curr_has_bezier))
                        curr_subpath = [_xform(_float(operands[-2]), _float(operands[-1]))]
                        curr_has_bezier = False
                    except (ValueError, TypeError):
                        pass
                operands.clear()
                continue

            if tok in paint_ops:
                if not in_bt:
                    if len(curr_subpath) >= 2:
                        subpaths.append((curr_subpath, tok in close_paint_ops, curr_has_bezier))
                    curr_subpath = []
                    curr_has_bezier = False
                    _emit_painted_subpaths(tok, subpaths)
                    subpaths = []
                operands.clear()
                continue

            if tok == 'c':
                if not in_bt and curr_subpath and len(operands) >= 6:
                    try:
                        p0 = curr_subpath[-1]
                        p1 = _xform(_float(operands[-6]), _float(operands[-5]))
                        p2 = _xform(_float(operands[-4]), _float(operands[-3]))
                        p3 = _xform(_float(operands[-2]), _float(operands[-1]))
                        curr_subpath.extend(cubic_bezier(p0, p1, p2, p3, steps=12)[1:])
                        curr_has_bezier = True
                    except (ValueError, TypeError):
                        pass
                operands.clear()
                continue

            if tok == 'h':
                if not in_bt and len(curr_subpath) >= 2:
                    subpaths.append((curr_subpath, True, curr_has_bezier))
                    curr_subpath = []
                    curr_has_bezier = False
                operands.clear()
                continue

            if tok == 're':
                if not in_bt and len(operands) >= 4:
                    try:
                        if len(curr_subpath) >= 2:
                            subpaths.append((curr_subpath, False, curr_has_bezier))
                            curr_subpath = []
                            curr_has_bezier = False
                        rx = _float(operands[-4])
                        ry = _float(operands[-3])
                        rw = _float(operands[-2])
                        rh = _float(operands[-1])
                        subpaths.append((
                            [_xform(rx, ry), _xform(rx + rw, ry), _xform(rx + rw, ry + rh), _xform(rx, ry + rh)],
                            True,
                            False,
                        ))
                    except (ValueError, TypeError):
                        pass
                operands.clear()
                continue

            if tok == 'q':
                if not in_bt:
                    ctm_stack.append((ctm, stroke_rgb, fill_rgb, stroke_cs, fill_cs, dash_ltype, dash_period_pt, lineweight_pt))
                operands.clear()
                continue

            if tok == 'Q':
                if not in_bt and ctm_stack:
                    ctm, stroke_rgb, fill_rgb, stroke_cs, fill_cs, dash_ltype, dash_period_pt, lineweight_pt = ctm_stack.pop()
                    ca, cb, cc, cd, ce, cf = ctm
                operands.clear()
                continue

            if tok == 'cm':
                if not in_bt and len(operands) >= 6:
                    try:
                        new_m = (
                            _float(operands[-6]), _float(operands[-5]), _float(operands[-4]),
                            _float(operands[-3]), _float(operands[-2]), _float(operands[-1]),
                        )
                        ctm = mat_mul(new_m, ctm)
                        ca, cb, cc, cd, ce, cf = ctm
                    except (ValueError, TypeError):
                        pass
                operands.clear()
                continue

            if tok in ('CS', 'cs'):
                if operands and isinstance(operands[-1], str):
                    new_space = device_color_space(operands[-1], color_spaces)
                    if new_space is None:
                        unsupported_color_spaces.add(operands[-1])
                    # The new color space selects its initial black value.
                    if tok == 'CS':
                        stroke_cs, stroke_rgb = new_space, (0.0, 0.0, 0.0)
                    else:
                        fill_cs, fill_rgb = new_space, (0.0, 0.0, 0.0)
                operands.clear()
                continue

            if tok in ('SC', 'SCN', 'sc', 'scn', 'RG', 'rg', 'G', 'g', 'K', 'k'):
                is_stroke = tok[0].isupper()
                space = {'RG': '/DeviceRGB', 'G': '/DeviceGray', 'K': '/DeviceCMYK'}.get(tok.upper())
                if space is not None:
                    if is_stroke:
                        stroke_cs = space
                    else:
                        fill_cs = space
                else:
                    space = stroke_cs if is_stroke else fill_cs
                rgb = device_components_to_rgb(space, operands)
                if rgb is not None:
                    if is_stroke:
                        stroke_rgb = rgb
                    else:
                        fill_rgb = rgb
                operands.clear()
                continue

            if tok == 'w':
                if not in_bt and operands:
                    try:
                        ctm_sc = _hypot(ca, cb) or 1.0
                        lineweight_pt = max(0.0, _float(operands[-1])) * ctm_sc
                    except (ValueError, TypeError):
                        pass
                operands.clear()
                continue

            if tok == 'd':
                if len(operands) >= 2 and isinstance(operands[-2], list):
                    try:
                        nums = [_float(x) for x in operands[-2]]
                        ctm_sc = _hypot(ca, cb) or 1.0
                        dash_ltype, dash_period_pt = classify_pdf_dash_pattern(nums, ctm_scale=ctm_sc)
                    except (ValueError, TypeError):
                        pass
                operands.clear()
                continue

            if tok == 'v' or tok == 'y':
                if not in_bt and curr_subpath and len(operands) >= 4:
                    try:
                        p0 = curr_subpath[-1]
                        pa = _xform(_float(operands[-4]), _float(operands[-3]))
                        pb = _xform(_float(operands[-2]), _float(operands[-1]))
                        if tok == 'v':
                            curr_subpath.extend(cubic_bezier(p0, p0, pa, pb, steps=12)[1:])
                        else:
                            curr_subpath.extend(cubic_bezier(p0, pa, pb, pb, steps=12)[1:])
                        curr_has_bezier = True
                    except (ValueError, TypeError):
                        pass
                operands.clear()
                continue

            if tok == 'n':
                if not in_bt:
                    curr_subpath = []
                    curr_has_bezier = False
                    subpaths = []
                operands.clear()
                continue

            if tok == 'BDC':
                oc_layer_stack.append(current_layer)
                if len(operands) >= 2 and operands[-2] in ('/OC', '/Layer') and isinstance(operands[-1], str):
                    current_layer = oc_map.get((operands[-2], operands[-1]), current_layer)
                operands.clear()
                continue

            if tok == 'BMC':
                oc_layer_stack.append(current_layer)
                operands.clear()
                continue

            if tok == 'EMC':
                if oc_layer_stack:
                    current_layer = oc_layer_stack.pop()
                operands.clear()
                continue

            if tok == 'Do':
                name = operands[-1] if operands and isinstance(operands[-1], str) else None
                if name in xobjects:
                    obj = xobjects[name].get_object()
                    subtype = obj.get('/Subtype')
                    if subtype == '/Image':
                        image_drawn = True
                    elif subtype == '/Form':
                        key = id(obj)
                        if key in active_forms:
                            raise ValueError("PDF contains a cyclic Form XObject reference")
                        if key not in form_cache:
                            fmat = tuple(float(v) for v in obj.get('/Matrix', [1, 0, 0, 1, 0, 0]))
                            fdata = obj.get_data().decode('latin1', errors='replace')
                            # Older forms may omit Resources and use the
                            # invocation scope; do not cache the parent scope.
                            form_cache[key] = (fmat, fdata, obj.get('/Resources'))
                        fmat, fdata, resources = form_cache[key]
                        child_scope = resource_scope(resources) if resources is not None else scope
                        saved_state = (ctm, stroke_rgb, fill_rgb, stroke_cs, fill_cs, dash_ltype, dash_period_pt,
                                       lineweight_pt, current_layer, in_bt, last_tf_size,
                                       last_tm_info, curr_subpath, curr_has_bezier, subpaths)
                        saved_ctm_stack = list(ctm_stack)
                        saved_layer_stack = list(oc_layer_stack)
                        ctm = mat_mul(fmat, ctm)
                        ctm_stack.clear()
                        oc_layer_stack.clear()
                        curr_subpath, curr_has_bezier, subpaths = [], False, []
                        active_forms.add(key)
                        try:
                            parse_stream_lines(fdata, child_scope)
                        finally:
                            active_forms.remove(key)
                            (ctm, stroke_rgb, fill_rgb, stroke_cs, fill_cs, dash_ltype, dash_period_pt,
                             lineweight_pt, current_layer, in_bt, last_tf_size,
                             last_tm_info, curr_subpath, curr_has_bezier, subpaths) = saved_state
                            ctm_stack[:] = saved_ctm_stack
                            oc_layer_stack[:] = saved_layer_stack
                            ca, cb, cc, cd, ce, cf = ctm
                operands.clear()
                continue

            if tok == 'BT':
                in_bt = True
                has_bt_block = True
                operands.clear()
                continue

            if tok == 'ET':
                in_bt = False
                operands.clear()
                continue

            if tok == 'Tf':
                if operands:
                    try:
                        last_tf_size = _float(operands[-1])
                    except (ValueError, TypeError):
                        pass
                operands.clear()
                continue

            if tok == 'Tm':
                if len(operands) >= 6:
                    try:
                        ta = _float(operands[-6])
                        tb = _float(operands[-5])
                        te = _float(operands[-2])
                        tf_val = _float(operands[-1])
                        ux, uy = _xform(te, tf_val)
                        bt_records.append((ux, uy, effective_layer(), len(all_strokes_pt)))
                        t_scale = _hypot(ta, tb) * _hypot(ca, cb)
                        ang = math.degrees(math.atan2(tb, ta))
                        if rot == 270:
                            ang = (ang + 90.0) % 360.0
                        if abs(ang) < 1.5 or abs(ang - 360.0) < 1.5:
                            ang = 0.0
                        elif abs(ang - 90.0) < 1.5:
                            ang = 90.0
                        elif abs(ang - 270.0) < 1.5 or abs(ang + 90.0) < 1.5:
                            ang = -90.0  # 保留方向符号，勿与 +90° 合并
                        last_tm_info = (ux, uy, ang, max(last_tf_size * t_scale, 4.0))
                    except (ValueError, TypeError):
                        pass
                operands.clear()
                continue

            if tok == 'Tj':
                if operands and operands[-1] == r'(\/)':
                    escaped_slashes.append(last_tm_info)
                operands.clear()
                continue

            # 其它 PDF 图形/文本算子（如 J/j/M/gs/W/W*/Td/TJ 等）直接清空操作数栈
            if tok not in ('true', 'false', 'null'):
                operands.clear()

    parse_stream_lines(data, page_scope)

    # 若页面无任何 BT/ET 内嵌文本块（纯 SHX 矢量图纸），直接跳过耗时的 pdfplumber 全页解析
    if has_bt_block or bt_records or escaped_slashes:
        pdf_texts_pt = extract_sorted_pdf_texts(
            pdf_path, bt_records, escaped_slashes, all_strokes_pt, page_index=page_index, plumber_doc=plumber_doc
        )
    else:
        pdf_texts_pt = []

    # A raster engineering drawing can include only a searchable title
    # or watermark. Such a page is not a usable vector CAD conversion.
    # Keep the original PDF intact and reject before writing a title-only DXF.
    if image_drawn and not all_strokes_pt and not hatches_pt and not solids_pt:
        raise ValueError(
            f"第 {page_index + 1} 页仅有位图及可搜索文字，无可转换的矢量图形；"
            "本程序不支持扫描版图纸，未生成标题文字残缺 DXF。"
        )

    # 若当前页为纯扫描件（无矢量笔画、无填充且无内嵌文字），返回 None 由上层触发光栅回退
    if len(all_strokes_pt) < 5 and len(pdf_texts_pt) == 0 and len(hatches_pt) == 0:
        return None

    # 子集化 CID 字体 ToUnicode 塌缩/损坏自动分流：不输出乱码 TEXT，优先提取 1:1 字形或内容流矢量轮廓打包为 SHX_TXT_k 块；
    # 若字形表损坏且内容流无矢量笔画，则干净跳过（宁缺毋滥，不写乱码 TEXT）。
    cid_fallback_clusters_pt = []
    cid_fallback_strokes_pt = []
    cid_consumed_stroke_indices = set()
    corrupted_cid_groups_fallback = 0
    corrupted_cid_groups_skipped = 0
    cid_skipped_groups = []
    cid_outlier_stats = {"outliers_removed": 0, "clusters_split": 0}
    if bool(getattr(cfg, "cid_font_fallback", True)) and pdf_texts_pt:
        untrusted_groups = [g for g in pdf_texts_pt if g.get("cid_untrusted")]
        if untrusted_groups:
            font_entries = _collect_page_font_dicts(page)
            clean_texts = []
            for g in pdf_texts_pt:
                if g.get("cid_untrusted"):
                    g_clusters = extract_cid_group_vector_clusters(
                        g,
                        font_entries,
                        all_strokes_pt=all_strokes_pt,
                        consumed_stroke_indices=cid_consumed_stroke_indices,
                        outlier_stats=cid_outlier_stats,
                    )
                    if g_clusters:
                        for c_st in g_clusters:
                            cid_fallback_clusters_pt.append(c_st)
                            cid_fallback_strokes_pt.extend(c_st)
                    else:
                        corrupted_cid_groups_skipped += 1
                        cid_skipped_groups.append(g)
                    corrupted_cid_groups_fallback += 1
                else:
                    clean_texts.append(g)
            pdf_texts_pt = clean_texts

    page_warnings = []
    if unsupported_color_spaces:
        page_warnings.append("未支持的 PDF 颜色空间（使用黑色近似）：" + ", ".join(sorted(unsupported_color_spaces)))
    if corrupted_cid_groups_skipped:
        page_warnings.append(
            f"{corrupted_cid_groups_skipped} 组 CID 文字因 ToUnicode 损坏/错位且内嵌字形不可用被跳过"
            "（原生中文未恢复，非静默丢失）："
            + ("将尝试 OCR 兜底（见下）。" if bool(getattr(cfg, "cid_ocr_fallback", True)) else "当前配置已关闭 CID OCR。")
            + "仍建议索取源 DWG/正常导出 PDF 核对。"
        )
    recognizer = recognizer if recognizer is not None else UniversalTextRecognizer.get_shared(cfg)

    exact_shx_strokes_pt = []
    exact_shx_clusters_pt = []
    scale_info = {}
    def _safe_assemble_annotations():
        """标注语义重建异常隔离：失败时降级为原始几何+文字输出，不整图失败。"""
        try:
            return assemble_all_annotations(
                solids_pt,
                all_strokes_pt,
                pdf_texts_pt,
                recognizer,
                page_size_pt=(mb_w, mb_h),
                exact_shx_strokes_out=exact_shx_strokes_pt,
                exact_shx_clusters_out=exact_shx_clusters_pt,
                scale_info_out=scale_info,
            )
        except Exception as exc:  # noqa: BLE001 - 降级兜底
            page_warnings.append(f"标注语义重建失败，已降级为原始几何输出：{type(exc).__name__}: {exc}")
            scale_info.update({"auto_scale": 25.4 / 72.0, "scale_source": "paper_fallback",
                               "scale_confidence": "low", "scale_ratio_samples": 0})
            return set(), set(), set(), [], [], [], 10.0, 25.4 / 72.0

    (
        used_stroke_indices,
        used_solid_indices,
        used_pdf_text_indices,
        native_dims_pt,
        standalone_shx_texts,
        single_arrows_pt,
        typical_arrow_len_pt,
        auto_scale,
    ) = _safe_assemble_annotations()
    page_warnings.extend(scale_info.get('scale_warnings') or [])
    _fffd_cnt = sum(
        str(t.get('text', '')).count('\ufffd') for t in pdf_texts_pt
    ) + sum(str(t[2]).count('\ufffd') for t in standalone_shx_texts)
    if _fffd_cnt:
        page_warnings.append(
            f"{_fffd_cnt} 个 U+FFFD 替代符（ToUnicode 缺失/损坏）已从输出文字中剔除，"
            "对应字形信息不可恢复，请核对原图。"
        )
    if cid_consumed_stroke_indices:
        used_stroke_indices.update(cid_consumed_stroke_indices)
    if cid_fallback_clusters_pt:
        exact_shx_clusters_pt.extend(cid_fallback_clusters_pt)
    if cid_fallback_strokes_pt:
        exact_shx_strokes_pt.extend(cid_fallback_strokes_pt)

    scale_from_pt = cfg.user_scale if cfg.user_scale is not None else auto_scale
    global_ltscale = round(max(0.1, min(1000.0, scale_from_pt / PT_TO_MM)), 4)
    dim_scale_est = scale_info.get("dim_scale")
    arch_plot_scale_n = scale_info.get("arch_plot_scale_n")
    if cfg.user_scale is None and dim_scale_est is not None and scale_from_pt > 1e-6 and abs(dim_scale_est / scale_from_pt - 1.0) > 0.05:
        dimlfac = round(dim_scale_est / scale_from_pt, 4)
    else:
        dimlfac = 1.0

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
            'is_arch_tick': bool(d.get('is_arch_tick', False)),
            'dimstyle': d.get('dimstyle', 'ARCH_TICK' if d.get('is_arch_tick') else 'STANDARD'),
            # Every entity retains its own page measurement factor. A proven
            # local view may differ, but paper geometry coordinates stay fixed.
            'dimlfac': (d['local_scale_mm_per_pt'] / sc if d.get('local_scale_mm_per_pt') else dimlfac),
        })

    # 独立 SHX TEXT 在 annotations 中按 auto_scale 生成；手动比例与自动比例不一致时
    # 必须按 scale_from_pt/auto_scale 同步缩放位置与字高（修复手动比例 SHX 文字不跟随 bug）
    _auto_scale = float(scale_info.get("auto_scale") or auto_scale or scale_from_pt)
    if _auto_scale > 1e-9 and abs(scale_from_pt / _auto_scale - 1.0) > 1e-9:
        _k = scale_from_pt / _auto_scale
        texts_out = [
            (lay, aci, txt, tx * _k, ty * _k, th * _k, tang)
            for lay, aci, txt, tx, ty, th, tang in standalone_shx_texts
        ]
    else:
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
        ex_pt = pt_item.get('end_x', pt_item['x'])
        ey_pt = pt_item.get('end_y', pt_item['y'])
        actual_span_mm = math.hypot(ex_pt - pt_item['x'], ey_pt - pt_item['y']) * scale_from_pt
        wf = compute_adaptive_width_factor(txt, actual_span_mm, h_mm)
        texts_out.append(with_style(
            (pt_item['layer'], pt_item['aci'], txt, x_mm, y_mm, h_mm, pt_item['angle']),
            width_factor=wf,
        ))

    try:
        lines_out, polylines_out, texts_out, sym_blocks_out = assemble_annotation_blocks(
            lines_out, polylines_out, solids_pt, texts_out, single_arrows_pt, used_solid_indices, scale_from_pt, typical_arrow_len_pt,
            circles_out=circles_out, dimensions_out=dimensions_out
        )
    except Exception as exc:  # noqa: BLE001
        page_warnings.append(f"标注块组装失败，已跳过该阶段：{type(exc).__name__}: {exc}")
        sym_blocks_out = []

    # CID 无字形中文 OCR 兜底：默认自动启用；可选依赖 pypdfium2 缺失时仅警告不崩溃。
    cid_ocr_texts_added = 0
    cid_ocr_conf_min = None
    if cid_skipped_groups and bool(getattr(cfg, "cid_ocr_fallback", True)):
        try:
            from .cid_ocr_fallback import filter_ocr_lines, install_hint, ocr_fallback_available, ocr_page_texts
            _avail, _missing = ocr_fallback_available()
            if not _avail:
                page_warnings.append(
                    f"CID OCR 兜底未执行：缺少可选依赖 {', '.join(_missing)}，"
                    f"安装后可自动恢复被跳过的中文：{install_hint(_missing)}"
                )
            else:
                _lines = filter_ocr_lines(
                    ocr_page_texts(pdf_path, page_index=page_index),
                    cid_skipped_groups, existing_texts=pdf_texts_pt,
                )
                for _ln in _lines:
                    texts_out.append(with_style((
                        _ln.get("layer") or "TEXT", _ln.get("aci", 7), _ln["text"],
                        _ln["x_pt"] * scale_from_pt, _ln["y_pt"] * scale_from_pt,
                        max(_ln["h_pt"] * scale_from_pt * 0.70, 0.5), 0.0,
                    )))
                cid_ocr_texts_added = len(_lines)
                if _lines:
                    cid_ocr_conf_min = round(min(_ln["conf"] for _ln in _lines), 3)
                    page_warnings.append(
                        f"CID OCR 兜底已恢复 {cid_ocr_texts_added} 行文字"
                        f"（置信度 {cid_ocr_conf_min:.2f}–{max(_ln['conf'] for _ln in _lines):.2f}）："
                        "OCR 定位/字高为估算，请人工复核后再用于正式图纸。"
                    )
                else:
                    page_warnings.append("CID OCR 兜底已执行，但未在被跳过区域识别到可靠文字，请人工补字。")
        except Exception as exc:  # noqa: BLE001 - 兜底失败不整图失败
            page_warnings.append(f"CID OCR 兜底失败（不影响其余转换）：{type(exc).__name__}: {exc}")

    solids_out = [
        (layer, aci, [(p[0] * scale_from_pt, p[1] * scale_from_pt) for p in pts])
        for idx, (layer, aci, pts, _) in enumerate(solids_pt)
        if idx not in used_solid_indices
    ]

    try:
        lines_out, polylines_out, solids_out, hatch_blocks = detect_and_assemble_hatch_regions(
            lines_out, polylines_out, solids_out, typical_arrow_len_pt * scale_from_pt
        )
        sym_blocks_out.extend(hatch_blocks)
    except Exception as exc:  # noqa: BLE001
        page_warnings.append(f"填充区域识别失败，已跳过该阶段：{type(exc).__name__}: {exc}")
    sym_blocks_out, _ = deduplicate_and_instantiate_block_references(sym_blocks_out)

    # 3) 轻量 OVERKILL 同层同几何去重 + 轮廓层度数=2 安全多段线重建（在 HATCH/标注块分离后、exact SHX 块之前运行，互不干扰）
    overkill_stats = {"removed_lines": 0, "removed_polylines": 0, "removed_solids": 0}
    if bool(getattr(cfg, "overkill_dedup", True)):
        try:
            lines_out, polylines_out, solids_out, overkill_stats = overkill_deduplicate_entities(
                lines_out, polylines_out, solids_out, tol=0.05
            )
        except Exception as exc:  # noqa: BLE001
            page_warnings.append(f"去重阶段失败，已跳过：{type(exc).__name__}: {exc}")
    contour_polys_rebuilt = 0
    if bool(getattr(cfg, "contour_polyline_rebuild", True)):
        try:
            lines_out, rebuilt_contour_polys = rebuild_contour_polylines_deg2(
                lines_out, scale_from_pt=scale_from_pt
            )
            contour_polys_rebuilt = len(rebuilt_contour_polys)
            polylines_out.extend(rebuilt_contour_polys)
        except Exception as exc:  # noqa: BLE001
            page_warnings.append(f"轮廓重建阶段失败，已跳过：{type(exc).__name__}: {exc}")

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
    if bool(getattr(cfg, "shx_block_exact", True)) and exact_shx_clusters_pt:
        shx_blk_idx = 0
        for c_strokes in exact_shx_clusters_pt:
            c_lines_abs = []
            c_polys_abs = []
            all_xs, all_ys = [], []
            layer_counts = defaultdict(int)
            for s_info in c_strokes:
                layer = s_info['layer']
                aci = s_info['aci']
                st_lw = s_info.get('lineweight')
                sp_pts = [(p[0] * scale_from_pt, p[1] * scale_from_pt) for p in s_info['pts']]
                is_closed = bool(s_info['closed'])
                if len(sp_pts) == 2 and not is_closed:
                    if math.hypot(sp_pts[0][0] - sp_pts[1][0], sp_pts[0][1] - sp_pts[1][1]) > 1e-6:
                        c_lines_abs.append((layer, aci, sp_pts[0], sp_pts[1], st_lw))
                        all_xs.extend((sp_pts[0][0], sp_pts[1][0]))
                        all_ys.extend((sp_pts[0][1], sp_pts[1][1]))
                        layer_counts[layer] += 1
                elif len(sp_pts) >= 2:
                    c_polys_abs.append((layer, aci, sp_pts, is_closed, st_lw))
                    for px, py in sp_pts:
                        all_xs.append(px)
                        all_ys.append(py)
                    layer_counts[layer] += 1
            if not c_lines_abs and not c_polys_abs:
                continue
            shx_blk_idx += 1
            cid_origin_pt = None
            for s_info in c_strokes:
                if s_info.get("cid_group_origin_pt") is not None:
                    cid_origin_pt = s_info["cid_group_origin_pt"]
                    break
            if cid_origin_pt is not None:
                base_x = float(cid_origin_pt[0]) * scale_from_pt
                base_y = float(cid_origin_pt[1]) * scale_from_pt
            else:
                base_x = min(all_xs)
                base_y = min(all_ys)
            blk_layer = max(layer_counts.items(), key=lambda kv: kv[1])[0]
            rel_lines = [
                with_style((lay, aci, (p0[0] - base_x, p0[1] - base_y), (p1[0] - base_x, p1[1] - base_y)), lineweight=st_lw)
                for lay, aci, p0, p1, st_lw in c_lines_abs
            ]
            rel_polys = [
                with_style((lay, aci, [(p[0] - base_x, p[1] - base_y) for p in pts], is_cl), lineweight=st_lw)
                for lay, aci, pts, is_cl, st_lw in c_polys_abs
            ]
            rel_hatches = (
                build_glyph_solid_hatches(c_strokes, scale_from_pt=scale_from_pt, offset=(base_x, base_y))
                if bool(getattr(cfg, "cid_glyph_solid_hatch", True))
                else []
            )
            sym_blocks_out.append({
                "block_name": f"SHX_TXT_{shx_blk_idx}",
                "layer": blk_layer,
                "ins_pt": (base_x, base_y),
                "lines": rel_lines,
                "polylines": rel_polys,
                "solids": [],
                "hatches": rel_hatches,
                "circles": [],
                "arcs": [],
                "texts": [],
                "is_shx_text_block": True,
            })
        sym_blocks_out, _ = deduplicate_and_instantiate_block_references(sym_blocks_out)
    else:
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
        if bool(getattr(cfg, "cid_glyph_solid_hatch", True)) and exact_shx_strokes_pt:
            hatches_out.extend(build_glyph_solid_hatches(exact_shx_strokes_pt, scale_from_pt=scale_from_pt))

    return {
        "oc_layers": list(dict.fromkeys(v for layers, _, _ in scope_cache.values() for v in layers.values())),
        "scale_from_pt": scale_from_pt,
        "ltscale": global_ltscale,
        "dimlfac": dimlfac,
        "arch_plot_scale_n": arch_plot_scale_n,
        "corrupted_cid_groups_fallback": corrupted_cid_groups_fallback,
        "corrupted_cid_groups_skipped": corrupted_cid_groups_skipped,
        "cid_ocr_texts_added": cid_ocr_texts_added,
        "cid_ocr_conf_min": cid_ocr_conf_min,
        "cid_outliers_removed": cid_outlier_stats["outliers_removed"],
        "cid_clusters_split": cid_outlier_stats["clusters_split"],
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
        "contour_polylines_rebuilt": contour_polys_rebuilt,
        "overkill_stats": overkill_stats,
        "warnings": page_warnings,
        "scale_info": scale_info,
        "dropped": {
            "absorbed_strokes_solids": len(used_stroke_indices) + len(used_solid_indices),
            "cid_groups_skipped": corrupted_cid_groups_skipped,
            "cid_outliers_removed": cid_outlier_stats["outliers_removed"],
            "overkill_removed": overkill_stats["removed_lines"] + overkill_stats["removed_polylines"] + overkill_stats["removed_solids"],
        },
    }


def convert_vector_pdf_to_dxf(pdf_path, out_dxf_path, config: EngineConfig = None):
    """支持单页及多页打印版（矢量）PDF 自动横向平铺转换（自动为跨页块名编号）。不支持扫描版。"""
    cfg = config or EngineConfig()
    reader = PdfReader(pdf_path)
    num_pages = len(reader.pages)
    selected_pages = parse_page_selection(getattr(cfg, "pages", None), num_pages)
    preflight = preflight_pdf(pdf_path, pages=selected_pages)
    all_warnings = [w for pf in preflight for w in pf.get("warnings", [])]
    last_scale_info = {}
    total_dropped = {}

    all_oc_layers = []
    lines_out, circles_out, arcs_out, polylines_out = [], [], [], []
    exact_shx_lines_out, exact_shx_polylines_out = [], []
    solids_out, hatches_out, texts_out, dimensions_out, sym_blocks_out = [], [], [], [], []
    total_absorbed = 0
    total_contour_rebuilt = 0
    total_overkill_removed_lines = 0
    total_overkill_removed_polys = 0
    total_overkill_removed_solids = 0
    total_corrupted_cid_fallback = 0
    total_corrupted_cid_skipped = 0
    total_cid_ocr_added = 0
    total_cid_ocr_conf_min = None
    total_cid_outliers_removed = 0
    total_cid_clusters_split = 0
    scale_from_pt = cfg.user_scale or 1.0
    global_ltscale = round(max(0.1, min(1000.0, scale_from_pt / PT_TO_MM)), 4)
    global_dimlfac = 1.0
    page_measurement_factors = []
    arch_plot_scale_n = None
    offset_x_mm = 0.0

    # 延迟按需使用轻量文本专用提取器（无 BT 块页面零开销；仅在异常回退时才按需打开 pdfplumber）
    plumber_doc = None
    recognizer = UniversalTextRecognizer.get_shared(cfg)

    try:
        for p_idx in selected_pages:
            page_res = _extract_single_pdf_page_entities(pdf_path, reader, p_idx, cfg, plumber_doc=plumber_doc, recognizer=recognizer)
            if page_res is None:
                # 打印版 PDF 每页均应含矢量路径或内嵌文字；无任何矢量内容视为扫描版，明确报错
                raise ValueError(
                    f"第 {p_idx + 1} 页未检测到任何矢量内容，可能是扫描版 PDF。"
                    f"本程序仅支持打印版（矢量）PDF，不支持扫描版图纸。"
                )

            scale_from_pt = page_res["scale_from_pt"]
            global_ltscale = page_res.get("ltscale", global_ltscale)
            global_dimlfac = page_res.get("dimlfac", global_dimlfac)
            page_measurement_factors.append({
                "page": p_idx + 1, "geometry_mm_per_pt": round(scale_from_pt, 8),
                "default_dimlfac": float(global_dimlfac),
                "local_scale_dimensions": int((page_res.get("scale_info") or {}).get("local_scale_dimensions", 0)),
            })
            if page_res.get("arch_plot_scale_n") is not None:
                arch_plot_scale_n = page_res.get("arch_plot_scale_n")
            all_warnings.extend(page_res.get("warnings", []))
            last_scale_info = page_res.get("scale_info") or last_scale_info
            for _k, _v in (page_res.get("dropped") or {}).items():
                total_dropped[_k] = total_dropped.get(_k, 0) + int(_v)
            total_corrupted_cid_fallback += int(page_res.get("corrupted_cid_groups_fallback", 0))
            total_corrupted_cid_skipped += int(page_res.get("corrupted_cid_groups_skipped", 0))
            total_cid_ocr_added += int(page_res.get("cid_ocr_texts_added", 0))
            _ocm = page_res.get("cid_ocr_conf_min")
            if _ocm is not None:
                total_cid_ocr_conf_min = _ocm if total_cid_ocr_conf_min is None else min(total_cid_ocr_conf_min, _ocm)
            total_cid_outliers_removed += int(page_res.get("cid_outliers_removed", 0))
            total_cid_clusters_split += int(page_res.get("cid_clusters_split", 0))
            all_oc_layers.extend(page_res["oc_layers"])
            total_absorbed += page_res["absorbed"]
            total_contour_rebuilt += int(page_res.get("contour_polylines_rebuilt", 0))
            ok_st = page_res.get("overkill_stats") or {}
            total_overkill_removed_lines += int(ok_st.get("removed_lines", 0))
            total_overkill_removed_polys += int(ok_st.get("removed_polylines", 0))
            total_overkill_removed_solids += int(ok_st.get("removed_solids", 0))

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
            for t_item in page_res["texts_out"]:
                lay, aci, txt, tx, ty, th, tang = t_item
                texts_out.append(with_style((lay, aci, txt, tx + dx, ty, th, tang), src=t_item))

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
                + [sb["ins_pt"][0] for sb in sym_blocks_out]
            )
            if page_xs:
                offset_x_mm = max(page_xs) + 150.0
    finally:
        if plumber_doc is not None:
            try:
                plumber_doc.close()
            except Exception:
                pass

    if len({round(x["default_dimlfac"], 5) for x in page_measurement_factors}) > 1:
        all_warnings.append("多页尺寸倍率不同：各原生标注保留所属页的 DIMLFAC，纸面几何仍保持原布局。")
    result = _finalize_and_write_dxf(
        out_dxf_path, cfg, all_oc_layers,
        lines_out, exact_shx_lines_out, circles_out, arcs_out,
        polylines_out, exact_shx_polylines_out, solids_out, hatches_out,
        texts_out, dimensions_out, sym_blocks_out,
        scale_from_pt, global_ltscale, total_absorbed,
        selected_pages, num_pages,
        contour_polylines_rebuilt=total_contour_rebuilt,
        overkill_removed_lines=total_overkill_removed_lines,
        overkill_removed_polylines=total_overkill_removed_polys,
        overkill_removed_solids=total_overkill_removed_solids,
        dimlfac=global_dimlfac,
        arch_plot_scale_n=arch_plot_scale_n,
        corrupted_cid_groups_fallback=total_corrupted_cid_fallback,
        corrupted_cid_groups_skipped=total_corrupted_cid_skipped,
        cid_ocr_texts_added=total_cid_ocr_added,
        cid_ocr_conf_min=total_cid_ocr_conf_min,
        cid_outliers_removed=total_cid_outliers_removed,
        cid_clusters_split=total_cid_clusters_split,
        preflight=preflight,
        warnings=all_warnings,
        scale_info=last_scale_info,
        dropped=total_dropped,
    )
    result["page_measurement_factors"] = page_measurement_factors
    return result


def _finalize_and_write_dxf(
    out_dxf_path, cfg, all_oc_layers,
    lines_out, exact_shx_lines_out, circles_out, arcs_out,
    polylines_out, exact_shx_polylines_out, solids_out, hatches_out,
    texts_out, dimensions_out, sym_blocks_out,
    scale_from_pt, global_ltscale, total_absorbed,
    selected_pages, num_pages,
    contour_polylines_rebuilt=0,
    overkill_removed_lines=0,
    overkill_removed_polylines=0,
    overkill_removed_solids=0,
    dimlfac=1.0,
    arch_plot_scale_n=None,
    corrupted_cid_groups_fallback=0,
    corrupted_cid_groups_skipped=0,
    cid_ocr_texts_added=0,
    cid_ocr_conf_min=None,
    cid_outliers_removed=0,
    cid_clusters_split=0,
    preflight=None,
    warnings=None,
    scale_info=None,
    dropped=None,
):
    if not lines_out and not exact_shx_lines_out and not circles_out and not polylines_out and not exact_shx_polylines_out and not texts_out and not hatches_out and not sym_blocks_out:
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
        texts_out = [with_style((remap_to_standard_layer(t_item[0], naming, is_text=True),) + tuple(t_item[1:]), src=t_item) for t_item in texts_out]
        for d in dimensions_out:
            d["layer"] = remap_to_standard_layer(d["layer"], naming, is_dimension=True)
            if d.get("text_strokes"):
                d["text_strokes"] = [
                    (d["layer"], st_aci, st_pts, st_cl)
                    for _, st_aci, st_pts, st_cl in d["text_strokes"]
                ]
        for sb in sym_blocks_out:
            is_shx_blk = bool(sb.get("is_shx_text_block")) or str(sb.get("block_name", "")).startswith("SHX_TXT_")
            sb["layer"] = remap_to_standard_layer(sb["layer"], naming, is_text=is_shx_blk)
            for key in ("polylines", "lines", "solids", "circles", "arcs", "texts"):
                is_txt_ent = (key == "texts")
                is_txt_lay = is_txt_ent or (is_shx_blk and key in ("lines", "polylines"))
                remapped = []
                for item in sb.get(key, []):
                    new_lay = remap_to_standard_layer(item[0], naming, is_text=is_txt_lay)
                    if is_txt_ent:
                        remapped.append(with_style((new_lay,) + tuple(item[1:]), src=item))
                    else:
                        remapped.append(_remap_styled(item, new_lay))
                sb[key] = remapped
            for h_item in sb.get("hatches", []):
                h_item["layer"] = remap_to_standard_layer(h_item.get("layer", "0"), naming, is_text=is_shx_blk)
            for attr in sb.get("attributes", []):
                attr["layer"] = remap_to_standard_layer(attr.get("layer", "0"), naming, is_text=True)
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

    shx_blocks_cnt = sum(1 for sb in sym_blocks_out if sb.get("is_shx_text_block") or str(sb.get("block_name", "")).startswith("SHX_TXT_"))
    exact_shx_blk_strokes = sum(
        len(sb.get("lines", [])) + len(sb.get("polylines", []))
        for sb in sym_blocks_out
        if sb.get("is_shx_text_block") or str(sb.get("block_name", "")).startswith("SHX_TXT_")
    )
    exact_shx_stroke_cnt = len(exact_shx_lines_out) + len(exact_shx_polylines_out) + exact_shx_blk_strokes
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
        hatches_out=hatches_out, ltscale=global_ltscale, dimlfac=dimlfac
    )

    # A zero unknown-text counter in exact mode does not mean every SHX
    # glyph is editable. Surface the distinction in the result and warnings.
    warnings = list(warnings or [])
    if exact_shx_stroke_cnt:
        warnings.append(f"{exact_shx_stroke_cnt} 条疑似轮廓文字笔画以矢量保留（{shx_blocks_cnt} 个块引用）；不是已识别的可编辑文字，请按原图核对。")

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
        "shx_block_exact": bool(getattr(cfg, "shx_block_exact", True)),
        "contour_polyline_rebuild": bool(getattr(cfg, "contour_polyline_rebuild", True)),
        "overkill_dedup": bool(getattr(cfg, "overkill_dedup", True)),
        "cid_font_fallback": bool(getattr(cfg, "cid_font_fallback", True)),
        "corrupted_cid_groups_fallback": corrupted_cid_groups_fallback,
        "corrupted_cid_groups_skipped": corrupted_cid_groups_skipped,
        "cid_ocr_fallback": bool(getattr(cfg, "cid_ocr_fallback", True)),
        "cid_ocr_texts_added": cid_ocr_texts_added,
        "cid_ocr_conf_min": cid_ocr_conf_min,
        "cid_outliers_removed": cid_outliers_removed,
        "cid_clusters_split": cid_clusters_split,
        "arch_true_scale": bool(getattr(cfg, "arch_true_scale", True)),
        "arch_plot_scale_n": arch_plot_scale_n,
        "dimlfac": round(float(dimlfac or 1.0), 4),
        "contour_polylines_rebuilt": contour_polylines_rebuilt,
        "overkill_removed_lines": overkill_removed_lines,
        "overkill_removed_polylines": overkill_removed_polylines,
        "overkill_removed_solids": overkill_removed_solids,
        "exact_shx_strokes": exact_shx_stroke_cnt,
        "exact_shx_blocks": shx_blocks_cnt,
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
        "solid_hatches": len(hatches_out) + sum(len(sb.get("hatches", [])) for sb in sym_blocks_out),
        "cid_glyph_solid_hatch": bool(getattr(cfg, "cid_glyph_solid_hatch", True)),
        "cid_glyph_solid_hatches": sum(
            len(sb.get("hatches", []))
            for sb in sym_blocks_out
            if sb.get("is_shx_text_block") or str(sb.get("block_name", "")).startswith("SHX_TXT_")
        ),
        "standalone_editable_texts": len(texts_out),
        "total_scattered_entities_absorbed": total_absorbed,
        "preflight": preflight or [],
        "warnings": warnings or [],
        "quality": {
            "entities_total": (
                len(lines_out) + len(circles_out) + len(arcs_out) + len(polylines_out)
                + len(texts_out) + len(dimensions_out) + len(sym_blocks_out)
                + len(solids_out) + len(hatches_out)
            ),
            "dimensions": len(dimensions_out),
            "texts": len(texts_out),
            "text_representation": {
                "standalone_editable_runs": len(texts_out),
                "candidate_outline_strokes_preserved": exact_shx_stroke_cnt,
                "outline_block_references": shx_blocks_cnt,
                "cid_groups_skipped": corrupted_cid_groups_skipped,
                "outline_is_not_recognized_text": bool(exact_shx_stroke_cnt),
            },
            "scale_mm_per_pt": round(scale_from_pt, 4),
            "scale_source": (scale_info or {}).get("scale_source"),
            "scale_confidence": (scale_info or {}).get("scale_confidence"),
            "scale_label_applied": (scale_info or {}).get("scale_label_applied"),
            "scale_labels": (scale_info or {}).get("scale_labels") or [],
            "scale_multi": bool((scale_info or {}).get("scale_multi")),
            "scale_ratio_samples": (scale_info or {}).get("scale_ratio_samples"),
            "image_coverage": max([pf.get("image_coverage", 0) for pf in (preflight or [])] or [0]),
            "dropped": dropped or {},
            "warnings_count": len(warnings or []),
        },
    }


def convert_vector_pdf_pages_to_dxfs(pdf_path, page_output_pairs, config: EngineConfig = None):
    """单次读盘多页拆分导出：仅打开一次 PdfReader，跨页复用共享识别器 LRU 缓存，逐页写出独立 DXF。

    参数:
        pdf_path: 源 PDF 路径
        page_output_pairs: 序列 [(page_index_0based, out_dxf_path), ...]
        config: EngineConfig
    返回:
        [{"input": pdf_path, "output": out_dxf_path, "stats": stats}, ...]
    """
    cfg = config or EngineConfig()
    pairs = list(page_output_pairs)
    if not pairs:
        return []
    reader = PdfReader(pdf_path)
    num_pages = len(reader.pages)
    recognizer = UniversalTextRecognizer.get_shared(cfg)
    results = []
    for p_idx, out_dxf_path in pairs:
        if p_idx < 0 or p_idx >= num_pages:
            raise ValueError(f"页码超出范围：请求第 {p_idx + 1} 页，文档共 {num_pages} 页")
        page_res = _extract_single_pdf_page_entities(
            pdf_path, reader, p_idx, cfg, plumber_doc=None, recognizer=recognizer
        )
        if page_res is None:
            raise ValueError(
                f"第 {p_idx + 1} 页未检测到任何矢量内容，可能是扫描版 PDF。"
                f"本程序仅支持打印版（矢量）PDF，不支持扫描版图纸。"
            )
        scale_from_pt = page_res["scale_from_pt"]
        global_ltscale = page_res.get("ltscale", round(max(0.1, min(1000.0, scale_from_pt / PT_TO_MM)), 4))
        stats = _finalize_and_write_dxf(
            out_dxf_path,
            cfg,
            list(page_res["oc_layers"]),
            list(page_res["lines_out"]),
            list(page_res.get("exact_shx_lines_out", [])),
            list(page_res["circles_out"]),
            list(page_res["arcs_out"]),
            list(page_res["polylines_out"]),
            list(page_res.get("exact_shx_polylines_out", [])),
            list(page_res["solids_out"]),
            list(page_res.get("hatches_out", [])),
            list(page_res["texts_out"]),
            list(page_res["dimensions_out"]),
            list(page_res["sym_blocks_out"]),
            scale_from_pt,
            global_ltscale,
            page_res["absorbed"],
            [p_idx],
            num_pages,
            contour_polylines_rebuilt=int(page_res.get("contour_polylines_rebuilt", 0)),
            overkill_removed_lines=int((page_res.get("overkill_stats") or {}).get("removed_lines", 0)),
            overkill_removed_polylines=int((page_res.get("overkill_stats") or {}).get("removed_polylines", 0)),
            overkill_removed_solids=int((page_res.get("overkill_stats") or {}).get("removed_solids", 0)),
            dimlfac=float(page_res.get("dimlfac", 1.0)),
            arch_plot_scale_n=page_res.get("arch_plot_scale_n"),
            corrupted_cid_groups_fallback=int(page_res.get("corrupted_cid_groups_fallback", 0)),
            corrupted_cid_groups_skipped=int(page_res.get("corrupted_cid_groups_skipped", 0)),
            cid_ocr_texts_added=int(page_res.get("cid_ocr_texts_added", 0)),
            cid_ocr_conf_min=page_res.get("cid_ocr_conf_min"),
        cid_outliers_removed=int(page_res.get("cid_outliers_removed", 0)),
        cid_clusters_split=int(page_res.get("cid_clusters_split", 0)),
            warnings=page_res.get("warnings") or [],
            scale_info=page_res.get("scale_info") or {},
            dropped=page_res.get("dropped") or {},
        )
        results.append({"input": pdf_path, "output": out_dxf_path, "stats": stats})
    return results
