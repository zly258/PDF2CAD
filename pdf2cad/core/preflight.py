# -*- coding: utf-8 -*-
"""转换前预检与质量报告：分类图纸类型、给出预期提示、汇总警告。

设计目标：把"效果不稳定"变成可预期、可诊断。预检不改变转换结果，
只报告：矢量/扫描/混合分类、位图覆盖率、字体类型、图层、公制比例标注。
英制比例/尺寸不在处理范围（按维护者要求），仅在检测到时提示未处理。
"""
import re

# 公制比例标注：1:50 / 1：100 / 比例 1:50 / SCALE 1:50 / ESCALA 2:1 / 2:1
_RE_SCALE_LABEL = re.compile(
    r"(?:比例|SCALE|ESCALA|MASSSTAB)?\s*[:：]?\s*(\d+(?:\.\d+)?)\s*[:：]\s*(\d+(?:\.\d+)?)",
    re.IGNORECASE,
)
# 英制比例形如 1/4"=1'-0"（仅提示，不处理）
_RE_IMPERIAL_SCALE = re.compile(r"\d+\s*/\s*\d+\s*\"\s*=\s*\d+\s*'")


def detect_metric_scale_labels(texts):
    """从文本组列表中检测公制比例标注，返回 [(factor, label, count)] 按票数降序。

    factor = b/a（图纸 a:b，真实尺寸 = 纸面尺寸 × factor）。
    仅接受独立成段或带比例关键词的标注，避免把时间/坐标误判为比例：
    - 文本整体即 "1:144" / "2:1" 形式；
    - 或含 比例/SCALE/ESCALA 关键词且含 a:b。
    """
    votes = {}
    for t in texts or ():
        raw = str(t.get("text", "") if isinstance(t, dict) else t).strip()
        if not raw or len(raw) > 40:
            continue
        upper = raw.upper()
        has_keyword = any(k in upper for k in ("比例", "SCALE", "ESCALA"))
        m = _RE_SCALE_LABEL.search(raw)
        if not m:
            continue
        # 无关键词时要求整段就是比例（允许前后少量符号）
        if not has_keyword:
            stripped = re.sub(r"@.*$", "", raw)
            stripped = re.sub(r"^[^0-9]+|[^0-9]+$", "", stripped)
            if not re.fullmatch(r"\d+(?:\.\d+)?\s*[:：]\s*\d+(?:\.\d+)?", stripped):
                continue
        try:
            a, b = float(m.group(1)), float(m.group(2))
        except ValueError:
            continue
        if a <= 0 or b <= 0:
            continue
        factor = b / a
        if factor < 0.05 or factor > 1000:
            continue
        # 排除日期/时间类常见误判：a、b 均为两位数且无关键词时不采信
        if not has_keyword and a >= 10 and b >= 10:
            continue
        key = round(factor, 4)
        label = f"{m.group(1)}:{m.group(2)}"
        if key in votes:
            votes[key]["count"] += 1
        else:
            votes[key] = {"factor": factor, "label": label, "count": 1}
    return sorted(votes.values(), key=lambda v: -v["count"])


def _font_kind(fontname):
    fn = (fontname or "").upper()
    if not fn:
        return "unknown"
    if "SHX" in fn:
        return "shx"
    if "CID" in fn or "GB" in fn and "CID" in fn:
        return "cid"
    return "native"


def preflight_page(pdf_path, page_index=0, plumber_page=None):
    """单页预检。返回 dict：classification/warnings/expectation/统计量。"""
    import pdfplumber

    close = False
    page = plumber_page
    if page is None:
        doc = pdfplumber.open(pdf_path)
        close = True
        page = doc.pages[min(page_index, len(doc.pages) - 1)]
    try:
        w, h = float(page.width), float(page.height)
        page_area = max(w * h, 1.0)
        images = list(page.images or [])
        image_area = 0.0
        for im in images:
            try:
                iw = abs(float(im["x1"]) - float(im["x0"]))
                ih = abs(float(im["bottom"]) - float(im["top"]))
                image_area += iw * ih
            except Exception:
                pass
        image_coverage = min(image_area / page_area, 1.0) if images else 0.0
        n_lines = len(page.lines or [])
        n_curves = len(page.curves or [])
        n_rects = len(page.rects or [])
        n_strokes = n_lines + n_curves + n_rects
        chars = list(page.chars or [])
        fonts = {}
        for c in chars:
            fn = str(c.get("fontname", "") or "")
            fonts[fn] = fonts.get(fn, 0) + 1
        font_kinds = {}
        for fn, cnt in fonts.items():
            k = _font_kind(fn)
            font_kinds[k] = font_kinds.get(k, 0) + cnt
        text_sample = ""
        try:
            text_sample = page.extract_text() or ""
        except Exception:
            pass
        scale_labels = detect_metric_scale_labels(
            [{"text": s} for s in re.split(r"\s+", text_sample) if s.strip()]
        )
        imperial = bool(_RE_IMPERIAL_SCALE.search(text_sample))

        warnings = []
        if n_strokes < 5 and not chars:
            classification = "scan"
            expectation = "扫描版图纸：无矢量内容，本程序不支持，将明确报错。"
            warnings.append("扫描版 PDF：无矢量笔画与内嵌文字，不支持转换。")
        elif image_coverage >= 0.35 and n_strokes < 200:
            classification = "mixed_bitmap_dominant"
            expectation = "混合图（位图为主）：位图部分不会转换，预计只能提取少量矢量与文字，结果可能近乎空图。"
            warnings.append(
                f"位图覆盖率约 {image_coverage:.0%} 且矢量笔画仅 {n_strokes} 条："
                "位图内容不会被转换，输出可能近乎空图，请确认图纸来源。"
            )
        elif images and image_coverage >= 0.10:
            classification = "mixed"
            expectation = "混合图：矢量部分正常转换，位图部分（图片/渲染/扫描背景）不会转换。"
            warnings.append(
                f"检测到位图 {len(images)} 个，覆盖率约 {image_coverage:.0%}：位图部分不会被转换。"
            )
        elif n_strokes >= 5:
            classification = "vector"
            expectation = "矢量图纸：预计可正常转换，文字与标注按规则重建，转换后请复核比例与尺寸。"
        else:
            classification = "sparse"
            expectation = "内容稀疏：矢量笔画很少，转换结果可能不完整。"
            warnings.append(f"矢量笔画仅 {n_strokes} 条，转换结果可能不完整。")

        if font_kinds.get("shx"):
            warnings.append("检测到 SHX 单线字体文字：将走笔画识别/保真路径，个别字符可能误读。")
        if font_kinds.get("cid"):
            warnings.append("检测到 CID 字体：若 ToUnicode 损坏将走字形回退，文字可能不可编辑。")
        if imperial:
            warnings.append("检测到英制比例标注：本程序不处理英制比例/尺寸，比例将按纸面或公制标注处理。")
        if scale_labels:
            top = scale_labels[0]
            warnings.append(f"检测到公制比例标注 {top['label']}（{top['count']} 处）。")

        return {
            "page": page_index + 1,
            "classification": classification,
            "expectation": expectation,
            "page_size_pt": [round(w, 1), round(h, 1)],
            "strokes": n_strokes,
            "lines": n_lines,
            "curves": n_curves,
            "rects": n_rects,
            "chars": len(chars),
            "images": len(images),
            "image_coverage": round(image_coverage, 4),
            "fonts": fonts,
            "font_kinds": font_kinds,
            "scale_labels": scale_labels,
            "imperial_scale_detected": imperial,
            "warnings": warnings,
        }
    finally:
        if close:
            try:
                page.pdf.close()
            except Exception:
                pass


def preflight_pdf(pdf_path, pages=None):
    """多页预检，返回每页结果列表。失败时返回空列表（预检不阻断转换）。"""
    try:
        import pdfplumber

        with pdfplumber.open(pdf_path) as doc:
            idxs = pages if pages is not None else list(range(len(doc.pages)))
            return [preflight_page(pdf_path, i, plumber_page=doc.pages[i]) for i in idxs]
    except Exception:
        return []


def format_quality_report(stats):
    """把 stats 中的 preflight/quality/warnings 格式化为人读文本。"""
    lines = []
    for pf in stats.get("preflight") or []:
        lines.append(
            f"第{pf['page']}页预检：{pf['classification']}，笔画 {pf['strokes']}，"
            f"字符 {pf['chars']}，位图 {pf['images']} 个（覆盖 {pf['image_coverage']:.0%}）"
        )
        lines.append(f"  预期：{pf['expectation']}")
    q = stats.get("quality") or {}
    if q:
        lines.append(
            f"质量报告：实体 {q.get('entities_total')}，DIMENSION {q.get('dimensions')}，"
            f"TEXT {q.get('texts')}，比例 {q.get('scale_mm_per_pt')} mm/pt"
            f"（来源 {q.get('scale_source')}，置信度 {q.get('scale_confidence')}）"
        )
        dropped = q.get("dropped") or {}
        if any(dropped.values()):
            lines.append(f"  丢弃/吸收计数：{dropped}")
    for w in stats.get("warnings") or []:
        lines.append(f"警告：{w}")
    return "\n".join(lines)
