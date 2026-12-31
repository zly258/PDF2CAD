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
"""原生 PDF 文本提取与基线聚类器（支持表格竖线阻断、空格恢复、重影去重与字高校准）（参考脚本 §4）。"""
from bisect import bisect_left, bisect_right
from collections import defaultdict
import math
import re

import pdfplumber
import numpy as np

from .cid_font_fallback import _font_source_key, detect_untrusted_cid_fonts, recover_embedded_cid_unicode_map
from .encoding import (
    GDT_SYMBOL_MAP,
    auto_fix_pdf_mojibake,
    restore_english_spacing,
    pdf_rgb_to_color_token,
    color_token_aci,
)


# ==============================================================================
# 4. 原生 PDF 文本提取与基线聚类器（支持表格竖线阻断、空格恢复、重影去重与字高校准）
# ==============================================================================

_RE_RC_FRAC = re.compile(r'^Rc\s*(\d)/(\d)$')
_RE_PATH_ONLY_LINE = re.compile(
    rb'(?:^|(?<=[\r\n]))[ \t]*(?:[-+]?\d*\.?\d+[ \t]+){0,6}'
    rb'(?:m|l|c|v|y|re|h|S|s|f|F|f\*|B|B\*|b|b\*|n|W|W\*)[ \t]*(?=[\r\n]|$)'
)
# 内容流 token：字符串/十六进制串/字典/数组定界/名称/数字/算子（字符串内部不误判算子）
_RE_STREAM_TOKEN = re.compile(
    rb'\((?:\\[\s\S]|[^\\()])*\)'  # 常见 literal string
    rb'|\('                             # 嵌套括号由平衡扫描处理
    rb'|<[0-9A-Fa-f\s]*>'            # hex string
    rb'|<<|>>|\[|\]'
    rb'|/[^\s<>\[\]{}/%()]+'         # name
    rb'|[-+]?(?:\d+\.?\d*|\.\d+)'    # number
    rb"|[A-Za-z'\"*][A-Za-z0-9'\"*]*"  # operator / keyword
    rb'|%[^\r\n]*'                   # comment
)
_PATH_OPS = frozenset(
    b"m l c v y re h S s f F f* B B* b b* n W W* sh".split()
)


# PDF literal strings ignore the backslash before an unknown escape, not
# the following byte. pdfminer drops both bytes (e.g. \/ in cable specs).
_RE_LITERAL_ESCAPE = re.compile(rb"\\([\s\S])")
_LITERAL_KNOWN_ESCAPES = frozenset(b"btnfr()\\01234567\r\n")


def _normalize_literal_escapes(token):
    return _RE_LITERAL_ESCAPE.sub(
        lambda m: m.group() if m.group(1)[0] in _LITERAL_KNOWN_ESCAPES
        else b"\\%03o" % m.group(1)[0], token,
    )


def _balanced_literal_end(raw, start):
    """Find the end of a literal with unescaped nested parentheses."""
    depth = 1
    pos = start + 1
    while pos < len(raw):
        ch = raw[pos]
        if ch == 92:
            pos += 2
            continue
        if ch == 40:
            depth += 1
        elif ch == 41:
            depth -= 1
            if not depth:
                return pos + 1
        pos += 1
    return None


def _stream_tokens(raw):
    pos = 0
    while (match := _RE_STREAM_TOKEN.search(raw, pos)) is not None:
        token = match.group()
        pos = match.end()
        if token == b"(":
            end = _balanced_literal_end(raw, match.start())
            if end is None:
                # Malformed input: leave the rest as a literal, do not
                # accidentally interpret text as PDF operators.
                yield raw[match.start():]
                return
            token = raw[match.start():end]
            pos = end
        if token.startswith(b"("):
            token = _normalize_literal_escapes(token)
        yield token


def _prune_content_stream_for_text(raw: bytes) -> bytes:
    """为纯文字提取瘦身内容流（token 级解析，尊重字符串边界）。

    删除 BT..ET 外的路径构造/绘制算子（连同操作数），再删除不含
    BT/Do 的 q..Q 图形状态块（逐笔画包裹是复杂页内容流膨胀主因）。
    保留文字、cm/Do、颜色与文字状态算子，字符结果与未过滤一致；
    复杂页内容流可由 MB 级降至百 KB 级，pdfminer 不再逐笔画解析。
    """
    if b"BT" not in raw and b"Do" not in raw:
        return b""
    if re.search(rb"(?<!\S)BI(?=\s)", raw):
        return raw  # 内联图像数据不可 token 化，原样交给 pdfminer
    # 先用行级正则批量删整行路径算子，减少 token 循环量（行锚定，安全）
    if not re.search(rb"\((?:\\[^\r\n]|[^\\()\r\n])*(?:\(|\\?[\r\n])", raw):
        raw = _RE_PATH_ONLY_LINE.sub(b"", raw)
    kept = []       # 已确认保留的 token
    pending = []    # 当前算子的操作数 token
    in_text = False
    for tok in _stream_tokens(raw):
        if tok[:1] == b"%":
            continue
        is_op = tok[:1].isalpha() or tok[:1] in b"'\"*"
        if in_text:
            kept.append(tok)
            if tok == b"ET":
                in_text = False
            continue
        if not is_op:
            pending.append(tok)
            continue
        if tok == b"BT":
            kept.extend(pending)
            pending = []
            kept.append(tok)
            in_text = True
        elif tok in _PATH_OPS:
            pending = []
        else:
            kept.extend(pending)
            pending = []
            kept.append(tok)
    kept.extend(pending)
    # 删除不含 BT/Do 的 q..Q 块（栈式匹配，嵌套安全）
    out = []
    stack = []  # 每层: [起始下标, 是否含文字]
    for tok in kept:
        if tok == b"q":
            stack.append([len(out), False])
            out.append(tok)
        elif tok == b"Q":
            if stack:
                start, has_text = stack.pop()
                if has_text:
                    out.append(tok)
                else:
                    del out[start:]
                    # 外层块的起始下标不受影响（删除区在栈顶之后）
            # 无匹配 q 的 Q 直接丢弃
        else:
            if tok in (b"BT", b"Do"):
                for frame in stack:
                    frame[1] = True
            out.append(tok)
    return b" ".join(out)


def _normalize_ncolor(ncolor):
    if ncolor is None:
        return (0.0, 0.0, 0.0)
    if isinstance(ncolor, (int, float)):
        v = float(ncolor)
        return (v, v, v)
    if isinstance(ncolor, (tuple, list)):
        if len(ncolor) == 1:
            v = float(ncolor[0])
            return (v, v, v)
        if len(ncolor) == 3:
            return (float(ncolor[0]), float(ncolor[1]), float(ncolor[2]))
        if len(ncolor) == 4:
            c, m, y, k = (float(x) for x in ncolor)
            return ((1.0 - c) * (1.0 - k), (1.0 - m) * (1.0 - k), (1.0 - y) * (1.0 - k))
    return (0.0, 0.0, 0.0)


def _extract_page_chars_fast(pdf_path, page_index=0):
    """基于 pdfminer 轻量文本专用解释器提取字符：跳过全部矢量路径解析，速度比 pdfplumber 快 2~3 倍且坐标完全一致。"""
    from pdfminer.converter import PDFPageAggregator
    from pdfminer.layout import LTChar, LTContainer
    from pdfminer.pdfdocument import PDFDocument
    from pdfminer.pdfinterp import PDFPageInterpreter, PDFResourceManager
    from pdfminer.pdfpage import PDFPage
    from pdfminer.pdfparser import PDFParser
    from pdfminer.pdftypes import dict_value, resolve1, stream_value
    from pdfminer.psparser import literal_name
    from pdfminer.cmapdb import FileUnicodeMap

    class _FastTextInterpreter(PDFPageInterpreter):
        def do_m(self, x, y): pass
        def do_l(self, x, y): pass
        def do_c(self, x1, y1, x2, y2, x3, y3): pass
        def do_v(self, x2, y2, x3, y3): pass
        def do_y(self, x1, y1, x3, y3): pass
        def do_h(self): pass
        def do_re(self, x, y, w, h): pass
        def do_S(self): pass
        def do_s(self): pass
        def do_f(self): pass
        def do_F(self): pass
        def do_f_a(self): pass
        def do_B(self): pass
        def do_B_a(self): pass
        def do_b(self): pass
        def do_b_a(self): pass
        def do_n(self): pass
        def do_W(self): pass
        def do_W_a(self): pass

        def execute(self, streams):
            # 多内容流须合并后统一过滤：q/cm 与 BT 可能分属不同流，
            # 分开过滤会丢图形状态导致坐标变换错误。
            raws = [stream_value(s).get_data() for s in streams]
            joined = b"\n".join(raws)
            if b"BT" not in joined and b"Do" not in joined:
                return
            st = stream_value(streams[0])
            st.data = _prune_content_stream_for_text(joined)
            st.rawdata = None
            super().execute([streams[0]])

    chars_out = []
    with open(pdf_path, "rb") as fp:
        parser = PDFParser(fp)
        doc = PDFDocument(parser)
        # 懒枚举到目标页为止：list(create_pages) 会解析全文档每一页的
        # 内容流（71 页施工图实测约 1.4s 纯浪费），目标页靠前时尤甚。
        target = None
        for _i, _pg in enumerate(PDFPage.create_pages(doc)):
            target = _pg
            if _i >= page_index:
                break
        if target is None:
            return chars_out
        class _CidTrackingAggregator(PDFPageAggregator):
            def __init__(self, rsrcmgr, pageno=1, laparams=None):
                super().__init__(rsrcmgr, pageno=pageno, laparams=laparams)
                self._next_char_explicit_pos = True
                self._font_refs = {}

            def render_string_horizontal(
                self, seq, matrix, pos, font, fontsize, scaling,
                charspace, wordspace, rise, dxscale, ncs, graphicstate
            ):
                from pdfminer import utils as _pm_utils
                (x, y) = pos
                needcharspace = False
                self._next_char_explicit_pos = True
                for obj in seq:
                    if isinstance(obj, (int, float)):
                        x -= obj * dxscale
                        if abs(float(obj)) > 1e-3:
                            self._next_char_explicit_pos = True
                        needcharspace = True
                    elif isinstance(obj, bytes):
                        for cid in font.decode(obj):
                            if needcharspace:
                                x += charspace
                            x += self.render_char(
                                _pm_utils.translate_matrix(matrix, (x, y)),
                                font,
                                fontsize,
                                scaling,
                                rise,
                                cid,
                                ncs,
                                graphicstate,
                            )
                            if cid == 32 and wordspace:
                                x += wordspace
                            needcharspace = True
                return (x, y)

            def render_char(self, matrix, font, fontsize, scaling, rise, cid, ncs, graphicstate):
                objs = getattr(self.cur_item, "_objs", None)
                n_before = len(objs) if objs is not None else 0
                explicit_pos = bool(getattr(self, "_next_char_explicit_pos", False))
                self._next_char_explicit_pos = False
                adv = super().render_char(matrix, font, fontsize, scaling, rise, cid, ncs, graphicstate)
                if objs is not None and len(objs) > n_before:
                    item = objs[-1]
                    if isinstance(item, LTChar):
                        item._pdf_cid = cid
                        # Multiple Type3/Type0 font resources can reuse one
                        # display name but have independent character codes.
                        self._font_refs[id(font)] = font
                        item._pdf_font_identity = id(font)
                        item._pdf_vertical = bool(font.is_vertical())
                        item._pdf_fontsize = float(fontsize)
                        item._pdf_scaling = float(scaling)
                        item._pdf_rise = float(rise)
                        item._pdf_explicit_pos = explicit_pos
                return adv

        class _SourceFontResourceManager(PDFResourceManager):
            def get_font(self, objid, spec):
                font = super().get_font(objid, spec)
                # Called for the descendant spec by PDFResourceManager's
                # Type0 dispatch. Preserve explicit ToUnicode and all
                # successfully decoded fonts. Recover only from embedded
                # TrueType metadata, with no external font substitutions.
                try:
                    if (literal_name(spec.get("Subtype")) == "CIDFontType2"
                            and literal_name(spec.get("Encoding")) in ("Identity-H", "Identity-V")
                            and "ToUnicode" not in spec
                            and getattr(font, "unicode_map", None) is None):
                        desc = dict_value(spec.get("FontDescriptor", {}))
                        fstream = stream_value(desc["FontFile2"])
                        cidmap = resolve1(spec.get("CIDToGIDMap"))
                        if cidmap is None:
                            pass
                        elif hasattr(cidmap, "get_data"):
                            cidmap = cidmap.get_data()
                        elif literal_name(cidmap) == "Identity":
                            cidmap = None
                        else:
                            return font
                        mapping = recover_embedded_cid_unicode_map(fstream.get_data(), cidmap)
                        if mapping:
                            umap = FileUnicodeMap()
                            umap.cid2unichr.update(mapping)
                            font.unicode_map = umap
                except Exception:
                    # Bad/unsupported embedded font retains the existing
                    # explicit uncertainty/outline fallback, not guessed text.
                    pass
                return font

        rsrcmgr = _SourceFontResourceManager()
        device = _CidTrackingAggregator(rsrcmgr, laparams=None)
        interpreter = _FastTextInterpreter(rsrcmgr, device)
        interpreter.process_page(target)
        layout = device.get_result()
        stack = [layout]
        while stack:
            obj = stack.pop()
            if isinstance(obj, LTChar):
                ncolor = _normalize_ncolor(getattr(obj.graphicstate, "ncolor", None))
                chars_out.append({
                    "text": obj.get_text(),
                    "matrix": obj.matrix,
                    "x0": obj.x0,
                    "y0": obj.y0,
                    "x1": obj.x1,
                    "y1": obj.y1,
                    "width": obj.width,
                    "height": obj.height,
                    "fontname": obj.fontname,
                    "cid": getattr(obj, "_pdf_cid", None),
                    "font_identity": getattr(obj, "_pdf_font_identity", None),
                    "advance": getattr(obj, "adv", None),
                    "vertical_font": getattr(obj, "_pdf_vertical", None),
                    "fontsize": getattr(obj, "_pdf_fontsize", None),
                    "scaling": getattr(obj, "_pdf_scaling", None),
                    "rise": getattr(obj, "_pdf_rise", None),
                    "size": getattr(obj, "size", None),
                    "explicit_pos": getattr(obj, "_pdf_explicit_pos", None),
                    "non_stroking_color": ncolor,
                })
            elif isinstance(obj, LTContainer):
                stack.extend(reversed(obj._objs))
    return chars_out


def _digit_gap_breaks_cluster(prev_txt, next_txt, gap, base_h):
    """嵌入文字聚类时数字-数字大间隙应断开（链式尺寸相邻标签防粘连）。

    正常数字字内间隙远小于字高（TrueType 数字前进宽约 0.55 字高、
    字形宽约 0.5 字高，间隙约 0.05 字高）；链式尺寸相邻标签间隙
    可达 0.4 字高以上。仅数字与数字直接相邻时判断，小数点、空格、
    字母参与的正常数字（如 '315.5'、'100 200'）不受影响。
    """
    if not prev_txt or not next_txt or base_h <= 0:
        return False
    return (
        prev_txt[-1].isascii() and prev_txt[-1].isdigit()
        and next_txt[0].isascii() and next_txt[0].isdigit()
        and gap > 0.30 * base_h
    )


def extract_sorted_pdf_texts(pdf_path, bt_records, escaped_slashes=None, all_strokes_pt=None, page_index=0, plumber_doc=None):
    escaped_slashes = escaped_slashes or []
    all_strokes_pt = all_strokes_pt or []
    out_groups = []

    # 收集图纸中的竖直分隔线段（如标题栏/明细表单元格竖线），按 vx 排序并用二分检索加速
    vert_barriers = []
    for st in all_strokes_pt:
        pts = st['pts']
        for k in range(len(pts) - 1):
            p0, p1 = pts[k], pts[k + 1]
            if abs(p0[0] - p1[0]) < 1.5 and abs(p1[1] - p0[1]) > 6.0:
                vx = 0.5 * (p0[0] + p1[0])
                vy0, vy1 = min(p0[1], p1[1]), max(p0[1], p1[1])
                vert_barriers.append((vx, vy0, vy1))
    vert_barriers.sort(key=lambda b: b[0])
    vb_xs = [b[0] for b in vert_barriers]

    def crosses_vertical_barrier(c1, c2):
        if not vert_barriers or abs(c1["angle"]) > 5.0:
            return False
        x_left = min(c1["e"], c2["e"]) + 0.5
        x_right = max(c1["e"], c2["e"]) - 0.5
        if x_right <= x_left:
            return False
        ym = 0.5 * (c1["f"] + c2["f"])
        lo = bisect_right(vb_xs, x_left)
        hi = bisect_left(vb_xs, x_right)
        for idx in range(lo, hi):
            _, vy0, vy1 = vert_barriers[idx]
            if vy0 + 0.5 <= ym <= vy1 - 0.5:
                return True
        return False

    doc = plumber_doc
    close_doc = False
    raw_chars = None
    if doc is None:
        try:
            raw_chars = _extract_page_chars_fast(pdf_path, page_index=page_index)
        except Exception:
            raw_chars = None
    if raw_chars is None:
        if doc is None:
            doc = pdfplumber.open(pdf_path)
            close_doc = True
    try:
        if raw_chars is None:
            p = doc.pages[min(page_index, len(doc.pages) - 1)]
            raw_chars = p.chars
        char_items = []
        seen_char_pos = set()
        cjk_overprints = defaultdict(list)

        # 预排序 bt_records 按 x 坐标，用二分 + 剪枝加速最近图层归属查询（从 O(G*B) 降至 O(G*log B)）
        bt_sorted = sorted(bt_records, key=lambda r: r[0]) if bt_records else []
        bt_xs = [r[0] for r in bt_sorted]

        def _nearest_bt(qx, qy):
            if not bt_sorted:
                return (0, 0, "0", 0)
            idx_b = bisect_left(bt_xs, qx)
            best_r = bt_sorted[idx_b] if idx_b < len(bt_sorted) else bt_sorted[-1]
            best_d = math.hypot(best_r[0] - qx, best_r[1] - qy)
            # 向右扫描
            k = idx_b
            n_bt = len(bt_sorted)
            while k < n_bt:
                r = bt_sorted[k]
                dx_b = r[0] - qx
                if dx_b >= best_d:
                    break
                d = math.hypot(dx_b, r[1] - qy)
                if d < best_d:
                    best_d = d
                    best_r = r
                k += 1
            # 向左扫描
            k = idx_b - 1
            while k >= 0:
                r = bt_sorted[k]
                dx_b = qx - r[0]
                if dx_b >= best_d:
                    break
                d = math.hypot(dx_b, r[1] - qy)
                if d < best_d:
                    best_d = d
                    best_r = r
                k -= 1
            return best_r

        for ch in raw_chars:
            txt_raw = auto_fix_pdf_mojibake(ch["text"])
            if not txt_raw:
                continue
            # 保留显式空格字符参与聚类：长文本词间空格丢失的主因是空格被提前过滤，
            # 之后只能靠几何间隙猜测。空格以单空格归一化保留。
            if not txt_raw.strip():
                txt_raw = " "
            a, b, c_mat, d_mat, e, f_mat = ch["matrix"]
            raw_angle = math.degrees(math.atan2(b, a))
            if abs(raw_angle) < 1.5:
                angle = 0.0
            elif abs(raw_angle - 90.0) < 1.5:
                angle = 90.0
            elif abs(raw_angle + 90.0) < 1.5 or abs(raw_angle - 270.0) < 1.5:
                angle = -90.0
            else:
                angle = raw_angle

            rad = math.radians(angle)
            cos_r, sin_r = math.cos(rad), math.sin(rad)
            font_h = abs(ch["width"] * sin_r) + abs(ch["height"] * cos_r)
            char_w = abs(ch["width"] * cos_r) + abs(ch["height"] * sin_r)
            # AABB projection double-counts the two axes for oblique text.
            # Use the source text-space advance and transformed em height
            # where pdfminer has supplied the actual horizontal font state.
            # This prevents close, parallel angled notes from stealing
            # characters from one another; no guessed font metrics.
            advance = ch.get("advance")
            size = ch.get("fontsize")
            if ch.get("vertical_font") is False and advance is not None and size is not None:
                basis_len = math.hypot(a, b)
                if basis_len > 1e-8:
                    actual_width = abs(float(advance)) * basis_len
                    actual_height = abs((-b * c_mat + a * d_mat) / basis_len * float(size))
                    if math.isfinite(actual_width) and math.isfinite(actual_height) and actual_height > 1e-6:
                        font_h, char_w = actual_height, actual_width
            if txt_raw not in (".", "-", "_"):
                font_h = max(font_h, 2.0)
            fn_name = str(ch.get("fontname", "")).upper()
            c_txt = GDT_SYMBOL_MAP.get(txt_raw, txt_raw) if "GDT" in fn_name else txt_raw
            # Solid Edge ISO1Symbols encodes the diameter glyph as Latin O.
            # Restrict this verified CAD symbol mapping to that exact font
            # family (never reinterpret ordinary engineering O/letter IDs).
            if fn_name.rsplit('+', 1)[-1] == 'SOLIDEDGEISO1SYMBOLS' and txt_raw == 'O':
                c_txt = 'Ø'

            # 过滤同坐标重影字符
            dedup_key = (c_txt, round(e, 1), round(f_mat, 1), round(angle, 0))
            if dedup_key in seen_char_pos:
                continue
            seen_char_pos.add(dedup_key)

            color = _normalize_ncolor(ch.get("non_stroking_color"))
            # Real manufacturing title blocks may overprint an identical
            # Chinese glyph to mimic bold (e.g. two origins 0.24 pt apart).
            # Require same source font/CID, color, angle and glyph extent;
            # otherwise leave the original glyphs alone.
            if len(c_txt) == 1 and '\u3400' <= c_txt <= '\u9fff' and ch.get('cid') is not None:
                cell = 0.35
                ix, iy = math.floor(e / cell), math.floor(f_mat / cell)
                identity = (_font_source_key(ch), ch['cid'], c_txt, round(angle, 2), color)
                near = min(cell, font_h * 0.04)
                if any(math.hypot(e - px, f_mat - py) <= near
                       and abs(font_h - ph) <= 0.02 * font_h
                       and abs(char_w - pw) <= 0.02 * max(char_w, 1e-6)
                       for dx in (-1, 0, 1) for dy in (-1, 0, 1)
                       for px, py, ph, pw in cjk_overprints.get((identity, ix + dx, iy + dy), ())):
                    continue
                cjk_overprints[(identity, ix, iy)].append((e, f_mat, font_h, char_w))
            along = e * cos_r + f_mat * sin_r
            perp = -e * sin_r + f_mat * cos_r
            char_items.append({
                "txt": c_txt,
                "e": e,
                "f": f_mat,
                "angle": angle,  # 保留 -90° 符号，勿归一为 +90°（差180°翻转）
                "rad": rad,
                "font_h": font_h,
                "char_w": min(max(char_w, font_h * 0.35), font_h * 2.50),
                "along": along,
                "perp": perp,
                "color": color,
                "fontname": str(ch.get("fontname", "") or ""),
                "font_identity": ch.get("font_identity"),
                "cid": ch.get("cid"),
                "matrix": ch.get("matrix"),
                "fontsize": ch.get("fontsize"),
                "scaling": ch.get("scaling"),
                "rise": ch.get("rise"),
                "size": ch.get("size"),
                "explicit_pos": ch.get("explicit_pos"),
                "x0": ch.get("x0"),
                "y0": ch.get("y0"),
                "x1": ch.get("x1"),
                "y1": ch.get("y1"),
            })

        for sx, sy, s_ang, s_fh in escaped_slashes:
            if not any(math.hypot(c["e"] - sx, c["f"] - sy) < s_fh * 0.25 and c["txt"] == "/" for c in char_items):
                rad = math.radians(s_ang)
                cos_r, sin_r = math.cos(rad), math.sin(rad)
                along = sx * cos_r + sy * sin_r
                perp = -sx * sin_r + sy * cos_r
                char_items.append({
                    "txt": "/",
                    "e": sx,
                    "f": sy,
                    "angle": s_ang,
                    "rad": rad,
                    "font_h": s_fh,
                    "char_w": s_fh * 0.35,
                    "along": along,
                    "perp": perp,
                    "color": (0.0, 0.0, 0.0),
                })

        # 按 (角度桶, perp 空间桶) 索引字符，避免每次聚类 O(N^2) 扫描全部字符
        perp_cell = 4.0
        buckets = defaultdict(list)
        for idx_c, c in enumerate(char_items):
            r_key = int(round(c["rad"] * 20.0))
            p_key = int(math.floor(c["perp"] / perp_cell))
            buckets[(r_key, p_key)].append(idx_c)

        used = [False] * len(char_items)
        for i in range(len(char_items)):
            if used[i]:
                continue
            seed = char_items[i]
            used[i] = True
            cluster = [seed]
            seed_rk = int(round(seed["rad"] * 20.0))
            changed = True
            while changed:
                changed = False
                a_min = min(c["along"] for c in cluster)
                a_max = max(c["along"] + c["char_w"] for c in cluster)
                base_perp = float(np.median([c["perp"] for c in cluster]))
                non_dot_hs = [c["font_h"] for c in cluster if c["txt"] not in (".", "°", "/")]
                base_h = max(non_dot_hs) if non_dot_hs else max(c["font_h"] for c in cluster)
                has_pm = any(("±" in c["txt"]) or ("%%p" in c["txt"]) for c in cluster)
                perp_tol = base_h * 0.20
                pk_lo = int(math.floor((base_perp - perp_tol) / perp_cell))
                pk_hi = int(math.floor((base_perp + perp_tol) / perp_cell))
                max_gap = base_h * 0.44

                for rk in (seed_rk - 1, seed_rk, seed_rk + 1):
                    for pk in range(pk_lo, pk_hi + 1):
                        cand_indices = buckets.get((rk, pk))
                        if not cand_indices:
                            continue
                        for j in cand_indices:
                            if used[j]:
                                continue
                            cand = char_items[j]
                            if cand["color"] != seed["color"]:
                                continue
                            if abs(cand["rad"] - seed["rad"]) > 0.05:
                                continue
                            if abs(cand["perp"] - base_perp) > perp_tol:
                                continue
                            if cand["txt"] not in (".", "°", "/"):
                                h_ratio = min(cand["font_h"], base_h) / max(cand["font_h"], base_h)
                                allow_small = (
                                    has_pm
                                    or ("±" in cand["txt"])
                                    or ("%%p" in cand["txt"])
                                    or (cand["txt"] in ("h", "F", "H", "g", "6", "7") and any(("Φ" in c["txt"]) or ("%%c" in c["txt"]) or ("M" in c["txt"]) for c in cluster))
                                )
                                if h_ratio < (0.62 if allow_small else 0.86):
                                    continue
                            c_start = cand["along"]
                            c_end = cand["along"] + cand["char_w"]
                            if (a_min - max_gap <= c_end) and (c_start <= a_max + max_gap):
                                nearest_c = min(cluster, key=lambda c: abs(c["along"] - cand["along"]))
                                char_gap = max(
                                    cand["along"] - (nearest_c["along"] + nearest_c["char_w"]),
                                    nearest_c["along"] - (cand["along"] + cand["char_w"]),
                                )
                                if char_gap > base_h * 0.08 and crosses_vertical_barrier(nearest_c, cand):
                                    continue
                                if _digit_gap_breaks_cluster(
                                        nearest_c["txt"], cand["txt"],
                                        char_gap, base_h):
                                    continue
                                cluster.append(cand)
                                used[j] = True
                                changed = True
                                if c_start < a_min:
                                    a_min = c_start
                                if c_end > a_max:
                                    a_max = c_end

            cluster.sort(key=lambda c: c["along"])
            parts = []
            for k_c, c in enumerate(cluster):
                if k_c > 0:
                    prev_c = cluster[k_c - 1]
                    gap = c["along"] - (prev_c["along"] + prev_c["char_w"])
                    if gap > prev_c["font_h"] * 0.12:
                        p_ch = prev_c["txt"][-1] if prev_c["txt"] else ""
                        n_ch = c["txt"][0] if c["txt"] else ""
                        if (p_ch.isascii() and n_ch.isascii()) and not (p_ch in "+-" or n_ch in ".,:"):
                            parts.append(" ")
                parts.append(c["txt"])
            raw_str = "".join(parts)
            raw_str = re.sub(r" {2,}", " ", raw_str).strip()
            if "()" in raw_str and len(raw_str) > 2:
                inner = raw_str.replace("()", "").strip()
                raw_str = f"({inner})"
            raw_str = _RE_RC_FRAC.sub(r'Rc \1/\2', raw_str)
            raw_str = restore_english_spacing(raw_str)
            if not raw_str.strip():
                continue

            sx, sy = cluster[0]["e"], cluster[0]["f"]
            ex = cluster[-1]["e"] + cluster[-1]["char_w"] * math.cos(seed["rad"])
            ey = cluster[-1]["f"] + cluster[-1]["char_w"] * math.sin(seed["rad"])
            non_dot_hs = [c["font_h"] for c in cluster if c["txt"] not in (".", "°", "/")]
            max_h = max(non_dot_hs) if non_dot_hs else max(c["font_h"] for c in cluster)
            best_bt = _nearest_bt(sx, sy)
            aci = pdf_rgb_to_color_token(seed["color"])
            layer = best_bt[2]
            if layer == "0" and color_token_aci(aci) == 3:
                layer = "DIM"
            fn_counts = defaultdict(int)
            for c in cluster:
                fn_c = c.get("fontname") or ""
                if fn_c:
                    fn_counts[(fn_c, c.get("font_identity"))] += 1
            dom_font, dom_identity = max(fn_counts.items(), key=lambda kv: kv[1])[0] if fn_counts else ("", None)
            out_groups.append({
                "text": raw_str,
                "x": sx,
                "y": sy,
                "end_x": ex,
                "end_y": ey,
                "cx": 0.5 * (sx + ex),
                "cy": 0.5 * (sy + ey),
                "font_h": max_h,
                "angle": seed["angle"],
                "aci": aci,
                "layer": layer,
                "stream_pos": best_bt[3],
                "fontname": dom_font,
                "font_identity": dom_identity,
                "chars": [
                    {
                        "text": c["txt"],
                        "fontname": c.get("fontname", ""),
                        "font_identity": c.get("font_identity"),
                        "cid": c.get("cid"),
                        "matrix": c.get("matrix"),
                        "fontsize": c.get("fontsize"),
                        "scaling": c.get("scaling"),
                        "rise": c.get("rise"),
                        "size": c.get("size"),
                        "explicit_pos": c.get("explicit_pos"),
                        "x0": c.get("x0"),
                        "y0": c.get("y0"),
                        "x1": c.get("x1"),
                        "y1": c.get("y1"),
                    }
                    for c in cluster
                ],
            })

        # 识别 ToUnicode 塌缩/损坏的子集化 CID 字体并标记不可信文本组
        untrusted_fonts = detect_untrusted_cid_fonts(raw_chars, out_groups)
        for g in out_groups:
            g["cid_untrusted"] = bool(g.get("is_garbled_cid") or _font_source_key(g) in untrusted_fonts
                                      or any(_font_source_key(c) in untrusted_fonts for c in g.get("chars", ())))
    finally:
        if close_doc and doc is not None:
            try:
                doc.close()
            except Exception:
                pass
    return out_groups


_NARROW_WIDTH_CHARS = frozenset("1Iil|!.,:;'\"()[]{} /\\-")
_WIDE_WIDTH_CHARS = frozenset("WMwm@%#")


def _is_cjk_or_fullwidth(ch):
    code = ord(ch)
    return (
        0x3000 <= code <= 0x303F
        or 0x3400 <= code <= 0x4DBF
        or 0x4E00 <= code <= 0x9FFF
        or 0xF900 <= code <= 0xFAFF
        or 0xFF00 <= code <= 0xFFEF
    )


def compute_adaptive_width_factor(text, actual_span, h_eff, default_wf=0.78, min_wf=0.55, max_wf=1.05):
    """
    根据 PDF 实测文字跨度 actual_span 与 CAD 有效字高 h_eff 估算自适应 DXF 宽度因子（组码 41）。
    - 单字或极窄符号（如 '1', 'I', '.'）直接回退 default_wf，避免窄字符被异常拉宽或压扁；
    - 多字符文本按 CJK / 宽拉丁 / 窄符号 / 常规 ASCII 分档估算 wf=1.0 时的基准宽度，
      并将比值钳位在 [min_wf, max_wf]（默认 [0.55, 1.05]）。
    """
    if not text:
        return default_wf
    stripped = str(text).strip()
    if len(stripped) <= 1:
        return default_wf
    if len(stripped) == 2 and all(ch in _NARROW_WIDTH_CHARS for ch in stripped):
        return default_wf
    try:
        span = float(actual_span)
        h = float(h_eff)
    except (TypeError, ValueError):
        return default_wf
    if not (math.isfinite(span) and math.isfinite(h)) or span <= 1e-6 or h <= 1e-6:
        return default_wf

    units = 0.0
    for ch in stripped:
        if _is_cjk_or_fullwidth(ch):
            units += 1.0
        elif ch in _NARROW_WIDTH_CHARS:
            units += 0.45
        elif ch in _WIDE_WIDTH_CHARS:
            units += 0.90
        else:
            units += 0.75

    est_w_at_1 = units * h
    if est_w_at_1 <= 1e-6:
        return default_wf
    wf = span / est_w_at_1
    wf = max(float(min_wf), min(float(max_wf), wf))
    return round(wf, 4)
