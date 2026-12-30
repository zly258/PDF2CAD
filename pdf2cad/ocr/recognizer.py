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
"""SHX 字形几何拓扑解析器（参考脚本 §3），可选 RapidOCR 兜底。

仅用于矢量（打印版）PDF 内 SHX 单线字形的识别：拓扑解析为主，
RapidOCR 作为纯矢量字形识别失败的兜底（按需延迟加载 + 归一化字形簇缓存 + NumPy 向量化光栅化）。
"""
from collections import OrderedDict
import math
import os

import numpy as np

from ..core.config import EngineConfig


# ==============================================================================
# 3. 极简 OCR 识别器（内置 RapidOCR + 几何拓扑引擎）
# ==============================================================================

class UniversalTextRecognizer:
    """内置 RapidOCR + 几何拓扑引擎（支持进程内跨页 LRU 字形簇缓存复用）。"""

    _shared_rapid_ocr = None
    _rapid_init_attempted = False
    _shared_cluster_cache = OrderedDict()
    _shared_instance = None
    _DEFAULT_CACHE_MAX = 4096

    def __init__(self, config: EngineConfig = None, shared_cache: bool = False, cache_max: int = None):
        self.cfg = config or EngineConfig()
        self._use_shared_cache = bool(shared_cache)
        if cache_max is None:
            try:
                cache_max = int(os.environ.get("PDF2CAD_CLUSTER_CACHE_MAX", str(self._DEFAULT_CACHE_MAX)))
            except Exception:
                cache_max = self._DEFAULT_CACHE_MAX
        self._cache_max = max(64, int(cache_max))
        # 同图纸/跨页重复 SHX 字形簇识别 LRU 缓存（归一化几何签名 -> (text, uncertain, used_ocr, conf)）
        self._cluster_cache = UniversalTextRecognizer._shared_cluster_cache if self._use_shared_cache else OrderedDict()
        self.cache_hits = 0

    @classmethod
    def get_shared(cls, config: EngineConfig = None):
        """获取进程内复用的识别器实例（跨页/跨文件共享 RapidOCR 模型与 LRU 字形簇缓存）。"""
        inst = cls._shared_instance
        if inst is None:
            inst = cls(config=config, shared_cache=True)
            cls._shared_instance = inst
        elif config is not None:
            inst.cfg = config
        return inst

    @classmethod
    def clear_shared_cache(cls):
        """清空进程级跨页共享字形簇缓存（用于测试或内存回收）。"""
        cls._shared_cluster_cache.clear()
        if cls._shared_instance is not None:
            cls._shared_instance.cache_hits = 0

    def _cache_get(self, sig):
        if sig is None:
            return None
        cache = self._cluster_cache
        if sig in cache:
            if isinstance(cache, OrderedDict):
                cache.move_to_end(sig)
            self.cache_hits += 1
            return cache[sig]
        return None

    def _cache_put(self, sig, value):
        if sig is None:
            return
        cache = self._cluster_cache
        cache[sig] = value
        if isinstance(cache, OrderedDict):
            cache.move_to_end(sig)
            while len(cache) > self._cache_max:
                cache.popitem(last=False)

    @staticmethod
    def _ocr_runtime_kwargs():
        """Bound per-process ONNX pools; small OCR crops do not benefit
        from three unconstrained thread pools per worker. 0 restores the
        upstream automatic scheduling. This changes scheduling only.
        """
        try:
            cores = len(os.sched_getaffinity(0))
        except (AttributeError, OSError):
            cores = os.cpu_count() or 1
        default = max(1, min(2, cores))
        try:
            threads = int(os.environ.get("PDF2CAD_OCR_THREADS", str(default)))
        except (TypeError, ValueError):
            threads = default
        if threads == 0:
            return {}
        return {"intra_op_num_threads": max(1, min(threads, max(1, cores))),
                "inter_op_num_threads": 1}

    def get_rapid_ocr(self):
        """按需延迟加载并全局共享 RapidOCR 实例（基于 ONNXRuntime，轻量极速）。"""
        if UniversalTextRecognizer._shared_rapid_ocr is None and not UniversalTextRecognizer._rapid_init_attempted:
            UniversalTextRecognizer._rapid_init_attempted = True
            for mod_name in ("rapidocr_onnxruntime", "rapidocr"):
                try:
                    mod = __import__(mod_name, fromlist=["RapidOCR"])
                    if mod_name == "rapidocr_onnxruntime":
                        try:
                            inst = mod.RapidOCR(**self._ocr_runtime_kwargs())
                        except TypeError:
                            # Older ONNX wrappers may not accept options.
                            inst = mod.RapidOCR()
                    else:
                        inst = mod.RapidOCR()
                    self._apply_rapid_det_limits(inst)
                    UniversalTextRecognizer._shared_rapid_ocr = inst
                    break
                except Exception:
                    continue
        return UniversalTextRecognizer._shared_rapid_ocr

    @staticmethod
    def _apply_rapid_det_limits(inst):
        """限制 DBNet 检测输入边长：SHX 字形簇都是小图，默认 736 会做大量无用填充/缩放。

        320 像素足以保留单行工程字，实测 Drawing1 检测耗时降到约 1/3，且文字召回与
        原实现一致。可用环境变量 PDF2CAD_RAPID_DET_LIMIT 覆盖（设为 0 表示不修改）。
        """
        try:
            limit = int(os.environ.get("PDF2CAD_RAPID_DET_LIMIT", "320"))
        except Exception:
            limit = 320
        if limit <= 0:
            return
        det = getattr(inst, "text_det", None)
        if det is None:
            return
        try:
            if hasattr(det, "limit_side_len"):
                det.limit_side_len = limit
            if hasattr(det, "limit_type"):
                det.limit_type = "max"
        except Exception:
            pass

    @staticmethod
    def rotate_pts(pts, center, angle_rad):
        cos_a, sin_a = math.cos(angle_rad), math.sin(angle_rad)
        cx, cy = center
        return [
            (cx + (x - cx) * cos_a - (y - cy) * sin_a, cy + (x - cx) * sin_a + (y - cy) * cos_a)
            for x, y in pts
        ]

    def rotate_strokes_upright(self, strokes_pt, angle_deg=0.0):
        """将字形簇笔画旋转至水平正向（不执行光栅化，供拓扑解析优先零开销使用）。"""
        if not strokes_pt:
            return []
        if abs(angle_deg % 360.0) < 1e-3:
            return strokes_pt
        all_pts = [p for s in strokes_pt for p in s]
        if not all_pts:
            return strokes_pt
        cx = 0.5 * (min(p[0] for p in all_pts) + max(p[0] for p in all_pts))
        cy = 0.5 * (min(p[1] for p in all_pts) + max(p[1] for p in all_pts))
        rad = -math.radians(angle_deg)
        return [self.rotate_pts(s, (cx, cy), rad) for s in strokes_pt]

    @staticmethod
    def _cluster_signature(rot_strokes):
        """计算字形簇的平移/缩放无关几何签名，用于复用同图纸重复标注（如 Rc 1/4、3.2、M8）的 OCR 结果。"""
        all_pts = [p for s in rot_strokes for p in s]
        if len(all_pts) < 2:
            return None
        xs = [p[0] for p in all_pts]
        ys = [p[1] for p in all_pts]
        x0, x1 = min(xs), max(xs)
        y0, y1 = min(ys), max(ys)
        w, h = max(x1 - x0, 1e-3), max(y1 - y0, 1e-3)
        aspect_q = int(round((w / h) * 10.0))
        sig_strokes = []
        for s in rot_strokes:
            if not s:
                continue
            # 取首、中、尾三点与顶点数作为紧凑拓扑签名
            idxs = (0, len(s) // 2, len(s) - 1) if len(s) >= 3 else tuple(range(len(s)))
            pts_q = tuple(
                (int(round(((s[k][0] - x0) / w) * 20.0)), int(round(((s[k][1] - y0) / h) * 20.0)))
                for k in idxs
            )
            sig_strokes.append((len(s), pts_q))
        sig_strokes.sort()
        return (aspect_q, len(sig_strokes), tuple(sig_strokes))

    def render_strokes_to_pil(self, strokes_pt, angle_deg=0.0, target_height=80, rot_strokes=None):
        """纯 NumPy 向量化笔画光栅化（替代逐像素 Python 双重循环，显著降低高密度 SHX 图纸耗时）。"""
        if rot_strokes is None:
            rot_strokes = self.rotate_strokes_upright(strokes_pt, angle_deg=angle_deg)
        r_pts = [p for s in rot_strokes for p in s]
        if not r_pts:
            return np.full((target_height + 40, 48), 255, dtype=np.uint8), rot_strokes

        x0 = min(p[0] for p in r_pts)
        y0 = min(p[1] for p in r_pts)
        x1 = max(p[0] for p in r_pts)
        y1 = max(p[1] for p in r_pts)
        w, h = max(x1 - x0, 1e-3), max(y1 - y0, 1e-3)

        scale = target_height / h
        pad = 20
        img_w = max(48, min(4096, int(math.ceil(w * scale)) + 2 * pad))
        img_h = target_height + 2 * pad

        canvas = np.full((img_h, img_w), 255, dtype=np.uint8)
        stroke_w = max(2, int(round(target_height / 18.0)))
        half = stroke_w // 2

        # 收集全部线段端点并用 NumPy 向量化采样所有像素点
        seg_x0, seg_y0, seg_x1, seg_y1 = [], [], [], []
        for s in rot_strokes:
            if len(s) >= 2:
                for k in range(len(s) - 1):
                    seg_x0.append(pad + (s[k][0] - x0) * scale)
                    seg_y0.append(img_h - pad - (s[k][1] - y0) * scale)
                    seg_x1.append(pad + (s[k + 1][0] - x0) * scale)
                    seg_y1.append(img_h - pad - (s[k + 1][1] - y0) * scale)

        if seg_x0:
            ax0 = np.asarray(seg_x0, dtype=np.float32)
            ay0 = np.asarray(seg_y0, dtype=np.float32)
            ax1 = np.asarray(seg_x1, dtype=np.float32)
            ay1 = np.asarray(seg_y1, dtype=np.float32)
            steps_arr = np.maximum(np.abs(ax1 - ax0), np.abs(ay1 - ay0))

            # 全向量化采样（与逐线段 linspace 采样点一致，浮点舍入偶差 1px）：每段点数
            # counts=max(2, ceil(steps)+1)，用 repeat+arange 构造全局 t。
            # 高笔画页 render 是 OCR 前处理大头（profile 约 1.3s/87 簇）。
            counts = np.maximum(2, np.ceil(steps_arr).astype(np.int64) + 1)
            total = int(counts.sum())
            seg_idx = np.repeat(np.arange(ax0.size), counts)
            starts = np.zeros(ax0.size, dtype=np.int64)
            if ax0.size > 1:
                starts[1:] = np.cumsum(counts)[:-1]
            local = np.arange(total, dtype=np.float32) - np.repeat(starts, counts)
            t = local / np.repeat((counts - 1).astype(np.float32), counts)
            px = np.rint(ax0[seg_idx] + (ax1[seg_idx] - ax0[seg_idx]) * t).astype(np.int32)
            py = np.rint(ay0[seg_idx] + (ay1[seg_idx] - ay0[seg_idx]) * t).astype(np.int32)
            for oy in range(-half, half + 1):
                py_o = py + oy
                valid_y = (py_o >= 0) & (py_o < img_h)
                if not np.any(valid_y):
                    continue
                py_v = py_o[valid_y]
                px_v = px[valid_y]
                for ox in range(-half, half + 1):
                    px_o = px_v + ox
                    valid_x = (px_o >= 0) & (px_o < img_w)
                    if np.any(valid_x):
                        canvas[py_v[valid_x], px_o[valid_x]] = 0

        return canvas, rot_strokes

    @staticmethod
    def is_standalone_ascii_stroke(stroke, total_h):
        n = len(stroke)
        if n not in (3, 4, 5, 11, 12, 13, 14, 15, 17, 23, 29):
            return False
        xs = [p[0] for p in stroke]
        ys = [p[1] for p in stroke]
        h = max(ys) - min(ys)
        w = max(xs) - min(xs)
        return (h >= 0.52 * total_h) and (w <= 0.88 * total_h)

    def classify_single_shx_glyph_topology(self, glyph_strokes, allow_cjk_fallback=False):
        pts = [p for s in glyph_strokes for p in s]
        if len(pts) < 2:
            return ""
        x0, y0 = min(p[0] for p in pts), min(p[1] for p in pts)
        x1, y1 = max(p[0] for p in pts), max(p[1] for p in pts)
        w, h = x1 - x0, y1 - y0
        aspect = w / max(h, 1e-4)
        n_strokes = len(glyph_strokes)

        cx_box = 0.5 * (x0 + x1)
        cy_box = 0.5 * (y0 + y1)
        box_diag = max(w, h, 1e-4)

        if n_strokes == 3 and all(len(s) == 2 for s in glyph_strokes):
            # 仅当 3 条直线段均经过字框中心且方向各异时才判定为 '*'，避免误判 '工'/'三'/'H'/'N'/'F'/'Z'
            mids_centered = all(
                math.hypot(0.5 * (s[0][0] + s[1][0]) - cx_box, 0.5 * (s[0][1] + s[1][1]) - cy_box) <= 0.22 * box_diag
                for s in glyph_strokes
            )
            angs = [math.degrees(math.atan2(s[1][1] - s[0][1], s[1][0] - s[0][0])) % 180.0 for s in glyph_strokes]
            distinct_angs = (
                min(abs(angs[0] - angs[1]), 180.0 - abs(angs[0] - angs[1])) > 20.0
                and min(abs(angs[1] - angs[2]), 180.0 - abs(angs[1] - angs[2])) > 20.0
                and min(abs(angs[0] - angs[2]), 180.0 - abs(angs[0] - angs[2])) > 20.0
            )
            if mids_centered and distinct_angs:
                return "*"
        if n_strokes == 2:
            lens = sorted(len(s) for s in glyph_strokes)
            if lens == [2, 2]:
                # 仅当一横一竖且在中心正交相交时才判定为 '+'，避免误判 'T'/'X'/'V'/'二'/'八'/'人'
                s0, s1 = glyph_strokes[0], glyph_strokes[1]
                d0x, d0y = abs(s0[1][0] - s0[0][0]), abs(s0[1][1] - s0[0][1])
                d1x, d1y = abs(s1[1][0] - s1[0][0]), abs(s1[1][1] - s1[0][1])
                is_hv = (d0y <= 0.2 * max(d0x, 1e-4) and d1x <= 0.2 * max(d1y, 1e-4)) or                         (d1y <= 0.2 * max(d1x, 1e-4) and d0x <= 0.2 * max(d0y, 1e-4))
                mids_centered = all(
                    math.hypot(0.5 * (s[0][0] + s[1][0]) - cx_box, 0.5 * (s[0][1] + s[1][1]) - cy_box) <= 0.22 * box_diag
                    for s in glyph_strokes
                )
                if is_hv and mids_centered:
                    return "+"
                # 两条在字框中心交叉的对称斜线：区分乘号 '×' 与字母 'X'
                if mids_centered:
                    a0 = math.degrees(math.atan2(s0[1][1] - s0[0][1], s0[1][0] - s0[0][0])) % 180.0
                    a1 = math.degrees(math.atan2(s1[1][1] - s1[0][1], s1[1][0] - s1[0][0])) % 180.0
                    lo_a, hi_a = (a0, a1) if a0 <= a1 else (a1, a0)
                    if 22.0 <= lo_a <= 72.0 and 108.0 <= hi_a <= 158.0 and abs((lo_a + hi_a) - 180.0) <= 18.0:
                        return "×" if aspect >= 0.72 else "X"
            if lens == [2, 3]:
                return "A"
            if lens[0] == 2 and lens[1] >= 10:
                s_line = [s for s in glyph_strokes if len(s) == 2][0]
                lx_mean = 0.5 * (s_line[0][0] + s_line[1][0])
                return "d" if lx_mean > x0 + 0.72 * w else "Ø"

        if n_strokes == 1:
            s = glyph_strokes[0]
            n = len(s)
            end_dist = math.hypot(s[0][0] - s[-1][0], s[0][1] - s[-1][1]) / max(h, 1e-4)
            is_closed = end_dist < 0.08

            if n == 3:
                mid_y = (s[1][1] - y0) / max(h, 1e-4)
                if mid_y < 0.35:
                    return "L"
                stem_dx = abs(s[2][0] - s[1][0]) / max(h, 1e-4)
                serif_dy = (s[1][1] - s[0][1]) / max(h, 1e-4)
                if aspect < 0.32 or (stem_dx < 0.12 and serif_dy > 0.08):
                    return "1"
                return "7"
            if n == 4:
                # SHX 大写 'N'：左右两条近全高竖杆 + 中间斜杠（避免被误判为数字 '4'，如 DN50 -> D450）
                dx01, dy01 = abs(s[1][0] - s[0][0]), abs(s[1][1] - s[0][1])
                dx23, dy23 = abs(s[3][0] - s[2][0]), abs(s[3][1] - s[2][1])
                if (
                    aspect >= 0.35
                    and dx01 <= 0.18 * max(w, 1e-4)
                    and dx23 <= 0.18 * max(w, 1e-4)
                    and dy01 >= 0.70 * max(h, 1e-4)
                    and dy23 >= 0.70 * max(h, 1e-4)
                    and abs(0.5 * (s[0][0] + s[1][0]) - 0.5 * (s[2][0] + s[3][0])) >= 0.55 * max(w, 1e-4)
                ):
                    return "N"
                d01 = math.hypot(s[1][0] - s[0][0], s[1][1] - s[0][1])
                d23 = math.hypot(s[3][0] - s[2][0], s[3][1] - s[2][1])
                return "1" if (aspect < 0.45 or d23 > d01 * 1.4) else "4"
            if n == 5 and not is_closed:
                return "M"
            if 11 <= n <= 14 and is_closed:
                return "D"
            if n == 14 and not is_closed:
                return "2"
            if n == 15 and not is_closed:
                return "3"
            if n in (16, 17):
                return "0" if is_closed else "5"
            if n == 23:
                cy = sum(p[1] for p in s) / n
                ymid = 0.5 * (y0 + y1)
                # 6 的圆肚在下半部（质心低于中线，首尾端点均值高于中线），9 恰好相反
                end_mid_y = 0.5 * (s[0][1] + s[-1][1])
                if abs(cy - ymid) > 0.005 * max(h, 1e-4):
                    return "6" if cy < ymid else "9"
                return "6" if end_mid_y > ymid else "9"
            if n >= 26:
                return "8"

        return ""

    def segment_and_decode_upright_strokes(self, rot_strokes, allow_cjk_fallback=False):
        items = []
        all_y = [p[1] for s in rot_strokes for p in s]
        total_h = max(all_y) - min(all_y) if all_y else 1.0
        for s in rot_strokes:
            xs = [p[0] for p in s]
            ys = [p[1] for p in s]
            if max(xs) - min(xs) < 1e-3 and max(ys) - min(ys) < 1e-3:
                continue
            items.append([min(xs), max(xs), min(ys), max(ys), [s]])

        items.sort(key=lambda it: (it[0], it[1]))
        n_it = len(items)
        overlap_counts = [0] * n_it
        margin_x = 0.1 * total_h
        for i in range(n_it):
            x0_i, x1_i = items[i][0] - margin_x, items[i][1] + margin_x
            # 利用按 x0 排序特性，提前剪枝右侧不重叠项
            for j in range(i + 1, n_it):
                other = items[j]
                if other[0] - margin_x > x1_i:
                    break
                ic_j = 0.5 * (other[0] + other[1])
                if x0_i <= ic_j <= x1_i:
                    overlap_counts[j] += 1
                ic_i = 0.5 * (items[i][0] + items[i][1])
                if other[0] - margin_x <= ic_i <= other[1] + margin_x:
                    overlap_counts[i] += 1

        char_boxes = []
        for i, it in enumerate(items):
            is_isolated_ascii = (overlap_counts[i] == 0) and self.is_standalone_ascii_stroke(it[4][0], total_h)
            it_ext = it + [is_isolated_ascii]
            if not char_boxes:
                char_boxes.append(it_ext)
            else:
                prev = char_boxes[-1]
                overlap = min(prev[1], it[1]) - max(prev[0], it[0])
                min_w = max(min(prev[1] - prev[0], it[1] - it[0]), 1e-3)
                merged_w = max(prev[1], it[1]) - min(prev[0], it[0])
                ic = 0.5 * (it[0] + it[1])
                pc = 0.5 * (prev[0] + prev[1])
                center_inside = (prev[0] - 1e-3 <= ic <= prev[1] + 1e-3) or (it[0] - 1e-3 <= pc <= it[1] + 1e-3)

                prev_is_ascii = prev[5] and len(prev[4]) == 1
                it_is_ascii = is_isolated_ascii

                if ((overlap / min_w > 0.25 or center_inside) and not (prev_is_ascii and it_is_ascii)) or \
                   (not prev_is_ascii and not it_is_ascii and overlap > -0.10 * total_h and merged_w <= 0.96 * total_h):
                    prev[0] = min(prev[0], it[0])
                    prev[1] = max(prev[1], it[1])
                    prev[2] = min(prev[2], it[2])
                    prev[3] = max(prev[3], it[3])
                    prev[4].extend(it[4])
                    prev[5] = False
                else:
                    char_boxes.append(it_ext)

        decoded_chars = []
        unknown_boxes = 0
        for cb in char_boxes:
            ch = self.classify_single_shx_glyph_topology(cb[4])
            if ch:
                decoded_chars.append(ch)
            else:
                unknown_boxes += 1
                decoded_chars.append("?")

        final_str = []
        for idx, ch in enumerate(decoded_chars):
            if idx > 0 and ord(decoded_chars[idx - 1]) >= 0x2E80 and ord(ch) < 127:
                final_str.append(" ")
            final_str.append(ch)
        return "".join(final_str), unknown_boxes, char_boxes

    @staticmethod
    def is_plausible_ocr_text(txt):
        """过滤由孤立几何线段误触 OCR 产生的纯标点/噪声输出。"""
        if not txt:
            return False
        s = str(txt).strip()
        if not s:
            return False
        # 至少包含一个字母、数字、中文字符或典型工程符号
        return any(
            ch.isalnum() or (0x4E00 <= ord(ch) <= 0x9FFF) or ch in "ØΦ∅±°∠⊥∥◎○"
            for ch in s
        )

    @staticmethod
    def _parse_box_bounds(box):
        """从 RapidOCR 4 点检测框解析像素边界 (x_min, x_max, y_min, y_max)，无有效框时返回 None。"""
        if box is None:
            return None
        try:
            pts = [(float(p[0]), float(p[1])) for p in box if len(p) >= 2]
            if len(pts) < 2:
                return None
            xs = [p[0] for p in pts]
            ys = [p[1] for p in pts]
            return (min(xs), max(xs), min(ys), max(ys))
        except Exception:
            return None

    @classmethod
    def _parse_rapid_entries(cls, res):
        """把 RapidOCR 各种返回形态统一为 [(box_bounds_or_None, txt, conf)]。

        兼容 det+rec 的 [box, txt, conf] 与 rec-only 的 [txt, conf] 两种形态；
        txt 中的 U+FFFD 替代符直接剔除。
        """
        entries = []
        if not res:
            return entries
        if hasattr(res, "txts") and res.txts:
            txts = list(res.txts)
            scores = list(getattr(res, "scores", None) or [])
            boxes = list(getattr(res, "boxes", None) or [])
            for idx_t, t in enumerate(txts):
                if not t:
                    continue
                sc = float(scores[idx_t]) if idx_t < len(scores) and scores[idx_t] is not None else None
                bx = cls._parse_box_bounds(boxes[idx_t]) if idx_t < len(boxes) else None
                entries.append((bx, str(t).replace("\ufffd", ""), sc))
            return entries
        for item in res:
            if isinstance(item, (list, tuple)) and len(item) >= 2:
                if isinstance(item[0], str):
                    # rec-only: [txt, conf]
                    sc = None
                    try:
                        sc = float(item[1]) if item[1] is not None else None
                    except Exception:
                        sc = None
                    entries.append((None, item[0].replace("\ufffd", ""), sc))
                    continue
                bx = cls._parse_box_bounds(item[0])
                t = str(item[1]).replace("\ufffd", "")
                sc = None
                if len(item) >= 3 and item[2] is not None:
                    try:
                        sc = float(item[2])
                    except Exception:
                        sc = None
                entries.append((bx, t, sc))
            elif isinstance(item, dict) and "txt" in item:
                bx = cls._parse_box_bounds(item.get("box"))
                sc = item.get("score")
                try:
                    sc = float(sc) if sc is not None else None
                except Exception:
                    sc = None
                entries.append((bx, str(item["txt"]).replace("\ufffd", ""), sc))
        return [e for e in entries if e[1].strip()]

    @staticmethod
    def _dedupe_overlapping_entries(entries):
        """剔除检测框大面积重叠的重复读数（同一字形被读两次）。

        典型故障：DBNet 把「期」拆框，得到重叠的「日其」+「期」拼接成
        「日其期」。同行正常分箱框互不重叠；x 重叠 >45% 窄框宽且 y 重叠
        >50% 时保留置信度高者（并列保留文本长者）。
        """
        if len(entries) < 2 or not all(e[0] is not None for e in entries):
            return entries
        kept = []
        for e in sorted(entries, key=lambda v: v[0][0]):
            bx = e[0]
            dup_idx = None
            for i, k in enumerate(kept):
                kb = k[0]
                ox = min(bx[1], kb[1]) - max(bx[0], kb[0])
                oy = min(bx[3], kb[3]) - max(bx[2], kb[2])
                min_w = max(min(bx[1] - bx[0], kb[1] - kb[0]), 1e-6)
                min_h = max(min(bx[3] - bx[2], kb[3] - kb[2]), 1e-6)
                if ox > 0.45 * min_w and oy > 0.50 * min_h:
                    dup_idx = i
                    break
            if dup_idx is None:
                kept.append(e)
            else:
                k = kept[dup_idx]
                e_key = (e[2] if e[2] is not None else -1.0, len(e[1].strip()))
                k_key = (k[2] if k[2] is not None else -1.0, len(k[1].strip()))
                if e_key > k_key:
                    kept[dup_idx] = e
        return kept

    @staticmethod
    def _rec_only_plausible(txt, conf, cluster_aspect):
        """整簇 rec-only 结果门禁：置信度 + 字宽/簇宽高比一致性。

        簇已是单行裁剪图，rec 模型无需 det 分箱；但 rec 对噪声几何也总会
        输出文字，故要求 conf>=0.88 且估算字宽单位与簇宽高比相符
        （CJK=1 单位、ASCII=0.55、空格=0.3，比值应在 0.45~1.35）。
        """
        if not txt or conf is None or conf < 0.88:
            return False
        if cluster_aspect is None or cluster_aspect <= 0 or cluster_aspect > 14.0:
            return False
        units = 0.0
        for ch in txt.strip():
            if ch == " ":
                units += 0.3
            elif ord(ch) >= 0x2E80:
                units += 1.0
            else:
                units += 0.55
        if units <= 0:
            return False
        ratio = cluster_aspect / units
        return 0.45 <= ratio <= 1.35

    def run_rapid_on_image_detailed(self, arr_rgb, cluster_aspect=None):
        """调用 RapidOCR 并保留置信度与分箱像素坐标。

        返回 (full_txt, min_conf, segments)：
        - full_txt: 拼接后的整行文本
        - min_conf: 最小置信度（无分数时为 None）
        - segments: [(x_min_px, x_max_px, y_min_px, y_max_px, txt, conf), ...]（按 x_min_px 排序）

        cluster_aspect（簇宽/高）给定时先走整簇 rec-only（跳过 DBNet 检测
        与方向分类）：簇本身已是单行裁剪，det 分箱反而会把复合字拆框
        重叠读数（如「日期」->「日其」+「期」），且 det+cls 是高笔画页
        OCR 耗时大头。rec-only 未过门禁时回退完整 det+cls+rec 管线。
        """
        rapid_inst = self.get_rapid_ocr()
        if rapid_inst is None:
            return "", None, []
        det = getattr(rapid_inst, "text_det", None)
        saved_limit = None
        try:
            if arr_rgb.ndim == 2:
                arr_rgb = np.stack([arr_rgb] * 3, axis=-1)
            if cluster_aspect is not None and cluster_aspect >= 1.4:
                try:
                    out = rapid_inst(arr_rgb, use_det=False, use_cls=False)
                except TypeError:
                    out = None  # 旧版/ mock 不支持 kwargs：走完整管线
                if out is not None:
                    res = out[0] if isinstance(out, tuple) else out
                    entries = self._parse_rapid_entries(res)
                    if len(entries) == 1:
                        txt = entries[0][1].strip()
                        conf = entries[0][2]
                        if self.is_plausible_ocr_text(txt) and self._rec_only_plausible(
                            txt, conf, cluster_aspect
                        ):
                            return txt, conf, []
            # 对超宽长句（如 25~40 字整行说明，宽 > 640px）临时按比例放宽 DBNet limit_side_len，
            # 避免 320px 上限将行高压扁至 <15px 导致漏检；短簇仍保持 320px 极速路径
            if det is not None and hasattr(det, "limit_side_len") and getattr(det, "limit_type", None) == "max":
                base_limit = det.limit_side_len
                img_h, img_w = arr_rgb.shape[0], arr_rgb.shape[1]
                if isinstance(base_limit, (int, float)) and base_limit > 0 and img_w > max(640, int(base_limit) * 2) and img_h > 0:
                    needed = min(1600, max(int(base_limit), int(math.ceil(img_w * 0.45))))
                    if needed > base_limit:
                        saved_limit = base_limit
                        det.limit_side_len = needed
            out = rapid_inst(arr_rgb)
            res = out[0] if isinstance(out, tuple) else out
            raw_entries = self._dedupe_overlapping_entries(self._parse_rapid_entries(res))
            if not raw_entries:
                return "", None, []

            # 若全部含有效检测框，按 x_min 排序以保证从左到右阅读顺序
            if all(e[0] is not None for e in raw_entries):
                raw_entries.sort(key=lambda e: e[0][0])

            full_txt = "".join(e[1] for e in raw_entries if e[1]).strip()
            confs = [e[2] for e in raw_entries if e[2] is not None]
            min_conf = min(confs) if confs else None
            segments = []
            for bx, t, sc in raw_entries:
                ts = t.strip()
                if bx is not None and ts:
                    segments.append((bx[0], bx[1], bx[2], bx[3], ts, sc))
            return full_txt, min_conf, segments
        except Exception:
            return "", None, []
        finally:
            if saved_limit is not None and det is not None:
                try:
                    det.limit_side_len = saved_limit
                except Exception:
                    pass

    def run_rapid_on_image(self, arr_rgb):
        """调用 RapidOCR (rapidocr_onnxruntime / rapidocr) 识别单块图像文字。"""
        txt, _, _ = self.run_rapid_on_image_detailed(arr_rgb)
        return txt

    def recognize_cluster_with_fidelity(self, strokes_pt, angle_deg=0.0, target_height=80, allow_ocr=True):
        """单次完成字形簇的旋转、拓扑解码、按需光栅化与 RapidOCR 兜底，并附带置信度与分箱 PDF 坐标。"""
        if str(getattr(self.cfg, "shx_text_fidelity", "") or "").strip().lower() == "exact":
            allow_ocr = False
        rot_strokes = self.rotate_strokes_upright(strokes_pt, angle_deg=angle_deg)

        # 1. 纯数字/ASCII 工程单线符号优先走零误差几何拓扑解析（无需光栅化，零 OCR 开销）
        topo_ascii, unk_ascii, char_boxes = self.segment_and_decode_upright_strokes(rot_strokes)
        if unk_ascii == 0 and topo_ascii:
            return {
                "text": topo_ascii,
                "uncertain": False,
                "topo_str": topo_ascii,
                "unk_cnt": 0,
                "char_boxes": char_boxes,
                "used_ocr": False,
                "ocr_conf": 1.0,
                "segments_pt": [],
            }

        if not allow_ocr:
            res_txt = topo_ascii.strip()
            return {
                "text": res_txt,
                "uncertain": True,
                "topo_str": topo_ascii,
                "unk_cnt": unk_ascii,
                "char_boxes": char_boxes,
                "used_ocr": False,
                "ocr_conf": None,
                "segments_pt": [],
            }

        # 2. 查询同图纸重复字形簇缓存，避免对重复标注重复执行光栅化与 OCR
        sig = self._cluster_signature(rot_strokes)
        cached = self._cache_get(sig)
        if cached is not None:
            c_txt, c_unc, c_used_ocr, c_conf = cached
            return {
                "text": c_txt,
                "uncertain": c_unc,
                "topo_str": topo_ascii,
                "unk_cnt": unk_ascii,
                "char_boxes": char_boxes,
                "used_ocr": c_used_ocr,
                "ocr_conf": c_conf,
                "segments_pt": [],
            }

        # 3. 仅当 RapidOCR 可用时才执行光栅化与离线识别
        if self.get_rapid_ocr() is not None:
            img, _ = self.render_strokes_to_pil(
                strokes_pt, angle_deg=angle_deg, target_height=target_height, rot_strokes=rot_strokes
            )
            _r_pts = [p for s in rot_strokes for p in s]
            _aspect = None
            # 仅纯未知多字形簇（拓扑全 ?，典型 CJK）走整簇 rec-only：
            # 含 ASCII 已解码/单字形/噪声几何簇 rec 置信度普遍低或易误报
            # （如方形符号读成「口」），直接走 det 管线更准且不浪费一次 rec。
            if _r_pts and unk_ascii >= 2 and unk_ascii == len(char_boxes):
                _rw = max(p[0] for p in _r_pts) - min(p[0] for p in _r_pts)
                _rh = max(p[1] for p in _r_pts) - min(p[1] for p in _r_pts)
                if _rh > 1e-3:
                    _aspect = _rw / _rh
            txt, min_conf, segs_px = self.run_rapid_on_image_detailed(
                img, cluster_aspect=_aspect
            )
            if txt and self.is_plausible_ocr_text(txt):
                segments_pt = []
                r_pts = [p for s in rot_strokes for p in s]
                if segs_px and r_pts:
                    rx0 = min(p[0] for p in r_pts)
                    ry0 = min(p[1] for p in r_pts)
                    ry1 = max(p[1] for p in r_pts)
                    rh = max(ry1 - ry0, 1e-3)
                    scale = target_height / rh
                    pad = 20.0
                    for px0, px1, py0, py1, seg_txt, seg_conf in segs_px:
                        sx0 = rx0 + max(0.0, (px0 - pad) / scale)
                        sx1 = rx0 + max(0.0, (px1 - pad) / scale)
                        segments_pt.append((sx0 - rx0, sx1 - rx0, seg_txt, seg_conf))
                self._cache_put(sig, (txt, False, True, min_conf))
                return {
                    "text": txt,
                    "uncertain": False,
                    "topo_str": topo_ascii,
                    "unk_cnt": unk_ascii,
                    "char_boxes": char_boxes,
                    "used_ocr": True,
                    "ocr_conf": min_conf,
                    "segments_pt": segments_pt,
                }

        # 4. 未识别：保留拓扑解析出的部分（未知字形以 ? 占位），交由上层按区域策略处理
        res_txt = topo_ascii.strip()
        res_unc = bool(res_txt)
        self._cache_put(sig, (res_txt, res_unc, False, None))
        return {
            "text": res_txt,
            "uncertain": res_unc,
            "topo_str": topo_ascii,
            "unk_cnt": unk_ascii,
            "char_boxes": char_boxes,
            "used_ocr": False,
            "ocr_conf": None,
            "segments_pt": [],
        }

    def recognize_cluster_detailed(self, strokes_pt, angle_deg=0.0, allow_ocr=True):
        """单次完成字形簇的旋转、拓扑解码、按需光栅化与 RapidOCR 兜底（带缓存，杜绝重复计算）。

        返回 (text, uncertain, topo_str, unk_cnt, char_boxes, used_ocr)。
        """
        info = self.recognize_cluster_with_fidelity(strokes_pt, angle_deg=angle_deg, allow_ocr=allow_ocr)
        return (
            info["text"],
            info["uncertain"],
            info["topo_str"],
            info["unk_cnt"],
            info["char_boxes"],
            info["used_ocr"],
        )

    def recognize_cluster(self, strokes_pt, angle_deg=0.0, allow_ocr=True):
        """识别一个字形簇：拓扑解析优先，失败回退 RapidOCR（allow_ocr=False 或 exact 模式下严禁调用 OCR）。

        返回 (text, uncertain)：
        - 拓扑全部解出或 OCR 成功 → (识别文本, False)
        - 拓扑含未解码字形（?占位）且 OCR 也没给出结果 → (含 ? 的拓扑文本, True)，由上层标红提示人工校正
        """
        txt, uncertain, _, _, _, _ = self.recognize_cluster_detailed(
            strokes_pt, angle_deg=angle_deg, allow_ocr=allow_ocr
        )
        return txt, uncertain
