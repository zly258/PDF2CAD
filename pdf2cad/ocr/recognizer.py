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
RapidOCR 作为纯矢量字形识别失败的兜底（按需延迟加载）。
如需接入其他 OCR 引擎（如百度 PaddleOCR、第三方视觉大模型 LLM API），
开发者可直接在本模块仿照 `get_rapid_ocr` 的延迟加载方式自行扩展。
"""
import math

import numpy as np

from ..core.config import EngineConfig


# ==============================================================================
# 3. 极简 OCR 识别器（内置 RapidOCR + 几何拓扑引擎）
# ==============================================================================

class UniversalTextRecognizer:
    """内置 RapidOCR + 几何拓扑引擎。"""

    _shared_rapid_ocr = None
    _rapid_init_attempted = False

    def __init__(self, config: EngineConfig = None):
        self.cfg = config or EngineConfig()

    def get_rapid_ocr(self):
        """按需延迟加载并全局共享 RapidOCR 实例（基于 ONNXRuntime，轻量极速）。"""
        if UniversalTextRecognizer._shared_rapid_ocr is None and not UniversalTextRecognizer._rapid_init_attempted:
            UniversalTextRecognizer._rapid_init_attempted = True
            for mod_name in ("rapidocr_onnxruntime", "rapidocr"):
                try:
                    mod = __import__(mod_name, fromlist=["RapidOCR"])
                    UniversalTextRecognizer._shared_rapid_ocr = mod.RapidOCR()
                    break
                except Exception:
                    continue
        return UniversalTextRecognizer._shared_rapid_ocr

    @staticmethod
    def rotate_pts(pts, center, angle_rad):
        cos_a, sin_a = math.cos(angle_rad), math.sin(angle_rad)
        cx, cy = center
        return [
            (cx + (x - cx) * cos_a - (y - cy) * sin_a, cy + (x - cx) * sin_a + (y - cy) * cos_a)
            for x, y in pts
        ]

    def render_strokes_to_pil(self, strokes_pt, angle_deg=0.0, target_height=80):
        all_pts = [p for s in strokes_pt for p in s]
        cx = 0.5 * (min(p[0] for p in all_pts) + max(p[0] for p in all_pts))
        cy = 0.5 * (min(p[1] for p in all_pts) + max(p[1] for p in all_pts))

        rad = -math.radians(angle_deg)
        rot_strokes = [self.rotate_pts(s, (cx, cy), rad) for s in strokes_pt]
        r_pts = [p for s in rot_strokes for p in s]

        x0, y0 = min(p[0] for p in r_pts), min(p[1] for p in r_pts)
        x1, y1 = max(p[0] for p in r_pts), max(p[1] for p in r_pts)
        w, h = max(x1 - x0, 1e-3), max(y1 - y0, 1e-3)

        scale = target_height / h
        pad = 20
        img_w = max(48, int(math.ceil(w * scale)) + 2 * pad)
        img_h = target_height + 2 * pad

        # 纯 numpy 逐线段光栅化（Bresenham），不再依赖 OpenCV/PIL —— 拓扑解析只需二值网格
        canvas = np.full((img_h, img_w), 255, dtype=np.uint8)
        stroke_w = max(2, int(round(target_height / 18.0)))
        half = stroke_w // 2

        def _draw_line(x0i, y0i, x1i, y1i):
            dx, dy = abs(x1i - x0i), abs(y1i - y0i)
            sx = 1 if x0i < x1i else -1
            sy = 1 if y0i < y1i else -1
            err = dx - dy
            while True:
                for ox in range(-half, half + 1):
                    for oy in range(-half, half + 1):
                        px, py = x0i + ox, y0i + oy
                        if 0 <= py < img_h and 0 <= px < img_w:
                            canvas[py, px] = 0
                if x0i == x1i and y0i == y1i:
                    break
                e2 = 2 * err
                if e2 > -dy:
                    err -= dy
                    x0i += sx
                if e2 < dx:
                    err += dx
                    y0i += sy

        for s in rot_strokes:
            if len(s) >= 2:
                for k in range(len(s) - 1):
                    x0i = int(round(pad + (s[k][0] - x0) * scale))
                    y0i = int(round(img_h - pad - (s[k][1] - y0) * scale))
                    x1i = int(round(pad + (s[k + 1][0] - x0) * scale))
                    y1i = int(round(img_h - pad - (s[k + 1][1] - y0) * scale))
                    _draw_line(x0i, y0i, x1i, y1i)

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

        if n_strokes == 3 and all(len(s) == 2 for s in glyph_strokes):
            return "*"
        if n_strokes == 2:
            lens = sorted(len(s) for s in glyph_strokes)
            if lens == [2, 2]:
                return "+"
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
                return "L" if mid_y < 0.35 else "7"
            if n == 4:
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
                return "6" if s[0][1] > cy else "9"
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
        overlap_counts = []
        for i, it in enumerate(items):
            ic = 0.5 * (it[0] + it[1])
            cnt = sum(1 for j, other in enumerate(items) if i != j and (other[0] - 0.1 * total_h <= ic <= other[1] + 0.1 * total_h))
            overlap_counts.append(cnt)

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
            if idx > 0 and ord(decoded_chars[idx - 1]) > 127 and ord(ch) < 127:
                final_str.append(" ")
            final_str.append(ch)
        return "".join(final_str), unknown_boxes, char_boxes

    def run_rapid_on_image(self, arr_rgb):
        """调用 RapidOCR (rapidocr_onnxruntime / rapidocr) 识别单块图像文字。"""
        rapid_inst = self.get_rapid_ocr()
        if rapid_inst is None:
            return ""
        try:
            if arr_rgb.ndim == 2:
                arr_rgb = np.stack([arr_rgb] * 3, axis=-1)
            out = rapid_inst(arr_rgb)
            res = out[0] if isinstance(out, tuple) else out
            if not res:
                return ""
            if hasattr(res, "txts") and res.txts:
                return "".join(str(t) for t in res.txts if t).strip()
            lines_txt = []
            for item in res:
                if isinstance(item, (list, tuple)) and len(item) >= 2:
                    lines_txt.append(str(item[1]))
                elif isinstance(item, dict) and "txt" in item:
                    lines_txt.append(str(item["txt"]))
            return "".join(lines_txt).strip()
        except Exception:
            return ""

    def recognize_cluster(self, strokes_pt, angle_deg=0.0):
        """识别一个字形簇：拓扑解析优先，失败回退 RapidOCR。

        返回 (text, uncertain)：
        - 拓扑全部解出或 OCR 成功 → (识别文本, False)
        - 拓扑含未解码字形（?占位）且 OCR 也没给出结果 → (含 ? 的拓扑文本, True)，由上层标红提示人工校正
        """
        img, rot_strokes = self.render_strokes_to_pil(strokes_pt, angle_deg=angle_deg)

        # 1. 纯数字/ASCII 工程单线符号优先走零误差几何拓扑解析
        topo_ascii, unk_ascii, char_boxes = self.segment_and_decode_upright_strokes(rot_strokes)
        if unk_ascii == 0 and topo_ascii:
            return topo_ascii, False

        # 2. 内置 RapidOCR（轻量高速离线识别）
        txt = self.run_rapid_on_image(np.array(img))
        if txt:
            return txt, False

        # 3. 未识别：保留拓扑解析出的部分（未知字形以 ? 占位），交由上层标红
        return topo_ascii.strip(), bool(topo_ascii)
