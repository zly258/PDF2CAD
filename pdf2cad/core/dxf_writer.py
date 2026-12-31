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
"""标准 DXF 写入器：默认输出严格合法的 AutoCAD 2018 (AC1032, UTF-8)，同时兼容 R2000 (AC1015) 与 R12 (AC1009)。"""
import math
import os
import numpy as np

from .config import DEFAULT_DXF_VERSION, SUPPORTED_DXF_VERSIONS
from .encoding import (
    ACAD_LINEWEIGHTS,
    color_token_aci,
    color_token_truecolor,
    STANDARD_LTYPE_DEFS,
    SUPPORTED_LTYPE_NAMES,
    format_cad_text,
    get_entity_style,
    get_text_width_factor,
    sanitize_block_name,
    sanitize_layer_name,
)
from ..version import __version__, __copyright__

# 文字样式字体：默认改用与 PDF 原字体更贴近的 TrueType 中文字体（微软雅黑），
# 显著提升中文标题栏/说明文字的字形保真度；如需回退为 GB 国标 SHX，
# 设置环境变量 TEXT_FONT=txt.shx 且 TEXT_BIGFONT=gbcbig.shx 即可。
DEFAULT_TEXT_FONT = os.environ.get("TEXT_FONT", "msyh.ttc")
DEFAULT_TEXT_BIGFONT = os.environ.get("TEXT_BIGFONT", "")

_DXF_VERSION_ALIASES = {
    "AC1032": "AC1032",
    "R2018": "AC1032",
    "2018": "AC1032",
    "AC1015": "AC1015",
    "R2000": "AC1015",
    "2000": "AC1015",
    "AC1009": "AC1009",
    "R12": "AC1009",
}


def resolve_dxf_version(dxf_version=None, use_lwpolyline=None):
    """解析目标 DXF 版本与 LWPOLYLINE 开关，向后兼容仅传 use_lwpolyline 的旧调用。

    返回 (resolved_version, resolved_use_lw)。
    """
    if dxf_version is not None:
        raw = str(dxf_version).strip().upper()
        ver = _DXF_VERSION_ALIASES.get(raw)
        if ver not in SUPPORTED_DXF_VERSIONS:
            raise ValueError(
                f"不支持的 DXF 版本: {dxf_version!r}（支持: {', '.join(SUPPORTED_DXF_VERSIONS)}）"
            )
        if ver == "AC1009":
            return ver, False
        return ver, (True if use_lwpolyline is None else bool(use_lwpolyline))

    if use_lwpolyline is False:
        return "AC1009", False
    return DEFAULT_DXF_VERSION, True


def _is_finite_pt(p):
    return (
        p is not None
        and len(p) >= 2
        and math.isfinite(p[0])
        and math.isfinite(p[1])
    )


def _safe_aci(aci):
    try:
        v = int(color_token_aci(aci))
    except Exception:
        return 7
    if 1 <= v <= 255:
        return v
    return 7


def _write_color(wp, color):
    wp(62, _safe_aci(color))
    rgb = color_token_truecolor(color)
    if rgb is not None and getattr(wp, "supports_truecolor", False):
        wp(420, rgb)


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
    solids_out, texts_out, dimensions_out, sym_blocks_out, hatches_out=None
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
    for h in (hatches_out or ()):
        raw_layers.append(h.get("layer", "0"))
    for d in dimensions_out:
        raw_layers.append(d.get("layer", "0"))
        for st in d.get("text_strokes", []):
            if st:
                raw_layers.append(st[0])
    for sb in sym_blocks_out:
        raw_layers.append(sb.get("layer", "0"))
        for key in ("polylines", "lines", "solids", "circles", "arcs", "texts"):
            for sub in sb.get(key, []):
                if sub:
                    raw_layers.append(sub[0])
        for h_sub in sb.get("hatches", []):
            if h_sub:
                raw_layers.append(h_sub.get("layer", "0"))
        for attr in sb.get("attributes", []):
            raw_layers.append(attr.get("layer", "0"))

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


def _write_entity_style(wp, lay, ltype=None, ltscale=None, lineweight=None, is_modern=True):
    """写出实体级线型(6)、线型比例(48)与线宽(370)，保留图层默认行为且仅在非默认时写出。"""
    eff_lt = None
    if ltype:
        lt_up = str(ltype).strip().upper()
        if lt_up in SUPPORTED_LTYPE_NAMES:
            _, lay_default_lt = _layer_style_props(lay)
            if lt_up != "CONTINUOUS" or lay_default_lt != "CONTINUOUS":
                eff_lt = lt_up
                wp(6, eff_lt)
    if ltscale is not None:
        try:
            sc_val = float(ltscale)
            if math.isfinite(sc_val) and sc_val > 1e-6:
                if eff_lt is not None or abs(sc_val - 1.0) > 1e-4:
                    wp(48, f"{sc_val:.4f}")
        except (TypeError, ValueError):
            pass
    if is_modern and lineweight is not None:
        try:
            lw_int = int(lineweight)
            if lw_int in ACAD_LINEWEIGHTS:
                wp(370, lw_int)
        except (TypeError, ValueError):
            pass


def _signed_polygon_area(pts):
    n = len(pts)
    if n < 3:
        return 0.0
    area2 = 0.0
    for i in range(n):
        x0, y0 = pts[i]
        x1, y1 = pts[(i + 1) % n]
        area2 += x0 * y1 - x1 * y0
    return 0.5 * area2


def _point_in_polygon(pt, poly):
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


def _normalize_hatch_loops(loops):
    """清理 HATCH 边界环、判定外环/内孔并统一绕向（外环逆时针 flags=3，内孔顺时针 flags=18）。"""
    cleaned = []
    for raw_loop in (loops or ()):
        pts = _clean_polyline_pts(raw_loop)
        if len(pts) >= 2 and math.hypot(pts[0][0] - pts[-1][0], pts[0][1] - pts[-1][1]) <= 1e-4:
            pts = pts[:-1]
        if len(pts) < 3:
            continue
        if abs(_signed_polygon_area(pts)) <= 1e-6:
            continue
        cleaned.append(pts)
    if not cleaned:
        return []

    normalized = []
    n_loops = len(cleaned)
    for i, pts in enumerate(cleaned):
        depth = 0
        if n_loops > 1:
            test_pt = pts[0]
            for j, other in enumerate(cleaned):
                if i != j and _point_in_polygon(test_pt, other):
                    depth += 1
        is_hole = (depth % 2 == 1)
        area = _signed_polygon_area(pts)
        if is_hole:
            if area > 0.0:
                pts = list(reversed(pts))
            flags = 18  # Outermost/Hole (16) | Polyline (2)
        else:
            if area < 0.0:
                pts = list(reversed(pts))
            flags = 3   # External (1) | Polyline (2)
        normalized.append((pts, flags))
    return normalized


def _write_hatch(wp, h, handle_gen=None, owner_handle=None):
    """写出严格符合 AutoCAD R2000+/R2018 规范的原生 SOLID AcDbHatch 实体。"""
    loops = _normalize_hatch_loops(h.get("loops"))
    if not loops:
        return
    lay = sanitize_layer_name(h.get("layer", "0"))
    aci = h.get("aci", 7)
    lineweight = h.get("lineweight")
    wp(0, "HATCH")
    if handle_gen is not None:
        wp(5, handle_gen())
        wp(330, owner_handle)
        wp(100, "AcDbEntity")
    wp(8, lay)
    _write_color(wp, aci)
    _write_entity_style(wp, lay, lineweight=lineweight, is_modern=(handle_gen is not None))
    if handle_gen is not None:
        wp(100, "AcDbHatch")
    wp(10, "0.0")
    wp(20, "0.0")
    wp(30, "0.0")
    wp(210, "0.0")
    wp(220, "0.0")
    wp(230, "1.0")
    wp(2, "SOLID")
    wp(70, 1)
    wp(71, 0)
    wp(91, len(loops))
    for pts, flags in loops:
        wp(92, flags)
        wp(72, 0)
        wp(73, 1)
        wp(93, len(pts))
        for px, py in pts:
            wp(10, f"{px:.4f}")
            wp(20, f"{py:.4f}")
        wp(97, 0)
    wp(75, 0)
    wp(76, 1)
    wp(98, 0)


def write_polyline_entity(
    wp, lay, aci, pts, is_closed, use_lw=False, handle_gen=None, owner_handle=None,
    ltype=None, ltscale=None, lineweight=None
):
    """写入优化后的折线图元：过滤相邻重合微小点，2 点开放折线自动降阶为 LINE，支持严格 R12 与现代 LWPOLYLINE。"""
    clean_pts = _clean_polyline_pts(pts)
    if len(clean_pts) < 2:
        return
    lay = sanitize_layer_name(lay)

    if len(clean_pts) == 2 and not is_closed:
        _write_line(
            wp, lay, aci, clean_pts[0], clean_pts[1],
            handle_gen=handle_gen, owner_handle=owner_handle,
            ltype=ltype, ltscale=ltscale, lineweight=lineweight,
        )
        return

    if use_lw:
        wp(0, "LWPOLYLINE")
        if handle_gen is not None:
            wp(5, handle_gen())
            wp(330, owner_handle)
            wp(100, "AcDbEntity")
        wp(8, lay)
        _write_color(wp, aci)
        _write_entity_style(wp, lay, ltype=ltype, ltscale=ltscale, lineweight=lineweight, is_modern=(handle_gen is not None))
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
        _write_color(wp, aci)
        _write_entity_style(wp, lay, ltype=ltype, ltscale=ltscale, lineweight=lineweight, is_modern=(handle_gen is not None))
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
            _write_color(wp, aci)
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


def _write_line(wp, lay, aci, p0, p1, handle_gen=None, owner_handle=None, ltype=None, ltscale=None, lineweight=None):
    if not (_is_finite_pt(p0) and _is_finite_pt(p1)):
        return
    if math.hypot(p1[0] - p0[0], p1[1] - p0[1]) <= 1e-6:
        return
    safe_lay = sanitize_layer_name(lay)
    wp(0, "LINE")
    if handle_gen is not None:
        wp(5, handle_gen())
        wp(330, owner_handle)
        wp(100, "AcDbEntity")
    wp(8, safe_lay)
    _write_color(wp, aci)
    _write_entity_style(wp, safe_lay, ltype=ltype, ltscale=ltscale, lineweight=lineweight, is_modern=(handle_gen is not None))
    if handle_gen is not None:
        wp(100, "AcDbLine")
    wp(10, f"{p0[0]:.4f}")
    wp(20, f"{p0[1]:.4f}")
    wp(30, "0.0")
    wp(11, f"{p1[0]:.4f}")
    wp(21, f"{p1[1]:.4f}")
    wp(31, "0.0")


def _write_circle(wp, lay, aci, cx, cy, r, handle_gen=None, owner_handle=None, ltype=None, ltscale=None, lineweight=None):
    if not (math.isfinite(cx) and math.isfinite(cy) and math.isfinite(r) and r > 1e-6):
        return
    safe_lay = sanitize_layer_name(lay)
    wp(0, "CIRCLE")
    if handle_gen is not None:
        wp(5, handle_gen())
        wp(330, owner_handle)
        wp(100, "AcDbEntity")
    wp(8, safe_lay)
    _write_color(wp, aci)
    _write_entity_style(wp, safe_lay, ltype=ltype, ltscale=ltscale, lineweight=lineweight, is_modern=(handle_gen is not None))
    if handle_gen is not None:
        wp(100, "AcDbCircle")
    wp(10, f"{cx:.4f}")
    wp(20, f"{cy:.4f}")
    wp(30, "0.0")
    wp(40, f"{r:.4f}")


def _write_arc(wp, lay, aci, cx, cy, r, a0, a1, handle_gen=None, owner_handle=None, ltype=None, ltscale=None, lineweight=None):
    if not (math.isfinite(cx) and math.isfinite(cy) and math.isfinite(r) and r > 1e-6
            and math.isfinite(a0) and math.isfinite(a1)):
        return
    safe_lay = sanitize_layer_name(lay)
    wp(0, "ARC")
    if handle_gen is not None:
        wp(5, handle_gen())
        wp(330, owner_handle)
        wp(100, "AcDbEntity")
    wp(8, safe_lay)
    _write_color(wp, aci)
    _write_entity_style(wp, safe_lay, ltype=ltype, ltscale=ltscale, lineweight=lineweight, is_modern=(handle_gen is not None))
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
    _write_color(wp, aci)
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


def _format_width_factor(width_factor):
    wf = 0.78 if width_factor is None else float(width_factor)
    if not math.isfinite(wf) or wf <= 0.0:
        wf = 0.78
    if abs(wf - 0.78) < 1e-6:
        return "0.78"
    s = f"{wf:.4f}".rstrip("0")
    return s + "0" if s.endswith(".") else s


def _write_text(wp, lay, aci, txt, x_mm, y_mm, h_mm, angle, handle_gen=None, owner_handle=None, width_factor=None):
    """按 AutoCAD R2000+/R2018 规范写出 TEXT 实体：完整 AcDbEntity -> AcDbText -> AcDbText 子类与 STANDARD/自适应宽比绑定。"""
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
    _write_color(wp, aci)
    if handle_gen is not None:
        wp(100, "AcDbText")
    wp(10, f"{x_mm:.4f}")
    wp(20, f"{y_mm:.4f}")
    wp(30, "0.0")
    wp(40, f"{h_val:.4f}")
    wp(1, formatted)
    wp(50, f"{angle % 360.0:.2f}")
    wp(41, _format_width_factor(width_factor))
    wp(7, "STANDARD")
    wp(71, 0)
    wp(72, 0)
    if handle_gen is not None:
        wp(100, "AcDbText")
        wp(73, 0)


def _write_attribute_entity(wp, kind, attr, x_mm, y_mm, handle_gen=None, owner_handle=None):
    """写出 ATTDEF（块定义内）或 ATTRIB（INSERT 后）属性实体。

    kind='ATTDEF' 时 group 1 为默认值、另写 prompt(3)；kind='ATTRIB'
    时 group 1 为该引用实例的实际值。标签 tag 写入 group 2。
    """
    tag = str(attr.get("tag", "LABEL")).strip().upper() or "LABEL"
    lay = sanitize_layer_name(attr.get("layer", "0"))
    h_val = max(float(attr.get("height", 2.5) or 2.5), 0.1)
    angle = float(attr.get("angle", 0.0) or 0.0)
    wp(0, kind)
    if handle_gen is not None:
        wp(5, handle_gen())
        wp(330, owner_handle)
        wp(100, "AcDbEntity")
    wp(8, lay)
    _write_color(wp, attr.get("aci", 7))
    if handle_gen is not None:
        wp(100, "AcDbText")
    wp(10, f"{float(x_mm):.4f}")
    wp(20, f"{float(y_mm):.4f}")
    wp(30, "0.0")
    wp(40, f"{h_val:.4f}")
    wp(1, format_cad_text(attr.get("value", "")))
    wp(50, f"{angle % 360.0:.2f}")
    wp(41, "1.0000")
    wp(7, "STANDARD")
    if handle_gen is not None:
        wp(100, "AcDbAttributeDefinition" if kind == "ATTDEF" else "AcDbAttribute")
    if kind == "ATTDEF":
        wp(3, tag)
    wp(2, tag)
    wp(70, 0)
    wp(71, 0)
    wp(72, 0)


def _write_insert_attributes(wp, sb, ins_pt, handle_gen=None, owner_handle=None, insert_handle=None):
    """INSERT 之后写出 ATTRIB 序列并以 SEQEND 收尾（无属性时不写）。"""
    attrs = sb.get("attributes", []) or []
    if not attrs:
        return
    for attr in attrs:
        rel = attr.get("pos", (0.0, 0.0))
        _write_attribute_entity(
            wp, "ATTRIB", attr, ins_pt[0] + float(rel[0]), ins_pt[1] + float(rel[1]),
            handle_gen=handle_gen, owner_handle=owner_handle,
        )
    wp(0, "SEQEND")
    if handle_gen is not None:
        wp(5, handle_gen())
        wp(330, insert_handle)
        wp(100, "AcDbEntity")
    wp(8, sanitize_layer_name(sb.get("layer", "0")))


def _write_dimension(wp, bname, d, handle_gen=None, owner_handle=None, dxf_version="AC1032", dimlfac=1.0):
    """按 d['kind'] 写出符合 AutoCAD 规范的 DIMENSION 实体（支持 LINEAR / ALIGNED / ANGULAR / DIAMETER / RADIUS）。"""
    lay = sanitize_layer_name(d.get("layer", "0"))
    aci = d.get("aci", 2)
    kind = str(d.get("kind") or "LINEAR").strip().upper()
    if kind not in ("LINEAR", "ALIGNED", "ANGULAR", "DIAMETER", "RADIUS"):
        kind = "LINEAR"

    t1 = d.get("t1") if _is_finite_pt(d.get("t1")) else (d.get("defpoint1") if _is_finite_pt(d.get("defpoint1")) else (0.0, 0.0))
    t2 = d.get("t2") if _is_finite_pt(d.get("t2")) else (d.get("defpoint2") if _is_finite_pt(d.get("defpoint2")) else (0.0, 0.0))
    def1 = d.get("defpoint1") if _is_finite_pt(d.get("defpoint1")) else t1
    def2 = d.get("defpoint2") if _is_finite_pt(d.get("defpoint2")) else t2
    text_mid = d.get("text_mid") if _is_finite_pt(d.get("text_mid")) else (
        d.get("text_ins") if _is_finite_pt(d.get("text_ins")) else (0.5 * (t1[0] + t2[0]), 0.5 * (t1[1] + t2[1]))
    )
    dim_angle = float(d.get("dim_angle_deg", 0.0))
    if not math.isfinite(dim_angle):
        dim_angle = 0.0
    dim_angle %= 360.0

    # 计算各类标注的标准定义点 (10/20/30) 与子类特定点 (13/14/15)
    vertex_pt = None
    if kind == "LINEAR":
        base_type = 0
        defpoint = t2
    elif kind == "ALIGNED":
        base_type = 1
        defpoint = t2
    elif kind == "ANGULAR":
        base_type = 5  # 3-Point Angular Dimension (AcDb3PointAngularDimension)
        arcs = d.get("arcs") or []
        if arcs and len(arcs[0]) >= 5 and all(math.isfinite(v) for v in arcs[0][:5]):
            cx, cy, r, a0, a1 = arcs[0][:5]
            vertex_pt = (float(cx), float(cy))
            sweep = (float(a1) - float(a0)) % 360.0
            amid = math.radians(float(a0) + 0.5 * sweep)
            defpoint = (cx + r * math.cos(amid), cy + r * math.sin(amid))
        else:
            vertex_pt = d.get("vertex") if _is_finite_pt(d.get("vertex")) else (0.5 * (def1[0] + def2[0]), 0.5 * (def1[1] + def2[1]))
            defpoint = text_mid
    elif kind == "DIAMETER":
        base_type = 3
        defpoint = t2
    else:  # RADIUS
        base_type = 4
        defpoint = def1

    is_modern = handle_gen is not None
    wp(0, "DIMENSION")
    if is_modern:
        wp(5, handle_gen())
        wp(330, owner_handle)
        wp(100, "AcDbEntity")
    wp(8, lay)
    _write_color(wp, aci)
    if is_modern:
        wp(100, "AcDbDimension")
        if dxf_version == "AC1032":
            wp(280, 0)
    wp(2, bname)
    wp(10, f"{defpoint[0]:.4f}")
    wp(20, f"{defpoint[1]:.4f}")
    wp(30, "0.0")
    wp(11, f"{text_mid[0]:.4f}")
    wp(21, f"{text_mid[1]:.4f}")
    wp(31, "0.0")
    # 现代 DXF 中 bit 32 表示匿名块 *D{k} 专属于该标注实体，避免 AutoCAD 重建或散架
    wp(70, (base_type | 32) if is_modern else base_type)
    if is_modern:
        wp(71, 5)
    if d.get("text"):
        formatted_dim_txt = format_cad_text(d["text"])
        if formatted_dim_txt:
            wp(1, formatted_dim_txt)
    dimstyle_name = str(d.get("dimstyle") or ("ARCH_TICK" if d.get("is_arch_tick") else "STANDARD")).strip()
    if dimstyle_name not in ("STANDARD", "ARCH_TICK"):
        dimstyle_name = "STANDARD"
    wp(3, dimstyle_name)

    if kind == "LINEAR":
        if is_modern:
            wp(100, "AcDbAlignedDimension")
        wp(13, f"{def1[0]:.4f}")
        wp(23, f"{def1[1]:.4f}")
        wp(33, "0.0")
        wp(14, f"{def2[0]:.4f}")
        wp(24, f"{def2[1]:.4f}")
        wp(34, "0.0")
        wp(50, f"{dim_angle:.2f}")
        if is_modern:
            wp(100, "AcDbRotatedDimension")
    elif kind == "ALIGNED":
        if is_modern:
            wp(100, "AcDbAlignedDimension")
        wp(13, f"{def1[0]:.4f}")
        wp(23, f"{def1[1]:.4f}")
        wp(33, "0.0")
        wp(14, f"{def2[0]:.4f}")
        wp(24, f"{def2[1]:.4f}")
        wp(34, "0.0")
    elif kind == "ANGULAR":
        if is_modern:
            wp(100, "AcDb3PointAngularDimension")
        wp(13, f"{def1[0]:.4f}")
        wp(23, f"{def1[1]:.4f}")
        wp(33, "0.0")
        wp(14, f"{def2[0]:.4f}")
        wp(24, f"{def2[1]:.4f}")
        wp(34, "0.0")
        wp(15, f"{vertex_pt[0]:.4f}")
        wp(25, f"{vertex_pt[1]:.4f}")
        wp(35, "0.0")
    elif kind == "DIAMETER":
        if is_modern:
            wp(100, "AcDbDiametricDimension")
        wp(15, f"{t1[0]:.4f}")
        wp(25, f"{t1[1]:.4f}")
        wp(35, "0.0")
    else:  # RADIUS
        if is_modern:
            wp(100, "AcDbRadialDimension")
        wp(15, f"{t2[0]:.4f}")
        wp(25, f"{t2[1]:.4f}")
        wp(35, "0.0")

    # A page-local or view-local factor is a real CAD measurement style
    # override, not a changed text label or a rescaled paper-space feature.
    factor = d.get("dimlfac")
    if kind != "ANGULAR" and factor is not None:
        factor = float(factor)
        if math.isfinite(factor) and factor > 0 and abs(factor - float(dimlfac)) > 1e-5:
            wp(1001, "ACAD")
            wp(1000, "DSTYLE")
            wp(1002, "{")
            wp(1070, 144)  # DIMLFAC DIMSTYLE variable code
            wp(1040, f"{factor:.10g}")
            wp(1002, "}")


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


def _compute_extents(lines_out, circles_out, arcs_out, polylines_out, texts_out, hatches_out=None):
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
    for h in (hatches_out or ()):
        for loop in (h.get("loops") or ()):
            for p in loop:
                if _is_finite_pt(p):
                    all_x.append(p[0])
                    all_y.append(p[1])
    if all_x and all_y:
        return min(all_x), min(all_y), max(all_x), max(all_y)
    return 0.0, 0.0, 841.0, 594.0


def _write_dim_block_contents(wp, d, handle_gen=None, owner_handle=None, use_lwpolyline=False):
    lay = sanitize_layer_name(d['layer'])
    aci = d['aci']
    for p0, p1 in deduplicate_line_pairs(d.get('dim_lines', []) + d.get('ext_lines', [])):
        _write_line(wp, lay, aci, p0, p1, handle_gen=handle_gen, owner_handle=owner_handle)
    for cx, cy, r, a0, a1_ang in d.get('arcs', []):
        _write_arc(wp, lay, aci, cx, cy, r, a0, a1_ang, handle_gen=handle_gen, owner_handle=owner_handle)
    for apts in (d.get('arrow1_pts', []), d.get('arrow2_pts', [])):
        if len(apts) == 2:
            _write_line(wp, lay, aci, apts[0], apts[1], handle_gen=handle_gen, owner_handle=owner_handle)
        else:
            _write_solid(wp, lay, aci, apts, handle_gen=handle_gen, owner_handle=owner_handle)
    text_strokes = d.get('text_strokes') or []
    if text_strokes:
        for st_lay, st_aci, st_pts, st_closed in text_strokes:
            write_polyline_entity(
                wp, st_lay, st_aci, st_pts, st_closed,
                use_lw=use_lwpolyline, handle_gen=handle_gen, owner_handle=owner_handle
            )
    elif d.get('text'):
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
    for p_item in sb.get('polylines', []):
        p_lay, p_aci, pts, is_closed = p_item
        lt, sc, lw = get_entity_style(p_item)
        write_polyline_entity(
            wp, p_lay, p_aci, pts, is_closed,
            use_lw=use_lwpolyline, handle_gen=handle_gen, owner_handle=owner_handle,
            ltype=lt, ltscale=sc, lineweight=lw,
        )
    for l_item in sb.get('lines', []):
        l_lay, l_aci, lp0, lp1 = l_item
        lt, sc, lw = get_entity_style(l_item)
        _write_line(wp, l_lay, l_aci, lp0, lp1, handle_gen=handle_gen, owner_handle=owner_handle, ltype=lt, ltscale=sc, lineweight=lw)
    for s_lay, s_aci, s_pts in sb.get('solids', []):
        _write_solid(wp, s_lay, s_aci, s_pts, handle_gen=handle_gen, owner_handle=owner_handle)
    if handle_gen is not None:
        for h_item in sb.get('hatches', []):
            _write_hatch(wp, h_item, handle_gen=handle_gen, owner_handle=owner_handle)
    for c_item in sb.get('circles', []):
        c_lay, c_aci, ccx, ccy, cr = c_item
        lt, sc, lw = get_entity_style(c_item)
        _write_circle(wp, c_lay, c_aci, ccx, ccy, cr, handle_gen=handle_gen, owner_handle=owner_handle, ltype=lt, ltscale=sc, lineweight=lw)
    for a_item in sb.get('arcs', []):
        a_lay, a_aci, acx, acy, ar, aa0, aa1 = a_item
        lt, sc, lw = get_entity_style(a_item)
        _write_arc(wp, a_lay, a_aci, acx, acy, ar, aa0, aa1, handle_gen=handle_gen, owner_handle=owner_handle, ltype=lt, ltscale=sc, lineweight=lw)
    for t_item in sb.get('texts', []):
        t_lay, t_aci, txt, t_pos, th, tang = t_item
        _write_text(
            wp, t_lay, t_aci, txt, t_pos[0], t_pos[1], th, tang,
            handle_gen=handle_gen, owner_handle=owner_handle,
            width_factor=get_text_width_factor(t_item),
        )
    for attr in sb.get('attributes', []):
        rel = attr.get('pos', (0.0, 0.0))
        _write_attribute_entity(
            wp, 'ATTDEF', attr, float(rel[0]), float(rel[1]),
            handle_gen=handle_gen, owner_handle=owner_handle,
        )


def _write_r12_dxf(
    out_dxf_path, safe_layers, lines_out, circles_out, arcs_out, polylines_out,
    solids_out, texts_out, dim_blocks, unique_sym_defs, sym_inserts,
    extents, dim_txt_h, dim_arrow_sz, hatches_out=None, ltscale=1.0, dimlfac=1.0
):
    """写入严格符合 AutoCAD R12 (AC1009) 规范的 DXF 文件（GBK 编码，兼容旧系统）。"""
    ext_min_x, ext_min_y, ext_max_x, ext_max_y = extents

    buf = []
    buf_append = buf.append

    def wp(code, val):
        buf_append(f"{code:3d}\n{val}\n")

    wp(999, f"Generated by PDF2CAD v{__version__} | {__copyright__}")
    wp(0, "SECTION")
    wp(2, "HEADER")
    wp(9, "$ACADVER")
    wp(1, "AC1009")
    wp(9, "$DWGCODEPAGE")
    wp(3, "ANSI_936")
    wp(9, "$MEASUREMENT")
    wp(70, 1)
    wp(9, "$LTSCALE")
    wp(40, f"{max(float(ltscale or 1.0), 1e-3):.4f}")
    wp(9, "$TEXTSTYLE")
    wp(7, "STANDARD")
    wp(9, "$DIMSTYLE")
    wp(2, "STANDARD")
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
    if abs(float(dimlfac or 1.0) - 1.0) > 1e-4:
        wp(9, "$DIMLFAC")
        wp(40, f"{float(dimlfac):.4f}")
    wp(0, "ENDSEC")

    wp(0, "SECTION")
    wp(2, "TABLES")

    wp(0, "TABLE")
    wp(2, "LTYPE")
    wp(70, len(STANDARD_LTYPE_DEFS))
    for lt_name, lt_desc, lt_elems, lt_len in STANDARD_LTYPE_DEFS:
        wp(0, "LTYPE")
        wp(2, lt_name)
        wp(70, 0)
        wp(3, lt_desc)
        wp(72, 65)
        wp(73, len(lt_elems))
        wp(40, f"{lt_len:.4f}")
        for el in lt_elems:
            wp(49, f"{el:.4f}")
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

    # 文字样式：默认 TrueType 中文字体（微软雅黑），字形贴合 PDF 原图；TEXT_FONT=txt.shx 可回退 SHX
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
    wp(3, DEFAULT_TEXT_FONT)
    wp(4, DEFAULT_TEXT_BIGFONT)
    wp(0, "ENDTAB")

    if any(d.get("dimlfac") is not None and abs(float(d["dimlfac"]) - float(dimlfac)) > 1e-5 for _, d in dim_blocks):
        wp(0, "TABLE")
        wp(2, "APPID")
        wp(70, 1)
        wp(0, "APPID")
        wp(2, "ACAD")
        wp(70, 0)
        wp(0, "ENDTAB")

    wp(0, "TABLE")
    wp(2, "DIMSTYLE")
    wp(70, 2)
    wp(0, "DIMSTYLE")
    wp(2, "STANDARD")
    wp(70, 0)
    wp(41, f"{dim_arrow_sz:.4f}")
    wp(42, "0.0")
    wp(44, f"{dim_arrow_sz * 0.5:.4f}")
    wp(140, f"{dim_txt_h:.4f}")
    if abs(float(dimlfac or 1.0) - 1.0) > 1e-4:
        wp(144, f"{float(dimlfac):.4f}")
    wp(147, f"{dim_txt_h * 0.25:.4f}")
    wp(73, 0)
    wp(74, 0)
    wp(77, 1)
    wp(0, "DIMSTYLE")
    wp(2, "ARCH_TICK")
    wp(70, 0)
    wp(41, f"{dim_arrow_sz:.4f}")
    wp(42, "0.0")
    wp(44, f"{dim_arrow_sz * 0.5:.4f}")
    wp(140, f"{dim_txt_h:.4f}")
    wp(142, f"{dim_arrow_sz * 0.5:.4f}")
    if abs(float(dimlfac or 1.0) - 1.0) > 1e-4:
        wp(144, f"{float(dimlfac):.4f}")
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
        _write_dim_block_contents(wp, d, use_lwpolyline=False)
        wp(0, "ENDBLK")
        wp(8, "0")

    for bname, sb in unique_sym_defs:
        wp(0, "BLOCK")
        wp(8, "0")
        wp(2, bname)
        wp(70, 2 if sb.get("attributes") else 0)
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
        _write_dimension(wp, bname, d, handle_gen=None, owner_handle=None, dxf_version="AC1009", dimlfac=dimlfac)

    for bname, sb in sym_inserts:
        ins_pt = sb['ins_pt']
        if not _is_finite_pt(ins_pt):
            continue
        wp(0, "INSERT")
        wp(8, sanitize_layer_name(sb['layer']))
        if sb.get("attributes"):
            wp(66, 1)
        wp(2, bname)
        wp(10, f"{ins_pt[0]:.4f}")
        wp(20, f"{ins_pt[1]:.4f}")
        wp(30, "0.0")
        _write_insert_attributes(wp, sb, ins_pt)

    for l_item in lines_out:
        layer, aci, p1, p2 = l_item
        lt, sc, lw = get_entity_style(l_item)
        _write_line(wp, layer, aci, p1, p2, ltype=lt, ltscale=sc, lineweight=lw)

    for c_item in circles_out:
        layer, aci, cx, cy, r = c_item
        lt, sc, lw = get_entity_style(c_item)
        _write_circle(wp, layer, aci, cx, cy, r, ltype=lt, ltscale=sc, lineweight=lw)

    for a_item in arcs_out:
        layer, aci, cx, cy, r, a0, a1 = a_item
        lt, sc, lw = get_entity_style(a_item)
        _write_arc(wp, layer, aci, cx, cy, r, a0, a1, ltype=lt, ltscale=sc, lineweight=lw)

    for p_item in polylines_out:
        layer, aci, pts, is_closed = p_item
        lt, sc, lw = get_entity_style(p_item)
        write_polyline_entity(wp, layer, aci, pts, is_closed, use_lw=False, ltype=lt, ltscale=sc, lineweight=lw)

    for layer, aci, pts in solids_out:
        _write_solid(wp, layer, aci, pts)

    for h in (hatches_out or ()):
        h_lay = h.get("layer", "0")
        h_aci = h.get("aci", 7)
        for pts, _ in _normalize_hatch_loops(h.get("loops")):
            write_polyline_entity(wp, h_lay, h_aci, pts, True, use_lw=False)

    for t_item in texts_out:
        layer, aci, txt, x_mm, y_mm, h_mm, angle = t_item
        _write_text(wp, layer, aci, txt, x_mm, y_mm, h_mm, angle, width_factor=get_text_width_factor(t_item))

    wp(0, "ENDSEC")
    wp(0, "EOF")

    with open(out_dxf_path, 'w', encoding='gbk', errors='replace') as f:
        f.write("".join(buf))


def _write_modern_dxf(
    out_dxf_path, safe_layers, lines_out, circles_out, arcs_out, polylines_out,
    solids_out, texts_out, dim_blocks, unique_sym_defs, sym_inserts,
    extents, dim_txt_h, dim_arrow_sz, dxf_version="AC1032", use_lwpolyline=True,
    hatches_out=None, ltscale=1.0, dimlfac=1.0
):
    """写入严格符合 AutoCAD 2018 (AC1032, UTF-8) 或 R2000 (AC1015, GBK) 规范的现代 DXF 文件。

    包含完整句柄、$HANDSEED、CLASSES、BLOCK_RECORD、100 子类标记、330 所有者、OBJECTS 根字典与 LWPOLYLINE。
    """
    is_r2018 = (dxf_version == "AC1032")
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
    h_dimstyle_arch_tick = next_handle()

    h_ms_blkrec = next_handle()
    h_ps_blkrec = next_handle()
    dim_blkrec_handles = {bname: next_handle() for bname, _ in dim_blocks}
    sym_blkrec_handles = {bname: next_handle() for bname, _ in unique_sym_defs}

    body_lines = []

    def wp(code, val):
        body_lines.append(f"{code:3d}\n{val}\n")
    wp.supports_truecolor = is_r2018

    # ---------------- CLASSES ----------------
    wp(0, "SECTION")
    wp(2, "CLASSES")
    wp(0, "CLASS")
    wp(1, "ACDBDICTIONARYWDFLT")
    wp(2, "AcDbDictionaryWithDefault")
    wp(3, "ObjectDBX Classes")
    wp(90, 0)
    if is_r2018:
        wp(91, 1)
    wp(280, 0)
    wp(281, 0)
    wp(0, "ENDSEC")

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
    modern_ltypes = (
        ("ByBlock", "", (), 0.0),
        ("ByLayer", "", (), 0.0),
    ) + STANDARD_LTYPE_DEFS
    wp(0, "TABLE")
    wp(2, "LTYPE")
    wp(5, h_ltype_tbl)
    wp(330, "0")
    wp(100, "AcDbSymbolTable")
    wp(70, len(modern_ltypes))
    for lt_name, lt_desc, lt_elems, lt_len in modern_ltypes:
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

    # STYLE (默认 TrueType 中文字体，字形贴合 PDF 原图；TEXT_FONT=txt.shx 可回退 SHX)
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
    wp(3, DEFAULT_TEXT_FONT)
    wp(4, DEFAULT_TEXT_BIGFONT)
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

    # DIMSTYLE (R2000+ 中 DIMSTYLE 记录句柄使用组码 105 而非 5)
    wp(0, "TABLE")
    wp(2, "DIMSTYLE")
    wp(5, h_dimstyle_tbl)
    wp(330, "0")
    wp(100, "AcDbSymbolTable")
    wp(70, 2)
    wp(100, "AcDbDimStyleTable")
    wp(71, 2)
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
    if abs(float(dimlfac or 1.0) - 1.0) > 1e-4:
        wp(144, f"{float(dimlfac):.4f}")
    wp(147, f"{dim_txt_h * 0.25:.4f}")
    wp(73, 0)
    wp(74, 0)
    wp(77, 1)
    wp(271, 0)
    wp(340, h_style_standard)
    wp(0, "DIMSTYLE")
    wp(105, h_dimstyle_arch_tick)
    wp(330, h_dimstyle_tbl)
    wp(100, "AcDbSymbolTableRecord")
    wp(100, "AcDbDimStyleTableRecord")
    wp(2, "ARCH_TICK")
    wp(70, 0)
    wp(41, f"{dim_arrow_sz:.4f}")
    wp(42, "0.0")
    wp(44, f"{dim_arrow_sz * 0.5:.4f}")
    wp(140, f"{dim_txt_h:.4f}")
    wp(142, f"{dim_arrow_sz * 0.5:.4f}")
    if abs(float(dimlfac or 1.0) - 1.0) > 1e-4:
        wp(144, f"{float(dimlfac):.4f}")
    wp(147, f"{dim_txt_h * 0.25:.4f}")
    wp(73, 0)
    wp(74, 0)
    wp(77, 1)
    wp(271, 0)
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
        _write_dim_block_contents(wp, d, handle_gen=next_handle, owner_handle=rec_h, use_lwpolyline=use_lwpolyline)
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
        wp(70, 2 if sb.get("attributes") else 0)
        wp(10, "0.0")
        wp(20, "0.0")
        wp(30, "0.0")
        wp(3, bname)
        wp(1, "")
        _write_sym_block_contents(wp, sb, use_lwpolyline=use_lwpolyline, handle_gen=next_handle, owner_handle=rec_h)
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
        _write_dimension(wp, bname, d, handle_gen=next_handle, owner_handle=h_ms_blkrec, dxf_version=dxf_version, dimlfac=dimlfac)

    for bname, sb in sym_inserts:
        ins_pt = sb['ins_pt']
        if not _is_finite_pt(ins_pt):
            continue
        ins_handle = next_handle()
        wp(0, "INSERT")
        wp(5, ins_handle)
        wp(330, h_ms_blkrec)
        wp(100, "AcDbEntity")
        wp(8, sanitize_layer_name(sb['layer']))
        wp(100, "AcDbBlockReference")
        if sb.get("attributes"):
            wp(66, 1)
        wp(2, bname)
        wp(10, f"{ins_pt[0]:.4f}")
        wp(20, f"{ins_pt[1]:.4f}")
        wp(30, "0.0")
        _write_insert_attributes(
            wp, sb, ins_pt, handle_gen=next_handle,
            owner_handle=h_ms_blkrec, insert_handle=ins_handle,
        )

    for l_item in lines_out:
        layer, aci, p1, p2 = l_item
        lt, sc, lw = get_entity_style(l_item)
        _write_line(
            wp, layer, aci, p1, p2, handle_gen=next_handle, owner_handle=h_ms_blkrec,
            ltype=lt, ltscale=sc, lineweight=lw,
        )

    for c_item in circles_out:
        layer, aci, cx, cy, r = c_item
        lt, sc, lw = get_entity_style(c_item)
        _write_circle(
            wp, layer, aci, cx, cy, r, handle_gen=next_handle, owner_handle=h_ms_blkrec,
            ltype=lt, ltscale=sc, lineweight=lw,
        )

    for a_item in arcs_out:
        layer, aci, cx, cy, r, a0, a1 = a_item
        lt, sc, lw = get_entity_style(a_item)
        _write_arc(
            wp, layer, aci, cx, cy, r, a0, a1, handle_gen=next_handle, owner_handle=h_ms_blkrec,
            ltype=lt, ltscale=sc, lineweight=lw,
        )

    for p_item in polylines_out:
        layer, aci, pts, is_closed = p_item
        lt, sc, lw = get_entity_style(p_item)
        write_polyline_entity(
            wp, layer, aci, pts, is_closed,
            use_lw=use_lwpolyline, handle_gen=next_handle, owner_handle=h_ms_blkrec,
            ltype=lt, ltscale=sc, lineweight=lw,
        )

    for layer, aci, pts in solids_out:
        _write_solid(wp, layer, aci, pts, handle_gen=next_handle, owner_handle=h_ms_blkrec)

    for h in (hatches_out or ()):
        _write_hatch(wp, h, handle_gen=next_handle, owner_handle=h_ms_blkrec)

    for t_item in texts_out:
        layer, aci, txt, x_mm, y_mm, h_mm, angle = t_item
        _write_text(
            wp, layer, aci, txt, x_mm, y_mm, h_mm, angle,
            handle_gen=next_handle, owner_handle=h_ms_blkrec,
            width_factor=get_text_width_factor(t_item),
        )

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

    file_encoding = "utf-8" if is_r2018 else "gbk"
    file_errors = "strict" if is_r2018 else "replace"
    with open(out_dxf_path, 'w', encoding=file_encoding, errors=file_errors) as f:
        def wh(code, val):
            f.write(f"{code:3d}\n{val}\n")

        wh(999, f"Generated by PDF2CAD v{__version__} | {__copyright__}")
        wh(0, "SECTION")
        wh(2, "HEADER")
        wh(9, "$ACADVER")
        wh(1, dxf_version)
        if is_r2018:
            wh(9, "$ACADMAINTVER")
            wh(90, 4)
        wh(9, "$DWGCODEPAGE")
        wh(3, "ANSI_936")
        wh(9, "$HANDSEED")
        wh(5, handseed_hex)
        wh(9, "$INSUNITS")
        wh(70, 4)
        wh(9, "$MEASUREMENT")
        wh(70, 1)
        wh(9, "$LTSCALE")
        wh(40, f"{max(float(ltscale or 1.0), 1e-3):.4f}")
        wh(9, "$TEXTSTYLE")
        wh(7, "STANDARD")
        wh(9, "$DIMSTYLE")
        wh(2, "STANDARD")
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
        if abs(float(dimlfac or 1.0) - 1.0) > 1e-4:
            wh(9, "$DIMLFAC")
            wh(40, f"{float(dimlfac):.4f}")
        wh(0, "ENDSEC")
        f.writelines(body_lines)


def _write_r2000_dxf(
    out_dxf_path, safe_layers, lines_out, circles_out, arcs_out, polylines_out,
    solids_out, texts_out, dim_blocks, unique_sym_defs, sym_inserts,
    extents, dim_txt_h, dim_arrow_sz
):
    """兼容旧内部调用：写入 AutoCAD R2000 (AC1015) DXF 文件。"""
    _write_modern_dxf(
        out_dxf_path, safe_layers, lines_out, circles_out, arcs_out, polylines_out,
        solids_out, texts_out, dim_blocks, unique_sym_defs, sym_inserts,
        extents, dim_txt_h, dim_arrow_sz, dxf_version="AC1015", use_lwpolyline=True
    )


def write_standard_dxf(
    out_dxf_path, all_layers, lines_out, circles_out, arcs_out, polylines_out,
    solids_out, texts_out, dimensions_out=None, sym_blocks_out=None,
    use_lwpolyline=None, dxf_version=None, hatches_out=None, ltscale=None, dimlfac=None
):
    """写出标准 DXF 文件。默认输出 AutoCAD 2018 (AC1032, UTF-8)；兼容旧版 use_lwpolyline 参数。"""
    dimensions_out = dimensions_out or []
    sym_blocks_out = sym_blocks_out or []
    hatches_out = hatches_out or []

    resolved_ver, resolved_lw = resolve_dxf_version(
        dxf_version=dxf_version, use_lwpolyline=use_lwpolyline
    )

    dim_txt_h = float(np.median([d['text_height'] for d in dimensions_out])) if dimensions_out else 3.5
    dim_arrow_sz = float(np.median([d['arrow_len'] for d in dimensions_out])) if dimensions_out else 2.5

    safe_layers = _collect_all_sanitized_layers(
        all_layers, lines_out, circles_out, arcs_out, polylines_out,
        solids_out, texts_out, dimensions_out, sym_blocks_out, hatches_out=hatches_out
    )
    dim_blocks = _prepare_dimension_blocks(dimensions_out)
    unique_sym_defs, sym_inserts = _prepare_sym_blocks(sym_blocks_out)
    extents = _compute_extents(lines_out, circles_out, arcs_out, polylines_out, texts_out, hatches_out=hatches_out)
    eff_ltscale = float(ltscale) if (ltscale is not None and math.isfinite(float(ltscale)) and float(ltscale) > 0) else 1.0
    eff_dimlfac = float(dimlfac) if (dimlfac is not None and math.isfinite(float(dimlfac)) and float(dimlfac) > 0) else 1.0

    if resolved_ver == "AC1009":
        _write_r12_dxf(
            out_dxf_path, safe_layers, lines_out, circles_out, arcs_out, polylines_out,
            solids_out, texts_out, dim_blocks, unique_sym_defs, sym_inserts,
            extents, dim_txt_h, dim_arrow_sz, hatches_out=hatches_out, ltscale=eff_ltscale, dimlfac=eff_dimlfac
        )
    else:
        _write_modern_dxf(
            out_dxf_path, safe_layers, lines_out, circles_out, arcs_out, polylines_out,
            solids_out, texts_out, dim_blocks, unique_sym_defs, sym_inserts,
            extents, dim_txt_h, dim_arrow_sz,
            dxf_version=resolved_ver, use_lwpolyline=resolved_lw,
            hatches_out=hatches_out, ltscale=eff_ltscale, dimlfac=eff_dimlfac
        )
    return resolved_ver
