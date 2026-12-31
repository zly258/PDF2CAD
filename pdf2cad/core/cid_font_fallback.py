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
"""子集化 Type0/CID 字体 ToUnicode 塌缩检测与内嵌字形矢量轮廓提取（降级为 SHX_TXT_k 块，消除中文乱码）。"""
from collections import defaultdict
import io
import math
import re
import struct

from .geometry import cubic_bezier

_RE_SUBSET_PREFIX = re.compile(r"^[A-Z]{6}\+")


def _is_cjk_ideograph(ch):
    code = ord(ch)
    return 0x4E00 <= code <= 0x9FFF or 0x3400 <= code <= 0x4DBF


def is_subset_fontname(fontname):
    """判断字体名是否带有 PDF 标准 6 位大写字母子集前缀（如 STNOQQ+宋体 / ABCDEF+SimSun）。"""
    if not fontname:
        return False
    name = str(fontname).lstrip("/")
    return bool(_RE_SUBSET_PREFIX.match(name))


def _normalize_font_key(fontname):
    if not fontname:
        return ""
    if isinstance(fontname, (bytes, bytearray)):
        for enc in ("utf-8", "gb18030", "latin1"):
            try:
                fontname = fontname.decode(enc)
                break
            except UnicodeDecodeError:
                continue
    s = str(fontname).strip()
    if len(s) >= 3 and s[:2] in ("b'", 'b"') and s[-1] == s[1]:
        inner = s[2:-1]
        try:
            raw = inner.encode("latin1").decode("unicode_escape").encode("latin1")
            for enc in ("utf-8", "gb18030", "latin1"):
                try:
                    s = raw.decode(enc)
                    break
                except UnicodeDecodeError:
                    continue
        except Exception:
            s = inner
    return s.lstrip("/").strip()


def is_garbled_cid_text(text, fontname=""):
    """
    判断一段 PDF 内嵌文字提取结果是否呈现 ToUnicode CMap 塌缩/损坏乱码特征：
    1. 含替代符 '\\ufffd'、'(cid:...)' 或私用区字符 (U+E000..U+F8FF)；
    2. 含 3 个及以上连续相同汉字（如 '外外外外'、'参外外外外立梃'）；
    3. 含 >= 2 组连续重叠相同汉字对（如 '17.6彩彩建建钢彩'、'8.3在在...厂厂...'）；
    4. 长中文串（>= 6 汉字）唯一字符占比 <= 0.45，或子集字体中 >= 4 汉字唯一占比 <= 0.50 且存在相邻重复汉字。
    """
    if not text:
        return False
    s = str(text)
    if "\ufffd" in s or "(cid:" in s.lower():
        return True
    if any(0xE000 <= ord(ch) <= 0xF8FF for ch in s):
        return True

    cjk = [ch for ch in s if _is_cjk_ideograph(ch)]
    n_cjk = len(cjk)
    if n_cjk < 3:
        return False

    # 统计连续相同汉字游程与相邻重复对
    max_run = 1
    curr_run = 1
    adj_pairs = 0
    # Keep separators: e.g. 双X双Y双Z is not a run of three 双;
    # stripping Latin identifiers caused valid Chinese engineering notes to
    # be flagged as corrupted CID text and discarded.
    for i in range(1, len(s)):
        if _is_cjk_ideograph(s[i]) and s[i] == s[i - 1]:
            curr_run += 1
            if curr_run > max_run:
                max_run = curr_run
            if curr_run == 2:
                adj_pairs += 1
        else:
            curr_run = 1

    if max_run >= 3:
        return True
    if adj_pairs >= 2:
        return True

    uniq_ratio = len(set(cjk)) / float(n_cjk)
    if n_cjk >= 6 and uniq_ratio <= 0.45 and adj_pairs >= 1:
        return True
    if is_subset_fontname(fontname) and n_cjk >= 4 and uniq_ratio <= 0.50 and adj_pairs >= 1:
        return True
    return False


def _font_source_key(record):
    """Resource identity, not a potentially shared display/BaseFont name."""
    name = _normalize_font_key(record.get("fontname", ""))
    identity = record.get("font_identity")
    return name if identity is None else (name, identity)


def _font_source_name(key):
    return key[0] if isinstance(key, tuple) else key


def detect_untrusted_cid_fonts(raw_chars, text_groups):
    """
    结合字符级 CID->Unicode 碰撞检测与页面级字体污染传播，识别 ToUnicode CMap 塌缩/不可信的子集化字体集合。
    - 信号 A（确定性 CMap 塌缩）：同一子集字体下多个不同 CID 映射到同一非空白汉字；
    - 信号 B（未定义/PUA 占比过高）：同一子集字体中 >= 15% 字符解码为 '\\ufffd' / '(cid:...)' / PUA；
    - 信号 C（字体级污染传播）：同一子集字体在页面上有 >= 2 个文本组（或占其 CJK 文本组 >= 20%）触发乱码重复特征。
    """
    untrusted = set()

    # 1) 字符级统计：CID -> Unicode 碰撞与坏字符比例
    font_char_total = defaultdict(int)
    font_bad_chars = defaultdict(int)
    font_uni_to_cids = defaultdict(lambda: defaultdict(set))

    for ch in (raw_chars or ()):
        fn = _font_source_key(ch)
        if not _font_source_name(fn):
            continue
        txt = str(ch.get("text") or "")
        cid = ch.get("cid")
        font_char_total[fn] += 1
        if "\ufffd" in txt or "(cid:" in txt.lower() or any(0xE000 <= ord(c) <= 0xF8FF for c in txt):
            font_bad_chars[fn] += 1
        if cid is not None and len(txt) == 1 and _is_cjk_ideograph(txt):
            font_uni_to_cids[fn][txt].add(int(cid))

    for fn, total in font_char_total.items():
        if total <= 0:
            continue
        is_sub = is_subset_fontname(_font_source_name(fn))
        if is_sub and (font_bad_chars[fn] / float(total)) >= 0.15:
            untrusted.add(fn)
            continue
        uni_map = font_uni_to_cids.get(fn)
        if uni_map:
            collisions = sum(1 for cids in uni_map.values() if len(cids) >= 2)
            max_multi = max((len(cids) for cids in uni_map.values()), default=0)
            if (is_sub and (collisions >= 2 or max_multi >= 3)) or (collisions >= 3 or max_multi >= 4):
                untrusted.add(fn)

    # 2) 页面文本组级污染传播（确保同一损坏子集字体的短词/2字标签也被一并降级）
    font_cjk_groups = defaultdict(int)
    font_garbled_groups = defaultdict(int)
    for g in (text_groups or ()):
        fn = _font_source_key(g)
        txt = str(g.get("text") or "")
        has_cjk = any(_is_cjk_ideograph(c) for c in txt)
        if has_cjk and fn:
            font_cjk_groups[fn] += 1
        if is_garbled_cid_text(txt, fontname=_font_source_name(fn)):
            g["is_garbled_cid"] = True
            if fn:
                font_garbled_groups[fn] += 1

    for fn, bad_g in font_garbled_groups.items():
        if not is_subset_fontname(_font_source_name(fn)):
            continue
        tot_g = max(font_cjk_groups.get(fn, 0), bad_g)
        if bad_g >= 2 or (tot_g <= 3 and bad_g >= 1) or (tot_g > 0 and bad_g / float(tot_g) >= 0.20):
            untrusted.add(fn)

    return untrusted


def recover_embedded_cid_unicode_map(font_bytes, cid_to_gid=None):
    """Invert the embedded TrueType Unicode cmap through the PDF CID→GID map.

    Only a unique Unicode scalar for a nonzero glyph is evidence. Conflicts
    between Unicode subtables/aliases, absent glyphs, private-use values and
    malformed CID maps are intentionally unresolved. No external font,
    character-shape guess, or PDF BaseFont-name heuristic is used.
    """
    from fontTools.ttLib import TTFont

    with TTFont(io.BytesIO(font_bytes), lazy=True) as font:
        if "cmap" not in font or "glyf" not in font:
            return {}
        glyph_to_chars = defaultdict(set)
        for table in font["cmap"].tables:
            if not table.isUnicode() or not hasattr(table, "cmap"):
                continue
            for code, glyph in table.cmap.items():
                if not isinstance(code, int) or not (0 <= code <= 0x10FFFF):
                    continue
                glyph_to_chars[glyph].add(code)
        gid_to_char = {}
        for glyph, codepoints in glyph_to_chars.items():
            if len(codepoints) != 1:
                continue
            code = next(iter(codepoints))
            ch = chr(code)
            if not (ch.isprintable() or ch == " ") or code == 0xFFFD:
                continue
            if 0xE000 <= code <= 0xF8FF or 0xF0000 <= code <= 0x10FFFD:
                continue
            gid = font.getGlyphID(glyph)
            if gid > 0:
                gid_to_char[gid] = ch

        if cid_to_gid is None:
            return {gid: ch for gid, ch in gid_to_char.items() if gid <= 0xFFFF}
        if len(cid_to_gid) % 2 or len(cid_to_gid) > 2 * 65536:
            return {}
        return {
            cid: gid_to_char[gid]
            for cid, (gid,) in enumerate(struct.iter_unpack(">H", cid_to_gid))
            if gid in gid_to_char
        }


def recover_cid_unicode_from_glyphs(ttfont, gid):
    """可选扩展接口：基于嵌入字形轮廓相似度反查常见中文字体 Unicode（默认返回 None，直接走 1:1 矢量轮廓保真）。"""
    return None


def _collect_page_font_dicts(page_obj):
    """从 pypdf Page 对象（含嵌套 Form XObject）收集全部字体字典与嵌入流信息。"""
    font_entries = {}
    visited_xobjs = set()

    def _deref(obj):
        try:
            return obj.get_object() if hasattr(obj, "get_object") else obj
        except Exception:
            return obj

    def _scan_resources(res):
        res = _deref(res)
        if not isinstance(res, dict):
            return
        fonts = _deref(res.get("/Font"))
        if isinstance(fonts, dict):
            for _res_name, f_ref in fonts.items():
                f_obj = _deref(f_ref)
                if not isinstance(f_obj, dict):
                    continue
                base_font = _normalize_font_key(f_obj.get("/BaseFont", ""))
                if not base_font:
                    continue
                if base_font in font_entries:
                    continue
                # Type0 字体：从 DescendantFonts[0] 读取 FontDescriptor 与 CIDToGIDMap
                subtype = str(f_obj.get("/Subtype", ""))
                desc_font = f_obj
                cid2gid = "Identity"
                if subtype == "/Type0":
                    desc_arr = _deref(f_obj.get("/DescendantFonts"))
                    if isinstance(desc_arr, list) and desc_arr:
                        df0 = _deref(desc_arr[0])
                        if isinstance(df0, dict):
                            desc_font = df0
                            c2g = _deref(df0.get("/CIDToGIDMap"))
                            if c2g is not None and str(c2g) != "/Identity":
                                try:
                                    cid2gid = c2g.get_data()
                                except Exception:
                                    cid2gid = "Identity"
                fdesc = _deref(desc_font.get("/FontDescriptor"))
                font_bytes = None
                if isinstance(fdesc, dict):
                    for key in ("/FontFile2", "/FontFile3", "/FontFile"):
                        fstream = _deref(fdesc.get(key))
                        if fstream is not None and hasattr(fstream, "get_data"):
                            try:
                                font_bytes = fstream.get_data()
                                if font_bytes:
                                    break
                            except Exception:
                                pass
                if font_bytes:
                    entry = {"font_bytes": font_bytes, "cid2gid": cid2gid, "ttfont": None}
                    cand_names = [base_font]
                    desc_bf = _normalize_font_key(desc_font.get("/BaseFont", "")) if isinstance(desc_font, dict) else ""
                    if desc_bf:
                        cand_names.append(desc_bf)
                    fd_name = _normalize_font_key(fdesc.get("/FontName", "")) if isinstance(fdesc, dict) else ""
                    if fd_name:
                        cand_names.append(fd_name)
                    for nm in cand_names:
                        font_entries.setdefault(nm, entry)
                        if "+" in nm:
                            prefix = nm.split("+", 1)[0]
                            font_entries.setdefault(prefix + "+", entry)

        xobjs = _deref(res.get("/XObject"))
        if isinstance(xobjs, dict):
            for _xname, x_ref in xobjs.items():
                x_id = id(_deref(x_ref))
                if x_id in visited_xobjs:
                    continue
                visited_xobjs.add(x_id)
                x_obj = _deref(x_ref)
                if isinstance(x_obj, dict) and str(x_obj.get("/Subtype", "")) == "/Form":
                    _scan_resources(x_obj.get("/Resources"))

    _scan_resources(page_obj.get("/Resources"))
    return font_entries


def _get_loaded_ttfont(entry):
    """原子加载嵌入 TTF：仅当 head/glyph_order/glyph_set 全部解析成功后才写入缓存，绝不留下半初始化状态。"""
    if entry is None:
        return None
    if entry.get("load_failed"):
        return None
    if (
        entry.get("ttfont") is not None
        and entry.get("glyph_set") is not None
        and entry.get("glyph_order") is not None
        and entry.get("upem") is not None
    ):
        return entry["ttfont"]
    try:
        from fontTools.ttLib import TTFont
        tt = TTFont(io.BytesIO(entry["font_bytes"]), lazy=True)
        upem = float(tt["head"].unitsPerEm or 1000.0)
        glyph_order = tt.getGlyphOrder()
        glyph_set = tt.getGlyphSet()
        if not glyph_order or glyph_set is None:
            raise ValueError("empty glyph_order or glyph_set")
        # 全部解析成功后再原子写入 entry，避免 hmtx 截断等异常留下 ttfont 非空但缺少 glyph_set
        entry["upem"] = upem
        entry["glyph_order"] = glyph_order
        entry["glyph_set"] = glyph_set
        entry["ttfont"] = tt
        return tt
    except Exception:
        entry["load_failed"] = True
        entry["ttfont"] = None
        entry.pop("glyph_set", None)
        entry.pop("glyph_order", None)
        entry.pop("upem", None)
        return None


class _GlyfGlyphProxy:
    """将 glyf 表单个字形包装为兼容 DecomposingRecordingPen 的单参 draw(pen) 接口。"""
    __slots__ = ("_glyph", "_glyf")

    def __init__(self, glyph, glyf):
        self._glyph = glyph
        self._glyf = glyf

    def draw(self, pen):
        self._glyph.draw(pen, self._glyf)


class _GlyfTableGlyphSet:
    """只读 glyf 表适配层：完全绕过损坏/截断的 hmtx 与 cmap 表，支持简单与复合字形递归展开。"""
    __slots__ = ("_glyf",)

    def __init__(self, glyf):
        self._glyf = glyf

    def __contains__(self, name):
        return name in self._glyf

    def __getitem__(self, name):
        return _GlyfGlyphProxy(self._glyf[name], self._glyf)


def _get_loaded_glyf_direct(entry):
    """绕过损坏的 hmtx/cmap 表，直接原子加载嵌入 TTF 的 head + glyphOrder + glyf 表。"""
    if entry is None:
        return None
    if entry.get("glyf_failed"):
        return None
    if (
        entry.get("glyf_glyph_set") is not None
        and entry.get("glyf_order") is not None
        and entry.get("glyf_upem") is not None
    ):
        return entry["glyf_glyph_set"]
    try:
        from fontTools.ttLib import TTFont
        tt = TTFont(io.BytesIO(entry["font_bytes"]), lazy=True)
        if "glyf" not in tt or "head" not in tt:
            raise ValueError("missing glyf or head table")
        upem = float(tt["head"].unitsPerEm or 1000.0)
        glyph_order = tt.getGlyphOrder()
        glyf_table = tt["glyf"]
        if not glyph_order or glyf_table is None:
            raise ValueError("empty glyf table or glyph_order")
        glyf_gs = _GlyfTableGlyphSet(glyf_table)
        # 原子写入缓存
        entry["glyf_upem"] = upem
        entry["glyf_order"] = glyph_order
        entry["glyf_glyph_set"] = glyf_gs
        entry["glyf_ttfont"] = tt
        return glyf_gs
    except Exception:
        entry["glyf_failed"] = True
        entry.pop("glyf_glyph_set", None)
        entry.pop("glyf_order", None)
        entry.pop("glyf_upem", None)
        entry.pop("glyf_ttfont", None)
        return None


def _sample_quad_bezier(p0, p1, p2, steps=4):
    pts = []
    for k in range(1, steps + 1):
        t = k / float(steps)
        mt = 1.0 - t
        x = mt * mt * p0[0] + 2.0 * mt * t * p1[0] + t * t * p2[0]
        y = mt * mt * p0[1] + 2.0 * mt * t * p1[1] + t * t * p2[1]
        pts.append((x, y))
    return pts


def _recording_to_contours(recording_value, quad_steps=6):
    """将 fontTools DecomposingRecordingPen.value 离散化为闭合折线点列（字形单位坐标系）。"""
    q_steps = max(2, int(quad_steps or 6))
    contours = []
    curr = []
    last_pt = None
    for op, args in recording_value:
        if op == "moveTo":
            if len(curr) >= 2:
                contours.append(curr)
            p0 = (float(args[0][0]), float(args[0][1]))
            curr = [p0]
            last_pt = p0
        elif op == "lineTo":
            p1 = (float(args[0][0]), float(args[0][1]))
            if last_pt is None or math.hypot(p1[0] - last_pt[0], p1[1] - last_pt[1]) > 1e-4:
                curr.append(p1)
                last_pt = p1
        elif op == "qCurveTo":
            if not args:
                continue
            pts_arg = [(float(p[0]), float(p[1])) if p is not None else None for p in args]
            if pts_arg[-1] is None:
                # 全离曲线闭合轮廓
                off = pts_arg[:-1]
                if len(off) >= 2:
                    start = (0.5 * (off[-1][0] + off[0][0]), 0.5 * (off[-1][1] + off[0][1]))
                    curr = [start]
                    last_pt = start
                    for idx_o in range(len(off)):
                        c_pt = off[idx_o]
                        nxt = off[(idx_o + 1) % len(off)]
                        on_pt = (0.5 * (c_pt[0] + nxt[0]), 0.5 * (c_pt[1] + nxt[1]))
                        curr.extend(_sample_quad_bezier(last_pt, c_pt, on_pt, steps=q_steps))
                        last_pt = on_pt
                continue
            if last_pt is None:
                last_pt = pts_arg[0]
                curr = [last_pt]
            if len(pts_arg) == 1:
                curr.append(pts_arg[0])
                last_pt = pts_arg[0]
            else:
                for idx_q in range(len(pts_arg) - 1):
                    c_pt = pts_arg[idx_q]
                    if idx_q == len(pts_arg) - 2:
                        on_pt = pts_arg[-1]
                    else:
                        nxt = pts_arg[idx_q + 1]
                        on_pt = (0.5 * (c_pt[0] + nxt[0]), 0.5 * (c_pt[1] + nxt[1]))
                    curr.extend(_sample_quad_bezier(last_pt, c_pt, on_pt, steps=q_steps))
                    last_pt = on_pt
        elif op == "curveTo":
            if last_pt is not None and len(args) == 3:
                p1 = (float(args[0][0]), float(args[0][1]))
                p2 = (float(args[1][0]), float(args[1][1]))
                p3 = (float(args[2][0]), float(args[2][1]))
                sampled = cubic_bezier(last_pt, p1, p2, p3, steps=6, flatness_tol=1.5)
                curr.extend(sampled[1:])
                last_pt = p3
        elif op in ("closePath", "endPath"):
            if len(curr) >= 3:
                if math.hypot(curr[0][0] - curr[-1][0], curr[0][1] - curr[-1][1]) <= 1e-3:
                    curr = curr[:-1]
                if len(curr) >= 3:
                    contours.append(curr)
            curr = []
            last_pt = None
    if len(curr) >= 3:
        contours.append(curr)
    return contours


def _is_non_degenerate_stroke_group(strokes, min_span_pt=0.25):
    """校验提取出的矢量笔画组是否具有有效的二维包围盒（拒绝单条水平/竖直退化线）。"""
    if not strokes:
        return False
    xs = []
    ys = []
    for s_info in strokes:
        pts = s_info.get("pts")
        if not pts:
            continue
        for p in pts:
            xs.append(float(p[0]))
            ys.append(float(p[1]))
    if len(xs) < 3:
        return False
    span_x = max(xs) - min(xs)
    span_y = max(ys) - min(ys)
    if span_x <= min_span_pt or span_y <= min_span_pt:
        return False
    return True


def _extract_content_stream_strokes_for_group(group_item, all_strokes_pt, consumed_stroke_indices=None):
    """从 PDF 内容流矢量路径中抓取落在该 CID 文本组包围盒内的字形级矢量笔画（排除下划线/图框线等退化单线）。"""
    if not all_strokes_pt:
        return []
    font_h = max(float(group_item.get("font_h", 8.0) or 8.0), 2.0)
    xs = [float(group_item.get("x", 0.0)), float(group_item.get("end_x", group_item.get("x", 0.0)))]
    ys = [float(group_item.get("y", 0.0)), float(group_item.get("end_y", group_item.get("y", 0.0)))]
    ang = abs(float(group_item.get("angle", 0.0) or 0.0)) % 180.0
    if 45.0 < ang < 135.0:
        gx0 = min(xs) - font_h * 1.15
        gx1 = max(xs) + font_h * 0.35
        gy0 = min(ys) - font_h * 0.25
        gy1 = max(ys) + font_h * 0.25
    else:
        gx0 = min(xs) - font_h * 0.25
        gx1 = max(xs) + font_h * 0.25
        gy0 = min(ys) - font_h * 0.30
        gy1 = max(ys) + font_h * 1.15

    pad = max(1.5, 0.35 * font_h)
    max_glyph_span = max(font_h * 2.2, 12.0)
    matched = []
    matched_indices = []
    for s_idx, s_info in enumerate(all_strokes_pt):
        if consumed_stroke_indices is not None and s_idx in consumed_stroke_indices:
            continue
        pts = s_info.get("pts")
        if not pts or len(pts) < 2:
            continue
        sx0 = min(p[0] for p in pts)
        sx1 = max(p[0] for p in pts)
        sy0 = min(p[1] for p in pts)
        sy1 = max(p[1] for p in pts)
        if (sx1 - sx0) > max_glyph_span or (sy1 - sy0) > max_glyph_span:
            continue
        if sx0 >= gx0 - pad and sx1 <= gx1 + pad and sy0 >= gy0 - pad and sy1 <= gy1 + pad:
            matched.append(s_info)
            matched_indices.append(s_idx)

    # 严格反退化校验：内容流笔画必须包含 >= 2 条路径且整体包围盒宽/高均达到有效字形尺度，
    # 彻底避免单条水平下划线/表格短边（height==0）劫持文本并生成退化 SHX_TXT_k 块。
    min_dim = max(0.15 * font_h, 0.5)
    if len(matched) < 2 or not _is_non_degenerate_stroke_group(matched, min_span_pt=min_dim):
        return []

    if consumed_stroke_indices is not None:
        consumed_stroke_indices.update(matched_indices)
    return matched


def _resolve_char_page_transform(ch):
    """
    计算从归一化字形坐标 (gx/upem, gy/upem) 到 PDF 页面点坐标 (pt) 的精确仿射矩阵 (eff_a, eff_b, eff_c, eff_d, eff_e, eff_f)。

    PDF 规范中 pdfminer 的 LTChar.matrix = Tm * CTM，不含 Tf 字号（fontsize）、水平缩放（scaling = Tz/100）与基线抬升（rise = Ts）：
      x_text = (gx / upem) * fontsize * scaling
      y_text = (gy / upem) * fontsize + rise
      x_pt   = a * x_text + c * y_text + e
      y_pt   = b * x_text + d * y_text + f
    若上游为直接构造的合成矩阵（不含 fontsize 且不含 size），则认为 matrix 已包含字号缩放（向后兼容）。
    """
    mat = ch.get("matrix")
    a, b, c_m, d_m, e_m, f_m = [float(v) for v in mat]
    fs_raw = ch.get("fontsize")
    if fs_raw is not None:
        fs = float(fs_raw)
        hscale = float(ch["scaling"]) if ch.get("scaling") is not None else 1.0
        rise = float(ch["rise"]) if ch.get("rise") is not None else 0.0
    elif ch.get("size") is not None:
        mat_h = math.hypot(c_m, d_m)
        fs = float(ch["size"]) / mat_h if mat_h > 1e-9 else float(ch["size"])
        hscale = float(ch["scaling"]) if ch.get("scaling") is not None else 1.0
        rise = float(ch["rise"]) if ch.get("rise") is not None else 0.0
    else:
        fs = 1.0
        hscale = 1.0
        rise = 0.0

    eff_a = a * fs * hscale
    eff_b = b * fs * hscale
    eff_c = c_m * fs
    eff_d = d_m * fs
    eff_e = e_m + c_m * rise
    eff_f = f_m + d_m * rise
    # 水平正向文本优先使用字符自带的绝对页面 x0，彻底杜绝任何矩阵/步进漂移
    if abs(b) < 1e-6 and abs(c_m) < 1e-6 and a > 0.0 and d_m > 0.0 and ch.get("x0") is not None:
        eff_e = float(ch["x0"])
    return eff_a, eff_b, eff_c, eff_d, eff_e, eff_f


def _is_halfwidth_ascii_char(ch):
    """判断字符是否为半宽西文/数字/ASCII 标点（用于无可靠位移时的 0.5em 步进兜底）。"""
    txt = str(ch.get("text") or "")
    if len(txt) == 1:
        code = ord(txt)
        if 0x20 <= code < 0x7F:
            return True
    return False


def _compute_normalized_char_transforms(chars, max_gap_em=3.0):
    """
    逐字符绝对页面坐标定位（b5r7 彻底废除串内 advance 链式累加）：
    - 每个字符的定位原点 (ox, oy) 一律直接取该字符自身的绝对页面坐标 (eff_e, eff_f)
      （水平正向优先取 char['x0']），字符间绝不做任何链式 advance 累加，长串末端零累积漂移；
    - 保留 b5r5 的 > max_gap_em * em（默认 3×em）及法向 > 1.5×char_h 离群切分逻辑。
    """
    resolved = []
    prev_raw = None
    prev_basis = None
    run_id = 0

    for ch in chars:
        mat = ch.get("matrix")
        if not mat or len(mat) != 6:
            resolved.append(None)
            continue
        eff_a, eff_b, eff_c, eff_d, eff_e, eff_f = _resolve_char_page_transform(ch)
        norm_x = math.hypot(eff_a, eff_b)
        char_h = math.hypot(eff_c, eff_d)
        if char_h <= 1e-6:
            char_h = norm_x
        if norm_x <= 1e-6:
            norm_x = char_h
        if char_h <= 1e-6:
            resolved.append(None)
            continue

        if prev_raw is not None:
            p_ux, p_uy, p_vx, p_vy, p_em_x, p_char_h = prev_basis
            dx_raw = eff_e - prev_raw[0]
            dy_raw = eff_f - prev_raw[1]
            raw_along = dx_raw * p_ux + dy_raw * p_uy
            raw_perp = dx_raw * p_vx + dy_raw * p_vy
            if abs(raw_along) > float(max_gap_em) * p_em_x or abs(raw_perp) > 1.5 * p_char_h:
                run_id += 1

        ux = eff_a / norm_x
        uy = eff_b / norm_x
        vx = -uy
        vy = ux
        em_x = min(norm_x, char_h * 1.15) if norm_x >= 0.2 * char_h else char_h

        resolved.append((eff_a, eff_b, eff_c, eff_d, eff_e, eff_f, run_id))
        prev_raw = (eff_e, eff_f)
        prev_basis = (ux, uy, vx, vy, em_x, char_h)

    return resolved


def _signed_area_2d(pts):
    n = len(pts)
    if n < 3:
        return 0.0
    acc = 0.0
    for i in range(n):
        x0, y0 = pts[i]
        x1, y1 = pts[(i + 1) % n]
        acc += x0 * y1 - x1 * y0
    return 0.5 * acc


def _pt_in_poly_2d(pt, poly):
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


def build_glyph_solid_hatches(strokes, scale_from_pt=1.0, offset=(0.0, 0.0)):
    """
    将 CID/glyf 提取的闭合字形轮廓按字符分组构建原生 SOLID HATCH 列表：
    - 每个闭合外轮廓（偶嵌套深度）生成一个独立 SOLID HATCH；
    - 落在该外轮廓内部的直接内孔（奇嵌套深度，如 '口'/'回'/'日' 内腔）作为复合边界环附加到所属外轮廓 HATCH；
    - 保证实心 HATCH 数与闭合外轮廓数 1:1 一致，兼容 AcDbHatch 与 ezdxf audit 0/0。
    """
    ox, oy = float(offset[0]), float(offset[1])
    sc = float(scale_from_pt)
    by_char = defaultdict(list)
    for idx, s_info in enumerate(strokes or ()):
        if not s_info.get("cid_glyph_contour") or not s_info.get("closed"):
            continue
        raw_pts = s_info.get("pts") or []
        if len(raw_pts) < 3:
            continue
        pts_mm = [(float(p[0]) * sc - ox, float(p[1]) * sc - oy) for p in raw_pts]
        if len(pts_mm) >= 2 and math.hypot(pts_mm[0][0] - pts_mm[-1][0], pts_mm[0][1] - pts_mm[-1][1]) <= 1e-5:
            pts_mm = pts_mm[:-1]
        if len(pts_mm) < 3:
            continue
        area = abs(_signed_area_2d(pts_mm))
        if area <= 1e-6:
            continue
        c_key = s_info.get("cid_char_idx", idx)
        by_char[c_key].append((pts_mm, area, s_info.get("layer", "0"), s_info.get("aci", 7)))

    hatches = []
    for c_key in sorted(by_char.keys()):
        items = by_char[c_key]
        n = len(items)
        bboxes = []
        for pts_mm, _, _, _ in items:
            xs = [p[0] for p in pts_mm]
            ys = [p[1] for p in pts_mm]
            bboxes.append((min(xs), min(ys), max(xs), max(ys)))

        containers = [[] for _ in range(n)]
        for i in range(n):
            pt_i = items[i][0][0]
            bx0, by0, bx1, by1 = bboxes[i]
            for j in range(n):
                if i == j:
                    continue
                ox0, oy0, ox1, oy1 = bboxes[j]
                if bx0 < ox0 - 1e-4 or bx1 > ox1 + 1e-4 or by0 < oy0 - 1e-4 or by1 > oy1 + 1e-4:
                    continue
                if items[j][1] <= items[i][1] + 1e-6:
                    continue
                if _pt_in_poly_2d(pt_i, items[j][0]):
                    containers[i].append(j)

        depths = [len(c) for c in containers]
        outer_holes = {i: [] for i in range(n) if depths[i] % 2 == 0}
        for i in range(n):
            if depths[i] % 2 == 1 and containers[i]:
                # 找到面积最小的直接父外环
                direct_parents = [j for j in containers[i] if depths[j] == depths[i] - 1]
                if not direct_parents:
                    direct_parents = [j for j in containers[i] if depths[j] % 2 == 0]
                if direct_parents:
                    parent_idx = min(direct_parents, key=lambda j: items[j][1])
                    outer_holes[parent_idx].append(items[i][0])

        for i in sorted(outer_holes.keys()):
            outer_pts, _, lay, aci = items[i]
            hatches.append({
                "layer": lay,
                "aci": aci,
                "loops": [outer_pts] + outer_holes[i],
                "fill_rule": "evenodd",
                "lineweight": None,
            })
    return hatches


def _extract_chars_via_glyph_source(chars, font_entries, layer, aci, use_glyf_direct=False, group_tag=0):
    """按指定字形源（完整 glyph_set 或绕过 hmtx 的 glyf 直取）将字符列还原为 1:1 闭合矢量轮廓。"""
    try:
        from fontTools.pens.recordingPen import DecomposingRecordingPen
    except ImportError:
        return []

    char_transforms = _compute_normalized_char_transforms(chars)
    out_strokes = []
    for char_idx, (ch, xform) in enumerate(zip(chars, char_transforms)):
        if xform is None:
            continue
        fn = _normalize_font_key(ch.get("fontname", ""))
        entry = font_entries.get(fn)
        if entry is None and "+" in fn:
            entry = font_entries.get(fn.split("+", 1)[0] + "+")
        if entry is None:
            continue

        cid = ch.get("cid")
        if cid is None:
            continue

        if use_glyf_direct:
            glyph_set = _get_loaded_glyf_direct(entry)
            if glyph_set is None:
                continue
            glyph_order = entry["glyf_order"]
            upem = entry["glyf_upem"]
        else:
            tt = _get_loaded_ttfont(entry)
            if (
                tt is None
                or entry.get("glyph_set") is None
                or entry.get("glyph_order") is None
            ):
                continue
            glyph_set = entry["glyph_set"]
            glyph_order = entry["glyph_order"]
            upem = entry["upem"]

        cid_i = int(cid)
        c2g = entry.get("cid2gid", "Identity")
        if isinstance(c2g, (bytes, bytearray)):
            off = 2 * cid_i
            if off + 2 <= len(c2g):
                gid = struct.unpack(">H", c2g[off : off + 2])[0]
            else:
                continue
        else:
            gid = cid_i

        if gid < 0 or gid >= len(glyph_order):
            continue
        gname = glyph_order[gid]
        if gname not in glyph_set:
            continue
        try:
            pen = DecomposingRecordingPen(glyph_set)
            glyph_set[gname].draw(pen)
        except Exception:
            continue

        eff_a, eff_b, eff_c, eff_d, eff_e, eff_f, run_id = xform
        ch_h_pt = max(math.hypot(eff_a, eff_b), math.hypot(eff_c, eff_d))
        if ch_h_pt <= 1e-4:
            continue
        q_steps = 4 if ch_h_pt <= 6.0 else (6 if ch_h_pt <= 14.0 else 8)
        contours = _recording_to_contours(pen.value, quad_steps=q_steps)
        if not contours:
            continue

        for c_pts in contours:
            # 单轮廓字形单位合法性校验：拒绝跨度 > 3em 或偏离原点 > 3em 的损坏/离群字形轮廓
            gxs = [gx / upem for gx, _ in c_pts]
            gys = [gy / upem for _, gy in c_pts]
            gw_em = max(gxs) - min(gxs)
            gh_em = max(gys) - min(gys)
            gcx_em = 0.5 * (min(gxs) + max(gxs))
            gcy_em = 0.5 * (min(gys) + max(gys))
            if gw_em > 3.0 or gh_em > 3.0 or abs(gcx_em - 0.5) > 3.0 or abs(gcy_em - 0.5) > 3.0:
                continue

            pts_pt = [
                (
                    eff_a * (gx / upem) + eff_c * (gy / upem) + eff_e,
                    eff_b * (gx / upem) + eff_d * (gy / upem) + eff_f,
                )
                for gx, gy in c_pts
            ]
            if len(pts_pt) < 3:
                continue
            xs_c = [p[0] for p in pts_pt]
            ys_c = [p[1] for p in pts_pt]
            if (max(xs_c) - min(xs_c)) <= 1e-4 or (max(ys_c) - min(ys_c)) <= 1e-4:
                continue
            out_strokes.append({
                "pts": pts_pt,
                "closed": True,
                "layer": layer,
                "aci": aci,
                "has_bezier": False,
                "ltype": None,
                "dash_period_pt": 0.0,
                "lineweight": None,
                "cid_glyph_contour": True,
                "cid_char_idx": (int(group_tag), int(char_idx)),
                "cid_run_id": int(run_id),
                "cid_em_pt": float(ch_h_pt),
                "cid_char_origin_pt": (float(eff_e), float(eff_f)),
            })
    return out_strokes


def _split_and_prune_glyph_clusters(strokes, group_item, max_gap_em=3.0, outlier_stats=None):
    """
    对提取出的 CID 字形轮廓按字符做空间离群检测与子簇切分：
    1. 先按 cid_run_id 分组，再按文本基线方向检查相邻可见字符之间的实际可见间隙；
       若可见间隙 > max_gap_em * em（默认 3×em，含中间跳过的空字形或误归组字符），切分为独立子簇；
    2. 当存在多字符主簇（>= 2 字）时，距离主簇 > 3×em 的孤立单字离群子簇直接剔除（不撑大块 bbox），
       同时保留同行的其他合法多字符词簇为独立紧凑块，确保文字墨迹零损失。
    """
    if not strokes:
        return []

    ang_rad = math.radians(float(group_item.get("angle", 0.0) or 0.0))
    ux, uy = math.cos(ang_rad), math.sin(ang_rad)
    vx, vy = -uy, ux

    # 按字符聚合并计算每个可见字符沿基线的投影区间与中心
    by_char = defaultdict(list)
    for st in strokes:
        ckey = st.get("cid_char_idx", id(st))
        by_char[ckey].append(st)

    char_blocks = []
    for ckey, c_sts in by_char.items():
        alongs, perps = [], []
        em_vals = []
        run_id = int(c_sts[0].get("cid_run_id", 0))
        for st in c_sts:
            if st.get("cid_em_pt"):
                em_vals.append(float(st["cid_em_pt"]))
            for px, py in st.get("pts") or ():
                alongs.append(px * ux + py * uy)
                perps.append(px * vx + py * vy)
        if not alongs:
            continue
        em_pt = max(
            (sum(em_vals) / len(em_vals)) if em_vals else float(group_item.get("font_h", 8.0) or 8.0),
            1.0,
        )
        char_blocks.append({
            "run_id": run_id,
            "a0": min(alongs),
            "a1": max(alongs),
            "p_mid": 0.5 * (min(perps) + max(perps)),
            "em_pt": em_pt,
            "origin_pt": c_sts[0].get("cid_char_origin_pt"),
            "strokes": c_sts,
        })

    if not char_blocks:
        return []

    char_blocks.sort(key=lambda cb: (cb["run_id"], cb["a0"]))
    sub_runs = []
    cur = [char_blocks[0]]
    for cb in char_blocks[1:]:
        prev = cur[-1]
        em_ref = max(prev["em_pt"], cb["em_pt"], 1.0)
        gap_along = cb["a0"] - prev["a1"]
        gap_perp = abs(cb["p_mid"] - prev["p_mid"])
        if (
            cb["run_id"] != prev["run_id"]
            or gap_along > float(max_gap_em) * em_ref
            or gap_along < -float(max_gap_em) * em_ref
            or gap_perp > 1.5 * em_ref
        ):
            sub_runs.append(cur)
            cur = [cb]
        else:
            cur.append(cb)
    sub_runs.append(cur)

    def _tag_cluster_origin(run_cbs, merged_sts):
        orig = run_cbs[0].get("origin_pt") if run_cbs else None
        if orig is not None:
            for st in merged_sts:
                st["cid_group_origin_pt"] = orig
        return merged_sts

    if len(sub_runs) == 1:
        merged = _tag_cluster_origin(sub_runs[0], [st for cb in sub_runs[0] for st in cb["strokes"]])
        return [merged] if _is_non_degenerate_stroke_group(merged, min_span_pt=1e-3) else []

    max_len = max(len(r) for r in sub_runs)
    kept_clusters = []
    outliers_removed = 0
    for r in sub_runs:
        if max_len >= 2 and len(r) == 1:
            outliers_removed += 1
            continue
        merged = _tag_cluster_origin(r, [st for cb in r for st in cb["strokes"]])
        if _is_non_degenerate_stroke_group(merged, min_span_pt=1e-3):
            kept_clusters.append(merged)

    if not kept_clusters:
        # 兜底：若全部子簇均被过滤，保留最长子簇
        best = max(sub_runs, key=lambda r: (len(r), sum(len(cb["strokes"]) for cb in r)))
        merged = _tag_cluster_origin(best, [st for cb in best for st in cb["strokes"]])
        if _is_non_degenerate_stroke_group(merged, min_span_pt=1e-3):
            kept_clusters.append(merged)

    if outlier_stats is not None:
        outlier_stats["outliers_removed"] = int(outlier_stats.get("outliers_removed", 0)) + outliers_removed
        if len(kept_clusters) > 1:
            outlier_stats["clusters_split"] = int(outlier_stats.get("clusters_split", 0)) + (len(kept_clusters) - 1)
    return kept_clusters


def extract_cid_group_vector_clusters(
    group_item, font_entries, all_strokes_pt=None, consumed_stroke_indices=None, outlier_stats=None
):
    """
    将 ToUnicode 损坏/塌缩的子集化 CID 字体文本组转换为 1 个或多个紧凑的 1:1 矢量笔画簇（供打包为 SHX_TXT_k 块）。
    降级链优先级（由高到低）：
    1. fontTools 完整原子加载（glyph_set）提取 1:1 精确字形轮廓（含 >3em 离群剔除与多词切分）；
    2. 绕过损坏/截断的 hmtx 与 cmap 表，直接从内嵌 glyf 表提取 1:1 真实字形轮廓（含复合字形递归与离群剔除）；
    3. 当内嵌字体缺失或彻底不可解析时，尝试抓取 PDF 内容流中该区域的非退化字形级矢量笔画（>=2 条且具备有效 2D 包围盒）；
    4. 上述均不可用或退化时返回空列表（干净跳过该组，绝不输出乱码 TEXT 或退化单线块）。
    """
    chars = group_item.get("chars") or []
    layer = group_item.get("layer", "0")
    aci = group_item.get("aci", 7)

    if chars and font_entries:
        g_tag = id(group_item)
        # 1) fontTools 完整加载（hmtx 完好时）
        full_strokes = _extract_chars_via_glyph_source(
            chars, font_entries, layer, aci, use_glyf_direct=False, group_tag=g_tag
        )
        full_clusters = _split_and_prune_glyph_clusters(
            full_strokes, group_item, max_gap_em=3.0, outlier_stats=outlier_stats
        )
        if full_clusters:
            return full_clusters

        # 2) glyf 直取路径（绕过损坏/截断的 hmtx 与缺失 cmap，从内嵌 glyf 表 1:1 找回汉字轮廓）
        glyf_strokes = _extract_chars_via_glyph_source(
            chars, font_entries, layer, aci, use_glyf_direct=True, group_tag=g_tag
        )
        glyf_clusters = _split_and_prune_glyph_clusters(
            glyf_strokes, group_item, max_gap_em=3.0, outlier_stats=outlier_stats
        )
        if glyf_clusters:
            return glyf_clusters

    # 3) 内容流非退化字形级矢量笔画兜底（仅当内嵌字形表不可用时启用，绝不让下划线劫持正常字形）
    cs_strokes = _extract_content_stream_strokes_for_group(
        group_item, all_strokes_pt, consumed_stroke_indices=consumed_stroke_indices
    )
    if cs_strokes:
        return [cs_strokes]

    # 4) 最后手段：干净跳过，宁缺毋滥
    return []


def extract_cid_group_vector_strokes(
    group_item, font_entries, all_strokes_pt=None, consumed_stroke_indices=None, outlier_stats=None
):
    """向后兼容单簇接口：返回经过 >3em 离群剔除后的主字形矢量笔画列表。"""
    clusters = extract_cid_group_vector_clusters(
        group_item,
        font_entries,
        all_strokes_pt=all_strokes_pt,
        consumed_stroke_indices=consumed_stroke_indices,
        outlier_stats=outlier_stats,
    )
    if not clusters:
        return []
    return max(clusters, key=len)
