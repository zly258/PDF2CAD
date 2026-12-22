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
"""标准 DXF 写入器：严格合法的 R12 (AC1009) 与 R2000 (AC1015) 输出，GBK/ANSI_936 + txt.shx/gbcbig.shx 绑定。"""
import math
import numpy as np

from .encoding import format_cad_text, sanitize_block_name, sanitize_layer_name
from ..version import __version__, __copyright__


def _is_finite_pt(p):
    return (
        p is not None
        and len(p) >= 2
        and math.isfinite(p[0])
        and math.isfinite(p[1])
    )


def _safe_aci(aci):
    try:
        v = int(aci)
    except Exception:
        return 7
    if 1 <= v <= 255:
        return v
    return 7


def _clean_polyline_pts(pts):
    clean_pts = []
    for p in pts or []:
        if not _is_finite_pt(p):
            continue
        if not clean_pts or math.hypot(p[0] - clean_pts[-1][0], p[1] - clean_pts[-1][1]) > 1e-4:
            clean_pts.append((float(p[0]), float(p[1])))
    return clean_pts


def _collect_all_sanitized_layers(
    all_layers, lines_out, circles_out, arcs_out, polylines_out,
    solids_out, texts_out, dimensions_out, sym_blocks_out
):
    """收集顶层实体及块内部子实体的全部图层名，统一合法化并去重，确保 LAYER 表完整无遗漏。"""
    raw_layers = ["0"]
    raw_layers.extend(all_layers or [])
    for item in lines_out:
        raw_layers.append(item[0])
    for item in circles_out:
        raw_layers.append(item[0])
    for item in arcs_out:
        raw_layers.append(item[0])
    for item in polylines_out:
        raw_layers.append(item[0])
    for item in solids_out:
        raw_layers.append(item[0])
    for item in texts_out:
        raw_layers.append(item[0])
    for d in dimensions_out:
        raw_layers.append(d.get("layer", "0"))
    for sb in sym_blocks_out:
        raw_layers.append(sb.get("layer", "0"))
        for key in ("polylines", "lines", "solids", "circles", "arcs", "texts"):
            for sub in sb.get(key, []):
                if sub:
                    raw_layers.append(sub[0])

    seen = set()
    ordered = []
    for raw in raw_layers:
        safe = sanitize_layer_name(raw)
        key = safe.upper()
        if key not in seen:
            seen.add(key)
            ordered.append(safe)
    return ordered


def _layer_style_props(lname):
    l_upper = str(lname).upper()
    # 标准四层固定配色：文字=3绿 标注=2黄 轮廓/图框=7白；其余沿用关键字规则
    if l_upper in ("文字", "TEXT", "TEXT-文字"):
        l_color = 3
    elif l_upper in ("标注", "DIM", "DIM-标注"):
        l_color = 2
    elif l_upper in ("轮廓", "CONTOUR", "CONTOUR-轮廓", "图框", "FRAME", "FRAME-图框"):
        l_color = 7
    else:
        l_color = (
            1 if ("CENTER" in l_upper or "中心" in l_upper)
            else (3 if ("DIM" in l_upper or "标注" in l_upper)
                  else (6 if ("DASH" in l_upper or "虚线" in l_upper) else 7))
        )
    l_type = (
        "CENTER" if ("CENTER" in l_upper or "中心" in l_upper)
        else ("DASHED" if ("HIDE" in l_upper or "DASH" in l_upper or "虚线" in l_upper) else "CONTINUOUS")
    )
    return l_color, l_type


def write_polyline_entity(wp, lay, aci, pts, is_closed, use_lw=False, handle_gen=None, owner_handle=None):
    """写入优化后的折线图元：过滤相邻重合微小点，2 点开放折线自动降阶为 LINE，支持严格 R12 与 R2000 LWPOLYLINE。"""
    clean_pts = _clean_polyline_pts(pts)
    if len(clean_pts) < 2:
        return
    lay = sanitize_layer_name(lay)
    aci = _safe_aci(aci)

    if len(clean_pts) == 2 and not is_closed:
        _write_line(wp, lay, aci, clean_pts[0], clean_pts[1], handle_gen=handle_gen, owner_handle=owner_handle)
        return

    if use_lw:
        wp(0, "LWPOLYLINE")
        if handle_gen is not None:
            wp(5, handle_gen())
            wp(330, owner_handle)
            wp(100, "AcDbEntity")
        wp(8, lay)
        wp(62, aci)
        if handle_gen is not None:
            wp(100, "AcDbPolyline")
        wp(90, len(clean_pts))
        wp(70, 1 if is_closed else 0)
        wp(43, "0.0")
        for pt in clean_pts:
            wp(10, f"{pt[0]:.4f}")
            wp(20, f"{pt[1]:.4f}")
    else:
        wp(0, "POLYLINE")
        if handle_gen is not None:
            poly_h = handle_gen()
            wp(5, poly_h)
            wp(330, owner_handle)
            wp(100, "AcDbEntity")
        else:
            poly_h = None
        wp(8, lay)
        wp(62, aci)
        if handle_gen is not None:
            wp(100, "AcDb2dPolyline")
        wp(66, 1)
        wp(10, "0.0")
        wp(20, "0.0")
        wp(30, "0.0")
        wp(70, 1 if is_closed else 0)
        for pt in clean_pts:
            wp(0, "VERTEX")
            if handle_gen is not None:
                wp(5, handle_gen())
                wp(330, poly_h)
                wp(100, "AcDbEntity")
            wp(8, lay)
            wp(62, aci)
            if handle_gen is not None:
                wp(100, "AcDbVertex")
                wp(100, "AcDb2dVertex")
            wp(10, f"{pt[0]:.4f}")
            wp(20, f"{pt[1]:.4f}")
            wp(30, "0.0")
        wp(0, "SEQEND")
        if handle_gen is not None:
            wp(5, handle_gen())
            wp(330, poly_h)
            wp(100, "AcDbEntity")
        wp(8, lay)


def _write_line(wp, lay, aci, p0, p1, handle_gen=None, owner_handle=None):
    if not (_is_finite_pt(p0) and _is_finite_pt(p1)):
        return
    if math.hypot(p1[0] - p0[0], p1[1] - p0[1]) <= 1e-6:
        return
    wp(0, "LINE")
    if handle_gen is not None:
        wp(5, handle_gen())
        wp(330, owner_handle)
        wp(100, "AcDbEntity")
    wp(8, sanitize_layer_name(lay))
    wp(62, _safe_aci(aci))
    if handle_gen is not None:
        wp(100, "AcDbLine")
    wp(10, f"{p0[0]:.4f}")
    wp(20, f"{p0[1]:.4f}")
    wp(30, "0.0")
    wp(11, f"{p1[0]:.4f}")
    wp(21, f"{p1[1]:.4f}")
    wp(31, "0.0")


def _write_circle(wp, lay, aci, cx, cy, r, handle_gen=None, owner_handle=None):
    if not (math.isfinite(cx) and math.isfinite(cy) and math.isfinite(r) and r > 1e-6):
        return
    wp(0, "CIRCLE")
    if handle_gen is not None:
        wp(5, handle_gen())
        wp(330, owner_handle)
        wp(100, "AcDbEntity")
    wp(8, sanitize_layer_name(lay))
    wp(62, _safe_aci(aci))
    if handle_gen is not None:
        wp(100, "AcDbCircle")
    wp(10, f"{cx:.4f}")
    wp(20, f"{cy:.4f}")
    wp(30, "0.0")
    wp(40, f"{r:.4f}")


def _write_arc(wp, lay, aci, cx, cy, r, a0, a1, handle_gen=None, owner_handle=None):
    if not (math.isfinite(cx) and math.isfinite(cy) and math.isfinite(r) and r > 1e-6
            and math.isfinite(a0) and math.isfinite(a1)):
        return
    wp(0, "ARC")
    if handle_gen is not None:
        wp(5, handle_gen())
        wp(330, owner_handle)
        wp(100, "AcDbEntity")
    wp(8, sanitize_layer_name(lay))
    wp(62, _safe_aci(aci))
    if handle_gen is not None:
        wp(100, "AcDbCircle")
    wp(10, f"{cx:.4f}")
    wp(20, f"{cy:.4f}")
    wp(30, "0.0")
    wp(40, f"{r:.4f}")
    if handle_gen is not None:
        wp(100, "AcDbArc")
    wp(50, f"{a0 % 360.0:.4f}")
    wp(51, f"{a1 % 360.0:.4f}")


def _write_solid(wp, lay, aci, pts, handle_gen=None, owner_handle=None):
    valid = [p for p in (pts or []) if _is_finite_pt(p)]
    if len(valid) < 3:
        return
    p0, p1, p2 = valid[0], valid[1], valid[2]
    if len(valid) >= 4:
        p2, p3 = valid[3], valid[2]
    else:
        p3 = p2
    wp(0, "SOLID")
    if handle_gen is not None:
        wp(5, handle_gen())
        wp(330, owner_handle)
        wp(100, "AcDbEntity")
    wp(8, sanitize_layer_name(lay))
    wp(62, _safe_aci(aci))
    if handle_gen is not None:
        wp(100, "AcDbTrace")
    wp(10, f"{p0[0]:.4f}")
    wp(20, f"{p0[1]:.4f}")
    wp(30, "0.0")
    wp(11, f"{p1[0]:.4f}")
    wp(21, f"{p1[1]:.4f}")
    wp(31, "0.0")
    wp(12, f"{p2[0]:.4f}")
    wp(22, f"{p2[1]:.4f}")
    wp(32, "0.0")
    wp(13, f"{p3[0]:.4f}")
    wp(23, f"{p3[1]:.4f}")
    wp(33, "0.0")


def _write_text(wp, lay, aci, txt, x_mm, y_mm, h_mm, angle, handle_gen=None, owner_handle=None):
    formatted = format_cad_text(txt)
    if not formatted:
        return
    if not (math.isfinite(x_mm) and math.isfinite(y_mm) and math.isfinite(h_mm) and math.isfinite(angle)):
        return
    h_val = max(float(h_mm), 0.1)
    wp(0, "TEXT")
    if handle_gen is not None:
        wp(5, handle_gen())
        wp(330, owner_handle)
        wp(100, "AcDbEntity")
    wp(8, sanitize_layer_name(lay))
    wp(62, _safe_aci(aci))
    if handle_gen is not None:
        wp(100, "AcDbText")
    wp(10, f"{x_mm:.4f}")
    wp(20, f"{y_mm:.4f}")
    wp(30, "0.0")
    wp(40, f"{h_val:.4f}")
    wp(1, formatted)
    wp(50, f"{angle % 360.0:.2f}")
    wp(41, "0.78")
    wp(7, "STANDARD")
    if handle_gen is not None:
        wp(100, "AcDbText")


def deduplicate_line_pairs(seg_list):
    """消除尺寸块内完全重合的冗余线段。"""
    seen = set()
    out = []
    for p0, p1 in seg_list:
        if not (_is_finite_pt(p0) and _is_finite_pt(p1)):
            continue
        k1 = (round(p0[0], 2), round(p0[1], 2), round(p1[0], 2), round(p1[1], 2))
        k2 = (round(p1[0], 2), round(p1[1], 2), round(p0[0], 2), round(p0[1], 2))
        if k1 not in seen and k2 not in seen:
            seen.add(k1)
            out.append((p0, p1))
    return out


def _prepare_dimension_blocks(dimensions_out):
    """规范化标注匿名块名：确保每个 DIMENSION 都绑定唯一的 `*D{k}` 匿名块名。"""
    prepared = []
    used_names = set()
    for idx, d in enumerate(dimensions_out or [], start=1):
        raw_name = d.get("block_name") or f"*D{idx}"
        if not str(raw_name).startswith("*"):
            raw_name = f"*{raw_name}"
        bname = sanitize_block_name(raw_name, allow_anonymous=True)
        if bname.upper() in used_names:
            k = idx
            while f"*D{k}".upper() in used_names:
                k += 1
            bname = f"*D{k}"
        used_names.add(bname.upper())
        prepared.append((bname, d))
    return prepared


def _prepare_sym_blocks(sym_blocks_out):
    """规范化符号块名并收集唯一块定义，确保每个 INSERT 引用的块名在 BLOCKS 段均有定义且无重名。"""
    unique_defs = []
    seen_defs = set()
    inserts = []
    for sb in sym_blocks_out or []:
        bname = sanitize_block_name(sb.get("block_name", "SYM_BLK"), allow_anonymous=False)
        bkey = bname.upper()
        if bkey not in seen_defs:
            seen_defs.add(bkey)
            unique_defs.append((bname, sb))
        inserts.append((bname, sb))
    return unique_defs, inserts


def _compute_extents(lines_out, circles_out, arcs_out, polylines_out, texts_out):
    all_x = []
    all_y = []
    for _, _, p0, p1 in lines_out:
        if _is_finite_pt(p0) and _is_finite_pt(p1):
            all_x.extend((p0[0], p1[0]))
            all_y.extend((p0[1], p1[1]))
    for _, _, cx, cy, r in circles_out:
        if math.isfinite(cx) and math.isfinite(cy) and math.isfinite(r):
            all_x.extend((cx - r, cx + r))
            all_y.extend((cy - r, cy + r))
    for _, _, cx, cy, r, _, _ in arcs_out:
        if math.isfinite(cx) and math.isfinite(cy) and math.isfinite(r):
            all_x.extend((cx - r, cx + r))
            all_y.extend((cy - r, cy + r))
    for _, _, pts, _ in polylines_out:
        for p in pts:
            if _is_finite_pt(p):
                all_x.append(p[0])
                all_y.append(p[1])
    for _, _, _, tx, ty, _, _ in texts_out:
        if math.isfinite(tx) and math.isfinite(ty):
            all_x.append(tx)
            all_y.append(ty)
    if all_x and all_y:
        return min(all_x), min(all_y), max(all_x), max(all_y)
    return 0.0, 0.0, 841.0, 594.0


def _write_dim_block_contents(wp, d, handle_gen=None, owner_handle=None):
    lay = sanitize_layer_name(d['layer'])
    aci = _safe_aci(d['aci'])
    for p0, p1 in deduplicate_line_pairs(d['dim_lines'] + d['ext_lines']):
        _write_line(wp, lay, aci, p0, p1, handle_gen=handle_gen, owner_handle=owner_handle)
    for cx, cy, r, a0, a1_ang in d.get('arcs', []):
        _write_arc(wp, lay, aci, cx, cy, r, a0, a1_ang, handle_gen=handle_gen, owner_handle=owner_handle)
    for apts in (d['arrow1_pts'], d['arrow2_pts']):
        _write_solid(wp, lay, aci, apts, handle_gen=handle_gen, owner_handle=owner_handle)
    if d.get('text'):
        _write_text(
            wp, lay, aci, d['text'],
            d['text_ins'][0], d['text_ins'][1], d['text_height'], d['angle_deg'],
            handle_gen=handle_gen, owner_handle=owner_handle
        )
    for et_txt, et_pos, et_h, et_ang in d.get('extra_texts', []):
        _write_text(
            wp, lay, aci, et_txt,
            et_pos[0], et_pos[1], et_h, et_ang,
            handle_gen=handle_gen, owner_handle=owner_handle
        )


def _write_sym_block_contents(wp, sb, use_lwpolyline, handle_gen=None, owner_handle=None):
    for p_lay, p_aci, pts, is_closed in sb.get('polylines', []):
        write_polyline_entity(
            wp, p_lay, p_aci, pts, is_closed,
            use_lw=use_lwpolyline, handle_gen=handle_gen, owner_handle=owner_handle
        )
    for l_lay, l_aci, lp0, lp1 in sb.get('lines', []):
        _write_line(wp, l_lay, l_aci, lp0, lp1, handle_gen=handle_gen, owner_handle=owner_handle)
    for s_lay, s_aci, s_pts in sb.get('solids', []):
        _write_solid(wp, s_lay, s_aci, s_pts, handle_gen=handle_gen, owner_handle=owner_handle)
    for c_lay, c_aci, ccx, ccy, cr in sb.get('circles', []):
        _write_circle(wp, c_lay, c_aci, ccx, ccy, cr, handle_gen=handle_gen, owner_handle=owner_handle)
    for a_lay, a_aci, acx, acy, ar, aa0, aa1 in sb.get('arcs', []):
        _write_arc(wp, a_lay, a_aci, acx, acy, ar, aa0, aa1, handle_gen=handle_gen, owner_handle=owner_handle)
    for t_lay, t_aci, txt, t_pos, th, tang in sb.get('texts', []):
        _write_text(
            wp, t_lay, t_aci, txt, t_pos[0], t_pos[1], th, tang,
            handle_gen=handle_gen, owner_handle=owner_handle
        )


def _write_r12_dxf(
    out_dxf_path, safe_layers, lines_out, circles_out, arcs_out, polylines_out,
    solids_out, texts_out, dim_blocks, unique_sym_defs, sym_inserts,
    extents, dim_txt_h, dim_arrow_sz
):
    """写入严格符合 AutoCAD R12 (AC1009) 规范的 DXF 文件。"""
    ext_min_x, ext_min_y, ext_max_x, ext_max_y = extents

    buf = []
    buf_append = buf.append

    def wp(code, val):
        buf_append(f"{code:3d}\n{val}\n")

    if True:

        wp(999, f"Generated by PDF2CAD v{__version__} | {__copyright__}")
        wp(0, "SECTION")
        wp(2, "HEADER")
        wp(9, "$ACADVER")
        wp(1, "AC1009")
        wp(9, "$DWGCODEPAGE")
        wp(3, "ANSI_936")
        wp(9, "$MEASUREMENT")
        wp(70, 1)
        wp(9, "$EXTMIN")
        wp(10, f"{ext_min_x:.4f}")
        wp(20, f"{ext_min_y:.4f}")
        wp(30, "0.0")
        wp(9, "$EXTMAX")
        wp(10, f"{ext_max_x:.4f}")
        wp(20, f"{ext_max_y:.4f}")
        wp(30, "0.0")
        wp(9, "$DIMTXT")
        wp(40, f"{dim_txt_h:.4f}")
        wp(9, "$DIMASZ")
        wp(40, f"{dim_arrow_sz:.4f}")
        wp(9, "$DIMEXE")
        wp(40, f"{dim_arrow_sz * 0.5:.4f}")
        wp(9, "$DIMEXO")
        wp(40, "0.0")
        wp(9, "$DIMGAP")
        wp(40, f"{dim_txt_h * 0.25:.4f}")
        wp(9, "$DIMTIH")
        wp(70, 0)
        wp(9, "$DIMTOH")
        wp(70, 0)
        wp(9, "$DIMTAD")
        wp(70, 1)
        wp(9, "$DIMDEC")
        wp(70, 0)
        wp(0, "ENDSEC")

        wp(0, "SECTION")
        wp(2, "TABLES")

        wp(0, "TABLE")
        wp(2, "LTYPE")
        wp(70, 3)

        wp(0, "LTYPE")
        wp(2, "CONTINUOUS")
        wp(70, 0)
        wp(3, "Solid line")
        wp(72, 65)
        wp(73, 0)
        wp(40, "0.0")

        wp(0, "LTYPE")
        wp(2, "CENTER")
        wp(70, 0)
        wp(3, "Center ____ _ ____ _ ____ _ ____")
        wp(72, 65)
        wp(73, 4)
        wp(40, "50.0")
        wp(49, "30.0")
        wp(49, "-5.0")
        wp(49, "10.0")
        wp(49, "-5.0")

        wp(0, "LTYPE")
        wp(2, "DASHED")
        wp(70, 0)
        wp(3, "Dashed __ __ __ __ __")
        wp(72, 65)
        wp(73, 2)
        wp(40, "15.0")
        wp(49, "10.0")
        wp(49, "-5.0")
        wp(0, "ENDTAB")

        wp(0, "TABLE")
        wp(2, "LAYER")
        wp(70, len(safe_layers))
        for safe_lname in safe_layers:
            l_color, l_type = _layer_style_props(safe_lname)
            wp(0, "LAYER")
            wp(2, safe_lname)
            wp(70, 0)
            wp(62, l_color)
            wp(6, l_type)
        wp(0, "ENDTAB")

        # 绑定 CAD 原生内置 txt.shx + gbcbig.shx 国标中文大字体，采用 0.78 工程字宽比
        wp(0, "TABLE")
        wp(2, "STYLE")
        wp(70, 1)
        wp(0, "STYLE")
        wp(2, "STANDARD")
        wp(70, 0)
        wp(40, "0.0")
        wp(41, "0.78")
        wp(50, "0.0")
        wp(71, 0)
        wp(42, f"{dim_txt_h:.4f}")
        wp(3, "txt.shx")
        wp(4, "gbcbig.shx")
        wp(0, "ENDTAB")

        wp(0, "TABLE")
        wp(2, "DIMSTYLE")
        wp(70, 1)
        wp(0, "DIMSTYLE")
        wp(2, "STANDARD")
        wp(70, 0)
        wp(41, f"{dim_arrow_sz:.4f}")
        wp(42, "0.0")
        wp(44, f"{dim_arrow_sz * 0.5:.4f}")
        wp(140, f"{dim_txt_h:.4f}")
        wp(147, f"{dim_txt_h * 0.25:.4f}")
        wp(73, 0)
        wp(74, 0)
        wp(77, 1)
        wp(0, "ENDTAB")

        wp(0, "ENDSEC")

        wp(0, "SECTION")
        wp(2, "BLOCKS")
        for bname, d in dim_blocks:
            wp(0, "BLOCK")
            wp(8, "0")
            wp(2, bname)
            wp(70, 1)
            wp(10, "0.0")
            wp(20, "0.0")
            wp(30, "0.0")
            wp(3, bname)
            wp(1, "")
            _write_dim_block_contents(wp, d)
            wp(0, "ENDBLK")
            wp(8, "0")

        for bname, sb in unique_sym_defs:
            wp(0, "BLOCK")
            wp(8, "0")
            wp(2, bname)
            wp(70, 0)
            wp(10, "0.0")
            wp(20, "0.0")
            wp(30, "0.0")
            wp(3, bname)
            wp(1, "")
            _write_sym_block_contents(wp, sb, use_lwpolyline=False)
            wp(0, "ENDBLK")
            wp(8, "0")
        wp(0, "ENDSEC")

        wp(0, "SECTION")
        wp(2, "ENTITIES")

        for bname, d in dim_blocks:
            lay = sanitize_layer_name(d['layer'])
            wp(0, "DIMENSION")
            wp(8, lay)
            wp(62, _safe_aci(d['aci']))
            wp(2, bname)
            wp(10, f"{d['t2'][0]:.4f}")
            wp(20, f"{d['t2'][1]:.4f}")
            wp(30, "0.0")
            wp(11, f"{d['text_mid'][0]:.4f}")
            wp(21, f"{d['text_mid'][1]:.4f}")
            wp(31, "0.0")
            wp(70, 0)
            if d.get('text'):
                wp(1, format_cad_text(d['text']))
            wp(3, "STANDARD")
            wp(13, f"{d['defpoint1'][0]:.4f}")
            wp(23, f"{d['defpoint1'][1]:.4f}")
            wp(33, "0.0")
            wp(14, f"{d['defpoint2'][0]:.4f}")
            wp(24, f"{d['defpoint2'][1]:.4f}")
            wp(34, "0.0")
            wp(50, f"{d['dim_angle_deg']:.2f}")

        for bname, sb in sym_inserts:
            ins_pt = sb['ins_pt']
            if not _is_finite_pt(ins_pt):
                continue
            wp(0, "INSERT")
            wp(8, sanitize_layer_name(sb['layer']))
            wp(2, bname)
            wp(10, f"{ins_pt[0]:.4f}")
            wp(20, f"{ins_pt[1]:.4f}")
            wp(30, "0.0")

        for layer, aci, p1, p2 in lines_out:
            _write_line(wp, layer, aci, p1, p2)

        for layer, aci, cx, cy, r in circles_out:
            _write_circle(wp, layer, aci, cx, cy, r)

        for layer, aci, cx, cy, r, a0, a1 in arcs_out:
            _write_arc(wp, layer, aci, cx, cy, r, a0, a1)

        for layer, aci, pts, is_closed in polylines_out:
            write_polyline_entity(wp, layer, aci, pts, is_closed, use_lw=False)

        for layer, aci, pts in solids_out:
            _write_solid(wp, layer, aci, pts)

        for layer, aci, txt, x_mm, y_mm, h_mm, angle in texts_out:
            _write_text(wp, layer, aci, txt, x_mm, y_mm, h_mm, angle)

        wp(0, "ENDSEC")
        wp(0, "EOF")

    with open(out_dxf_path, 'w', encoding='gbk', errors='replace') as f:
        f.write("".join(buf))


def _write_r2000_dxf(
    out_dxf_path, safe_layers, lines_out, circles_out, arcs_out, polylines_out,
    solids_out, texts_out, dim_blocks, unique_sym_defs, sym_inserts,
    extents, dim_txt_h, dim_arrow_sz
):
    """写入严格符合 AutoCAD R2000 (AC1015) 规范的 DXF 文件（完整句柄、子类标记、BLOCK_RECORD、OBJECTS 根字典与 LWPOLYLINE）。"""
    ext_min_x, ext_min_y, ext_max_x, ext_max_y = extents

    handle_counter = [0x10]

    def next_handle():
        h = f"{handle_counter[0]:X}"
        handle_counter[0] += 1
        return h

    # 预分配固定表、对象字典与空间块记录句柄，确保所有 330/350/390 引用闭合
    h_vport_tbl = next_handle()
    h_ltype_tbl = next_handle()
    h_layer_tbl = next_handle()
    h_style_tbl = next_handle()
    h_view_tbl = next_handle()
    h_ucs_tbl = next_handle()
    h_appid_tbl = next_handle()
    h_dimstyle_tbl = next_handle()
    h_blkrec_tbl = next_handle()

    h_root_dict = next_handle()
    h_acad_group = next_handle()
    h_plotstyle_dict = next_handle()
    h_plotstyle_normal = next_handle()

    h_style_standard = next_handle()
    h_dimstyle_standard = next_handle()

    h_ms_blkrec = next_handle()
    h_ps_blkrec = next_handle()
    dim_blkrec_handles = {bname: next_handle() for bname, _ in dim_blocks}
    sym_blkrec_handles = {bname: next_handle() for bname, _ in unique_sym_defs}

    body_lines = []

    def wp(code, val):
        body_lines.append(f"{code:3d}\n{val}\n")

    # ---------------- TABLES ----------------
    wp(0, "SECTION")
    wp(2, "TABLES")

    # VPORT
    wp(0, "TABLE")
    wp(2, "VPORT")
    wp(5, h_vport_tbl)
    wp(330, "0")
    wp(100, "AcDbSymbolTable")
    wp(70, 1)
    wp(0, "VPORT")
    wp(5, next_handle())
    wp(330, h_vport_tbl)
    wp(100, "AcDbSymbolTableRecord")
    wp(100, "AcDbViewportTableRecord")
    wp(2, "*Active")
    wp(70, 0)
    wp(10, "0.0")
    wp(20, "0.0")
    wp(11, "1.0")
    wp(21, "1.0")
    wp(12, f"{0.5 * (ext_min_x + ext_max_x):.4f}")
    wp(22, f"{0.5 * (ext_min_y + ext_max_y):.4f}")
    wp(40, f"{max(ext_max_y - ext_min_y, 100.0):.4f}")
    wp(41, "1.5")
    wp(0, "ENDTAB")

    # LTYPE
    wp(0, "TABLE")
    wp(2, "LTYPE")
    wp(5, h_ltype_tbl)
    wp(330, "0")
    wp(100, "AcDbSymbolTable")
    wp(70, 5)
    for lt_name, lt_desc, lt_elems, lt_len in (
        ("ByBlock", "", (), 0.0),
        ("ByLayer", "", (), 0.0),
        ("CONTINUOUS", "Solid line", (), 0.0),
        ("CENTER", "Center ____ _ ____ _ ____ _ ____", (30.0, -5.0, 10.0, -5.0), 50.0),
        ("DASHED", "Dashed __ __ __ __ __", (10.0, -5.0), 15.0),
    ):
        wp(0, "LTYPE")
        wp(5, next_handle())
        wp(330, h_ltype_tbl)
        wp(100, "AcDbSymbolTableRecord")
        wp(100, "AcDbLinetypeTableRecord")
        wp(2, lt_name)
        wp(70, 0)
        wp(3, lt_desc)
        wp(72, 65)
        wp(73, len(lt_elems))
        wp(40, f"{lt_len:.4f}")
        for el in lt_elems:
            wp(49, f"{el:.4f}")
            wp(74, 0)
    wp(0, "ENDTAB")

    # LAYER
    wp(0, "TABLE")
    wp(2, "LAYER")
    wp(5, h_layer_tbl)
    wp(330, "0")
    wp(100, "AcDbSymbolTable")
    wp(70, len(safe_layers))
    for safe_lname in safe_layers:
        l_color, l_type = _layer_style_props(safe_lname)
        wp(0, "LAYER")
        wp(5, next_handle())
        wp(330, h_layer_tbl)
        wp(100, "AcDbSymbolTableRecord")
        wp(100, "AcDbLayerTableRecord")
        wp(2, safe_lname)
        wp(70, 0)
        wp(62, l_color)
        wp(6, l_type)
        wp(290, 1)
        wp(370, -3)
        wp(390, h_plotstyle_normal)
    wp(0, "ENDTAB")

    # STYLE
    wp(0, "TABLE")
    wp(2, "STYLE")
    wp(5, h_style_tbl)
    wp(330, "0")
    wp(100, "AcDbSymbolTable")
    wp(70, 1)
    wp(0, "STYLE")
    wp(5, h_style_standard)
    wp(330, h_style_tbl)
    wp(100, "AcDbSymbolTableRecord")
    wp(100, "AcDbTextStyleTableRecord")
    wp(2, "STANDARD")
    wp(70, 0)
    wp(40, "0.0")
    wp(41, "0.78")
    wp(50, "0.0")
    wp(71, 0)
    wp(42, f"{dim_txt_h:.4f}")
    wp(3, "txt.shx")
    wp(4, "gbcbig.shx")
    wp(0, "ENDTAB")

    # VIEW
    wp(0, "TABLE")
    wp(2, "VIEW")
    wp(5, h_view_tbl)
    wp(330, "0")
    wp(100, "AcDbSymbolTable")
    wp(70, 0)
    wp(0, "ENDTAB")

    # UCS
    wp(0, "TABLE")
    wp(2, "UCS")
    wp(5, h_ucs_tbl)
    wp(330, "0")
    wp(100, "AcDbSymbolTable")
    wp(70, 0)
    wp(0, "ENDTAB")

    # APPID
    wp(0, "TABLE")
    wp(2, "APPID")
    wp(5, h_appid_tbl)
    wp(330, "0")
    wp(100, "AcDbSymbolTable")
    wp(70, 1)
    wp(0, "APPID")
    wp(5, next_handle())
    wp(330, h_appid_tbl)
    wp(100, "AcDbSymbolTableRecord")
    wp(100, "AcDbRegAppTableRecord")
    wp(2, "ACAD")
    wp(70, 0)
    wp(0, "ENDTAB")

    # DIMSTYLE (注意：R2000+ 中 DIMSTYLE 记录句柄使用组码 105 而非 5)
    wp(0, "TABLE")
    wp(2, "DIMSTYLE")
    wp(5, h_dimstyle_tbl)
    wp(330, "0")
    wp(100, "AcDbSymbolTable")
    wp(70, 1)
    wp(100, "AcDbDimStyleTable")
    wp(71, 1)
    wp(0, "DIMSTYLE")
    wp(105, h_dimstyle_standard)
    wp(330, h_dimstyle_tbl)
    wp(100, "AcDbSymbolTableRecord")
    wp(100, "AcDbDimStyleTableRecord")
    wp(2, "STANDARD")
    wp(70, 0)
    wp(41, f"{dim_arrow_sz:.4f}")
    wp(42, "0.0")
    wp(44, f"{dim_arrow_sz * 0.5:.4f}")
    wp(140, f"{dim_txt_h:.4f}")
    wp(147, f"{dim_txt_h * 0.25:.4f}")
    wp(73, 0)
    wp(74, 0)
    wp(77, 1)
    wp(340, h_style_standard)
    wp(0, "ENDTAB")

    # BLOCK_RECORD
    total_blkrecs = 2 + len(dim_blocks) + len(unique_sym_defs)
    wp(0, "TABLE")
    wp(2, "BLOCK_RECORD")
    wp(5, h_blkrec_tbl)
    wp(330, "0")
    wp(100, "AcDbSymbolTable")
    wp(70, total_blkrecs)
    for rec_name, rec_h in (
        [("*Model_Space", h_ms_blkrec), ("*Paper_Space", h_ps_blkrec)]
        + [(bname, dim_blkrec_handles[bname]) for bname, _ in dim_blocks]
        + [(bname, sym_blkrec_handles[bname]) for bname, _ in unique_sym_defs]
    ):
        wp(0, "BLOCK_RECORD")
        wp(5, rec_h)
        wp(330, h_blkrec_tbl)
        wp(100, "AcDbSymbolTableRecord")
        wp(100, "AcDbBlockTableRecord")
        wp(2, rec_name)
    wp(0, "ENDTAB")

    wp(0, "ENDSEC")

    # ---------------- BLOCKS ----------------
    wp(0, "SECTION")
    wp(2, "BLOCKS")

    for space_name, space_rec_h in (("*Model_Space", h_ms_blkrec), ("*Paper_Space", h_ps_blkrec)):
        wp(0, "BLOCK")
        wp(5, next_handle())
        wp(330, space_rec_h)
        wp(100, "AcDbEntity")
        wp(8, "0")
        wp(100, "AcDbBlockBegin")
        wp(2, space_name)
        wp(70, 0)
        wp(10, "0.0")
        wp(20, "0.0")
        wp(30, "0.0")
        wp(3, space_name)
        wp(1, "")
        wp(0, "ENDBLK")
        wp(5, next_handle())
        wp(330, space_rec_h)
        wp(100, "AcDbEntity")
        wp(8, "0")
        wp(100, "AcDbBlockEnd")

    for bname, d in dim_blocks:
        rec_h = dim_blkrec_handles[bname]
        wp(0, "BLOCK")
        wp(5, next_handle())
        wp(330, rec_h)
        wp(100, "AcDbEntity")
        wp(8, "0")
        wp(100, "AcDbBlockBegin")
        wp(2, bname)
        wp(70, 1)
        wp(10, "0.0")
        wp(20, "0.0")
        wp(30, "0.0")
        wp(3, bname)
        wp(1, "")
        _write_dim_block_contents(wp, d, handle_gen=next_handle, owner_handle=rec_h)
        wp(0, "ENDBLK")
        wp(5, next_handle())
        wp(330, rec_h)
        wp(100, "AcDbEntity")
        wp(8, "0")
        wp(100, "AcDbBlockEnd")

    for bname, sb in unique_sym_defs:
        rec_h = sym_blkrec_handles[bname]
        wp(0, "BLOCK")
        wp(5, next_handle())
        wp(330, rec_h)
        wp(100, "AcDbEntity")
        wp(8, "0")
        wp(100, "AcDbBlockBegin")
        wp(2, bname)
        wp(70, 0)
        wp(10, "0.0")
        wp(20, "0.0")
        wp(30, "0.0")
        wp(3, bname)
        wp(1, "")
        _write_sym_block_contents(wp, sb, use_lwpolyline=True, handle_gen=next_handle, owner_handle=rec_h)
        wp(0, "ENDBLK")
        wp(5, next_handle())
        wp(330, rec_h)
        wp(100, "AcDbEntity")
        wp(8, "0")
        wp(100, "AcDbBlockEnd")

    wp(0, "ENDSEC")

    # ---------------- ENTITIES ----------------
    wp(0, "SECTION")
    wp(2, "ENTITIES")

    for bname, d in dim_blocks:
        lay = sanitize_layer_name(d['layer'])
        wp(0, "DIMENSION")
        wp(5, next_handle())
        wp(330, h_ms_blkrec)
        wp(100, "AcDbEntity")
        wp(8, lay)
        wp(62, _safe_aci(d['aci']))
        wp(100, "AcDbDimension")
        wp(2, bname)
        wp(10, f"{d['t2'][0]:.4f}")
        wp(20, f"{d['t2'][1]:.4f}")
        wp(30, "0.0")
        wp(11, f"{d['text_mid'][0]:.4f}")
        wp(21, f"{d['text_mid'][1]:.4f}")
        wp(31, "0.0")
        wp(70, 32)
        if d.get('text'):
            wp(1, format_cad_text(d['text']))
        wp(3, "STANDARD")
        wp(100, "AcDbAlignedDimension")
        wp(13, f"{d['defpoint1'][0]:.4f}")
        wp(23, f"{d['defpoint1'][1]:.4f}")
        wp(33, "0.0")
        wp(14, f"{d['defpoint2'][0]:.4f}")
        wp(24, f"{d['defpoint2'][1]:.4f}")
        wp(34, "0.0")
        wp(50, f"{d['dim_angle_deg']:.2f}")
        wp(100, "AcDbRotatedDimension")

    for bname, sb in sym_inserts:
        ins_pt = sb['ins_pt']
        if not _is_finite_pt(ins_pt):
            continue
        wp(0, "INSERT")
        wp(5, next_handle())
        wp(330, h_ms_blkrec)
        wp(100, "AcDbEntity")
        wp(8, sanitize_layer_name(sb['layer']))
        wp(100, "AcDbBlockReference")
        wp(2, bname)
        wp(10, f"{ins_pt[0]:.4f}")
        wp(20, f"{ins_pt[1]:.4f}")
        wp(30, "0.0")

    for layer, aci, p1, p2 in lines_out:
        _write_line(wp, layer, aci, p1, p2, handle_gen=next_handle, owner_handle=h_ms_blkrec)

    for layer, aci, cx, cy, r in circles_out:
        _write_circle(wp, layer, aci, cx, cy, r, handle_gen=next_handle, owner_handle=h_ms_blkrec)

    for layer, aci, cx, cy, r, a0, a1 in arcs_out:
        _write_arc(wp, layer, aci, cx, cy, r, a0, a1, handle_gen=next_handle, owner_handle=h_ms_blkrec)

    for layer, aci, pts, is_closed in polylines_out:
        write_polyline_entity(
            wp, layer, aci, pts, is_closed,
            use_lw=True, handle_gen=next_handle, owner_handle=h_ms_blkrec
        )

    for layer, aci, pts in solids_out:
        _write_solid(wp, layer, aci, pts, handle_gen=next_handle, owner_handle=h_ms_blkrec)

    for layer, aci, txt, x_mm, y_mm, h_mm, angle in texts_out:
        _write_text(wp, layer, aci, txt, x_mm, y_mm, h_mm, angle, handle_gen=next_handle, owner_handle=h_ms_blkrec)

    wp(0, "ENDSEC")

    # ---------------- OBJECTS ----------------
    wp(0, "SECTION")
    wp(2, "OBJECTS")

    wp(0, "DICTIONARY")
    wp(5, h_root_dict)
    wp(330, "0")
    wp(100, "AcDbDictionary")
    wp(281, 1)
    wp(3, "ACAD_GROUP")
    wp(350, h_acad_group)
    wp(3, "ACAD_PLOTSTYLENAME")
    wp(350, h_plotstyle_dict)

    wp(0, "DICTIONARY")
    wp(5, h_acad_group)
    wp(330, h_root_dict)
    wp(100, "AcDbDictionary")
    wp(281, 1)

    wp(0, "ACDBDICTIONARYWDFLT")
    wp(5, h_plotstyle_dict)
    wp(330, h_root_dict)
    wp(100, "AcDbDictionary")
    wp(281, 1)
    wp(3, "Normal")
    wp(350, h_plotstyle_normal)
    wp(100, "AcDbDictionaryWithDefault")
    wp(340, h_plotstyle_normal)

    wp(0, "PLACEHOLDER")
    wp(5, h_plotstyle_normal)
    wp(330, h_plotstyle_dict)

    wp(0, "ENDSEC")
    wp(0, "EOF")

    handseed_hex = f"{handle_counter[0]:X}"

    with open(out_dxf_path, 'w', encoding='gbk', errors='replace') as f:
        def wh(code, val):
            f.write(f"{code:3d}\n{val}\n")

        wh(999, f"Generated by PDF2CAD v{__version__} | {__copyright__}")
        wh(0, "SECTION")
        wh(2, "HEADER")
        wh(9, "$ACADVER")
        wh(1, "AC1015")
        wh(9, "$DWGCODEPAGE")
        wh(3, "ANSI_936")
        wh(9, "$HANDSEED")
        wh(5, handseed_hex)
        wh(9, "$INSUNITS")
        wh(70, 4)
        wh(9, "$MEASUREMENT")
        wh(70, 1)
        wh(9, "$EXTMIN")
        wh(10, f"{ext_min_x:.4f}")
        wh(20, f"{ext_min_y:.4f}")
        wh(30, "0.0")
        wh(9, "$EXTMAX")
        wh(10, f"{ext_max_x:.4f}")
        wh(20, f"{ext_max_y:.4f}")
        wh(30, "0.0")
        wh(9, "$DIMTXT")
        wh(40, f"{dim_txt_h:.4f}")
        wh(9, "$DIMASZ")
        wh(40, f"{dim_arrow_sz:.4f}")
        wh(9, "$DIMEXE")
        wh(40, f"{dim_arrow_sz * 0.5:.4f}")
        wh(9, "$DIMEXO")
        wh(40, "0.0")
        wh(9, "$DIMGAP")
        wh(40, f"{dim_txt_h * 0.25:.4f}")
        wh(9, "$DIMTIH")
        wh(70, 0)
        wh(9, "$DIMTOH")
        wh(70, 0)
        wh(9, "$DIMTAD")
        wh(70, 1)
        wh(9, "$DIMDEC")
        wh(70, 0)
        wh(0, "ENDSEC")
        f.writelines(body_lines)


def write_standard_dxf(
    out_dxf_path, all_layers, lines_out, circles_out, arcs_out, polylines_out,
    solids_out, texts_out, dimensions_out=None, sym_blocks_out=None,
    use_lwpolyline=False
):
    dimensions_out = dimensions_out or []
    sym_blocks_out = sym_blocks_out or []

    dim_txt_h = float(np.median([d['text_height'] for d in dimensions_out])) if dimensions_out else 3.5
    dim_arrow_sz = float(np.median([d['arrow_len'] for d in dimensions_out])) if dimensions_out else 2.5

    safe_layers = _collect_all_sanitized_layers(
        all_layers, lines_out, circles_out, arcs_out, polylines_out,
        solids_out, texts_out, dimensions_out, sym_blocks_out
    )
    dim_blocks = _prepare_dimension_blocks(dimensions_out)
    unique_sym_defs, sym_inserts = _prepare_sym_blocks(sym_blocks_out)
    extents = _compute_extents(lines_out, circles_out, arcs_out, polylines_out, texts_out)

    if use_lwpolyline:
        _write_r2000_dxf(
            out_dxf_path, safe_layers, lines_out, circles_out, arcs_out, polylines_out,
            solids_out, texts_out, dim_blocks, unique_sym_defs, sym_inserts,
            extents, dim_txt_h, dim_arrow_sz
        )
    else:
        _write_r12_dxf(
            out_dxf_path, safe_layers, lines_out, circles_out, arcs_out, polylines_out,
            solids_out, texts_out, dim_blocks, unique_sym_defs, sym_inserts,
            extents, dim_txt_h, dim_arrow_sz
        )
