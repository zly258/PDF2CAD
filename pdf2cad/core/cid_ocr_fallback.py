# -*- coding: utf-8 -*-
"""CID 无字形中文的 OCR 兜底（正式功能，默认自动启用）。

背景：部分中文 PDF（如 GB2626 FzBookMaker 子集）字体无内嵌字形、
ToUnicode 错位，文字在信息层面不可恢复，只能渲染页面后 OCR。

依赖方案（定版）：
- RapidOCR 已是运行期必需依赖（SHX 兜底共用），直接复用；
- 页面渲染依赖 pypdfium2 为可选依赖：``pip install pdf2cad[ocr-fallback]``。
  缺失时不崩溃，调用方在质量报告中明确提示安装方法。

触发条件：质量报告 cid_groups_skipped>0 且配置 cid_ocr_fallback 开启（默认开）。
OCR 结果只保留落在被跳过 CID 组区域附近、且不与原生 TEXT 重复的行，
每行带置信度，调用方须在警告中标注置信度并提示人工复核。
"""
import math

_INSTALL_HINT = "pip install pdf2cad[ocr-fallback]（或 pip install pypdfium2）"


def ocr_fallback_available():
    """返回 (可用, 缺失依赖列表)。只做 import 探测，不加载模型。"""
    missing = []
    for mod in ("pypdfium2", "rapidocr_onnxruntime"):
        try:
            __import__(mod)
        except Exception:
            missing.append(mod)
    return (not missing, missing)


def install_hint(missing=None):
    return _INSTALL_HINT


def estimate_ocr_cost(page_w_pt, page_h_pt, scale=2.0):
    """粗估 OCR 像素量并建议渲染倍率（大图幅降 scale 控制像素量）。"""
    megapixels = (page_w_pt * scale) * (page_h_pt * scale) / 1e6
    return {"megapixels": round(megapixels, 1),
            "suggest_scale": 2.0 if megapixels < 8 else max(0.8, 2.0 * math.sqrt(8 / megapixels))}


def ocr_page_texts(pdf_path, page_index=0, scale=None, min_conf=0.85):
    """渲染单页并 OCR，返回 [{text, conf, x_pt, y_pt, h_pt, w_pt}]（PDF 坐标，原点左下）。

    scale=None 时按页面尺寸自动选择（见 estimate_ocr_cost）。
    依赖缺失时抛 ImportError，由调用方降级为警告，不崩溃整图转换。
    """
    import numpy as np
    import pypdfium2 as pdfium
    from rapidocr_onnxruntime import RapidOCR

    pdf = pdfium.PdfDocument(pdf_path)
    try:
        page = pdf[page_index]
        page_w, page_h = page.get_size()
        if scale is None:
            scale = estimate_ocr_cost(page_w, page_h)["suggest_scale"]
        bitmap = page.render(scale=scale)
        img = np.array(bitmap.to_pil().convert("RGB"))
    finally:
        pdf.close()
    result, _ = RapidOCR()(img)
    out = []
    for box, text, conf in result or []:
        if conf < min_conf or not text.strip():
            continue
        xs = [p[0] / scale for p in box]
        ys = [p[1] / scale for p in box]
        out.append({
            "text": text.strip(),
            "conf": float(conf),
            "x_pt": min(xs),
            "y_pt": page_h - max(ys),
            "h_pt": max(ys) - min(ys),
            "w_pt": max(xs) - min(xs),
        })
    return out


def _group_bbox(g):
    x0 = min(float(g.get("x", 0.0)), float(g.get("end_x", g.get("x", 0.0))))
    x1 = max(float(g.get("x", 0.0)), float(g.get("end_x", g.get("x", 0.0))))
    y = float(g.get("y", 0.0))
    h = float(g.get("font_h", 10.0) or 10.0)
    return x0, y - h * 0.3, max(x1, x0 + h), y + h * 1.3


def filter_ocr_lines(lines, skipped_groups, existing_texts=()):
    """筛选 OCR 行：只保留落在被跳过 CID 组区域附近的行，剔除与原生 TEXT 重复者。

    skipped_groups: 被跳过的 CID 文字组 dict 列表（含 x/y/end_x/font_h/layer/aci）。
    existing_texts: 已恢复的原生文字组 dict 列表（同字段 + text）。
    返回带 layer/aci（取最近被跳过组）的 OCR 行列表。
    """
    if not lines or not skipped_groups:
        return []
    boxes = [(_group_bbox(g), g) for g in skipped_groups]
    existing = [(str(t.get("text", "")).strip(), float(t.get("x", 0.0)), float(t.get("y", 0.0)))
                for t in existing_texts]
    kept = []
    for ln in lines:
        cx = ln["x_pt"] + ln.get("w_pt", 0.0) / 2.0
        cy = ln["y_pt"] + ln.get("h_pt", 0.0) / 2.0
        best, best_dist = None, None
        for (x0, y0, x1, y1), g in boxes:
            pad = max(12.0, float(g.get("font_h", 10.0) or 10.0) * 1.5)
            if x0 - pad <= cx <= x1 + pad and y0 - pad <= cy <= y1 + pad:
                dist = abs(cx - (x0 + x1) / 2.0) + abs(cy - (y0 + y1) / 2.0)
                if best_dist is None or dist < best_dist:
                    best, best_dist = g, dist
        if best is None:
            continue
        dup = any(txt == ln["text"] and abs(ex - ln["x_pt"]) < 20.0 and abs(ey - ln["y_pt"]) < 20.0
                  for txt, ex, ey in existing)
        if dup:
            continue
        kept.append({**ln, "layer": best.get("layer"), "aci": best.get("aci", 7)})
    return kept
