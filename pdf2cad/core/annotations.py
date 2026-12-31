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
"""全类型 CAD 标注组装器：线性/对齐/直径标注、角度标注与独立 SHX 文本簇（参考脚本 §5）。"""
from bisect import bisect_left, bisect_right
import math
import re

import numpy as np

from .config import resolve_shx_fidelity
from .preflight import detect_metric_scale_labels, select_dominant_scale_label
from .encoding import (
    classify_standard_layer,
    is_annotation_layer,
    is_pure_dim_or_text_layer,
    is_shx_text_candidate_layer,
    is_title_or_frame_layer,
    parse_dimension_numeric_value,
)
from .geometry import (
    SpatialGrid2D,
    fit_circle_or_arc,
    is_degenerate_collinear_loop,
    simplify_collinear_pts,
)


# ==============================================================================
# 5. 全类型 CAD 标注（线性/对齐/直径标注、角度标注、独立 SHX 文本）组装器
# ==============================================================================

_RE_TOL_NUM = re.compile(r'^[+\-]\d+(?:\.\d+)?$')
_RE_ANGULAR_LABEL = re.compile(r'^\(?\s*(\d+(?:[.,]\d+)?)\s*(?:°|%%d)(?=$|\s|[±+\-−)])', re.I)
_RE_ANGULAR_TOL = re.compile(r'^\s*[±+\-−]?\s*(?:0|\d+(?:[.,]\d+)?)\s*(?:°|%%d)?\s*$', re.I)


def _angular_label_value(text):
    """Explicit source degree label only, not a neighboring linear number."""
    m = _RE_ANGULAR_LABEL.match(str(text or '').strip())
    if m:
        v = float(m.group(1).replace(',', '.'))
        if 0 < v <= 360:
            return v
    return None


def _choose_angular_text(text_items, center, radius, start_angle, end_angle,
                         chord_midpoint, arrow_len, stream_start, stream_end,
                         layer, used_text_indices=()):
    """Rank explicit degree labels by true arc geometry; never invent a value."""
    cx, cy = center
    sweep = (end_angle - start_angle) % 360.0
    if sweep <= 1e-6:
        return None
    amid = math.radians(start_angle + 0.5 * sweep)
    arc_mid = (cx + radius * math.cos(amid), cy + radius * math.sin(amid))
    candidates = []
    for i, t in text_items:
        if i in used_text_indices or (t['layer'] != layer and not
                                     ('DIM' in t['layer'] and 'DIM' in layer)):
            continue
        val = _angular_label_value(t.get('text'))
        if val is None:
            continue
        angular_error = min(abs(val - sweep), abs(val - (360.0 - sweep)))
        # Genuine angular dimensions can round the source geometry, but an
        # arbitrary 30 degree annotation must not bind a 90 degree arc.
        if angular_error > max(3.0, 0.05 * val):
            continue
        pt = (t['cx'], t['cy'])
        stream = t['stream_pos']
        ds = max(stream_start - stream, stream - stream_end, 0)
        if ds > 30:
            continue
        distance = min(math.hypot(pt[0] - q[0], pt[1] - q[1]) for q in (arc_mid, chord_midpoint))
        if distance > max(radius * 0.65, arrow_len * 6.0):
            continue
        candidates.append((distance / max(arrow_len, 1e-6), angular_error, ds, i, t))
    if not candidates:
        return None
    _, _, _, i, t = min(candidates, key=lambda c: c[:4])
    return i, t


def _release_rejected_annotation_sources(kept, rejected, used_strokes, used_solids, used_texts):
    """Release only ownership not shared with another surviving annotation."""
    for key, used in (('_pending_strokes', used_strokes), ('_pending_solids', used_solids),
                      ('_pending_texts', used_texts)):
        keep_ids = {i for d in kept for i in d.get(key, ())}
        release_ids = {i for d in rejected for i in d.get(key, ())}
        used.difference_update(release_ids - keep_ids)



def is_stroke_arrow_outline(s_pts, arrow):
    if len(s_pts) > 6:
        return False
    tip = arrow['tip']
    ux, uy = arrow['dir']
    nx, ny = -uy, ux
    alen = arrow['length']
    for p in s_pts:
        dx, dy = p[0] - tip[0], p[1] - tip[1]
        proj = -(dx * ux + dy * uy)
        perp = abs(dx * nx + dy * ny)
        if not (-0.25 * alen <= proj <= 1.25 * alen and perp <= 0.65 * alen):
            return False
    return True


def _estimate_typical_arrow_len(dim_pairs, angular_pairs, arrows, pdf_texts_pt, all_strokes_pt):
    """估算图纸典型箭头尺度锚点（单位 pt）。

    优先级：
    1) 已成对验证的线性/角度尺寸箭头长度中位数（最可靠）；
    2) 标注/文字层上合理尺寸（>= 2.5pt）的独立箭头长度中位数；
    3) 无尺寸箭头图纸（如设计说明/图例表）的动态虚拟尺度锚点：
       优先取内嵌文本字高中位数 * 0.65，其次取 SHX 候选层短笔画 75% 分位 * 0.75，
       夹紧至 [4.5, 12.0]pt，彻底防止图例/图标内的 1.3pt 填充小三角拉低尺度导致整段文字碎裂。
    """
    paired_lens = (
        [a['length'] for a1, a2 in dim_pairs for a in (a1, a2)]
        + [a['length'] for a1, a2, _ in angular_pairs for a in (a1, a2)]
    )
    font_hs_all = [t['font_h'] for t in (pdf_texts_pt or ()) if t.get('font_h', 0.0) >= 2.0]
    font_anchor = None
    if font_hs_all:
        font_anchor = max(4.5, min(12.0, float(np.median(font_hs_all)) * 0.65))

    def _guarded(median_len):
        # 建筑斜线尺寸的成对「箭头」实为细长三角斜线，长度中位数可
        # 异常小（甘肃样本 1.62pt，而字高 8.7pt）；锚点过小会使
        # max_char_size 把 SHX 字形笔画整批过滤（轴号全漏检）。
        # 与字高交叉校验：锚点远小于字高时改用字高锚点。
        if font_anchor is not None and median_len < max(2.5, 0.35 * float(np.median(font_hs_all))):
            return font_anchor
        return float(median_len)

    if paired_lens:
        return _guarded(float(np.median(paired_lens)))

    dim_layer_lens = [
        a['length'] for a in arrows
        if a['length'] >= 2.5 and is_pure_dim_or_text_layer(a['layer'])
    ]
    if dim_layer_lens:
        return _guarded(float(np.median(dim_layer_lens)))

    # 动态虚拟尺度锚点：无可靠尺寸箭头时，以内嵌文本字高或 SHX 候选笔画尺寸推断
    font_hs = [t['font_h'] for t in (pdf_texts_pt or ()) if t.get('font_h', 0.0) >= 2.0]
    if font_hs:
        return max(4.5, min(12.0, float(np.median(font_hs)) * 0.65))

    stroke_spans = []
    for s_info in (all_strokes_pt or ()):
        if s_info['has_bezier'] or not is_shx_text_candidate_layer(s_info['layer']):
            continue
        pts = s_info['pts']
        if not pts:
            continue
        xs = [p[0] for p in pts]
        ys = [p[1] for p in pts]
        span = max(max(xs) - min(xs), max(ys) - min(ys))
        if 1.5 <= span <= 25.0:
            stroke_spans.append(span)
    if len(stroke_spans) >= 6:
        return max(4.5, min(12.0, float(np.percentile(stroke_spans, 75)) * 0.75))

    plausible_arrows = [a['length'] for a in arrows if a['length'] >= 3.0]
    if plausible_arrows:
        return float(np.median(plausible_arrows))
    return 8.0


def _cluster_shx_strokes_fast(rem_strokes, typical_arrow_len, h_barriers=None, v_barriers=None):
    """基于 SpatialGrid2D + 并查集的两阶段（字形级 -> 水平优先/孤立竖直文本行级）O(N) SHX 笔画聚类器。

    特性：
    - Pass 1：紧邻字形级聚类（单字内部笔画聚合）；
    - Pass 2A：水平同行聚类，受表格竖线 v_barriers 阻断（防跨单元格粘连）；
    - Pass 2B：竖直 90° 同列聚类仅作用于无水平邻接的孤立字形，并受表格横线 h_barriers 阻断，
      彻底杜绝多行水平中文段落被竖向粘连成整块 2D 区域而丢失。
    """
    n = len(rem_strokes)
    if n == 0:
        return []

    # ---- Pass 1: 字形级紧邻聚类（同一字符内部的笔画聚合成字形盒）----
    parent = list(range(n))

    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    def union(a, b):
        ra, rb = find(a), find(b)
        if ra != rb:
            parent[rb] = ra

    glyph_gap = max(min(typical_arrow_len * 0.25, 1.8), 0.75)
    # The exact rule allows ONE glyph_gap separation, so only the query
    # needs padding. Previously expanding both stored boxes and queries
    # resulted in a very dense candidate graph on real PCB schematics.
    grid1 = SpatialGrid2D(cell_size=max(glyph_gap * 2.0, 2.0))
    representatives = {}
    representative_ids = []
    for i, it in enumerate(rem_strokes):
        key = (it[5]['layer'], it[1], it[2], it[3], it[4])
        previous = representatives.get(key)
        if previous is not None:
            # Identical boxes necessarily pass the original gap and height
            # tests. Retain every original stroke in the union-find output,
            # but avoid repeating identical neighbourhood searches.
            union(previous, i)
        else:
            representatives[key] = i
            representative_ids.append(i)
            grid1.insert_bbox(it[1], it[2], it[3], it[4], i)

    for i in representative_ids:
        it1 = rem_strokes[i]
        lay1 = it1[5]['layer']
        x0, y0, x1, y1 = it1[1], it1[2], it1[3], it1[4]
        eps = 1e-12 * (1.0 + abs(x0) + abs(y0) + abs(x1) + abs(y1))
        for j in grid1.query_bbox(x0 - glyph_gap - eps, y0 - glyph_gap - eps,
                                  x1 + glyph_gap + eps, y1 + glyph_gap + eps):
            if j <= i:
                continue
            it2 = rem_strokes[j]
            if it2[5]['layer'] != lay1:
                continue
            if it2[1] > x1 + glyph_gap + eps or it2[2] > y1 + glyph_gap + eps or it2[3] < x0 - glyph_gap - eps or it2[4] < y0 - glyph_gap - eps:
                continue
            dx_gap = max(0.0, max(x0, it2[1]) - min(x1, it2[3]))
            dy_gap = max(0.0, max(y0, it2[2]) - min(y1, it2[4]))
            if dx_gap <= glyph_gap and dy_gap <= glyph_gap:
                h_a, h_b = max(y1 - y0, 1e-3), max(it2[4] - it2[2], 1e-3)
                h_hi, h_lo = (h_a, h_b) if h_a >= h_b else (h_b, h_a)
                if h_hi > typical_arrow_len * 1.8 and h_lo > typical_arrow_len * 0.55 and h_hi > 2.2 * h_lo:
                    continue
                union(i, j)

    glyph_map = {}
    for i, it in enumerate(rem_strokes):
        r = find(i)
        if r not in glyph_map:
            glyph_map[r] = [it[1], it[2], it[3], it[4], [it]]
        else:
            g = glyph_map[r]
            if it[1] < g[0]:
                g[0] = it[1]
            if it[2] < g[1]:
                g[1] = it[2]
            if it[3] > g[2]:
                g[2] = it[3]
            if it[4] > g[3]:
                g[3] = it[4]
            g[4].append(it)

    glyphs = list(glyph_map.values())
    m = len(glyphs)
    if m <= 1:
        return glyphs

    # 构建表格竖线/横线阻断空间索引（防止跨单元格粘连）
    v_grid = None
    if v_barriers:
        v_grid = SpatialGrid2D(cell_size=max(typical_arrow_len * 4.0, 20.0))
        for b_idx, (bx, by0, by1) in enumerate(v_barriers):
            v_grid.insert_bbox(bx - 0.5, by0, bx + 0.5, by1, b_idx)

    h_grid = None
    if h_barriers:
        h_grid = SpatialGrid2D(cell_size=max(typical_arrow_len * 4.0, 20.0))
        for b_idx, (by, bx0, bx1) in enumerate(h_barriers):
            h_grid.insert_bbox(bx0, by - 0.5, bx1, by + 0.5, b_idx)

    def _blocked_by_v(cx_a, cx_b, y_lo, y_hi):
        if v_grid is None:
            return False
        x_lo, x_hi = (cx_a, cx_b) if cx_a <= cx_b else (cx_b, cx_a)
        y_mid = 0.5 * (y_lo + y_hi)
        for b_idx in v_grid.query_bbox(x_lo, y_lo, x_hi, y_hi):
            bx, by0, by1 = v_barriers[b_idx]
            if x_lo < bx < x_hi and by0 <= y_mid <= by1:
                return True
        return False

    def _blocked_by_h(cy_a, cy_b, x_lo, x_hi):
        if h_grid is None:
            return False
        y_lo, y_hi = (cy_a, cy_b) if cy_a <= cy_b else (cy_b, cy_a)
        x_mid = 0.5 * (x_lo + x_hi)
        for b_idx in h_grid.query_bbox(x_lo, y_lo, x_hi, y_hi):
            by, bx0, bx1 = h_barriers[b_idx]
            if y_lo < by < y_hi and bx0 <= x_mid <= bx1:
                return True
        return False

    # ---- Pass 2A: 水平文本行优先聚类 ----
    g_parent = list(range(m))

    def g_find(x):
        while g_parent[x] != x:
            g_parent[x] = g_parent[g_parent[x]]
            x = g_parent[x]
        return x

    def g_union(a, b):
        ra, rb = g_find(a), g_find(b)
        if ra != rb:
            g_parent[rb] = ra

    search_pad = max(typical_arrow_len * 1.6, 4.0)
    grid2 = SpatialGrid2D(cell_size=max(typical_arrow_len, 4.0))
    for i, g in enumerate(glyphs):
        grid2.insert_bbox(g[0], g[1], g[2], g[3], i)

    has_horiz = [False] * m
    vert_candidates = []

    for i, g1 in enumerate(glyphs):
        lay1 = g1[4][0][5]['layer']
        x0, y0, x1, y1 = g1[0], g1[1], g1[2], g1[3]
        w1, h1 = max(x1 - x0, 1e-3), max(y1 - y0, 1e-3)
        eps = 1e-12 * (1.0 + abs(x0) + abs(y0) + abs(x1) + abs(y1))
        for j in grid2.query_bbox(x0 - search_pad - eps, y0 - search_pad - eps, x1 + search_pad + eps, y1 + search_pad + eps):
            if j <= i:
                continue
            g2 = glyphs[j]
            if g2[4][0][5]['layer'] != lay1:
                continue
            gx0, gy0, gx1, gy1 = g2[0], g2[1], g2[2], g2[3]
            w2, h2 = max(gx1 - gx0, 1e-3), max(gy1 - gy0, 1e-3)
            dx_gap = max(0.0, max(x0, gx0) - min(x1, gx1))
            dy_gap = max(0.0, max(y0, gy0) - min(y1, gy1))
            ov_x = min(x1, gx1) - max(x0, gx0)
            ov_y = min(y1, gy1) - max(y0, gy0)

            # 水平同行合并：Y 方向重叠或微偏移，X 方向间距 <= 1.35 * max(字高, alen)
            ref_h = max(h1, h2, typical_arrow_len * 0.5)
            horiz_ok = (
                dx_gap <= min(typical_arrow_len * 1.5, ref_h * 1.35)
                and (
                    ov_y >= min(h1, h2) * 0.25
                    or (dy_gap <= typical_arrow_len * 0.35 and abs(0.5 * (y0 + y1) - 0.5 * (gy0 + gy1)) <= ref_h * 0.55)
                )
                and max(h1, h2) <= typical_arrow_len * 4.2
                and not (max(h1, h2) > typical_arrow_len * 1.8 and min(h1, h2) < 0.45 * max(h1, h2))
            )
            if horiz_ok:
                if not _blocked_by_v(0.5 * (x0 + x1), 0.5 * (gx0 + gx1), min(y0, gy0), max(y1, gy1)):
                    g_union(i, j)
                    has_horiz[i] = True
                    has_horiz[j] = True
                continue

            # 竖直同列候选（90° 旋转标注）：延迟到 Pass 2B，仅合并无水平邻接的孤立字形
            ref_w = max(w1, w2, typical_arrow_len * 0.5)
            vert_ok = (
                dy_gap <= min(typical_arrow_len * 1.5, ref_w * 1.35)
                and ov_x >= min(w1, w2) * 0.35
                and max(w1, w2) <= typical_arrow_len * 3.5
                and (w1 <= h1 * 1.6 and w2 <= h2 * 1.6)
            )
            if vert_ok:
                vert_candidates.append((i, j))

    # ---- Pass 2B: 竖直 90° 文本行聚类（排除已归属水平行的字形，防多行段落粘连）----
    for i, j in vert_candidates:
        if has_horiz[i] or has_horiz[j]:
            continue
        g1, g2 = glyphs[i], glyphs[j]
        if not _blocked_by_h(0.5 * (g1[1] + g1[3]), 0.5 * (g2[1] + g2[3]), min(g1[0], g2[0]), max(g1[2], g2[2])):
            g_union(i, j)

    line_map = {}
    for i, g in enumerate(glyphs):
        r = g_find(i)
        if r not in line_map:
            line_map[r] = [g[0], g[1], g[2], g[3], list(g[4])]
        else:
            c = line_map[r]
            if g[0] < c[0]:
                c[0] = g[0]
            if g[1] < c[1]:
                c[1] = g[1]
            if g[2] > c[2]:
                c[2] = g[2]
            if g[3] > c[3]:
                c[3] = g[3]
            c[4].extend(g[4])
    return list(line_map.values())


def _is_plausible_shx_cluster(cx0, cy0, cx1, cy1, items, typical_arrow_len, near_shelf):
    """快速几何预筛选：放行图形区与图签区的真实 SHX 文本簇，拦截大型几何图形、退化细线与密集填充图标。"""
    n_items = len(items)
    if n_items == 0:
        return False
    cw = max(cx1 - cx0, 1e-3)
    ch = max(cy1 - cy0, 1e-3)
    short_dim = min(cw, ch)
    long_dim = max(cw, ch)

    # 1. 排除退化细扁几何（如 0.4pt 粗线、0.7pt 双点划线）与过小噪点
    if short_dim < max(typical_arrow_len * 0.25, 1.4):
        return False
    if long_dim < typical_arrow_len * 0.55:
        return False
    # 排除超大非单行几何区域（宽和高同时极大通常是零件轮廓或表格框）
    if short_dim > typical_arrow_len * 4.5:
        return False
    # 排除极端长宽比（> 80:1 通常为长虚线/双点划线/表格边线碎片而非文字）
    if long_dim / short_dim > 80.0:
        return False

    # 2. 笔画数上下限（防止单笔画粗糙度勾号/引线折角，或 >1200 条笔画的密集几何填充）。
    # 2 笔画字形（如轴号 1/7 的多点折线笔画）尺寸合理时放行，
    # 甘肃轴号实测 2 笔画簇被此门控整批漏检。
    if n_items < 2 or n_items > 1200:
        return False
    if n_items == 2 and all(len(it[5]['pts']) == 2 for it in items):
        return False

    # 3. 拦截纯 2 点直线段极端密集堆叠的几何/阀门填充图块（正常 SHX 文字单字平均仅 3~8 笔画）
    if n_items >= 15 and all(len(it[5]['pts']) == 2 for it in items):
        est_chars = max(long_dim / short_dim, 1.0)
        if (n_items / est_chars) > 14.0:
            return False

    # 4. 若全部是闭合矩形/多边形且无开口笔画，大概率是几何图元或符号框
    if n_items <= 3 and all(it[5]['closed'] and len(it[5]['pts']) <= 5 for it in items):
        return False

    return True



def _estimate_cad_text_width(text, height_pt, width_factor=0.78):
    """估算字符串在 AutoCAD (txt.shx + gbcbig.shx) 下按给定字高与宽比渲染的近似宽度（单位 pt）。"""
    if not text or height_pt <= 0:
        return 0.0
    total = 0.0
    narrow_ascii = ".,:;'`!|iIl1()[]{} "
    for ch in text:
        code = ord(ch)
        if ch == " ":
            total += 0.45
        elif code > 127 and ch not in "°±ØΦ∅×÷":
            total += 1.0
        elif ch in narrow_ascii:
            total += 0.42
        else:
            total += 0.66
    return total * height_pt * width_factor


def _is_non_dimension_prose_text(txt):
    """判断文本是否为明显非尺寸的纯中文/纯字母人名或说明词（无任何数字且无法解析为尺寸值）。"""
    if not txt:
        return False
    s = str(txt).strip()
    if not s:
        return False
    if parse_dimension_numeric_value(s) is not None:
        return False
    if any(ch.isdigit() for ch in s):
        return False
    return True


_RE_ZERO_COPY_LAYER = re.compile(r'^0(?:_CAD)?_COPY\d*$')
_EXPLICIT_DIM_LAYER_KEYWORDS = ("DIM", "尺寸", "标注")


def _is_zero_copy_layer(layer_name):
    """'0' 层的复制层（如甘肃基础详图的 '0_cad_copy'，整层均为斜线三角）。"""
    return bool(_RE_ZERO_COPY_LAYER.match(str(layer_name).upper()))


def _has_explicit_dim_keyword(layer_name):
    lu = str(layer_name).upper()
    return any(k in lu for k in _EXPLICIT_DIM_LAYER_KEYWORDS)


def _is_tick_candidate_layer(layer_name):
    """建筑斜线尺寸候选图层：标注/文字/默认 '0' 层，以及天正等软件把尺寸链放在
    AXIS/轴线层的情况（易门医院图实测：斜线三角、尺寸线、界线、SHX 数字均在
    AXIS 层 aci=3/7）。图框/标题层始终排除；剖面/墙体等几何层仍排除防假阳性。

    例外（甘肃基础平面 p29 实测）：详图斜线整层落在 '0_cad_copy'，尺寸线与
    数字在 'BASE_SING_XT_DIM'/'剖面图尺寸标注' 层——后者因含'剖面'被几何层
    判定覆盖，但图层名已明示尺寸标注，应按标注层处理。
    """
    if is_title_or_frame_layer(layer_name):
        return False
    if _is_zero_copy_layer(layer_name) or _has_explicit_dim_keyword(layer_name):
        return True
    if is_annotation_layer(layer_name):
        return True
    lu = str(layer_name).upper()
    return "AXIS" in lu or "轴线" in lu


def _layers_compatible_for_tick(lay_a, lay_b):
    """斜线与尺寸线图层兼容：同层、任一为 '0'（含其复制层），或同为标注类图层。

    天正/报建图常把斜线放 DIM_SYMB、尺寸线放 PUB_DIM/尺寸线图层，
    跨标注层拒绝会使整页 DIMENSION 重建为 0（郑州厂房实测）。
    """
    if lay_a == lay_b or lay_a == '0' or lay_b == '0':
        return True
    if _is_zero_copy_layer(lay_a) or _is_zero_copy_layer(lay_b):
        return True
    if _has_explicit_dim_keyword(lay_a) and _has_explicit_dim_keyword(lay_b):
        return True
    return is_annotation_layer(lay_a) and is_annotation_layer(lay_b)


def _stroke_crosses_chain_boundary(item, t1, ux, uy, dist_pt,
                                   shared_left, shared_right, tol=0.35):
    """笔画投影区间是否越过链式尺寸的共享端点边界。

    item 为 (s_idx, x0, y0, x1, y1, s_info)。仅共享端点一侧设界：
    本段数字即使标签宽于段距、字形部分越界，其投影区间仍与段区间
    相交而保留；相邻段数字区间完全落在界外（p29 实测最近者距界
    0.57pt）被排除。tol 容忍标签整体微偏移。
    """
    if not (shared_left or shared_right):
        return False
    projs = [
        (x - t1[0]) * ux + (y - t1[1]) * uy
        for x in (item[1], item[3]) for y in (item[2], item[4])
    ]
    if shared_left and max(projs) < -tol:
        return True
    if shared_right and min(projs) > dist_pt + tol:
        return True
    return False


def _split_long_digit_chain_items(items, is_vert, raw_h_pt):
    """独立纯数字长串按异常大字距拆组（链式尺寸未重建为 DIMENSION 时）。

    items 为 (s_idx, x0, y0, x1, y1, s_info) 列表。仅当段间间隙同时
    > 0.45*字高且 > 2.4*字内间隙中位数时拆分（p29 实测字内 1.38pt、
    段间 >=4.74pt、字高 6.84pt）；字距均匀的正常长数字、整体字距
    放宽的数字均不拆。返回分组列表，无拆分点时返回 None。
    """
    if len(items) < 4 or raw_h_pt <= 0:
        return None
    ordered = sorted(items, key=lambda it: it[2] if is_vert else it[1])
    gaps = []  # (gap, split_index) split_index 为后一组起始下标
    run_end = ordered[0][4] if is_vert else ordered[0][3]
    for k in range(1, len(ordered)):
        start = ordered[k][2] if is_vert else ordered[k][1]
        end = ordered[k][4] if is_vert else ordered[k][3]
        gaps.append((start - run_end, k))
        run_end = max(run_end, end)
    positive = sorted(g for g, _ in gaps if g > 0.05)
    if len(positive) < 3:
        return None
    median_gap = positive[len(positive) // 2]
    threshold = max(0.45 * raw_h_pt, 2.4 * median_gap)
    split_at = [k for g, k in gaps if g > threshold]
    if not split_at:
        return None
    groups = []
    prev = 0
    for k in split_at + [len(ordered)]:
        groups.append(ordered[prev:k])
        prev = k
    if len(groups) < 2 or any(len(g) < 2 for g in groups):
        return None
    return groups


def _thin_triangle_tick_axis(pts):
    """闭合细长三角形斜线（建筑尺寸端点短划的线宽轮廓）→ 轴线段 (apex, base_mid)。

    国内建筑图（僧寮/配殿/易门实测）斜线不是 2 点直线，而是 3 点闭合细长
    等腰三角形：底边约 0.55~1.3pt、腰长 2.0~5.0pt、轴线与水平约 37°。
    返回 (apex, base_mid, axis_len) 或 None（非细长/轴线近水平或近竖直时）。
    """
    if len(pts) != 3:
        return None
    ds = [
        math.hypot(pts[(k + 1) % 3][0] - pts[k][0], pts[(k + 1) % 3][1] - pts[k][1])
        for k in range(3)
    ]
    base = min(ds)
    side = max(ds)
    if side < 1.6 or side > 18.0 or base > 0.42 * side:
        return None
    bi = ds.index(base)
    apex = pts[(bi + 2) % 3]
    b1, b2 = pts[bi], pts[(bi + 1) % 3]
    base_mid = (0.5 * (b1[0] + b2[0]), 0.5 * (b1[1] + b2[1]))
    dx, dy = base_mid[0] - apex[0], base_mid[1] - apex[1]
    axis_len = math.hypot(dx, dy)
    if axis_len < 1.6 or axis_len > 18.0:
        return None
    # 斜线轴线必须明显倾斜（约 17°~73°），排除水平/竖直箭头轮廓与字形三角
    if abs(dx) < 0.28 * axis_len or abs(dy) < 0.28 * axis_len:
        return None
    return apex, base_mid, axis_len


def _parallelogram_tick_axis(pts):
    """4 点平行四边形斜线轮廓（天正报建图实测：长边约 5pt、短边约 1.4pt、
    轴线 45°）→ 轴线段 (短边中点, 短边中点, 长边长) 或 None。"""
    if len(pts) != 4:
        return None
    edges = []
    for k in range(4):
        a, b = pts[k], pts[(k + 1) % 4]
        edges.append((math.hypot(b[0] - a[0], b[1] - a[1]), a, b))
    lens = [e[0] for e in edges]
    long_len, short_len = max(lens), min(lens)
    if long_len < 1.6 or long_len > 18.0 or short_len > 0.45 * long_len:
        return None
    # 对边应近等长（平行四边形），排除一般四边形/梯形填充
    if abs(lens[0] - lens[2]) > 0.2 * long_len or abs(lens[1] - lens[3]) > 0.2 * long_len:
        return None
    short_idx = [k for k in range(4) if lens[k] <= 0.45 * long_len]
    if len(short_idx) != 2:
        return None
    mids = []
    for k in short_idx:
        _l, a, b = edges[k]
        mids.append((0.5 * (a[0] + b[0]), 0.5 * (a[1] + b[1])))
    dx, dy = mids[1][0] - mids[0][0], mids[1][1] - mids[0][1]
    axis_len = math.hypot(dx, dy)
    if axis_len < 1.6 or axis_len > 18.0:
        return None
    if abs(dx) < 0.28 * axis_len or abs(dy) < 0.28 * axis_len:
        return None
    return mids[0], mids[1], axis_len


def _detect_architectural_tick_pairs(two_pt_lines, used_stroke_indices):
    """识别建筑/给排水工程图常用的 45° 斜线（短划）尺寸端点对，并绑定其连接的尺寸线。

    防假阳性约束：
    1) 仅在标注/文字/默认 '0'/AXIS 层检测（见 _is_tick_candidate_layer），
       严格排除几何轮廓/剖面线/中心线/图框/标题栏层；
    2) 两端斜线长度相近（1.6..18pt，差 <= 25%）、同色同层且方向平行（|dot| >= 0.94）；
    3) 斜线与两端中点连线（尺寸线方向）夹角必须在约 30°~60°（|dot| in [0.48, 0.88]）；
    4) 必须存在至少一条同色、与中点连线共线且覆盖 >= 65% 跨距的连接尺寸线。
    斜线本体可以是 2 点直线，也可以是闭合细长三角形轮廓（轴线段已由
    assemble_all_annotations 提取，原始三角轮廓保存在 tick['outline'] 中，
    写回 DIMENSION 匿名块时以 SOLID 保留原几何）。
    """
    ticks = []
    dim_lines_pool = []
    for l_idx, p0, p1, l_len, l_info in two_pt_lines:
        if l_idx in used_stroke_indices:
            continue
        lay = l_info['layer']
        if not _is_tick_candidate_layer(lay):
            continue
        dx, dy = p1[0] - p0[0], p1[1] - p0[1]
        seg_len = math.hypot(dx, dy)
        if seg_len < 1.6:
            continue
        vx, vy = dx / seg_len, dy / seg_len
        if vy < -1e-6 or (abs(vy) <= 1e-6 and vx < 0):
            vx, vy = -vx, -vy
        if 1.6 <= seg_len <= 18.0:
            ticks.append({
                's_idx': l_idx,
                'layer': lay,
                'aci': l_info['aci'],
                'p0': p0,
                'p1': p1,
                'mid': (0.5 * (p0[0] + p1[0]), 0.5 * (p0[1] + p1[1])),
                'dir': (vx, vy),
                'len': seg_len,
                'outline': (
                    list(l_info['pts'])
                    if l_info.get('closed') and len(l_info.get('pts') or []) in (3, 4)
                    else None
                ),
            })
        if seg_len >= 4.0:
            dim_lines_pool.append((l_idx, p0, p1, seg_len, vx, vy, lay, l_info['aci']))

    if len(ticks) < 2 or not dim_lines_pool:
        return []

    dim_grid = SpatialGrid2D(cell_size=40.0)
    for d_i, (l_idx, p0, p1, seg_len, vx, vy, lay, aci) in enumerate(dim_lines_pool):
        x0, x1 = (p0[0], p1[0]) if p0[0] <= p1[0] else (p1[0], p0[0])
        y0, y1 = (p0[1], p1[1]) if p0[1] <= p1[1] else (p1[1], p0[1])
        dim_grid.insert_bbox(x0 - 8.0, y0 - 8.0, x1 + 8.0, y1 + 8.0, d_i)

    def _pair_possible(tk1, tk2):
        dx, dy = tk2['mid'][0] - tk1['mid'][0], tk2['mid'][1] - tk1['mid'][1]
        span = math.hypot(dx, dy)
        if span < max(0.6 * (tk1['len'] + tk2['len']), 4.0):
            return False
        ux, uy = dx / span, dy / span
        return all(0.48 <= abs(t['dir'][0] * ux + t['dir'][1] * uy) <= 0.88 for t in (tk1, tk2))

    def _find_connecting_dim_line_uncached(tk1, tk2):
        m1, m2 = tk1['mid'], tk2['mid']
        dx, dy = m2[0] - m1[0], m2[1] - m1[1]
        dist = math.hypot(dx, dy)
        l_avg = 0.5 * (tk1['len'] + tk2['len'])
        if dist < max(1.2 * l_avg, 4.0):
            return None
        ux, uy = dx / dist, dy / dist
        nx, ny = -uy, ux
        dot1 = abs(tk1['dir'][0] * ux + tk1['dir'][1] * uy)
        dot2 = abs(tk2['dir'][0] * ux + tk2['dir'][1] * uy)
        # 斜线与尺寸线夹角约 30°~60°（cos60=0.5, cos30=0.866，留微小容差 0.48..0.88）
        if not (0.48 <= dot1 <= 0.88 and 0.48 <= dot2 <= 0.88):
            return None

        bx0, bx1 = (m1[0], m2[0]) if m1[0] <= m2[0] else (m2[0], m1[0])
        by0, by1 = (m1[1], m2[1]) if m1[1] <= m2[1] else (m2[1], m1[1])
        pad = l_avg * 1.5
        intervals = []
        matched_layers = []
        best_stream_gap = 999999
        s_lo = min(tk1['s_idx'], tk2['s_idx'])
        s_hi = max(tk1['s_idx'], tk2['s_idx'])
        for d_i in dim_grid.query_bbox(bx0 - pad, by0 - pad, bx1 + pad, by1 + pad):
            l_idx, p0, p1, seg_len, vx, vy, lay, aci = dim_lines_pool[d_i]
            if l_idx == tk1['s_idx'] or l_idx == tk2['s_idx']:
                continue
            if aci != tk1['aci']:
                continue
            if not _layers_compatible_for_tick(lay, tk1['layer']):
                continue
            if abs(vx * ux + vy * uy) < 0.985:
                continue
            perp = abs((p0[0] - m1[0]) * nx + (p0[1] - m1[1]) * ny)
            if perp > max(0.35 * l_avg, 1.0):
                continue
            proj0 = (p0[0] - m1[0]) * ux + (p0[1] - m1[1]) * uy
            proj1 = (p1[0] - m1[0]) * ux + (p1[1] - m1[1]) * uy
            pmin, pmax = (proj0, proj1) if proj0 <= proj1 else (proj1, proj0)
            if pmin < -1.8 * l_avg or pmax > dist + 1.8 * l_avg:
                continue
            c0, c1 = max(0.0, pmin), min(dist, pmax)
            if c1 > c0 + 1e-3:
                intervals.append((c0, c1))
                sgap = 0 if s_lo <= l_idx <= s_hi else min(abs(l_idx - s_lo), abs(l_idx - s_hi))
                if sgap < best_stream_gap:
                    best_stream_gap = sgap
                matched_layers.append((sgap, lay))

        if not intervals:
            return None
        intervals.sort()
        covered = 0.0
        cur_a, cur_b = intervals[0]
        for a, b in intervals[1:]:
            if a <= cur_b:
                if b > cur_b:
                    cur_b = b
            else:
                covered += cur_b - cur_a
                cur_a, cur_b = a, b
        covered += cur_b - cur_a
        if covered < 0.65 * dist:
            return None

        # 优先采用非 '0' 的标注层（AutoCAD 建筑斜线块常落在 '0' 层而尺寸线在标注层）
        matched_layers.sort(key=lambda x: (0 if x[1] != '0' else 1, x[0]))
        dim_layer = matched_layers[0][1]
        return dim_layer, ux, uy

    tick_pairs = []
    used_tick_pos = set()

    # 中间斜线抑制：跨段配对的尺寸线上若还有同层同色平行斜线落在两端之间，
    # 说明这是链式尺寸的多段合并假尺寸，应只配相邻段（总尺寸线与链式线
    # 错行时中间斜线不在总尺寸线上，不受影响）
    _tick_mid_grid = SpatialGrid2D(cell_size=40.0)
    for _ti, _tk in enumerate(ticks):
        _tick_mid_grid.insert_bbox(
            _tk['mid'][0] - 1.0, _tk['mid'][1] - 1.0,
            _tk['mid'][0] + 1.0, _tk['mid'][1] + 1.0, _ti,
        )

    def _has_intermediate_tick_uncached(tk_a, tk_b):
        ax, ay = tk_a['mid']
        bx, by = tk_b['mid']
        span = math.hypot(bx - ax, by - ay)
        if span < 4.0 * tk_a['len']:
            return False
        ux, uy = (bx - ax) / span, (by - ay) / span
        nx, ny = -uy, ux
        for ti in _tick_mid_grid.query_bbox(
            min(ax, bx) - 2.0, min(ay, by) - 2.0,
            max(ax, bx) + 2.0, max(ay, by) + 2.0,
        ):
            tk = ticks[ti]
            if tk is tk_a or tk is tk_b:
                continue
            if tk['layer'] != tk_a['layer'] or tk['aci'] != tk_a['aci']:
                continue
            if abs(tk['dir'][0] * tk_a['dir'][0] + tk['dir'][1] * tk_a['dir'][1]) < 0.94:
                continue
            proj = (tk['mid'][0] - ax) * ux + (tk['mid'][1] - ay) * uy
            perp = abs((tk['mid'][0] - ax) * nx + (tk['mid'][1] - ay) * ny)
            if 0.12 * span <= proj <= 0.88 * span and perp <= 0.6 * tk_a['len']:
                return True
        return False

    # Bound memoization: many repeated same pairs arise from clustered
    # electronic drawings with multiple coincident candidate segments.
    from functools import lru_cache
    tick_index = {id(t): i for i, t in enumerate(ticks)}

    @lru_cache(maxsize=65536)
    def _connecting_cached(i, j):
        return _find_connecting_dim_line_uncached(ticks[i], ticks[j])

    @lru_cache(maxsize=65536)
    def _intermediate_cached(i, j):
        return _has_intermediate_tick_uncached(ticks[i], ticks[j])

    def _find_connecting_dim_line(tk1, tk2):
        return _connecting_cached(tick_index[id(tk1)], tick_index[id(tk2)])

    def _has_intermediate_tick(tk1, tk2):
        return _intermediate_cached(tick_index[id(tk1)], tick_index[id(tk2)])

    # Pass 1: 流顺序相邻配对（AutoCAD 打印 PDF 同一标注的两端斜线通常紧邻输出）
    n_tk = len(ticks)
    for i in range(n_tk):
        if i in used_tick_pos:
            continue
        tk1 = ticks[i]
        best_j = None
        best_res = None
        best_span = float('inf')
        for j in range(i + 1, min(n_tk, i + 7)):
            if j in used_tick_pos:
                continue
            tk2 = ticks[j]
            if tk2['s_idx'] - tk1['s_idx'] > 12:
                break
            if tk2['layer'] != tk1['layer'] or tk2['aci'] != tk1['aci']:
                continue
            if abs(tk1['len'] - tk2['len']) > 0.25 * max(tk1['len'], tk2['len']):
                continue
            if abs(tk1['dir'][0] * tk2['dir'][0] + tk1['dir'][1] * tk2['dir'][1]) < 0.94:
                continue
            if not _pair_possible(tk1, tk2) or _has_intermediate_tick(tk1, tk2):
                continue
            res = _find_connecting_dim_line(tk1, tk2)
            if res is not None:
                # 链式/连续尺寸中同一尺寸线可连接跨多段的斜线对，必须选
                # 中点距最近者，否则会拼出跨 2~3 段的假尺寸并吞掉中间段
                span = math.hypot(
                    tk2['mid'][0] - tk1['mid'][0], tk2['mid'][1] - tk1['mid'][1]
                )
                if best_j is None or span < best_span:
                    best_j = j
                    best_res = res
                    best_span = span
        if best_j is not None:
            used_tick_pos.add(i)
            used_tick_pos.add(best_j)
            dim_layer, ux, uy = best_res
            tk2 = ticks[best_j]
            ep1 = {
                'solid_id': -1 - tk1['s_idx'],
                'stream_pos': tk1['s_idx'],
                'layer': dim_layer,
                'tick_layer': tk1['layer'],
                'tick_s_idx': tk1['s_idx'],
                'aci': tk1['aci'],
                'tip': tk1['mid'],
                'base_mid': tk1['mid'],
                'pts': tk1.get('outline') or [tk1['p0'], tk1['p1']],
                'dir': (-ux, -uy),
                'length': tk1['len'],
                'is_tick': True,
            }
            ep2 = {
                'solid_id': -1 - tk2['s_idx'],
                'stream_pos': tk2['s_idx'],
                'layer': dim_layer,
                'tick_layer': tk2['layer'],
                'tick_s_idx': tk2['s_idx'],
                'aci': tk2['aci'],
                'tip': tk2['mid'],
                'base_mid': tk2['mid'],
                'pts': tk2.get('outline') or [tk2['p0'], tk2['p1']],
                'dir': (ux, uy),
                'length': tk2['len'],
                'is_tick': True,
            }
            tick_pairs.append((ep1, ep2))

    # Pass 2: 空间几何兜底配对（兼容非连续流顺序的 PDF 生成器）
    rem_tick_indices = [i for i in range(n_tk) if i not in used_tick_pos]
    if len(rem_tick_indices) >= 2:
        tk_grid = SpatialGrid2D(cell_size=25.0)
        for ti in rem_tick_indices:
            mx, my = ticks[ti]['mid']
            r = ticks[ti]['len']
            tk_grid.insert_bbox(mx - r, my - r, mx + r, my + r, ti)

        for l_idx, p0, p1, seg_len, vx, vy, lay, aci in dim_lines_pool:
            if seg_len < 6.0:
                continue
            cands0 = []
            cands1 = []
            for ti in tk_grid.query_bbox(p0[0] - 12.0, p0[1] - 12.0, p0[0] + 12.0, p0[1] + 12.0):
                if ti in used_tick_pos:
                    continue
                tk = ticks[ti]
                if tk['aci'] != aci:
                    continue
                if not _layers_compatible_for_tick(tk['layer'], lay):
                    continue
                if math.hypot(tk['mid'][0] - p0[0], tk['mid'][1] - p0[1]) <= 1.6 * tk['len']:
                    cands0.append(ti)
            if not cands0:
                continue
            for ti in tk_grid.query_bbox(p1[0] - 12.0, p1[1] - 12.0, p1[0] + 12.0, p1[1] + 12.0):
                if ti in used_tick_pos or ti in cands0:
                    continue
                tk = ticks[ti]
                if tk['aci'] != aci:
                    continue
                if not _layers_compatible_for_tick(tk['layer'], lay):
                    continue
                if math.hypot(tk['mid'][0] - p1[0], tk['mid'][1] - p1[1]) <= 1.6 * tk['len']:
                    cands1.append(ti)
            if not cands1:
                continue
            found = False
            for i0 in cands0:
                if i0 in used_tick_pos:
                    continue
                tk1 = ticks[i0]
                for i1 in cands1:
                    if i1 in used_tick_pos or i1 == i0:
                        continue
                    tk2 = ticks[i1]
                    if tk2['layer'] != tk1['layer'] or abs(tk1['len'] - tk2['len']) > 0.25 * max(tk1['len'], tk2['len']):
                        continue
                    if abs(tk1['dir'][0] * tk2['dir'][0] + tk1['dir'][1] * tk2['dir'][1]) < 0.94:
                        continue
                    if not _pair_possible(tk1, tk2) or _has_intermediate_tick(tk1, tk2):
                        continue
                    res = _find_connecting_dim_line(tk1, tk2)
                    if res is not None:
                        used_tick_pos.add(i0)
                        used_tick_pos.add(i1)
                        dim_layer, ux, uy = res
                        ep1 = {
                            'solid_id': -1 - tk1['s_idx'],
                            'stream_pos': tk1['s_idx'],
                            'layer': dim_layer,
                            'tick_layer': tk1['layer'],
                            'tick_s_idx': tk1['s_idx'],
                            'aci': tk1['aci'],
                            'tip': tk1['mid'],
                            'base_mid': tk1['mid'],
                            'pts': tk1.get('outline') or [tk1['p0'], tk1['p1']],
                            'dir': (-ux, -uy),
                            'length': tk1['len'],
                            'is_tick': True,
                        }
                        ep2 = {
                            'solid_id': -1 - tk2['s_idx'],
                            'stream_pos': tk2['s_idx'],
                            'layer': dim_layer,
                            'tick_layer': tk2['layer'],
                            'tick_s_idx': tk2['s_idx'],
                            'aci': tk2['aci'],
                            'tip': tk2['mid'],
                            'base_mid': tk2['mid'],
                            'pts': tk2.get('outline') or [tk2['p0'], tk2['p1']],
                            'dir': (ux, uy),
                            'length': tk2['len'],
                            'is_tick': True,
                        }
                        tick_pairs.append((ep1, ep2))
                        found = True
                        break
                if found:
                    break

    # Pass 3: 链式尺寸配对（天正/易门实测：一条多点共线尺寸线串联全部轴线，
    # 相邻两段共享同一条斜线；Pass 1/2 的独占配对会漏掉中间段）。
    # 以分解后的尺寸线段为单位：段两端各有一条同层同色、平行、与段夹角
    # 30°~60° 的斜线即成对，斜线可被相邻段复用，按端点坐标去重。
    def _pair_key(tk_a, tk_b):
        ka = (round(tk_a['mid'][0], 1), round(tk_a['mid'][1], 1))
        kb = (round(tk_b['mid'][0], 1), round(tk_b['mid'][1], 1))
        return (ka, kb) if ka <= kb else (kb, ka)

    seen_pair_keys = {_pair_key(ep_a, ep_b) for ep_a, ep_b in
                      [({'mid': a['tip']}, {'mid': b['tip']}) for a, b in tick_pairs]}
    all_tick_grid = SpatialGrid2D(cell_size=25.0)
    for ti, tk in enumerate(ticks):
        mx, my = tk['mid']
        r = max(tk['len'] * 1.8, 6.0)
        all_tick_grid.insert_bbox(mx - r, my - r, mx + r, my + r, ti)

    for l_idx, p0, p1, seg_len, vx, vy, lay, aci in dim_lines_pool:
        if seg_len < 6.0:
            continue
        # 链式尺寸线段为水平/竖直；斜向段（引线/剖面）不参与
        if abs(vx) > 0.02 and abs(vy) > 0.02:
            continue
        end_cands = []
        for ep_pt in (p0, p1):
            cands = []
            for ti in all_tick_grid.query_bbox(
                ep_pt[0] - 12.0, ep_pt[1] - 12.0, ep_pt[0] + 12.0, ep_pt[1] + 12.0
            ):
                tk = ticks[ti]
                if tk['s_idx'] == l_idx or tk['aci'] != aci:
                    continue
                if not _layers_compatible_for_tick(tk['layer'], lay):
                    continue
                d_end = math.hypot(tk['mid'][0] - ep_pt[0], tk['mid'][1] - ep_pt[1])
                if d_end <= 1.7 * tk['len']:
                    dot_seg = abs(tk['dir'][0] * vx + tk['dir'][1] * vy)
                    if 0.48 <= dot_seg <= 0.88:
                        cands.append((d_end, ti))
            cands.sort()
            end_cands.append(cands)
        if not end_cands[0] or not end_cands[1]:
            continue
        for _d0, i0 in end_cands[0][:3]:
            tk1 = ticks[i0]
            done = False
            for _d1, i1 in end_cands[1][:3]:
                if i1 == i0:
                    continue
                tk2 = ticks[i1]
                if tk2['layer'] != tk1['layer'] or tk2['aci'] != tk1['aci']:
                    continue
                if abs(tk1['len'] - tk2['len']) > 0.25 * max(tk1['len'], tk2['len']):
                    continue
                if abs(tk1['dir'][0] * tk2['dir'][0] + tk1['dir'][1] * tk2['dir'][1]) < 0.94:
                    continue
                key = _pair_key(tk1, tk2)
                if key in seen_pair_keys:
                    done = True
                    break
                # 段长须与斜线中点距基本一致（排除界线段误配：界线远端无斜线
                # 时已在 end_cands 落选；此处再挡跨段长线）
                mid_dist = math.hypot(
                    tk2['mid'][0] - tk1['mid'][0], tk2['mid'][1] - tk1['mid'][1]
                )
                if mid_dist < max(1.2 * tk1['len'], 4.0) or abs(mid_dist - seg_len) > 2.2 * tk1['len']:
                    continue
                if _has_intermediate_tick(tk1, tk2):
                    continue
                seen_pair_keys.add(key)
                ux, uy = vx, vy
                if (tk2['mid'][0] - tk1['mid'][0]) * ux + (tk2['mid'][1] - tk1['mid'][1]) * uy < 0:
                    ux, uy = -ux, -uy
                dim_layer = lay if lay != '0' else tk1['layer']
                ep1 = {
                    'solid_id': -1 - tk1['s_idx'],
                    'stream_pos': tk1['s_idx'],
                    'layer': dim_layer,
                    'tick_layer': tk1['layer'],
                    'tick_s_idx': tk1['s_idx'],
                    'aci': tk1['aci'],
                    'tip': tk1['mid'],
                    'base_mid': tk1['mid'],
                    'pts': tk1.get('outline') or [tk1['p0'], tk1['p1']],
                    'dir': (-ux, -uy),
                    'length': tk1['len'],
                    'is_tick': True,
                }
                ep2 = {
                    'solid_id': -1 - tk2['s_idx'],
                    'stream_pos': tk2['s_idx'],
                    'layer': dim_layer,
                    'tick_layer': tk2['layer'],
                    'tick_s_idx': tk2['s_idx'],
                    'aci': tk2['aci'],
                    'tip': tk2['mid'],
                    'base_mid': tk2['mid'],
                    'pts': tk2.get('outline') or [tk2['p0'], tk2['p1']],
                    'dir': (ux, uy),
                    'length': tk2['len'],
                    'is_tick': True,
                }
                tick_pairs.append((ep1, ep2))
                done = True
                break
            if done:
                break

    return tick_pairs


def _find_multiline_paragraph_clusters(line_clusters, typical_arrow_len):
    """识别多行 SHX 长段中文说明段落块（如设计施工说明栏），返回应保留原始 SHX 笔画的簇下标集合。

    判定条件（严格避免误伤独立短标签与 3 行以内短注记）：
    - 同图层、水平方向相近高度（h 比值 0.62..1.60）的逻辑行，按纵向间距 <= 2.6*h 且水平重叠/左对齐聚类；
    - 纵向连续堆叠 >= 4 行，且其中至少 2 行为长段文字（行宽 >= 10*h 且笔画数 >= 45）。
    - 命中段落块的所有行（含同行短续段与孤立标点碎片）整体保留原始 SHX 笔画，杜绝行内大片空白与标点漂移。
    """
    by_layer = {}
    for idx, (cx0, cy0, cx1, cy1, items) in enumerate(line_clusters):
        cw, ch = cx1 - cx0, cy1 - cy0
        if ch <= 1e-3 or cw < ch * 0.45:
            # 跳过明显竖排文字（单字标点若极矮如 0.7x2.5 仍可能归同行，由下方行吸附处理）
            if ch > cw * 1.8 and len(items) >= 4:
                continue
        if ch > typical_arrow_len * 4.2:
            continue
        lay = items[0][5]['layer']
        by_layer.setdefault(lay, []).append((idx, cx0, cy0, cx1, cy1, len(items)))

    para_indices = set()
    for lay, clist in by_layer.items():
        if len(clist) < 4:
            continue
        # 按 y 中心从上到下排序，再按 x0 排序
        clist.sort(key=lambda c: (-0.5 * (c[2] + c[4]), c[1]))

        # 1) 将同一水平行、同一栏内的多个片段（含逗号/句号分段）归并成逻辑行
        rows = []
        for idx, cx0, cy0, cx1, cy1, n_st in clist:
            ymid = 0.5 * (cy0 + cy1)
            ch = max(cy1 - cy0, 1e-3)
            placed = False
            for r in rows:
                r_h = max(r['h'], ch)
                if abs(ymid - r['ymid']) <= 0.55 * r_h:
                    # 同一栏内水平间隙 <= 4.5 * 行高，避免跨栏合并
                    h_gap = max(0.0, max(cx0, r['x0']) - min(cx1, r['x1']))
                    if h_gap <= max(4.5 * r_h, 25.0):
                        r['x0'] = min(r['x0'], cx0)
                        r['x1'] = max(r['x1'], cx1)
                        r['y0'] = min(r['y0'], cy0)
                        r['y1'] = max(r['y1'], cy1)
                        r['h'] = max(r['h'], ch)
                        r['ymid'] = 0.5 * (r['y0'] + r['y1'])
                        r['strokes'] += n_st
                        r['cids'].append(idx)
                        placed = True
                        break
            if not placed:
                rows.append({
                    'x0': cx0, 'x1': cx1, 'y0': cy0, 'y1': cy1,
                    'h': ch, 'ymid': ymid, 'strokes': n_st, 'cids': [idx],
                })

        n_rows = len(rows)
        if n_rows < 4:
            continue

        # 2) 并查集聚类纵向堆叠的同栏段落行
        parent = list(range(n_rows))

        def rfind(x):
            while parent[x] != x:
                parent[x] = parent[parent[x]]
                x = parent[x]
            return x

        def runion(a, b):
            ra, rb = rfind(a), rfind(b)
            if ra != rb:
                parent[rb] = ra

        for i in range(n_rows):
            ri = rows[i]
            for j in range(i + 1, n_rows):
                rj = rows[j]
                dy = abs(ri['ymid'] - rj['ymid'])
                h_max = max(ri['h'], rj['h'])
                if dy > 2.8 * h_max:
                    continue
                h_min = min(ri['h'], rj['h'])
                if h_min < 0.55 * h_max:
                    continue
                ov_x = min(ri['x1'], rj['x1']) - max(ri['x0'], rj['x0'])
                left_aligned = abs(ri['x0'] - rj['x0']) <= 3.5 * h_max
                if ov_x >= 0.0 or left_aligned:
                    runion(i, j)

        groups = {}
        for i, r in enumerate(rows):
            groups.setdefault(rfind(i), []).append(r)

        for grp in groups.values():
            if len(grp) < 4:
                continue
            long_rows = sum(
                1 for r in grp
                if (r['x1'] - r['x0']) >= 10.0 * max(r['h'], 1e-3) and r['strokes'] >= 30
            )
            if long_rows >= 2:
                for r in grp:
                    para_indices.update(r['cids'])

    return para_indices



def _resolve_safe_auto_scale(scale_ratios, pdf_texts_pt=None, page_size_pt=None):
    """稳健估算图纸缩放比例，返回 (auto_scale_mm_per_pt, dim_scale_mm_per_pt)。

    - 先对 scale_ratios 做中位数内点过滤（仅保留 [0.80*med, 1.25*med] 内点且至少 3 个），得到 dim_scale；
    - 再校验图幅与内嵌字高合理性：对于 1:20/1:40/1:100 等大比例建筑/给排水图纸（如 dim_scale=15.35），
      避免把整张 A1/A2 图幅放大 40+ 倍至数十米，自动回退纸面 1:1 比例 25.4/72 (0.3528 mm/pt)，
      同时仍保留 dim_scale 供尺寸数字 6/9 校验与缺字回填使用。
    """
    paper_scale = 25.4 / 72.0
    valid = [float(r) for r in (scale_ratios or ()) if r is not None and math.isfinite(r) and r > 1e-4]
    if len(valid) < 3:
        return paper_scale, None

    med0 = float(np.median(valid))
    inliers = [r for r in valid if 0.80 * med0 <= r <= 1.25 * med0]
    if len(inliers) < 3:
        return paper_scale, None

    dim_scale = float(np.median(inliers))

    # 比例与图幅/字高合理性门禁：仅对 1:1 ~ 1:10 机械/常规零件图启用整图自动比例缩放
    if not (0.15 <= dim_scale <= 3.5):
        return paper_scale, dim_scale

    if page_size_pt is not None and len(page_size_pt) >= 2:
        long_pt = max(float(page_size_pt[0]), float(page_size_pt[1]))
        if long_pt > 0.0 and long_pt * dim_scale > 4500.0:
            return paper_scale, dim_scale

    font_hs = [float(t['font_h']) for t in (pdf_texts_pt or ()) if t.get('font_h', 0.0) >= 2.0]
    if font_hs:
        med_font_h = float(np.median(font_hs))
        if med_font_h * dim_scale > 25.0:
            return paper_scale, dim_scale

    return dim_scale, dim_scale


_STANDARD_ARCH_PLOT_SCALES = (
    10, 15, 20, 25, 30, 40, 50, 60, 75, 80, 100, 120, 150, 200, 250, 300, 500
)


def _resolve_arch_true_scale(scale_ratios, auto_scale, dim_scale, enabled=True):
    """识别 1:N 标准建筑/工程出图比例（如 1:50 / 1:100），还原 1:1 真实毫米坐标。

    不依赖 _resolve_safe_auto_scale 的全局中位数（多视口/含异常值建筑图纸可能使 dim_scale=None），
    直接对全部有效 (标注数值 / 纸面pt距离) 比值在标准整数比例集合上做众数投票：
    - 若已有非纸面机械比例（如 1:2 / 1:5）或 1:1 票数占优，保持原比例不动；
    - 否则选取 ±3.5% 容差内得票最多的标准整数比例 N，满足一致性门禁时采用
      N * (25.4 / 72.0) mm/pt，使 DXF 中 DIMENSION.get_measurement() 与标注文字一致。
    返回 (final_auto_scale, matched_plot_scale_n_or_None)。
    """
    paper_scale = 25.4 / 72.0
    if not enabled:
        return auto_scale, None
    # 若 _resolve_safe_auto_scale 已采用非纸面真实比例（如 1:2 / 1:5 机械图），保持原值
    if abs(auto_scale - paper_scale) > 1e-4:
        return auto_scale, None

    valid = [float(r) for r in (scale_ratios or ()) if r is not None and math.isfinite(r) and r > 1e-4]
    if len(valid) < 2:
        return auto_scale, None

    # 统计 1:1 纸面比例票数，防止 1:1 机械图被少量异常标注误放大
    paper_votes = sum(1 for r in valid if abs(r - paper_scale) / paper_scale <= 0.05)

    best_n = None
    best_votes = 0
    best_err = float("inf")
    for n in _STANDARD_ARCH_PLOT_SCALES:
        target = n * paper_scale
        hits = [r for r in valid if abs(r - target) / target <= 0.035]
        cnt = len(hits)
        if cnt == 0:
            continue
        med_err = abs(float(np.median(hits)) - target) / target
        if cnt > best_votes or (cnt == best_votes and med_err < best_err):
            best_n = int(n)
            best_votes = cnt
            best_err = med_err

    if best_n is None or best_votes <= paper_votes:
        return auto_scale, None

    # 门禁：>=3 个独立标注命中同一标准比例且占比 >=25%，或稀疏图纸中 >=2 个在 ±2.5% 内一致且占比 >=50%
    if best_votes >= 3 and best_votes >= 0.25 * len(valid):
        return best_n * paper_scale, best_n
    if best_votes == 2 and len(valid) <= 4 and best_err <= 0.025:
        return best_n * paper_scale, best_n

    return auto_scale, None


def _linear_definition_span_pt(d):
    """Measure actual DXF definition points, never the label or guessed span."""
    if d.get("kind") not in ("LINEAR", "ALIGNED"):
        return None
    p0, p1 = d["defpoint1"], d["defpoint2"]
    dx, dy = p1[0] - p0[0], p1[1] - p0[1]
    if d["kind"] == "ALIGNED":
        return math.hypot(dx, dy)
    angle = math.radians(d["dim_angle_deg"])
    return abs(dx * math.cos(angle) + dy * math.sin(angle))


def _metric_value_matches(value, span_pt, scale, relative=0.025):
    return (value is not None and span_pt is not None and span_pt > 1e-6
            and math.isfinite(scale) and scale > 0
            and abs(value - span_pt * scale) <= max(0.05, value * relative))


def _reject_calibrated_outline_mismatches(dims, scale):
    """Split outline-only positive linear labels by actual definition points.

    This applies after a paper-geometry scale with a derived DIMLFAC has been
    chosen; it does not infer a second scale from an inconsistent label.
    """
    kept, rejected = [], []
    for d in dims:
        value = parse_dimension_numeric_value(d.get("text") or "")
        if (d.get("kind") in ("LINEAR", "ALIGNED") and value is not None and value > 0
                and not _metric_value_matches(value, _linear_definition_span_pt(d), scale)):
            rejected.append(d)
        else:
            kept.append(d)
    return kept, rejected


def _guard_voted_outline_tick_dimensions(dims, scale):
    """Do not invent native metric text for unverified architectural ticks.

    The standard scale is selected upstream. Require additional, distinct
    source-outline measurements at actual definition points (not the arrow
    distances used in the vote), and a clear majority among readable labels.
    A mixed-content page can contain native title text but outlined
    dimensions; sheet-level existence of native text is not dimension proof.
    Preserve uncertain glyphs, tick marks and extension lines by releasing
    the annotation's source ownership in the caller.
    """
    candidates = []
    readable = []
    supported = []
    for d in dims:
        if (d.get("kind") not in ("LINEAR", "ALIGNED")
                or not d.get("is_arch_tick") or d.get("_pending_texts")):
            continue
        value = parse_dimension_numeric_value(d.get("text") or "")
        span = _linear_definition_span_pt(d)
        matches = (value is not None and value > 0 and
                   _metric_value_matches(value, span, scale) and
                   bool(d.get("text_strokes")))
        candidates.append((d, matches))
        if value is not None and value > 0 and d.get("text_strokes"):
            readable.append(d)
        if matches:
            supported.append((value, span))
    distinct_values = {round(v, 4) for v, _ in supported}
    distinct_spans = {round(span, 3) for _, span in supported}
    if (len(distinct_values) < 3 or len(distinct_spans) < 3 or
            len(supported) * 3 < len(readable) * 2):
        return dims, []
    for d, matches in candidates:
        if matches:
            d["_verified_outline_tick"] = True
    rejected_ids = {id(d) for d, matches in candidates if not matches}
    return ([d for d in dims if id(d) not in rejected_ids],
            [d for d in dims if id(d) in rejected_ids])


def _source_local_scales(dims, texts, page_size_pt, check_scale):
    """Assign only independently evidenced, explicit local metric scales.

    Keep the printed geometry in its original page arrangement. A different
    source scale label must be spatially unambiguous and corroborated by
    at least two different numeric spans close to that same label. Never
    derive a factor from the individual dimension's nominal text.
    """
    if not page_size_pt:
        return {}
    anchors = []
    for t in texts:
        labels = detect_metric_scale_labels([t])
        if not labels:
            continue
        xy = (t.get("cx"), t.get("cy"))
        if any(x is None or not math.isfinite(x) for x in xy):
            continue
        scale = float(labels[0]["factor"]) * 25.4 / 72.0
        if scale > 0:
            anchors.append((xy, scale))
    if len({round(a[1], 5) for a in anchors}) < 2:
        return {}
    diag = math.hypot(*page_size_pt)
    votes = {}
    for d in dims:
        if not d.get("_pending_texts") or d.get("text_pos_direct") is None:
            continue
        span = _linear_definition_span_pt(d)
        val = parse_dimension_numeric_value(d.get("text") or "")
        if val is None or span is None or span <= 1e-6:
            continue
        if not any(parse_dimension_numeric_value(texts[i].get("text") or "") == val
                   for i in d["_pending_texts"] if 0 <= i < len(texts)):
            continue
        if not d.get("ext_lines"):
            continue
        tip_span = math.dist(d["t1"], d["t2"])
        if abs(tip_span - span) > max(0.02, 0.01 * span):
            continue
        # Numeric matches at main scale do not need local override.
        if _metric_value_matches(val, span, check_scale):
            continue
        pt = (0.5 * (d["t1"][0] + d["t2"][0]), 0.5 * (d["t1"][1] + d["t2"][1]))
        ranked = sorted((math.dist(pt, xy), i, sc) for i, (xy, sc) in enumerate(anchors))
        nearest, idx, local = ranked[0]
        rival = next((r[0] for r in ranked if abs(r[2] / local - 1.0) > 0.005), float("inf"))
        if nearest > 0.30 * diag or nearest > 0.8 * rival:
            continue
        if abs(local / check_scale - 1.0) < 0.05:
            continue
        if not _metric_value_matches(val, span, local, relative=0.01):
            continue
        votes.setdefault(idx, []).append((d, val, span, local))
    out = {}
    for group in votes.values():
        # Two different actual measurements, not duplicates of one mark.
        if len({round(v[1], 5) for v in group}) < 2 or len({round(v[2], 3) for v in group}) < 2:
            continue
        for d, _, _, local in group:
            out[id(d)] = local
    return out


def _repair_or_reject_metric_sources(dims, texts, check_scale, used_text_indices):
    """Resolve a wrong nearby source label only with independent scale and
    a uniquely matching original text aligned to its arrow axis. Uncertain
    pairs are demoted to original primitives by the caller.
    """
    supported = []
    for d in dims:
        val = parse_dimension_numeric_value(d.get("text") or "")
        span = _linear_definition_span_pt(d)
        if d.get("_pending_texts") and _metric_value_matches(val, span, check_scale):
            supported.append(val)
    if len(set(round(x, 4) for x in supported)) < 2:
        return dims, [], 0
    kept, rejected, repaired = [], [], 0
    for d in dims:
        span = _linear_definition_span_pt(d)
        val = parse_dimension_numeric_value(d.get("text") or "")
        if span is None or val is None or not d.get("_pending_texts") or _metric_value_matches(val, span, check_scale):
            kept.append(d)
            continue
        # Only repair a simple source string; never transplant a tolerance,
        # diameter, thread or multi-line callout to another geometric span.
        old = str(d.get("text", "")).strip()
        simple = re.fullmatch(r"[0-9]+(?:[.,][0-9]+)?", old) is not None
        if simple and len(d["_pending_texts"]) == 1 and not d.get("extra_texts") and span > 1e-6 and d.get("ext_lines"):
            p0, p1 = d["t1"], d["t2"]
            axis_len = math.dist(p0, p1)
            if axis_len > 1e-6 and abs(axis_len-span) <= max(0.02, 0.01*span):
                ux, uy = (p1[0]-p0[0])/axis_len, (p1[1]-p0[1])/axis_len
                mx, my = (p0[0]+p1[0])*0.5, (p0[1]+p1[1])*0.5
                candidates = []
                prior_id = d["_pending_texts"][0]
                old_t = texts[prior_id]
                old_perp = abs(-(old_t.get("cx", mx)-mx)*uy + (old_t.get("cy", my)-my)*ux)
                for i, t in enumerate(texts):
                    if i in used_text_indices or t.get("layer") != d.get("layer"):
                        continue
                    raw = str(t.get("text", "")).strip()
                    if not re.fullmatch(r"[0-9]+(?:[.,][0-9]+)?", raw):
                        continue
                    v = parse_dimension_numeric_value(raw)
                    if not _metric_value_matches(v, span, check_scale, relative=0.005):
                        continue
                    if abs((t.get("angle", 0.0) - d.get("angle_deg", 0.0) + 90.0) % 180.0 - 90.0) > 8.0:
                        continue
                    dx, dy = t["cx"]-mx, t["cy"]-my
                    along, perp = abs(dx*ux + dy*uy), abs(-dx*uy + dy*ux)
                    h = max(1.0, t.get("font_h", 0.0))
                    if perp > 0.8*h or old_perp-perp < 0.25*h or along > axis_len*0.5 + 2.0*h:
                        continue
                    candidates.append((i, t))
                if len(candidates) == 1:
                    i, t = candidates[0]
                    old_id = d["_pending_texts"][0]
                    used_text_indices.discard(old_id)
                    used_text_indices.add(i)
                    d["_pending_texts"] = [i]
                    d["text"] = t["text"]
                    d["text_pos_direct"] = (t["x"], t["y"], t["font_h"]*0.65)
                    d["angle_deg"] = t["angle"]
                    d["text_bbox"] = (min(t["x"], t["end_x"]), min(t["y"], t["end_y"]),
                                      max(t["x"], t["end_x"]) + (t["font_h"] if abs(abs(t["angle"])-90)<10 else 0),
                                      max(t["y"], t["end_y"]) + (t["font_h"] if abs(t["angle"])<10 else 0))
                    repaired += 1
                    kept.append(d)
                    continue
        rejected.append(d)
    return kept, rejected, repaired


def _dense_chinese_site_plan(source_text, stroke_count, fidelity_mode):
    """Identify dense planning overviews without affecting ordinary part drawings."""
    return (fidelity_mode == "exact" and stroke_count >= 1000
            and "总平面图" in source_text
            and sum(word in source_text for word in (
                "规划", "建筑", "用地", "红线", "停车位", "道路", "绿化", "图例")) >= 2)


def _site_plan_value_mm(text):
    """A trailing M on a planning drawing denotes metres, unlike thread M8."""
    metre = re.fullmatch(r"\s*(\d+(?:\.\d+)?)\s*[mM]\s*", text or "")
    return float(metre.group(1)) * 1000.0 if metre else parse_dimension_numeric_value(text)


def _conflicting_repeated_outline_spans(dims):
    """Reject an all-outline scale vote dominated by one conflicting span."""
    samples = []
    for d in dims:
        if d.get('kind') not in ('LINEAR', 'ALIGNED') or d.get('_pending_texts'):
            continue
        value = parse_dimension_numeric_value(d.get('text') or '')
        span = _linear_definition_span_pt(d)
        if value is not None and value > 0 and span is not None and span > 1e-2:
            samples.append((d, value, span))
    if len(samples) < 5:
        return set()
    spans = [x[2] for x in samples]
    values = [x[1] for x in samples]
    # Require the entire vote to be nearly equal-span, yet widely disparate
    # in numeric value. Genuine varied-length sheets remain unaffected.
    if max(spans) <= 1.10 * min(spans) and max(values) > 1.20 * min(values):
        return {id(d) for d, _, _ in samples}
    return set()


def assemble_all_annotations(
    solids_pt,
    all_strokes_pt,
    pdf_texts_pt,
    recognizer,
    page_size_pt=None,
    exact_shx_strokes_out=None,
    exact_shx_clusters_out=None,
    scale_info_out=None,
):
    cfg = getattr(recognizer, "cfg", None)
    fidelity_mode = resolve_shx_fidelity(cfg)
    # A named electrical schematic with many pin/component designators does
    # not have CAD measurement semantics: matching a pin number to a symbol
    # span can even yield a spurious consistent page scale. Apply this only
    # when source text identifies schematic content, no explicit metric scale
    # or dimension layer exists, and the native electrical evidence is strong.
    source_title_text = ' '.join(t.get('text', '').upper() for t in pdf_texts_pt)
    explicit_scales = detect_metric_scale_labels(pdf_texts_pt)
    metric_title = bool(re.search(r'\bDIMENSIONS\s+(?:ARE\s+)?IN\s+(?:MM|MILLIMETERS|MILLIMETRES)\b', source_title_text))
    designators = set(re.findall(r'\b(?:R|C|J|U|Q|D|L|TP|CN)\d{1,4}\b',source_title_text))
    circuit_nets = set(re.findall(r'\b(?:GND|PGND|AGND|VDD|VSS|VCC|VBUS|CAN\d?_[HL]|USB\d?_[A-Z0-9]+)\b',source_title_text))
    source_schematic = (
        ('原理图' in source_title_text or bool(re.search(r'\bSCHEMATIC\b',source_title_text)))
        and len(designators) >= 8 and len(circuit_nets) >= 2 and not explicit_scales and not metric_title
        and not any(_has_explicit_dim_keyword(st['layer']) for st in all_strokes_pt)
    )
    # Dense Chinese site-plan overview: contours, symbols and plot marks
    # can look exactly like SHX dimension digits. Require both an actual
    # source label and a compatible explicit page scale for native dimensions even if a layer name looks like a dimension layer. Keep every rejected
    # original path/text; do not create measurements from map symbols.
    source_site_plan = _dense_chinese_site_plan(source_title_text, len(all_strokes_pt), fidelity_mode)
    site_rejected = 0
    outline_scale_rejected = 0
    arrows = []
    for idx, (layer, aci, pts, stream_pos) in enumerate([] if source_schematic else solids_pt):
        if is_title_or_frame_layer(layer):
            continue
        unique_pts = []
        for p in pts:
            if all(math.hypot(p[0] - q[0], p[1] - q[1]) > 1e-4 for q in unique_pts):
                unique_pts.append(p)
        if len(unique_pts) != 3:
            continue
        dists = [
            math.hypot(unique_pts[1][0] - unique_pts[2][0], unique_pts[1][1] - unique_pts[2][1]),
            math.hypot(unique_pts[0][0] - unique_pts[2][0], unique_pts[0][1] - unique_pts[2][1]),
            math.hypot(unique_pts[0][0] - unique_pts[1][0], unique_pts[0][1] - unique_pts[1][1]),
        ]
        tip_idx = 0 if (dists[0] <= dists[1] and dists[0] <= dists[2]) else (1 if dists[1] <= dists[2] else 2)
        base_len = dists[tip_idx]
        side_len = 0.5 * (dists[(tip_idx + 1) % 3] + dists[(tip_idx + 2) % 3])
        # 严格校验等腰 CAD 实心箭头几何比例（长宽比 1.3..6.5，长度 1.2..35pt，中线垂直底边），
        # 过滤由粗线/表格边框三角剖分产生的细长直角三角形（避免产生数百个假尺寸标注）
        if base_len < 1e-5 or side_len < base_len * 1.3 or side_len > base_len * 6.5:
            continue
        tip = unique_pts[tip_idx]
        b1, b2 = unique_pts[(tip_idx + 1) % 3], unique_pts[(tip_idx + 2) % 3]
        base_mid = (0.5 * (b1[0] + b2[0]), 0.5 * (b1[1] + b2[1]))
        vx, vy = tip[0] - base_mid[0], tip[1] - base_mid[1]
        vlen = math.hypot(vx, vy)
        if vlen < 1.2 or vlen > 35.0:
            continue
        bx, by = b2[0] - b1[0], b2[1] - b1[1]
        if abs(vx * bx + vy * by) / (base_len * base_len) > 0.28:
            continue
        ux, uy = vx / vlen, vy / vlen
        if abs(ux) < 0.05:
            ux, uy = 0.0, (1.0 if uy > 0 else -1.0)
        elif abs(uy) < 0.05:
            ux, uy = (1.0 if ux > 0 else -1.0), 0.0
        arrows.append({
            'solid_id': idx,
            'stream_pos': stream_pos,
            'layer': layer,
            'aci': aci,
            'tip': tip,
            'base_mid': base_mid,
            'pts': unique_pts,
            'dir': (ux, uy),
            'length': vlen,
        })

    used_stroke_indices = set()
    used_solid_indices = set()
    used_pdf_text_indices = set()

    for a in arrows:
        a['outline_strokes'] = set()
        s0 = max(0, a['stream_pos'] - 4)
        s1 = min(len(all_strokes_pt), a['stream_pos'] + 7)
        for k in range(s0, s1):
            if all_strokes_pt[k]['layer'] == a['layer'] and is_stroke_arrow_outline(all_strokes_pt[k]['pts'], a):
                used_stroke_indices.add(k)
                a['outline_strokes'].add(k)

    def dist_to_arrow(pt, a):
        return min(
            math.hypot(pt[0] - a['tip'][0], pt[1] - a['tip'][1]),
            math.hypot(pt[0] - a['base_mid'][0], pt[1] - a['base_mid'][1]),
        )

    def find_connecting_arc(a1, a2):
        if abs(a1['length'] - a2['length']) > 0.25 * a1['length']:
            return None
        s0 = max(0, min(a1['stream_pos'], a2['stream_pos']) - 8)
        s1 = min(len(all_strokes_pt), max(a1['stream_pos'], a2['stream_pos']) + 8)
        alen = 0.5 * (a1['length'] + a2['length'])
        for k in range(s0, s1):
            if k in used_stroke_indices:
                continue
            st = all_strokes_pt[k]
            if len(st['pts']) >= 5 and st['layer'] == a1['layer']:
                res = fit_circle_or_arc(st['pts'], layer_name=st['layer'])
                if res and res[0] == 'ARC':
                    p0, p1 = st['pts'][0], st['pts'][-1]
                    if (dist_to_arrow(p0, a1) <= alen * 1.25 and dist_to_arrow(p1, a2) <= alen * 1.25) or \
                       (dist_to_arrow(p1, a1) <= alen * 1.25 and dist_to_arrow(p0, a2) <= alen * 1.25):
                        return k, res
        return None

    dim_pairs = []
    angular_pairs = []
    single_arrows = []
    i = 0
    while i < len(arrows):
        if i + 1 < len(arrows) and abs(arrows[i + 1]['stream_pos'] - arrows[i]['stream_pos']) <= 6 and arrows[i]['layer'] == arrows[i + 1]['layer']:
            a1, a2 = arrows[i], arrows[i + 1]
            dot = a1['dir'][0] * a2['dir'][0] + a1['dir'][1] * a2['dir'][1]
            dx, dy = a2['tip'][0] - a1['tip'][0], a2['tip'][1] - a1['tip'][1]
            dist = math.hypot(dx, dy)
            perp = abs(dx * a1['dir'][1] - dy * a1['dir'][0])
            if dot <= -0.92 and dist > 1e-3 and perp <= a1['length'] * 0.65 and abs(a1['length'] - a2['length']) <= 0.25 * a1['length']:
                dim_pairs.append((a1, a2))
                i += 2
                continue
            arc_match = find_connecting_arc(a1, a2)
            if arc_match is not None:
                angular_pairs.append((a1, a2, arc_match))
                i += 2
                continue
        single_arrows.append(arrows[i])
        i += 1

    # 全天候兼容非实心箭头：仅在纯标注/引线层（排除纯文字层，避免误吞 Q235A 等字母 'A'）识别双线开口 V 形箭头
    for s_idx, s_info in enumerate([] if source_schematic else all_strokes_pt):
        if s_idx in used_stroke_indices or not is_pure_dim_or_text_layer(s_info['layer']):
            continue
        _lu = str(s_info['layer']).upper()
        if any(k in _lu for k in ("TEXT", "TXT", "文字", "说明", "技术要求")) and not any(k in _lu for k in ("DIM", "LEADER", "标注", "尺寸", "引线")):
            continue
        pts_v = s_info['pts']
        if len(pts_v) == 4 and s_info['closed'] and math.hypot(pts_v[0][0] - pts_v[-1][0], pts_v[0][1] - pts_v[-1][1]) < 1e-3:
            pts_v = pts_v[:-1]
        if len(pts_v) == 3:
            p0, tip, p2 = pts_v
            d1 = math.hypot(p0[0] - tip[0], p0[1] - tip[1])
            d2 = math.hypot(p2[0] - tip[0], p2[1] - tip[1])
            base_d = math.hypot(p0[0] - p2[0], p0[1] - p2[1])
            if 1.8 <= d1 <= 22.0 and abs(d1 - d2) <= 0.22 * max(d1, d2) and 0.22 * d1 <= base_d <= 0.72 * d1:
                bmid = (0.5 * (p0[0] + p2[0]), 0.5 * (p0[1] + p2[1]))
                vx, vy = tip[0] - bmid[0], tip[1] - bmid[1]
                vlen = math.hypot(vx, vy)
                if vlen > 1e-3 and not any(math.hypot(tip[0] - a['tip'][0], tip[1] - a['tip'][1]) <= vlen * 0.8 for a in arrows):
                    ux, uy = vx / vlen, vy / vlen
                    arrows.append({
                        'solid_id': -1 - s_idx,
                        'stream_pos': s_idx,
                        'layer': s_info['layer'],
                        'aci': s_info['aci'],
                        'tip': tip,
                        'base_mid': bmid,
                        'pts': [p0, tip, p2],
                        'dir': (ux, uy),
                        'length': vlen,
                    })
                    used_stroke_indices.add(s_idx)

    typical_arrow_len = _estimate_typical_arrow_len(dim_pairs, angular_pairs, arrows, pdf_texts_pt, all_strokes_pt)
    max_char_size = typical_arrow_len * 4.5

    short_strokes = []
    short_stroke_ids = []
    two_pt_lines = []
    two_pt_line_ids = []
    long_segments = []

    for s_idx, s_info in enumerate(all_strokes_pt):
        if s_info['has_bezier']:
            continue
        pts = s_info['pts']
        if not pts:
            continue
        xs = [p[0] for p in pts]
        ys = [p[1] for p in pts]
        x0, x1 = min(xs), max(xs)
        y0, y1 = min(ys), max(ys)
        w, h = x1 - x0, y1 - y0
        box_size = max(w, h)
        if not s_info['closed']:
            if len(pts) == 2:
                two_pt_lines.append((s_idx, pts[0], pts[1], box_size, s_info))
                two_pt_line_ids.append(s_idx)
            elif 3 <= len(pts) <= 40:
                # 建筑尺寸的两种折线形态（国内样本实测）：
                # 1) U 形 4 点：界线+尺寸线+界线（僧寮/配殿，层 '0'）；
                # 2) 多点共线链式尺寸线：一条折线串联全部轴线（易门，AXIS 层，
                #    最多 32 点），相邻段共享斜线。
                # 两者均为全水平/竖直分段，分解为线段入池后斜线配对与
                # 尺寸线/界线吸收才能命中；同一 s_idx 的多段吸收时整笔划入
                # DIMENSION 匿名块，几何不丢失。要求至少一段 >= 8.5pt，
                # 排除 SHX 字形等小折线被分解污染候选池。
                seg_entries = []
                max_seg = 0.0
                all_axis_aligned = True
                for k in range(len(pts) - 1):
                    sdx = pts[k + 1][0] - pts[k][0]
                    sdy = pts[k + 1][1] - pts[k][1]
                    seg_len = math.hypot(sdx, sdy)
                    if seg_len < 0.8:
                        continue
                    if abs(sdx) > 0.05 and abs(sdy) > 0.05:
                        all_axis_aligned = False
                        break
                    max_seg = max(max_seg, seg_len)
                    seg_entries.append((pts[k], pts[k + 1], seg_len))
                if all_axis_aligned and seg_entries and max_seg >= 8.5:
                    for sp0, sp1, seg_len in seg_entries:
                        two_pt_lines.append((s_idx, sp0, sp1, seg_len, s_info))
                        two_pt_line_ids.append(s_idx)
                elif len(pts) <= 6 and box_size > typical_arrow_len * 0.8:
                    simp = simplify_collinear_pts(pts, tol=1e-2)
                    if len(simp) == 2:
                        two_pt_lines.append((s_idx, simp[0], simp[1], box_size, s_info))
                        two_pt_line_ids.append(s_idx)
        elif len(pts) == 3 and _is_tick_candidate_layer(s_info['layer']):
            # 建筑斜线端点：闭合细长三角形轮廓 → 轴线段入池（原轮廓由
            # tick['outline'] 保留，写回匿名块为 SOLID）
            tick_axis = _thin_triangle_tick_axis(pts)
            if tick_axis is not None:
                apex, base_mid, axis_len = tick_axis
                two_pt_lines.append((s_idx, apex, base_mid, axis_len, s_info))
                two_pt_line_ids.append(s_idx)
            elif box_size > typical_arrow_len * 0.35:
                col_pair = is_degenerate_collinear_loop(pts, tol=max(0.025 * typical_arrow_len, 0.04))
                if col_pair is not None:
                    two_pt_lines.append((s_idx, col_pair[0], col_pair[1], box_size, s_info))
                    two_pt_line_ids.append(s_idx)
        elif 3 <= len(pts) <= 6 and box_size > typical_arrow_len * 0.35:
            col_pair = is_degenerate_collinear_loop(pts, tol=max(0.025 * typical_arrow_len, 0.04))
            if col_pair is not None:
                two_pt_lines.append((s_idx, col_pair[0], col_pair[1], box_size, s_info))
                two_pt_line_ids.append(s_idx)
        # 放宽短笔画下限至 0.03 * alen，避免丢弃小数点、短撇/短点等中文 SHX 笔画
        if 0.03 * typical_arrow_len <= box_size <= max_char_size:
            if len(pts) == 2 and box_size > typical_arrow_len * 1.6:
                long_segments.append((s_idx, s_info))
            else:
                short_strokes.append((s_idx, x0, y0, x1, y1, s_info))
                short_stroke_ids.append(s_idx)
        elif box_size > max_char_size:
            long_segments.append((s_idx, s_info))

    # 平行四边形实心斜线（solids_pt 中，郑州厂房报建图实测）入池
    for _layer, _aci, _pts, _spos in solids_pt:
        if len(_pts) == 4 and _is_tick_candidate_layer(_layer):
            _axis = _parallelogram_tick_axis(_pts)
            if _axis is not None:
                two_pt_lines.append((_spos, _axis[0], _axis[1], _axis[2],
                                     {'layer': _layer, 'aci': _aci, 'pts': list(_pts), 'closed': True}))
                two_pt_line_ids.append(_spos)
    _order = sorted(range(len(two_pt_lines)), key=lambda i: two_pt_lines[i][0])
    two_pt_lines = [two_pt_lines[i] for i in _order]
    two_pt_line_ids = [two_pt_line_ids[i] for i in _order]

    # 识别建筑/给排水斜线（45° 短划）尺寸端点对，并纳入统一尺寸组装管线
    tick_pairs = [] if source_schematic else _detect_architectural_tick_pairs(two_pt_lines, used_stroke_indices)
    if tick_pairs:
        dim_pairs.extend(tick_pairs)
        dim_pairs.sort(key=lambda pair: min(pair[0]['stream_pos'], pair[1]['stream_pos']))
        if not arrows:
            typical_arrow_len = _estimate_typical_arrow_len(dim_pairs, angular_pairs, arrows, pdf_texts_pt, all_strokes_pt)

    def stream_dist_to_range(s_idx, s_start, s_end):
        if s_idx < s_start:
            return s_start - s_idx
        if s_idx > s_end:
            return s_idx - s_end
        return 0

    def is_spatially_near_pair(pt_xy, pair_tuple, margin_pt):
        pa1, pa2 = pair_tuple
        pmx = 0.5 * (pa1['tip'][0] + pa2['tip'][0])
        pmy = 0.5 * (pa1['tip'][1] + pa2['tip'][1])
        p_span = math.hypot(pa2['tip'][0] - pa1['tip'][0], pa2['tip'][1] - pa1['tip'][1])
        return math.hypot(pt_xy[0] - pmx, pt_xy[1] - pmy) <= 0.65 * p_span + margin_pt

    assembled_dims_pt = []
    scale_ratios = []
    # Preserve source ordering and original match priority while avoiding
    # rescanning every text object for every arrow pair.
    text_stream_order = sorted(range(len(pdf_texts_pt)), key=lambda j: pdf_texts_pt[j]['stream_pos'])
    text_stream_values = [pdf_texts_pt[j]['stream_pos'] for j in text_stream_order]
    def texts_in_stream(start, end, margin):
        lo = bisect_left(text_stream_values, start - margin)
        hi = bisect_right(text_stream_values, end + margin)
        return ((j, pdf_texts_pt[j]) for j in sorted(text_stream_order[lo:hi]))

    # Mechanical pages declaring one small metric scale do not supply
    # sufficient evidence for blank sketch/section strokes to become
    # architectural tick dimensions. Multi-scale and architectural sheets
    # retain the original path; unknown local geometry is not rescaled.
    mechanical_tick_scale = None
    # Source title blocks explicitly declaring metric dimensions and warning
    # against scaling allow conservative cleanup even on 1:10 detail sheets.
    metric_mechanical_title = (
        "DIMENSIONS ARE IN MILLIMETERS" in source_title_text and
        "DO NOT SCALE DRAWING" in source_title_text
    )
    if len(explicit_scales) == 1 and 0.05 <= explicit_scales[0]['factor'] <= 5.0:
        mechanical_tick_scale = explicit_scales[0]['factor'] * (25.4 / 72.0)


    # A SolidWorks PDF may emit every label before a single batch of arrow
    # solids. In that case a source-stream window is not valid evidence.
    # Index direct numeric text values and original two-point line endpoints;
    # the spatial fallback below requires a line connecting the exact tips.
    verified_numeric_texts = []
    verified_line_grid = None
    if mechanical_tick_scale is not None:
        verified_numeric_texts = sorted(
            (v, j) for j, t in enumerate(pdf_texts_pt)
            if (v := parse_dimension_numeric_value(t.get('text'))) is not None
        )
        verified_line_grid = SpatialGrid2D(cell_size=24.0)
        for j, (_, p0, p1, length, info) in enumerate(two_pt_lines):
            if length > 1e-3 and len(info.get('pts') or ()) == 2 and not info.get('closed'):
                verified_line_grid.insert_point(p0, j)
                verified_line_grid.insert_point(p1, j)
    verified_numeric_values = [v for v, _ in verified_numeric_texts]

    # A. 组装所有 2-Arrow 线性/对齐/直径尺寸标注（使用 bisect 按流位置区间精准检索，避免 O(M*N) 全表扫描）
    for p_idx, (a1_orig, a2_orig) in enumerate(dim_pairs):
        stream_start = min(a1_orig['stream_pos'], a2_orig['stream_pos'])
        stream_end = max(a1_orig['stream_pos'], a2_orig['stream_pos'])
        prev_s_start = min(dim_pairs[p_idx - 1][0]['stream_pos'], dim_pairs[p_idx - 1][1]['stream_pos']) if p_idx > 0 else -9999
        prev_s_end = max(dim_pairs[p_idx - 1][0]['stream_pos'], dim_pairs[p_idx - 1][1]['stream_pos']) if p_idx > 0 else -9999
        next_s_start = min(dim_pairs[p_idx + 1][0]['stream_pos'], dim_pairs[p_idx + 1][1]['stream_pos']) if p_idx + 1 < len(dim_pairs) else 999999
        next_s_end = max(dim_pairs[p_idx + 1][0]['stream_pos'], dim_pairs[p_idx + 1][1]['stream_pos']) if p_idx + 1 < len(dim_pairs) else 999999

        a1, a2 = a1_orig, a2_orig
        t1, t2 = a1['tip'], a2['tip']
        if (abs(t2[0] - t1[0]) >= abs(t2[1] - t1[1]) and t1[0] > t2[0]) or \
           (abs(t2[0] - t1[0]) < abs(t2[1] - t1[1]) and t1[1] > t2[1]):
            a1, a2 = a2, a1
            t1, t2 = a1['tip'], a2['tip']

        dist_pt = math.hypot(t2[0] - t1[0], t2[1] - t1[1])
        mx, my = 0.5 * (t1[0] + t2[0]), 0.5 * (t1[1] + t2[1])
        dx, dy = t2[0] - t1[0], t2[1] - t1[1]
        is_horiz = abs(dx) >= abs(dy)
        dim_angle = math.degrees(math.atan2(dy, dx)) % 180.0
        if abs(dim_angle) < 1.5 or abs(dim_angle - 180.0) < 1.5:
            dim_angle = 0.0
        elif abs(dim_angle - 90.0) < 1.5:
            dim_angle = 90.0
        text_angle = 0.0 if is_horiz else 90.0
        def _axial_diff(a, b):
            # 轴向角差（模180°）：-90° 与 90° 同轴，差为0；输出仍保留原符号
            d = abs((a - b) % 180.0)
            return 180.0 - d if d > 90.0 else d
        ux, uy = dx / dist_pt, dy / dist_pt
        nx, ny = -uy, ux
        alen = 0.5 * (a1['length'] + a2['length'])

        is_tick_pair = bool(a1.get('is_tick') and a2.get('is_tick'))
        tick_s_ids = {a1.get('tick_s_idx'), a2.get('tick_s_idx')} if is_tick_pair else set()
        # 链式尺寸共享端点：同层相邻段与本段共用一个斜线/箭头端点且共线，
        # 该端点即文字簇边界（防跨段吞数字粘连，如 '4006006'）；孤立尺寸
        # 无共享端点，标签宽于段距时不设界、不截断。
        chain_shared_left = False
        chain_shared_right = False
        if dist_pt > 1e-6:
            for q_idx, (q1, q2) in enumerate(dim_pairs):
                if q_idx == p_idx or q1['layer'] != a1['layer']:
                    continue
                for q_tip, q_other in ((q1['tip'], q2['tip']),
                                       (q2['tip'], q1['tip'])):
                    perp_q = abs((q_other[0] - t1[0]) * nx
                                 + (q_other[1] - t1[1]) * ny)
                    if perp_q > max(1.0, 0.2 * alen):
                        continue
                    proj_q = ((q_other[0] - t1[0]) * ux
                              + (q_other[1] - t1[1]) * uy)
                    if (math.hypot(q_tip[0] - t1[0], q_tip[1] - t1[1]) <= 1.2
                            and proj_q < -1.0):
                        chain_shared_left = True
                    elif (math.hypot(q_tip[0] - t2[0], q_tip[1] - t2[1]) <= 1.2
                            and proj_q > dist_pt + 1.0):
                        chain_shared_right = True
        # 斜线尺寸放宽流窗口：链式尺寸线整条折线只出现一次，流位置可离
        # 后续段斜线数十个笔画（易门实测链长 30~60）
        line_win = 90 if is_tick_pair else 10

        dim_line_segs = []
        ext1_candidates = []
        ext2_candidates = []

        lo_l = bisect_left(two_pt_line_ids, stream_start - line_win)
        hi_l = bisect_right(two_pt_line_ids, stream_end + line_win)
        for l_idx, p0, p1, l_len, l_info in two_pt_lines[lo_l:hi_l]:
            if l_idx in tick_s_ids or l_len < 1e-3:
                continue
            if l_idx in used_stroke_indices:
                # 链式尺寸线是整条多点共线折线、被相邻段共享：首段吸收后
                # 其余段仍须能引用同一笔画的对应分段，否则整链只剩一段。
                # 仅放行斜线尺寸引用已吸收的水平/竖直分解分段，几何在各
                # DIMENSION 匿名块中各保留一份（与原图每段都有尺寸线一致）。
                if not (
                    is_tick_pair
                    and len(l_info.get('pts') or []) >= 3
                    and (abs(p1[0] - p0[0]) <= 0.05 or abs(p1[1] - p0[1]) <= 0.05)
                ):
                    continue
            if l_info['layer'] != a1['layer'] and not (is_tick_pair and l_info['layer'] == '0' and l_info['aci'] == a1['aci']):
                continue
            d_curr = stream_dist_to_range(l_idx, stream_start, stream_end)
            if d_curr > line_win:
                continue
            # 共享分解分段（链式尺寸线/U 形界线）几何精确匹配时豁免流竞争：
            # 其流位置天然更靠近链首段，按流距离归属会误杀后续段
            shared_seg = False
            if is_tick_pair and len(l_info.get('pts') or []) >= 3 and (
                abs(p1[0] - p0[0]) <= 0.05 or abs(p1[1] - p0[1]) <= 0.05
            ):
                _vx, _vy = (p1[0] - p0[0]) / l_len, (p1[1] - p0[1]) / l_len
                _dot = abs(_vx * ux + _vy * uy)
                if _dot > 0.99:
                    _perp = abs((p0[0] - t1[0]) * nx + (p0[1] - t1[1]) * ny)
                    _pr0 = (p0[0] - t1[0]) * ux + (p0[1] - t1[1]) * uy
                    _pr1 = (p1[0] - t1[0]) * ux + (p1[1] - t1[1]) * uy
                    shared_seg = (
                        _perp <= alen * 0.35
                        and min(_pr0, _pr1) >= -alen * 1.5
                        and max(_pr0, _pr1) <= dist_pt + alen * 1.5
                    )
                elif _dot < 0.1:
                    _upos = 0.5 * (
                        (p0[0] - t1[0]) * ux + (p0[1] - t1[1]) * uy
                        + (p1[0] - t1[0]) * ux + (p1[1] - t1[1]) * uy
                    )
                    _n0 = (p0[0] - t1[0]) * nx + (p0[1] - t1[1]) * ny
                    _n1 = (p1[0] - t1[0]) * nx + (p1[1] - t1[1]) * ny
                    shared_seg = (
                        min(_n0, _n1) - alen * 0.6 <= 0.0 <= max(_n0, _n1) + alen * 0.6
                        and (abs(_upos) <= alen * 0.45 or abs(_upos - dist_pt) <= alen * 0.45)
                    )
            l_mid = (0.5 * (p0[0] + p1[0]), 0.5 * (p0[1] + p1[1]))
            d_prev = (
                stream_dist_to_range(l_idx, prev_s_start, prev_s_end)
                if (p_idx > 0 and dim_pairs[p_idx - 1][0]['layer'] == a1['layer']
                    and is_spatially_near_pair(l_mid, dim_pairs[p_idx - 1], alen * 8.0))
                else 999999
            )
            d_next = (
                stream_dist_to_range(l_idx, next_s_start, next_s_end)
                if (p_idx + 1 < len(dim_pairs) and dim_pairs[p_idx + 1][0]['layer'] == a1['layer']
                    and is_spatially_near_pair(l_mid, dim_pairs[p_idx + 1], alen * 8.0))
                else 999999
            )
            if not shared_seg and (d_curr > d_prev or d_curr >= d_next):
                continue

            vx, vy = (p1[0] - p0[0]) / l_len, (p1[1] - p0[1]) / l_len
            dot_u = abs(vx * ux + vy * uy)

            if dot_u > 0.99:
                perp_dist = abs((p0[0] - t1[0]) * nx + (p0[1] - t1[1]) * ny)
                if perp_dist <= alen * 0.35:
                    proj0 = (p0[0] - t1[0]) * ux + (p0[1] - t1[1]) * uy
                    proj1 = (p1[0] - t1[0]) * ux + (p1[1] - t1[1]) * uy
                    pmin, pmax = min(proj0, proj1), max(proj0, proj1)
                    if pmin >= -alen * 4.5 and pmax <= dist_pt + alen * 4.5:
                        dim_line_segs.append((l_idx, p0, p1))
            elif dot_u < 0.1:
                u_pos = 0.5 * ((p0[0] - t1[0]) * ux + (p0[1] - t1[1]) * uy + (p1[0] - t1[0]) * ux + (p1[1] - t1[1]) * uy)
                n0 = (p0[0] - t1[0]) * nx + (p0[1] - t1[1]) * ny
                n1 = (p1[0] - t1[0]) * nx + (p1[1] - t1[1]) * ny
                nmin, nmax = min(n0, n1), max(n0, n1)
                if nmin - alen * 0.6 <= 0.0 <= nmax + alen * 0.6:
                    # For a very short dimension both endpoint windows
                    # overlap. Assign the actual closest tip, not always t1.
                    e1, e2 = abs(u_pos), abs(u_pos - dist_pt)
                    if e1 <= e2 and e1 <= alen * 0.45:
                        ext1_candidates.append((l_idx, p0, p1, d_curr, e1))
                    elif e2 < e1 and e2 <= alen * 0.45:
                        ext2_candidates.append((l_idx, p0, p1, d_curr, e2))

        ext_segs = []
        defpoint1, defpoint2 = t1, t2
        if ext1_candidates:
            ext1_candidates.sort(key=lambda x: (x[3], x[4]))
            for cand in ext1_candidates:
                ext_segs.append((cand[0], cand[1], cand[2]))
            best_e1 = ext1_candidates[0]
            d_p0 = math.hypot(best_e1[1][0] - t1[0], best_e1[1][1] - t1[1])
            d_p1 = math.hypot(best_e1[2][0] - t1[0], best_e1[2][1] - t1[1])
            defpoint1 = best_e1[1] if d_p0 >= d_p1 else best_e1[2]

        if ext2_candidates:
            ext2_candidates.sort(key=lambda x: (x[3], x[4]))
            for cand in ext2_candidates:
                ext_segs.append((cand[0], cand[1], cand[2]))
            best_e2 = ext2_candidates[0]
            d_p0 = math.hypot(best_e2[1][0] - t2[0], best_e2[1][1] - t2[1])
            d_p1 = math.hypot(best_e2[2][0] - t2[0], best_e2[2][1] - t2[1])
            defpoint2 = best_e2[1] if d_p0 >= d_p1 else best_e2[2]

        def _pt_on_dim_line(pt):
            proj = (pt[0] - t1[0]) * ux + (pt[1] - t1[1]) * uy
            perp = abs((pt[0] - t1[0]) * nx + (pt[1] - t1[1]) * ny)
            return (-0.35 * alen <= proj <= dist_pt + 0.35 * alen) and (perp <= 0.28 * alen)

        extra_shelf_pts = []
        for s_idx in range(max(0, stream_start - line_win), min(len(all_strokes_pt), stream_end + line_win + 1)):
            if s_idx in used_stroke_indices:
                continue
            st = all_strokes_pt[s_idx]
            if st['layer'] == a1['layer'] and 3 <= len(st['pts']) <= 4 and not st['closed']:
                pts = st['pts']
                pxs = [p[0] for p in pts]
                pys = [p[1] for p in pts]
                span = max(max(pxs) - min(pxs), max(pys) - min(pys))
                if span <= 1.2 * alen:
                    continue
                near_ep = (
                    dist_to_arrow(pts[0], a1) <= alen * 0.25 or dist_to_arrow(pts[0], a2) <= alen * 0.25 or
                    dist_to_arrow(pts[-1], a1) <= alen * 0.25 or dist_to_arrow(pts[-1], a2) <= alen * 0.25
                )
                on_dl_0 = _pt_on_dim_line(pts[0]) and abs((pts[-1][0] - t1[0]) * nx + (pts[-1][1] - t1[1]) * ny) > 0.55 * alen
                on_dl_1 = _pt_on_dim_line(pts[-1]) and abs((pts[0][0] - t1[0]) * nx + (pts[0][1] - t1[1]) * ny) > 0.55 * alen
                if near_ep or on_dl_0 or on_dl_1:
                    for k_seg in range(len(pts) - 1):
                        dim_line_segs.append((s_idx, pts[k_seg], pts[k_seg + 1]))
                    extra_shelf_pts.extend(pts)

        pending_stroke_indices = set(tick_s_ids)
        for l_idx, _, _ in dim_line_segs:
            pending_stroke_indices.add(l_idx)
        for l_idx, _, _ in ext_segs:
            pending_stroke_indices.add(l_idx)
        pending_pdf_text_indices = set()

        matched_pdf_texts = []
        for t_idx, pt_item in texts_in_stream(stream_start, stream_end, 6):
            if t_idx in used_pdf_text_indices or _angular_label_value(pt_item.get('text')) is not None:
                continue
            if pt_item['layer'] != a1['layer'] and not ("DIM" in pt_item['layer'] and "DIM" in a1['layer']):
                continue
            t_spos = pt_item['stream_pos']
            d_curr = stream_dist_to_range(t_spos, stream_start, stream_end)
            if d_curr <= 6:
                tcx, tcy = pt_item['cx'], pt_item['cy']
                d_prev = (
                    stream_dist_to_range(t_spos, prev_s_start, prev_s_end)
                    if (p_idx > 0 and is_spatially_near_pair((tcx, tcy), dim_pairs[p_idx - 1], alen * 6.0))
                    else 999999
                )
                d_next = (
                    stream_dist_to_range(t_spos, next_s_start, next_s_end)
                    if (p_idx + 1 < len(dim_pairs) and is_spatially_near_pair((tcx, tcy), dim_pairs[p_idx + 1], alen * 6.0))
                    else 999999
                )
                if d_curr <= d_prev and d_curr < d_next:
                    along = abs((tcx - mx) * ux + (tcy - my) * uy)
                    perp = abs((tcx - mx) * nx + (tcy - my) * ny)
                    near_extra = any(math.hypot(tcx - ep[0], tcy - ep[1]) <= alen * 6.0 for ep in extra_shelf_pts)
                    angle_ok = _axial_diff(pt_item['angle'], text_angle) <= 15.0 or near_extra or dist_pt <= alen * 3.5
                    if angle_ok and ((along <= 0.75 * dist_pt + alen * 6.0 and perp <= alen * 2.8) or near_extra):
                        matched_pdf_texts.append((t_idx, pt_item))

        _spatial_fallback = False
        _verified_spatial_fallback = False
        if not matched_pdf_texts:
            # 空间位置优先的回退匹配：内容流顺序（stream_pos）会因笔画拆分/出图软件
            # 差异而漂移（实测尺寸文字比箭头早 9-24 个位置，超出 <=6 窗口导致
            # DIMENSION 大面积丢失）。回退时以空间邻近为主、stream 距离为辅，
            # 仅接受可解析数值的尺寸文字，避免把说明文字误配为尺寸。
            _cands = []
            for t_idx, pt_item in texts_in_stream(stream_start, stream_end, 30):
                if t_idx in used_pdf_text_indices:
                    continue
                if parse_dimension_numeric_value(pt_item['text']) is None:
                    continue
                if _axial_diff(pt_item['angle'], text_angle) > 15.0 and dist_pt > alen * 3.5:
                    continue
                tcx, tcy = pt_item['cx'], pt_item['cy']
                along = abs((tcx - mx) * ux + (tcy - my) * uy)
                perp = abs((tcx - mx) * nx + (tcy - my) * ny)
                if along <= 0.75 * dist_pt + alen * 6.0 and perp <= alen * 1.8:
                    d_stream = stream_dist_to_range(pt_item['stream_pos'], stream_start, stream_end)
                    if d_stream <= 30:
                        _cands.append((perp / max(alen, 1e-6) + d_stream * 0.01, t_idx, pt_item))
            if _cands:
                _cands.sort(key=lambda x: x[0])
                matched_pdf_texts = [(_cands[0][1], _cands[0][2])]
                _spatial_fallback = True

        # Strongly verified spatial fallback for batch-ordered PDF content.
        # Never invent a dimension or promote a bare tick: require direct
        # same-layer source numeric text, same axis, one declared metric
        # scale, a real source line touching BOTH arrow tips, and a unique
        # nearby text candidate. Other original strokes stay unconsumed.
        if (not matched_pdf_texts and not is_tick_pair and
                verified_line_grid is not None):
            expected = dist_pt * mechanical_tick_scale
            tolerance = max(0.03, expected * 0.005)
            lo = bisect_left(verified_numeric_values, expected - tolerance)
            hi = bisect_right(verified_numeric_values, expected + tolerance)
            candidates = []
            for _, j in verified_numeric_texts[lo:hi]:
                t = pdf_texts_pt[j]
                if j in used_pdf_text_indices or t['layer'] != a1['layer']:
                    continue
                if _axial_diff(t['angle'], text_angle) > 8.0:
                    continue
                along = abs((t['cx'] - mx) * ux + (t['cy'] - my) * uy)
                perp = abs((t['cx'] - mx) * nx + (t['cy'] - my) * ny)
                txt_span = math.hypot(t['end_x'] - t['x'], t['end_y'] - t['y'])
                if perp > 0.95 * alen or along > 0.5 * dist_pt + 6.0 * alen + 0.5 * txt_span:
                    continue
                candidates.append((perp / alen + along / max(dist_pt, 4.0 * alen) * 0.15, j, t))
            candidates.sort(key=lambda r: (r[0], r[1]))
            # A near-tie may be a neighbouring repeated or chain dimension.
            if candidates and (len(candidates) == 1 or candidates[1][0] - candidates[0][0] >= 0.25):
                endpoint_tol = max(0.15, alen * 0.08)
                full_lines = []
                for j in sorted(verified_line_grid.query_radius(t1[0], t1[1], endpoint_tol)):
                    idx, p0, p1, _, info = two_pt_lines[j]
                    if idx in used_stroke_indices or info['layer'] != a1['layer']:
                        continue
                    if min(max(math.dist(p0, t1), math.dist(p1, t2)),
                           max(math.dist(p1, t1), math.dist(p0, t2))) <= endpoint_tol:
                        full_lines.append((idx, p0, p1))
                # Only the exact connecting source line(s) are consumed.
                # Release speculative local stroke matches; independent
                # geometry is retained instead of reconstructed from guesses.
                if full_lines:
                    pending_stroke_indices.difference_update(
                        {i for i, _, _ in dim_line_segs} - {i for i, _, _ in ext_segs}
                    )
                    dim_line_segs = full_lines
                    pending_stroke_indices.update(i for i, _, _ in full_lines)
                    matched_pdf_texts = [(candidates[0][1], candidates[0][2])]
                    _spatial_fallback = True
                    _verified_spatial_fallback = True

        # A blank tick on a known mechanical-scale sheet cannot safely
        # be interpreted as a dimension. Do not infer its value via OCR,
        # and leave the original marks available for geometry output.
        if is_tick_pair and mechanical_tick_scale is not None and not matched_pdf_texts:
            continue
        if source_site_plan and not matched_pdf_texts:
            site_rejected += 1
            continue

        txt = ""
        text_bbox = (mx - alen, my + 0.2 * alen, mx + alen, my + 1.2 * alen)
        extra_block_texts = []
        dim_text_strokes_pt = []

        if matched_pdf_texts:
            def dim_text_priority(item):
                _, pt_it = item
                ang_diff = 0 if _axial_diff(pt_it['angle'], text_angle) <= 12.0 else 1
                is_tol_only = 1 if (pt_it['text'].startswith(('+', '-')) or pt_it['text'] == '0') else 0
                not_num_dim = 0 if parse_dimension_numeric_value(pt_it['text']) is not None else 1
                dist_m = math.hypot(pt_it['cx'] - mx, pt_it['cy'] - my)
                return (ang_diff, is_tol_only, not_num_dim, dist_m)

            matched_pdf_texts.sort(key=dim_text_priority)
            main_idx, main_t = matched_pdf_texts[0]
            pending_pdf_text_indices.add(main_idx)
            txt = main_t['text']
            text_angle = main_t['angle']
            tx0 = min(main_t['x'], main_t['end_x'])
            ty0 = min(main_t['y'], main_t['end_y'])
            tx1 = max(main_t['x'], main_t['end_x']) + (main_t['font_h'] if abs(abs(text_angle) - 90.0) < 10 else 0.0)
            ty1 = max(main_t['y'], main_t['end_y']) + (main_t['font_h'] if abs(text_angle) < 10 else 0.0)
            text_bbox = (tx0, ty0, tx1, ty1)
            for sub_idx, sub_t in matched_pdf_texts[1:]:
                stxt = sub_t['text'].strip()
                if abs(sub_t['angle'] - main_t['angle']) <= 10.0 and sub_t['font_h'] <= main_t['font_h'] * 0.90 and (
                    stxt in ('0', '+0', '-0') or _RE_TOL_NUM.match(stxt)
                ) and math.hypot(sub_t['cx'] - main_t['cx'], sub_t['cy'] - main_t['cy']) <= main_t['font_h'] * 2.5:
                    pending_pdf_text_indices.add(sub_idx)
                    extra_block_texts.append(sub_t)
            lo_l2 = bisect_left(two_pt_line_ids, stream_start - 6)
            hi_l2 = bisect_right(two_pt_line_ids, stream_end + 6)
            for l_idx, p0, p1, l_len, l_info in ([] if _verified_spatial_fallback else two_pt_lines[lo_l2:hi_l2]):
                if l_idx not in used_stroke_indices and l_idx not in pending_stroke_indices and l_info['layer'] == a1['layer']:
                    if stream_dist_to_range(l_idx, stream_start, stream_end) <= 6:
                        if math.hypot(0.5 * (p0[0] + p1[0]) - main_t['cx'], 0.5 * (p0[1] + p1[1]) - main_t['cy']) <= alen * 4.0:
                            dim_line_segs.append((l_idx, p0, p1))
                            pending_stroke_indices.add(l_idx)
        else:
            local_multi_pt_strokes = []
            local_two_pt_strokes = []
            lo_s = bisect_left(short_stroke_ids, stream_start - 14)
            hi_s = bisect_right(short_stroke_ids, stream_end + 14)
            for s_idx, sx0, sy0, sx1, sy1, s_info in short_strokes[lo_s:hi_s]:
                if s_idx in used_stroke_indices or s_idx in pending_stroke_indices or s_info['layer'] != a1['layer']:
                    continue
                # 斜线三角（含链式共享/重复绘制的斜线）不是字形，禁止进入
                # 尺寸文字簇，否则会被识别成 '7'/'L' 并吞掉真实数字
                if (
                    is_tick_pair
                    and s_info.get('closed')
                    and len(s_info.get('pts') or []) == 3
                    and _thin_triangle_tick_axis(s_info['pts']) is not None
                ):
                    continue
                d_curr = stream_dist_to_range(s_idx, stream_start, stream_end)
                if d_curr > 14:
                    continue
                scx, scy = 0.5 * (sx0 + sx1), 0.5 * (sy0 + sy1)
                along = abs((scx - mx) * ux + (scy - my) * uy)
                perp = abs((scx - mx) * nx + (scy - my) * ny)
                near_extra = any(math.hypot(scx - ep[0], scy - ep[1]) <= alen * 6.0 for ep in extra_shelf_pts)
                if is_tick_pair:
                    # 建筑尺寸数字居中于中点上方/侧方，空间范围收紧；
                    # 流竞争会误杀尾数字（'3900'→'39'），斜线尺寸不参与
                    if not (along <= 0.55 * dist_pt + alen * 2.5 and perp <= alen * 3.2):
                        continue
                    if len(s_info['pts']) >= 3:
                        local_multi_pt_strokes.append((s_idx, sx0, sy0, sx1, sy1, s_info))
                    else:
                        local_two_pt_strokes.append((s_idx, sx0, sy0, sx1, sy1, s_info))
                    continue
                if near_extra or (along <= 0.75 * dist_pt + alen * 9.5 and perp <= alen * 5.0):
                    d_prev = (
                        stream_dist_to_range(s_idx, prev_s_start, prev_s_end)
                        if (p_idx > 0 and dim_pairs[p_idx - 1][0]['layer'] == a1['layer']
                            and is_spatially_near_pair((scx, scy), dim_pairs[p_idx - 1], alen * 6.0))
                        else 999999
                    )
                    d_next = (
                        stream_dist_to_range(s_idx, next_s_start, next_s_end)
                        if (p_idx + 1 < len(dim_pairs) and dim_pairs[p_idx + 1][0]['layer'] == a1['layer']
                            and is_spatially_near_pair((scx, scy), dim_pairs[p_idx + 1], alen * 6.0))
                        else 999999
                    )
                    if d_curr <= d_prev and d_curr < d_next:
                        if len(s_info['pts']) >= 3:
                            local_multi_pt_strokes.append((s_idx, sx0, sy0, sx1, sy1, s_info))
                        else:
                            local_two_pt_strokes.append((s_idx, sx0, sy0, sx1, sy1, s_info))

            cluster = []
            if local_multi_pt_strokes:
                # 若存在引出横架（如 24XØ30 / 20XØ25 / 150），优先选离标注中点或引出架最近的笔画作为种子并沿同行传递聚合
                if is_tick_pair:
                    # 建筑尺寸数字居中于尺寸线中点附近；流顺序首笔画常是
                    # 相邻段数字/符号，种子取离中点最近者
                    seed = min(
                        local_multi_pt_strokes,
                        key=lambda c: math.hypot(
                            0.5 * (c[1] + c[3]) - mx, 0.5 * (c[2] + c[4]) - my
                        ),
                    )
                else:
                    seed = local_multi_pt_strokes[0]
                # 种子落在链式边界外说明本段无居中标签（邻段数字更靠近
                # 中点），宁可无文字由测量值回填，也不误绑邻段数字
                if _stroke_crosses_chain_boundary(
                        seed, t1, ux, uy, dist_pt,
                        chain_shared_left, chain_shared_right):
                    seed = None
                cluster = [seed] if seed is not None else []
                remaining_m = [c for c in local_multi_pt_strokes if c is not seed] \
                    if seed is not None else []
                changed = bool(cluster)
                while changed:
                    changed = False
                    c_x0 = min(c[1] for c in cluster)
                    c_y0 = min(c[2] for c in cluster)
                    c_x1 = max(c[3] for c in cluster)
                    c_y1 = max(c[4] for c in cluster)
                    next_rem = []
                    for item in remaining_m:
                        base_diff = abs(item[2] - seed[2]) if is_horiz else abs(item[1] - seed[1])
                        gap = max(0.0, max(item[1], c_x0) - min(item[3], c_x1)) if is_horiz else \
                              max(0.0, max(item[2], c_y0) - min(item[4], c_y1))
                        if base_diff <= alen * 0.55 and gap <= alen * 1.6 and not \
                                _stroke_crosses_chain_boundary(
                                    item, t1, ux, uy, dist_pt,
                                    chain_shared_left, chain_shared_right):
                            cluster.append(item)
                            changed = True
                        else:
                            next_rem.append(item)
                    remaining_m = next_rem

                if cluster:
                    c_x0, c_y0 = min(c[1] for c in cluster), min(c[2] for c in cluster)
                    c_x1, c_y1 = max(c[3] for c in cluster), max(c[4] for c in cluster)
                    c_h = (c_y1 - c_y0) if is_horiz else (c_x1 - c_x0)
                else:
                    c_x0 = c_y0 = c_x1 = c_y1 = c_h = 0.0
                for item in local_two_pt_strokes if cluster else []:
                    if _stroke_crosses_chain_boundary(
                            item, t1, ux, uy, dist_pt,
                            chain_shared_left, chain_shared_right):
                        continue
                    iw, ih = item[3] - item[1], item[4] - item[2]
                    if max(iw, ih) <= max(c_h * 1.65, alen * 1.5):
                        if is_horiz and abs(0.5 * (item[2] + item[4]) - 0.5 * (c_y0 + c_y1)) <= c_h * 0.6 and \
                           (c_x0 - c_h * 0.8 <= 0.5 * (item[1] + item[3]) <= c_x1 + c_h * 1.65):
                            cluster.append(item)
                        elif not is_horiz and abs(0.5 * (item[1] + item[3]) - 0.5 * (c_x0 + c_x1)) <= c_h * 0.6 and \
                             (c_y0 - c_h * 0.8 <= 0.5 * (item[2] + item[4]) <= c_y1 + c_h * 1.65):
                            cluster.append(item)
            elif len(local_two_pt_strokes) >= 2:
                # 兼容纯 2 点直线笔画构成的 SHX 尺寸数字（如 11 / 17 / 41 / 74）
                sub_clusters = _cluster_shx_strokes_fast(local_two_pt_strokes, alen)
                best_sc = None
                best_d = float('inf')
                for scx0, scy0, scx1, scy1, sc_items in sub_clusters:
                    sc_items = [
                        it for it in sc_items
                        if not _stroke_crosses_chain_boundary(
                            it, t1, ux, uy, dist_pt,
                            chain_shared_left, chain_shared_right)
                    ]
                    if len(sc_items) >= 2:
                        d_m = math.hypot(0.5 * (scx0 + scx1) - mx, 0.5 * (scy0 + scy1) - my)
                        if d_m < best_d:
                            best_d = d_m
                            best_sc = sc_items
                if best_sc:
                    cluster = best_sc

            if cluster:
                for c in cluster:
                    pending_stroke_indices.add(c[0])
                text_bbox = (
                    min(c[1] for c in cluster),
                    min(c[2] for c in cluster),
                    max(c[3] for c in cluster),
                    max(c[4] for c in cluster),
                )
                strokes_pt = [c[5]['pts'] for c in cluster]
                if fidelity_mode == "exact":
                    dim_text_strokes_pt = [
                        (
                            c[5]['layer'],
                            c[5]['aci'],
                            list(c[5]['pts']),
                            bool(c[5]['closed']),
                        )
                        for c in cluster
                    ]
                    topo_txt, topo_unc = recognizer.recognize_cluster(
                        strokes_pt, angle_deg=text_angle, allow_ocr=False
                    )
                    txt = topo_txt if (topo_txt and not topo_unc and "?" not in topo_txt) else ""
                else:
                    txt, _uncertain = recognizer.recognize_cluster(strokes_pt, angle_deg=text_angle)

        num_val = parse_dimension_numeric_value(txt)
        if source_site_plan:
            # Labels on the plan may be elevation levels, floor counts or
            # lengths in metres, not dimensions in the inferred mm model.
            # A suffix M belongs to a site-plan metre unit, not a threaded M
            # prefix; use its mm equivalent only for evidence, keep text.
            num_val = _site_plan_value_mm(txt)
            # Without explicit consistent mm scale evidence, retain literal
            # label and geometry instead of guessing or reusing the ratio.
            declared = float(explicit_scales[0]['factor']) * (25.4 / 72.0) if len(explicit_scales) == 1 else 0.0
            measured = _linear_definition_span_pt({
                'kind': 'ALIGNED' if is_tick_pair else 'LINEAR',
                'defpoint1': defpoint1, 'defpoint2': defpoint2, 'dim_angle_deg': dim_angle,
            }) or 0.0
            if (num_val is None or num_val <= 0 or declared <= 0 or measured <= 0
                    or abs(num_val - measured * declared) > max(0.05, num_val * 0.025)
                    or len(ext_segs) < 2):
                site_rejected += 1
                continue
        # An inferred outline-only number needs the *actual definition
        # points*, not merely the arrow-tip span, to agree with an
        # independent single sheet scale. Preserve mismatching source
        # strokes, rather than manufacturing a plausible-looking number.
        # Native text and true multi/local-scale labels are not changed.
        if (not source_site_plan and fidelity_mode == 'exact' and not matched_pdf_texts
                and len(explicit_scales) == 1 and num_val is not None and num_val > 0):
            measured = _linear_definition_span_pt({
                'kind': 'ALIGNED' if is_tick_pair else 'LINEAR',
                'defpoint1': defpoint1, 'defpoint2': defpoint2, 'dim_angle_deg': dim_angle,
            })
            declared = float(explicit_scales[0]['factor']) * (25.4 / 72.0)
            if not _metric_value_matches(num_val, measured, declared):
                outline_scale_rejected += 1
                continue
        # A declared single mechanical-scale sheet supports numeric
        # measurements, not converting section letters, unknown OCR glyphs
        # or unsupported symbolic dimensions into misleading native DIMENSIONs.
        # The raw text and geometry have not yet been consumed here.
        if mechanical_tick_scale is not None and num_val is None:
            continue
        # On outline-only PDFs an OCR reading such as '?', '0', or 'M'
        # is not reliable numeric measurement evidence. Leave the original
        # strokes and arrows untouched instead of manufacturing a dimension.
        if fidelity_mode != "exact" and not matched_pdf_texts and txt.strip() and num_val is None:
            continue

        # 严格假阳性过滤：
        # 1) 建筑斜线尺寸必须有连接尺寸线，且必须有尺寸界线或可解析尺寸数值，禁止把孤立斜线符号/剖面线误拼成标注；
        # 2) 实心箭头尺寸若无尺寸线且无尺寸界线，且文字是明显非尺寸人名/纯说明词（如"程俊杰"），或不在纯标注层且无数值，则拒收。
        if is_tick_pair:
            if mechanical_tick_scale is not None:
                expected_mm = dist_pt * mechanical_tick_scale
                # Require actual extracted numeric text, and agreement
                # with the declared drawing scale. On disagreement the
                # original text and geometry remain editable separately.
                if num_val is None or abs(num_val - expected_mm) > max(0.05, expected_mm * 0.025):
                    continue
            if not dim_line_segs or (not ext_segs and num_val is None):
                continue
            if txt and _is_non_dimension_prose_text(txt) and not ext_segs:
                continue
        else:
            if not dim_line_segs and not ext_segs:
                if txt and _is_non_dimension_prose_text(txt):
                    continue
                if not is_pure_dim_or_text_layer(a1['layer']) and num_val is None:
                    continue

        used_stroke_indices.update(pending_stroke_indices)
        used_pdf_text_indices.update(pending_pdf_text_indices)
        if not is_tick_pair:
            used_solid_indices.add(a1['solid_id'])
            used_solid_indices.add(a2['solid_id'])

        if num_val is not None and dist_pt > 1e-2:
            scale_ratios.append(num_val / dist_pt)

        is_oblique_dim = (5.0 < dim_angle < 85.0) or (95.0 < dim_angle < 175.0)
        dim_kind = 'ALIGNED' if (is_tick_pair and is_oblique_dim) else 'LINEAR'

        assembled_dims_pt.append({
            'kind': dim_kind,
            'layer': a1['layer'],
            'aci': a1['aci'],
            't1': t1,
            't2': t2,
            'defpoint1': defpoint1,
            'defpoint2': defpoint2,
            'arrow1_pts': a1['pts'],
            'arrow2_pts': a2['pts'],
            'dim_lines': [(p0, p1) for _, p0, p1 in dim_line_segs] or [(t1, t2)],
            'ext_lines': [(p0, p1) for _, p0, p1 in ext_segs],
            'arcs': [],
            'text': txt,
            'text_bbox': text_bbox,
            'text_pos_direct': (main_t['x'], main_t['y'], main_t['font_h'] * 0.65) if matched_pdf_texts else None,
            'extra_texts': extra_block_texts,
            'text_strokes': dim_text_strokes_pt,
            'is_horiz': is_horiz,
            'dim_angle_deg': dim_angle,
            'angle_deg': text_angle,
            'dist_pt': dist_pt,
            'arrow_len_pt': alen,
            'is_arch_tick': is_tick_pair,
            'dimstyle': 'ARCH_TICK' if is_tick_pair else 'STANDARD',
            'spatial_fallback': _spatial_fallback,
            '_pending_strokes': sorted(pending_stroke_indices | a1.get('outline_strokes', set()) | a2.get('outline_strokes', set())),
            '_pending_solids': [a1['solid_id'], a2['solid_id']] if not is_tick_pair else [],
            '_pending_texts': sorted(pending_pdf_text_indices),
        })

    # B. 组装所有 2-Arrow 角度尺寸标注
    for a1, a2, (arc_s_idx, arc_fit) in angular_pairs:
        _, cx, cy, r, ang0, ang1 = arc_fit
        s_start = min(a1['stream_pos'], a2['stream_pos'])
        s_end = max(a1['stream_pos'], a2['stream_pos'])
        alen = 0.5 * (a1['length'] + a2['length'])
        mx, my = 0.5 * (a1['tip'][0] + a2['tip'][0]), 0.5 * (a1['tip'][1] + a2['tip'][1])
        selected_angle = _choose_angular_text(
            texts_in_stream(s_start, s_end, 30), (cx, cy), r, ang0, ang1,
            (mx, my), alen, s_start, s_end, a1['layer'], used_pdf_text_indices)
        if selected_angle is None:
            # The arc/arrow shape alone does not establish an original
            # angular label. Keep the source glyphs/paths as geometry.
            continue
        t_idx, pt_item = selected_angle
        ang_txt = pt_item['text']
        ang_pos = (pt_item['x'], pt_item['y'], pt_item['font_h'] * 0.65)
        ang_angle = pt_item['angle']
        used_pdf_text_indices.add(t_idx)
        used_solid_indices.update((a1['solid_id'], a2['solid_id']))
        used_stroke_indices.add(arc_s_idx)
        angular_strokes = {arc_s_idx} | a1.get('outline_strokes', set()) | a2.get('outline_strokes', set())
        angular_texts = {t_idx}
        angular_extra = []
        for sub_idx, sub_t in texts_in_stream(s_start, s_end, 12):
            if sub_idx in used_pdf_text_indices or sub_t['layer'] != pt_item['layer']:
                continue
            sub_txt = sub_t['text'].strip()
            if not sub_txt.startswith(('±', '+', '-', '−')) and sub_txt not in ('0', '0°'):
                continue
            if (_RE_ANGULAR_TOL.match(sub_txt) and
                sub_t['font_h'] <= pt_item['font_h'] * .90 and
                abs(sub_t['angle'] - pt_item['angle']) <= 10.0 and
                math.hypot(sub_t['cx'] - pt_item['cx'], sub_t['cy'] - pt_item['cy'])
                <= pt_item['font_h'] * 2.5):
                angular_extra.append(sub_t)
                angular_texts.add(sub_idx)
                used_pdf_text_indices.add(sub_idx)

        rad_ext_lines = []
        lo_a = bisect_left(two_pt_line_ids, max(0, s_start - 8))
        hi_a = bisect_right(two_pt_line_ids, s_end + 8)
        for l_idx, p0, p1, l_len, l_info in two_pt_lines[lo_a:hi_a]:
            if l_idx in used_stroke_indices or l_info['layer'] != a1['layer']:
                continue
            if l_len > 1e-3:
                vx, vy = (p1[0] - p0[0]) / l_len, (p1[1] - p0[1]) / l_len
                perp_c = abs((cx - p0[0]) * (-vy) + (cy - p0[1]) * vx)
                if perp_c <= alen * 0.6 and (dist_to_arrow(p0, a1) <= alen * 3.0 or dist_to_arrow(p1, a1) <= alen * 3.0 or
                                             dist_to_arrow(p0, a2) <= alen * 3.0 or dist_to_arrow(p1, a2) <= alen * 3.0):
                    rad_ext_lines.append((p0, p1))
                    used_stroke_indices.add(l_idx)
                    angular_strokes.add(l_idx)

        assembled_dims_pt.append({
            'kind': 'ANGULAR',
            'layer': a1['layer'],
            'aci': a1['aci'],
            't1': a1['tip'],
            't2': a2['tip'],
            'defpoint1': a1['tip'],
            'defpoint2': a2['tip'],
            'arrow1_pts': a1['pts'],
            'arrow2_pts': a2['pts'],
            'dim_lines': [],
            'ext_lines': rad_ext_lines,
            'arcs': [(cx, cy, r, ang0, ang1)],
            'text': ang_txt,
            'text_bbox': (mx - alen, my - alen, mx + alen, my + alen),
            'text_pos_direct': ang_pos,
            'extra_texts': angular_extra,
            '_pending_strokes': sorted(angular_strokes),
            '_pending_solids': [a1['solid_id'], a2['solid_id']],
            '_pending_texts': sorted(angular_texts),
            'is_horiz': True,
            'dim_angle_deg': 0.0,
            'angle_deg': ang_angle,
            'dist_pt': r,
            'arrow_len_pt': alen,
        })

    # On pages consisting exclusively of outline glyphs, repeated
    # geometrically identical symbols can vote for a fictitious page scale.
    # If effectively equal spans carry materially incompatible inferred
    # numeric values, they cannot all represent dimensions at one scale.
    # Do not let repeated pin/symbol numbers determine the entire page scale.
    repeated_outline_rejected = 0
    if (fidelity_mode == 'exact' and not pdf_texts_pt and
            getattr(cfg, 'user_scale', None) is None):
        suspicious = _conflicting_repeated_outline_spans(assembled_dims_pt)
        if suspicious:
            rejected = [d for d in assembled_dims_pt if id(d) in suspicious]
            kept = [d for d in assembled_dims_pt if id(d) not in suspicious]
            _release_rejected_annotation_sources(kept, rejected, used_stroke_indices,
                                                 used_solid_indices, used_pdf_text_indices)
            assembled_dims_pt = kept
            repeated_outline_rejected = len(rejected)
            scale_ratios = [
                val / d['dist_pt'] for d in kept
                if d.get('kind') in ('LINEAR', 'ALIGNED') and d.get('dist_pt', 0) > 1e-2
                for val in [parse_dimension_numeric_value(d.get('text') or '')]
                if val is not None and val > 0
            ]
    auto_scale, dim_scale = _resolve_safe_auto_scale(scale_ratios, pdf_texts_pt=pdf_texts_pt, page_size_pt=page_size_pt)
    arch_true_enabled = bool(getattr(cfg, "arch_true_scale", True))
    est_true_scale, est_plot_n = _resolve_arch_true_scale(
        scale_ratios, auto_scale, dim_scale, enabled=True
    )
    if arch_true_enabled and est_plot_n is not None:
        auto_scale = est_true_scale
        arch_plot_n = est_plot_n
    else:
        arch_plot_n = None
    # 公制比例标注识别（1:144 / 2:1 等）：标注反推未得到真实比例时，
    # 采用图面标注的公制比例还原真实尺寸。英制比例不处理。
    # 多视口多比例页：按主导比例（标注字高面积/出现次数占优者，通常为主视图）
    # 整页输出，与单比例页的真实毫米口径一致，并显著警告局部详图区域
    # 尺寸偏离其标注比例（此前整页按 paper 比例输出、与单比例页不一致）。
    paper_scale = 25.4 / 72.0
    scale_labels = detect_metric_scale_labels(pdf_texts_pt)
    scale_label_applied = None
    scale_source = "dimension_ratios" if abs(auto_scale - paper_scale) > 1e-4 else "paper"
    if arch_plot_n is not None:
        scale_source = "arch_plot_scale_vote"
    scale_warnings = []
    if repeated_outline_rejected:
        scale_warnings.append(f'{repeated_outline_rejected} 个重复等跨距轮廓符号具有相互矛盾的数字，保留原始矢量，不用于推断全页比例。')
    if source_schematic:
        scale_warnings.append("检测到具有明确原理图标题和电气位号/网络的图纸，按纸面保留文字和矢量，不将管脚编号重建为尺寸。")
    if source_site_plan and site_rejected:
        scale_warnings.append(f"总平面图中 {site_rejected} 个无可信原始数字/比例/界线证据的候选标注保留源文字与矢量，不重建为原生尺寸。")
    if outline_scale_rejected:
        scale_warnings.append(f"{outline_scale_rejected} 个轮廓数字未与独立单一比例和实际尺寸定义点一致，保留源笔画，不重建为原生尺寸。")
    scale_multi = len(scale_labels) > 1
    valid_ratios = [float(r) for r in (scale_ratios or ()) if r and math.isfinite(r) and r > 1e-4]
    if arch_true_enabled and scale_labels:
        top, dominant_reason = select_dominant_scale_label(scale_labels)
        factor = float(top["factor"])
        label_scale = paper_scale * factor
        if scale_multi:
            labels_txt = "、".join(f"{v['label']}×{v['count']}" for v in scale_labels[:4])
            if (
                abs(auto_scale - paper_scale) <= 1e-4
                and 0.05 <= factor <= 1000
                and abs(factor - 1.0) > 1e-6
            ):
                auto_scale = label_scale
                scale_label_applied = top["label"]
                scale_source = "metric_scale_label_dominant_multi"
                if factor > 1 and float(factor).is_integer():
                    arch_plot_n = int(factor)
                scale_warnings.append(
                    f"⚠ 多比例页：检测到多个公制比例标注（{labels_txt}），疑似多视口多比例；"
                    f"已按主导比例 {top['label']}（{dominant_reason}）整页输出"
                    f"（{label_scale:.4f} mm/pt），其余局部详图区域尺寸将偏离其标注比例，"
                    "请逐视口复核尺寸。"
                )
            else:
                scale_warnings.append(
                    f"⚠ 多比例页：检测到多个公制比例标注（{labels_txt}），疑似多视口多比例；"
                    f"整页保留当前比例 {auto_scale:.4f} mm/pt（来源 {scale_source}），"
                    "局部详图区域尺寸可能偏离其标注比例，请逐视口复核尺寸。"
                )
        elif 0.05 <= factor <= 1000 and abs(factor - 1.0) > 1e-6:
            if abs(auto_scale - paper_scale) <= 1e-4:
                auto_scale = label_scale
                scale_label_applied = top["label"]
                scale_source = "metric_scale_label"
                if factor > 1 and float(factor).is_integer():
                    arch_plot_n = int(factor)
            elif abs(auto_scale - label_scale) / label_scale > 0.20:
                # 比例标注与尺寸反推冲突：反推样本少（<8）时建筑图易被家具/
                # 轴测尺寸误导，优先图面标注；样本充足时保留反推。两种都警告。
                if len(valid_ratios) < 8 and arch_plot_n is None:
                    scale_warnings.append(
                        f"比例冲突：图面标注 {top['label']}（{label_scale:.4f} mm/pt）与尺寸反推 "
                        f"{auto_scale:.4f} mm/pt 不一致，反推样本仅 {len(valid_ratios)} 个，"
                        "已优先采用图面标注，请复核。"
                    )
                    auto_scale = label_scale
                    scale_label_applied = top["label"]
                    scale_source = "metric_scale_label"
                    if factor > 1 and float(factor).is_integer():
                        arch_plot_n = int(factor)
                else:
                    scale_warnings.append(
                        f"比例冲突：图面标注 {top['label']}（{label_scale:.4f} mm/pt）与尺寸反推 "
                        f"{auto_scale:.4f} mm/pt 不一致，反推样本 {len(valid_ratios)} 个较充足，"
                        "已保留尺寸反推比例，请复核图面标注是否为局部详图比例。"
                    )
    # 无比例标注文字、靠尺寸反推主导比例时，若另有 >=4 个尺寸符合另一
    # 标准比例（局部详图，如基础平面 1:100 + 剖面详图 1:30），同样警告
    # 多比例，避免详图尺寸测量值与文字不一致却无提示
    if arch_plot_n is not None and not scale_multi and valid_ratios:
        other_clusters = []
        for _n in _STANDARD_ARCH_PLOT_SCALES:
            if _n == arch_plot_n:
                continue
            _target = _n * paper_scale
            _cnt = sum(
                1 for r in valid_ratios
                if abs(r - _target) / _target <= 0.035
            )
            if _cnt >= 4:
                other_clusters.append((_cnt, _n))
        if other_clusters:
            other_clusters.sort(reverse=True)
            scale_multi = True
            clusters_txt = "、".join(
                f"1:{_n}×{_cnt}" for _cnt, _n in other_clusters[:3])
            scale_warnings.append(
                f"⚠ 多比例页：尺寸反推主导比例 1:{arch_plot_n}，另有尺寸"
                f"符合 {clusters_txt}，疑似局部详图多比例；已按主导比例"
                "整页输出，局部详图区域尺寸测量值将偏离其标注文字，"
                "请逐视口复核尺寸。"
            )
    # 比例置信度：标注样本数与内点一致性 / 标注来源（多比例主导应用标 low 提示复核）
    if scale_source == "metric_scale_label_dominant_multi":
        scale_confidence = "low"
    elif scale_source in ("metric_scale_label", "arch_plot_scale_vote"):
        scale_confidence = "medium"
    elif scale_source == "dimension_ratios" and len(valid_ratios) >= 8:
        scale_confidence = "high"
    elif scale_source == "dimension_ratios":
        scale_confidence = "medium"
    elif dim_scale is not None:
        scale_confidence = "medium"
    else:
        scale_confidence = "low"
    if isinstance(scale_info_out, dict):
        scale_info_out["auto_scale"] = auto_scale
        scale_info_out["dim_scale"] = dim_scale if dim_scale is not None else (est_true_scale if est_plot_n is not None else None)
        scale_info_out["arch_plot_scale_n"] = arch_plot_n
        scale_info_out["arch_plot_scale_n_est"] = est_plot_n
        scale_info_out["scale_labels"] = scale_labels
        scale_info_out["scale_label_applied"] = scale_label_applied
        scale_info_out["scale_source"] = scale_source
        scale_info_out["scale_confidence"] = scale_confidence
        scale_info_out["scale_ratio_samples"] = len(valid_ratios)
        scale_info_out["scale_warnings"] = scale_warnings
        scale_info_out["scale_multi"] = bool(scale_multi)
    check_scale = auto_scale if arch_plot_n is not None else (dim_scale if dim_scale is not None else auto_scale)

    local_scales = {}
    if (fidelity_mode == "exact" and scale_multi and arch_true_enabled
            and getattr(cfg, "user_scale", None) is None and explicit_scales
            and not re.search(r"\b(?:DIMENSIONS\s+(?:ARE\s+)?IN\s+INCHES|UNITS\s*:?\s*INCHES)\b", source_title_text)):
        local_scales = _source_local_scales(assembled_dims_pt, pdf_texts_pt, page_size_pt, check_scale)

    # 比例一致性过滤：尺寸文字数值与箭头距离的比值应与整页比例一致，
    # 偏离中位数 >40% 的多为误配对（文字配错箭头），剔除并保留其文字为独立 TEXT
    if len(scale_ratios) >= 5:
        _med_ratio = float(np.median([r for r in scale_ratios if r and math.isfinite(r)]))
        _kept, _rejected = [], []
        for d in assembled_dims_pt:
            _v = parse_dimension_numeric_value(d.get('text') or '')
            if id(d) not in local_scales and d.get('spatial_fallback') and _v is not None and d.get('dist_pt', 0) > 1e-2:
                _r = _v / d['dist_pt']
                if abs(_r - _med_ratio) / _med_ratio > 0.40:
                    _rejected.append(d)
                    continue
            _kept.append(d)
        _release_rejected_annotation_sources(_kept, _rejected, used_stroke_indices,
                                             used_solid_indices, used_pdf_text_indices)
        assembled_dims_pt = _kept

    # 建筑斜线尺寸比例一致性处理：斜线配对在复杂平面图上会产生跨段/误配
    # 假尺寸（文字与跨距比值偏离整页主导比例数倍）。
    # 1) 与已保留的同线子段尺寸重叠的跨段大尺寸、端点重复尺寸剔除，
    #    并释放其吸收的笔画/文字——几何回落为散线与独立 TEXT，不丢失；
    # 2) 其余偏离 >18% 且不属于另一标准出图比例簇（局部详图 1:30 等，
    #    >=4 个同簇样本）的斜线尺寸多为真实跨距但文字截断/误绑
    #    （'3900'→'39'），清空误绑文字，由测量值回填，保留可编辑几何。
    if check_scale and check_scale > 1e-6:
        def _dim_ratio(d):
            _v = parse_dimension_numeric_value(d.get('text') or '')
            if _v is None or d.get('dist_pt', 0) <= 1e-2:
                return None
            return _v / d['dist_pt']

        _tick_dims = [d for d in assembled_dims_pt if d.get('is_arch_tick')]
        _support = sum(
            1 for d in _tick_dims
            if (_r := _dim_ratio(d)) is not None
            and abs(_r - check_scale) / check_scale <= 0.06
        )
        # 激活条件：斜线尺寸自身有一致簇，或整页已有可靠主导比例
        # （机械图上剖面/中心线斜线误配的假尺寸靠后者剔除）
        if _support >= 8 or (scale_source != "paper" and len(valid_ratios) >= 5):
            _other_scale_support = {}
            for _n in _STANDARD_ARCH_PLOT_SCALES:
                _target = _n * paper_scale
                if abs(_target - check_scale) / check_scale <= 0.06:
                    continue
                _other_scale_support[_n] = sum(
                    1 for d in _tick_dims
                    if (_r := _dim_ratio(d)) is not None
                    and abs(_r - _target) / _target <= 0.04
                )

            def _ratio_plausible(d):
                if id(d) in local_scales:
                    return True
                _txt = d.get('text') or ''
                if "'" in _txt or '"' in _txt:
                    return True  # 英制尺寸文字（16' / 3'-1"）不按公制比例校验
                _r = _dim_ratio(d)
                if _r is None:
                    # 无数值文字（空/符号）但有界线几何：保留，文字由测量值回填
                    return not _txt.strip()
                if abs(_r - check_scale) / check_scale <= 0.18:
                    return True
                for _n, _cnt in _other_scale_support.items():
                    if _cnt >= 4 and abs(_r - _n * paper_scale) / (_n * paper_scale) <= 0.04:
                        return True
                return False

            # 跨段/重复抑制：按跨距升序保留，剔除端点重复者与包含同线
            # 子段尺寸的大跨距者（总尺寸与链式尺寸错行，不会被误剔）
            _tick_sorted = sorted(_tick_dims, key=lambda d: d.get('dist_pt', 0.0))
            _suppressed = set()
            _kept_tick = []
            for d in _tick_sorted:
                _key = tuple(sorted([
                    (round(d['t1'][0], 1), round(d['t1'][1], 1)),
                    (round(d['t2'][0], 1), round(d['t2'][1], 1)),
                ]))
                if any(
                    tuple(sorted([
                        (round(k['t1'][0], 1), round(k['t1'][1], 1)),
                        (round(k['t2'][0], 1), round(k['t2'][1], 1)),
                    ])) == _key
                    for k in _kept_tick
                ):
                    _suppressed.add(id(d))
                    continue
                _dx = d['t2'][0] - d['t1'][0]
                _dy = d['t2'][1] - d['t1'][1]
                _span = math.hypot(_dx, _dy)
                if _span > 1e-6:
                    _ux, _uy = _dx / _span, _dy / _span
                    _nx, _ny = -_uy, _ux
                    for k in _kept_tick:
                        if k.get('dist_pt', 0.0) >= 0.8 * _span:
                            continue
                        _perp = abs(
                            (k['t1'][0] - d['t1'][0]) * _nx
                            + (k['t1'][1] - d['t1'][1]) * _ny
                        )
                        if _perp > 0.6 * d.get('arrow_len_pt', 5.0):
                            continue
                        _p0 = (k['t1'][0] - d['t1'][0]) * _ux + (k['t1'][1] - d['t1'][1]) * _uy
                        _p1 = (k['t2'][0] - d['t1'][0]) * _ux + (k['t2'][1] - d['t1'][1]) * _uy
                        if min(_p0, _p1) >= -1.0 and max(_p0, _p1) <= _span + 1.0:
                            _suppressed.add(id(d))
                            break
                if id(d) not in _suppressed:
                    _kept_tick.append(d)

            _kept_dims = []
            _dropped_dims = []
            for d in assembled_dims_pt:
                if d.get('is_arch_tick') and id(d) in _suppressed:
                    _dropped_dims.append(d)
                else:
                    if d.get('is_arch_tick') and not _ratio_plausible(d):
                        # Do not replace actual source text with a guessed
                        # measurement; reject the semantic reconstruction.
                        # For geometric strokes without source text, retain
                        # the existing measurement-only fallback.
                        if d.get('_pending_texts'):
                            _dropped_dims.append(d)
                            continue
                        d['text'] = ''
                    _kept_dims.append(d)
            if _dropped_dims:
                _release_rejected_annotation_sources(_kept_dims, _dropped_dims, used_stroke_indices,
                                                     used_solid_indices, used_pdf_text_indices)
                assembled_dims_pt = _kept_dims
    # Multi-scale mechanical sheets are exported as a single page.
    # Retain source text/lines for any local measurement that cannot be
    # represented honestly at the selected page scale; never guess a value.
    if scale_multi and check_scale and explicit_scales and all(
        0.05 <= x['factor'] <= (1000.0 if fidelity_mode == "exact" else (20.0 if metric_mechanical_title else 5.0))
        for x in explicit_scales
    ):
        kept_multi = []
        rejected_multi = []
        for d in assembled_dims_pt:
            value = parse_dimension_numeric_value(d.get('text') or '')
            if (d.get('kind') in ('LINEAR', 'ALIGNED')
                and (d.get('_pending_texts') or (d.get('is_arch_tick') and value is None))):
                expected = (_linear_definition_span_pt(d) or 0.0) * check_scale
                if id(d) not in local_scales and (value is None or abs(value - expected) > max(0.05, expected * 0.025)):
                    rejected_multi.append(d)
                    continue
            kept_multi.append(d)
        _release_rejected_annotation_sources(kept_multi, rejected_multi, used_stroke_indices,
                                             used_solid_indices, used_pdf_text_indices)
        assembled_dims_pt = kept_multi
    # No paper-scale evidence for uncertain outline-only OCR: an isolated
    # numeric guess is not enough to create a measured CAD dimension.
    if fidelity_mode != "exact" and scale_confidence == "low" and check_scale:
        kept_ocr = []
        rejected_ocr = []
        for d in assembled_dims_pt:
            value = parse_dimension_numeric_value(d.get('text') or '')
            expected = d.get('dist_pt', 0.0) * check_scale
            if (d.get('kind') in ('LINEAR', 'ALIGNED') and not d.get('_pending_texts')
                and value is not None and expected > 0
                and abs(value - expected) > max(0.05, expected * 0.025)):
                rejected_ocr.append(d)
            else:
                kept_ocr.append(d)
        _release_rejected_annotation_sources(kept_ocr, rejected_ocr, used_stroke_indices,
                                             used_solid_indices, used_pdf_text_indices)
        assembled_dims_pt = kept_ocr

    # With only paper-scale evidence, a numeric pin number or unlabelled
    # outline is not evidence of a real native linear measurement. Preserve
    # original arrows, source text and strokes rather than creating a CAD
    # DIMENSION with an invented or incompatible measurement. This gate does
    # not alter reliable declared/dimension-calibrated scales.
    if fidelity_mode == "exact" and scale_confidence == "low" and scale_source == "paper":
        kept_paper = []
        rejected_paper = []
        outline_without_label = 0
        for d in assembled_dims_pt:
            value = parse_dimension_numeric_value(d.get('text') or '')
            expected = d.get('dist_pt', 0.0) * check_scale
            # A named DIM layer alone cannot establish a numeric measurement
            # on an all-outline sheet with no recoverable text or scale.
            # In particular, repeated filled drafting symbols may resemble
            # paired arrows and silently become auto-valued dimensions.
            unsupported_outline = (not pdf_texts_pt and (
                (value is None and not d.get('text_strokes')) or
                (len(assembled_dims_pt) >= 5 and value is not None and value > 0
                 and not _metric_value_matches(value, _linear_definition_span_pt(d), check_scale))))
            if (d.get('kind') in ('LINEAR', 'ALIGNED') and
                (unsupported_outline or (
                    not _has_explicit_dim_keyword(d.get('layer', '')) and
                    not (d.get('is_arch_tick') and value is not None and len(d.get('ext_lines', ())) >= 2) and
                    (value is None or expected <= 0 or
                     abs(value - expected) > max(0.05, expected * 0.025))))):
                rejected_paper.append(d)
                outline_without_label += int(unsupported_outline)
            else:
                kept_paper.append(d)
        if outline_without_label:
            scale_warnings.append(f'{outline_without_label} 个纯轮廓候选标注无可信数字与比例，保留原始图线，不生成自动数值尺寸。')
        _release_rejected_annotation_sources(kept_paper, rejected_paper, used_stroke_indices,
                                             used_solid_indices, used_pdf_text_indices)
        assembled_dims_pt = kept_paper

    # An all-outline page can also obtain an inferred DIMLFAC while its
    # geometry remains at paper scale. That medium-confidence global vote
    # does not validate every reconstructed numeric label (e.g. a clipped
    # digit or an arrow paired with the wrong tick). Release inconsistent
    # candidates without rewriting their numbers or changing page geometry.
    if (fidelity_mode == "exact" and not pdf_texts_pt and not scale_multi
            and scale_source == "paper" and scale_confidence == "medium"
            and dim_scale is not None and getattr(cfg, "user_scale", None) is None
            and len(assembled_dims_pt) >= 5):
        kept, rejected = _reject_calibrated_outline_mismatches(assembled_dims_pt, check_scale)
        if rejected:
            _release_rejected_annotation_sources(kept, rejected, used_stroke_indices,
                                                 used_solid_indices, used_pdf_text_indices)
            assembled_dims_pt = kept
            scale_warnings.append(f"{len(rejected)} 个纯轮廓标注与推断 DIMLFAC、实际定义点不一致，保留原始图线。")

    # An inferred standard architecture scale may be well-supported even
    # when only the title block has native PDF text. Check each outline tick
    # separately before the legacy blank-label/6-9 correction path can
    # manufacture an apparent measurement that was never decoded.
    if (fidelity_mode == "exact" and not scale_multi
            and scale_source == "arch_plot_scale_vote"
            and scale_confidence == "medium" and len(valid_ratios) >= 5
            and getattr(cfg, "user_scale", None) is None):
        kept, rejected = _guard_voted_outline_tick_dimensions(
            assembled_dims_pt, check_scale)
        if rejected:
            _release_rejected_annotation_sources(kept, rejected, used_stroke_indices,
                                                 used_solid_indices, used_pdf_text_indices)
            assembled_dims_pt = kept
            scale_warnings.append(
                f"{len(rejected)} 个建筑轮廓斜线标注数字未能按独立标准比例及实际定义点验证，"
                "已保留原始数字笔画和图线，不生成猜测尺寸。")

    # On a metric fabrication drawing with independently calibrated scaling,
    # a mismatched linear measurement is not proof of valid native geometry.
    # Keep the source label, strokes, arrows and extension lines instead of
    # publishing a misleading native dimension or inventing a blank value.
    # Leave explicitly mixed-scale sheets to their existing local-scale path.
    if (fidelity_mode == 'exact' and metric_title and not scale_multi and
            scale_source == 'dimension_ratios' and scale_confidence == 'high'):
        kept_metric, rejected_metric = [], []
        for d in assembled_dims_pt:
            if d.get('kind') not in ('LINEAR', 'ALIGNED'):
                kept_metric.append(d)
                continue
            value = parse_dimension_numeric_value(d.get('text') or '')
            p0, p1 = d['defpoint1'], d['defpoint2']
            dx, dy = p1[0]-p0[0], p1[1]-p0[1]
            if d['kind'] == 'LINEAR':
                angle = math.radians(d['dim_angle_deg'])
                actual = abs(dx*math.cos(angle)+dy*math.sin(angle))*auto_scale
            else:
                actual = math.hypot(dx, dy)*auto_scale
            if (value is not None and abs(value-actual) > max(0.05, value*0.025)) or (
                    not d.get('text') and not _has_explicit_dim_keyword(d.get('layer',''))):
                rejected_metric.append(d)
            else:
                kept_metric.append(d)
        if rejected_metric:
            _release_rejected_annotation_sources(kept_metric, rejected_metric, used_stroke_indices,
                                                 used_solid_indices, used_pdf_text_indices)
            assembled_dims_pt = kept_metric
            scale_warnings.append(f'{len(rejected_metric)} 个公制标注的定义点测量值与源文字不一致或文字缺失，已保留原始文字和图线，需复核。')

    # One independent declared scale (or a confirmed architecture-scale vote)
    # and at least two distinct correctly matched original labels guard all
    # sheet languages, not only English title-block text. Keep uncertain
    # numeric measurements as source text/lines rather than false DIMENSIONs.
    if (fidelity_mode == "exact" and not scale_multi and getattr(cfg, "user_scale", None) is None
            and ((len(explicit_scales) == 1 and
                  abs(check_scale / (float(explicit_scales[0]["factor"])*paper_scale) - 1.0) <= 0.05)
                 or (est_plot_n is not None and len(valid_ratios) >= 3))
            and not re.search(r"\b(?:DIMENSIONS\s+(?:ARE\s+)?IN\s+INCHES|UNITS\s*:?\s*INCHES)\b", source_title_text)):
        kept, rejected, repaired = _repair_or_reject_metric_sources(
            assembled_dims_pt, pdf_texts_pt, check_scale, used_pdf_text_indices)
        if rejected:
            _release_rejected_annotation_sources(kept, rejected, used_stroke_indices,
                                                 used_solid_indices, used_pdf_text_indices)
        assembled_dims_pt = kept
        if rejected or repaired:
            scale_warnings.append(f"{repaired} 个标注按同一比例及唯一近邻源文字校正；{len(rejected)} 个不一致标注保留原始图线与文字。")
    local_count = 0
    for d in assembled_dims_pt:
        if id(d) in local_scales:
            d["local_scale_mm_per_pt"] = local_scales[id(d)]
            local_count += 1
    if local_count:
        scale_warnings.append(f"{local_count} 个标注有独立局部比例及多个不同实测数值支持，保持页内几何位置并设置各标注 DIMLFAC；不是局部几何自动恢复1:1。")
    if isinstance(scale_info_out, dict):
        scale_info_out["local_scale_dimensions"] = local_count

    # Outline reservations are scratch ownership for candidate arrows. Keep
    # only accepted dimension ownership and single arrows (processed by the
    # downstream leader builder). Protect orphan outlines from standalone OCR
    # until the final return so rejected geometry remains literal geometry.
    paired_outline_ids = {
        k for pair in dim_pairs for a in pair for k in a.get('outline_strokes', ())
    }
    paired_outline_ids.update(
        k for a1, a2, _ in angular_pairs for a in (a1, a2)
        for k in a.get('outline_strokes', ())
    )
    retained_ids = {k for d in assembled_dims_pt for k in d.get('_pending_strokes', ())}
    retained_ids.update(k for a in single_arrows for k in a.get('outline_strokes', ()))
    orphan_outline_ids = paired_outline_ids - retained_ids
    used_stroke_indices.update(orphan_outline_ids)
    for d in assembled_dims_pt:
        d.pop('_pending_strokes', None)
        d.pop('_pending_texts', None)
        d.pop('_pending_solids', None)

    native_dimensions = []
    for d in assembled_dims_pt:
        if (d['kind'] == 'LINEAR' and (d['text_pos_direct'] is None or not d['text'])
                and not d.pop('_verified_outline_tick', False)):
            txt = d['text']
            dist_mm = d['dist_pt'] * check_scale
            if txt and txt.isdigit() and dim_scale is not None:
                val = int(txt)
                if abs(val - dist_mm) > max(8.0, 0.03 * dist_mm):
                    alt = txt.replace('6', '9') if val < dist_mm else txt.replace('9', '6')
                    if alt.isdigit() and abs(int(alt) - dist_mm) <= max(8.0, 0.03 * dist_mm):
                        txt = alt
            elif not txt and dim_scale is not None:
                rounded_int = int(round(dist_mm))
                if abs(dist_mm - rounded_int) < 0.08:
                    txt = str(rounded_int)
                else:
                    txt = f"{dist_mm:.1f}".rstrip('0').rstrip('.')
            d['text'] = txt
        native_dimensions.append(d)

    # C. 识别独立 SHX 矢量文本簇（统一覆盖图签区与图形区，并严格排除纯几何轮廓/剖面/中心/虚线层防假阳性）
    horiz_shelves = []
    h_barriers = []
    v_barriers = []
    barrier_min_len = typical_arrow_len * 2.5
    for s_idx, seg in long_segments:
        pts = seg['pts']
        for k_seg in range(len(pts) - 1):
            p1, p2 = pts[k_seg], pts[k_seg + 1]
            dx_s = abs(p2[0] - p1[0])
            dy_s = abs(p2[1] - p1[1])
            if dy_s < 2.0 and dx_s > typical_arrow_len * 2.2:
                sx0, sx1 = (p1[0], p2[0]) if p1[0] <= p2[0] else (p2[0], p1[0])
                sy = 0.5 * (p1[1] + p2[1])
                horiz_shelves.append((sy, sx0, sx1))
                if dy_s < 1.0 and dx_s > barrier_min_len:
                    h_barriers.append((sy, sx0, sx1))
            elif dx_s < 1.0 and dy_s > barrier_min_len:
                by0, by1 = (p1[1], p2[1]) if p1[1] <= p2[1] else (p2[1], p1[1])
                v_barriers.append((0.5 * (p1[0] + p2[0]), by0, by1))

    horiz_shelves.sort(key=lambda item: item[0])
    shelf_ys = [item[0] for item in horiz_shelves]

    rem_strokes = [
        item for item in short_strokes
        if item[0] not in used_stroke_indices
        and is_shx_text_candidate_layer(item[5]['layer'])
    ]
    line_clusters = _cluster_shx_strokes_fast(
        rem_strokes, typical_arrow_len, h_barriers=h_barriers, v_barriers=v_barriers
    )

    paragraph_cluster_ids = (
        _find_multiline_paragraph_clusters(line_clusters, typical_arrow_len)
        if fidelity_mode in ("balanced", "auto")
        else set()
    )

    standalone_shx_texts = []
    if fidelity_mode == "exact":
        if exact_shx_strokes_out is not None or exact_shx_clusters_out is not None:
            collected_ids = set()
            for cx0, cy0, cx1, cy1, items in line_clusters:
                lo_sh = bisect_left(shelf_ys, cy0 - typical_arrow_len * 1.8)
                hi_sh = bisect_right(shelf_ys, cy0 + typical_arrow_len * 0.5)
                near_shelf = any(
                    (sx0 - typical_arrow_len <= cx0 and cx1 <= sx1 + typical_arrow_len * 3.0)
                    for _, sx0, sx1 in horiz_shelves[lo_sh:hi_sh]
                )
                if not _is_plausible_shx_cluster(cx0, cy0, cx1, cy1, items, typical_arrow_len, near_shelf):
                    continue
                cluster_strokes = []
                for it in items:
                    s_id = it[0]
                    if s_id not in collected_ids:
                        collected_ids.add(s_id)
                        used_stroke_indices.add(s_id)
                        if exact_shx_strokes_out is not None:
                            exact_shx_strokes_out.append(it[5])
                        cluster_strokes.append(it[5])
                if exact_shx_clusters_out is not None and cluster_strokes:
                    exact_shx_clusters_out.append(cluster_strokes)
            # 显式文字层（如 hz / 6文字层）上的孤立短笔画（标点、单笔画字符）同样纳入精确笔画直通保护
            for it in rem_strokes:
                s_id = it[0]
                if s_id not in collected_ids and s_id not in used_stroke_indices:
                    if classify_standard_layer(it[5]['layer']) == "TEXT":
                        collected_ids.add(s_id)
                        used_stroke_indices.add(s_id)
                        if exact_shx_strokes_out is not None:
                            exact_shx_strokes_out.append(it[5])
                        if exact_shx_clusters_out is not None:
                            exact_shx_clusters_out.append([it[5]])
    elif fidelity_mode != "strokes":
        for c_idx, (cx0, cy0, cx1, cy1, items) in enumerate(line_clusters):
            cw, ch = cx1 - cx0, cy1 - cy0
            lo_sh = bisect_left(shelf_ys, cy0 - typical_arrow_len * 1.8)
            hi_sh = bisect_right(shelf_ys, cy0 + typical_arrow_len * 0.5)
            near_shelf = any(
                (sx0 - typical_arrow_len <= cx0 and cx1 <= sx1 + typical_arrow_len * 3.0)
                for _, sx0, sx1 in horiz_shelves[lo_sh:hi_sh]
            )
            if not _is_plausible_shx_cluster(cx0, cy0, cx1, cy1, items, typical_arrow_len, near_shelf):
                continue

            # 方案 B（保真回退）：多行设计施工说明段落块整体保留原始 SHX 矢量笔画，杜绝行内大片空白与标点漂移
            if fidelity_mode in ("balanced", "auto") and c_idx in paragraph_cluster_ids:
                continue

            is_vert = ch > cw * 1.8
            ang = 90.0 if is_vert else 0.0
            strokes_pt = [it[5]['pts'] for it in sorted(items, key=lambda x: x[2] if is_vert else x[1])]

            # 对独立超长中文 SHX 句子在 balanced 模式下先做零开销拓扑预检，避免把长段中文强行交给 OCR
            if fidelity_mode in ("balanced", "auto") and not is_vert and cw >= ch * 10.0 and len(items) >= 50:
                rot_pre = recognizer.rotate_strokes_upright(strokes_pt, angle_deg=ang)
                _, unk_pre, cbs_pre = recognizer.segment_and_decode_upright_strokes(rot_pre)
                if len(cbs_pre) >= 12 and unk_pre >= 8:
                    continue

            # 单次调用完成拓扑解析 + 按需光栅化 + RapidOCR 兜底（附置信度与分箱 PDF 坐标）
            rec_info = recognizer.recognize_cluster_with_fidelity(strokes_pt, angle_deg=ang)
            full_txt = rec_info["text"]
            uncertain = rec_info["uncertain"]
            topo_str = rec_info["topo_str"]
            unk_cnt = rec_info["unk_cnt"]
            char_boxes = rec_info["char_boxes"]
            used_ocr = rec_info["used_ocr"]
            ocr_conf = rec_info["ocr_conf"]
            segments_pt = rec_info["segments_pt"]

            if not full_txt and unk_cnt == 0:
                full_txt = topo_str

            # 识别失败（拓扑含 ? 占位且 OCR 无结果）：
            # balanced 模式下直接保留原始 SHX 矢量笔画，避免在图纸上塞入破坏观感的红色 "???" 占位符；
            # ocr 模式下保留旧行为。
            if full_txt and (uncertain or "?" in full_txt):
                if fidelity_mode == "ocr":
                    multi_vert_cnt = sum(1 for it in items if len(it[5]['pts']) >= 3)
                    if near_shelf and len(items) >= 4 and multi_vert_cnt >= 3:
                        for it in items:
                            used_stroke_indices.add(it[0])
                        ins_x = (cx1 if is_vert else cx0) * auto_scale
                        ins_y = cy0 * auto_scale
                        h_mm = (cw if is_vert else ch) * auto_scale
                        standalone_shx_texts.append((items[0][5]['layer'], 1, full_txt, ins_x, ins_y, h_mm, ang))
                continue

            # 接受策略：
            # 1) 拓扑完全解码（>=3 字符，或纯数字 >=2 字符，或位于台面/表格区）；
            # 2) RapidOCR 成功识别出合理工程文字（balanced 模式下附加置信度与字宽一致性门禁）
            accept = False
            if full_txt:
                if unk_cnt == 0 and (len(topo_str) >= 3 or (len(topo_str) >= 2 and topo_str.isdigit()) or (near_shelf and len(items) >= 4)):
                    accept = True
                elif used_ocr:
                    if near_shelf or len(full_txt) >= 2:
                        accept = True
                    else:
                        aspect = (ch / max(cw, 1e-3)) if is_vert else (cw / max(ch, 1e-3))
                        if 0.15 <= aspect <= 2.2:
                            accept = True

            if not accept:
                continue

            raw_h_pt = cw if is_vert else ch
            orig_span_pt = ch if is_vert else cw

            # balanced 模式质量门禁：拦截低置信度、斜向错位字形（如 45° 标高 ±0.000）、
            # 机械图元误识（多直线构图误识为单字母 'L' 或低置信度超大 'IX'）以及中长句字宽偏差过大
            if fidelity_mode in ("balanced", "auto") and used_ocr:
                if ocr_conf is not None and ocr_conf < 0.78:
                    continue
                if len(full_txt) == 1 and full_txt.isascii() and len(items) >= 5:
                    continue
                if len(full_txt) <= 2 and full_txt.isascii() and ocr_conf is not None and ocr_conf < 0.90 and raw_h_pt > typical_arrow_len * 1.2:
                    continue
                if len(items) >= 3 and all(len(it[5]['pts']) >= 6 for it in items):
                    item_hs = [(it[3] - it[1]) if is_vert else (it[4] - it[2]) for it in items]
                    if float(np.median(item_hs)) < 0.62 * max(raw_h_pt, 1e-3):
                        continue
                if len(full_txt) >= 7 or len(items) >= 20 or orig_span_pt >= 6.5 * max(raw_h_pt, 1e-3):
                    est_w = _estimate_cad_text_width(full_txt, raw_h_pt, width_factor=0.78)
                    width_ratio = est_w / max(orig_span_pt, 1e-3)
                    if width_ratio < 0.72 or width_ratio > 1.28:
                        continue

            for it in items:
                used_stroke_indices.add(it[0])

            # 方案 A（精确排版）：按真实字高输出（取消原 0.72 压缩导致的行内空白）；
            # 若 OCR 返回多个带明显空隙的分箱段，按各段反投影 PDF 原始坐标分别定位输出
            h_mm = raw_h_pt * auto_scale
            lay_out = items[0][5]['layer']
            aci_out = items[0][5]['aci']
            has_gapped_segs = (
                used_ocr
                and len(segments_pt) >= 2
                and any(
                    segments_pt[k + 1][0] - segments_pt[k][1] > 0.75 * raw_h_pt
                    for k in range(len(segments_pt) - 1)
                )
            )
            # 链式尺寸未重建为 DIMENSION 时的独立数字长串（如
            # '350500500350'）：按异常大字距拆组、逐组识别校验后分别
            # 输出；任一组不是 >=2 位纯数字则整串保留，防误拆正常数字
            digit_chain_groups = None
            if full_txt.isdigit() and len(full_txt) >= 6 and unk_cnt == 0:
                digit_chain_groups = _split_long_digit_chain_items(
                    items, is_vert, raw_h_pt)
            split_texts = []
            if digit_chain_groups:
                for grp in digit_chain_groups:
                    grp_strokes = [
                        it[5]['pts']
                        for it in sorted(grp, key=lambda x: x[2] if is_vert else x[1])
                    ]
                    grp_info = recognizer.recognize_cluster_with_fidelity(
                        grp_strokes, angle_deg=ang)
                    grp_txt = (grp_info["text"] or "").strip()
                    if not (grp_txt.isdigit() and len(grp_txt) >= 2
                            and grp_info["unk_cnt"] == 0):
                        split_texts = []
                        break
                    gx0 = min(it[1] for it in grp)
                    gy0 = min(it[2] for it in grp)
                    gx1 = max(it[3] for it in grp)
                    split_texts.append((grp_txt, gx0, gy0, gx1))
                if split_texts and sum(len(t[0]) for t in split_texts) != len(full_txt):
                    split_texts = []
            if split_texts:
                for grp_txt, gx0, gy0, gx1 in split_texts:
                    ins_x = (gx1 if is_vert else gx0) * auto_scale
                    ins_y = gy0 * auto_scale
                    standalone_shx_texts.append(
                        (lay_out, aci_out, grp_txt, ins_x, ins_y, h_mm, ang))
            elif has_gapped_segs:
                for seg_x0_off, _, seg_txt, _ in segments_pt:
                    if not seg_txt:
                        continue
                    if is_vert:
                        ins_x = cx1 * auto_scale
                        ins_y = (cy0 + seg_x0_off) * auto_scale
                    else:
                        ins_x = (cx0 + seg_x0_off) * auto_scale
                        ins_y = cy0 * auto_scale
                    standalone_shx_texts.append((lay_out, aci_out, seg_txt, ins_x, ins_y, h_mm, ang))
            else:
                ins_x = (cx1 if is_vert else cx0) * auto_scale
                ins_y = cy0 * auto_scale
                standalone_shx_texts.append((lay_out, aci_out, full_txt, ins_x, ins_y, h_mm, ang))

    used_stroke_indices.difference_update(orphan_outline_ids)
    return used_stroke_indices, used_solid_indices, used_pdf_text_indices, native_dimensions, standalone_shx_texts, single_arrows, typical_arrow_len, auto_scale
