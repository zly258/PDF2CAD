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
"""转换配置数据类。"""
import os
from dataclasses import dataclass

SUPPORTED_DXF_VERSIONS = ("AC1032", "AC1015", "AC1009")
DEFAULT_DXF_VERSION = "AC1032"
SUPPORTED_SHX_FIDELITY = ("exact", "balanced", "strokes", "ocr")
DEFAULT_SHX_FIDELITY = "balanced"


def resolve_shx_fidelity(cfg) -> str:
    """解析最终生效的 SHX 文字保真策略（exact / balanced / strokes / ocr）。"""
    if cfg is None:
        return DEFAULT_SHX_FIDELITY
    raw = str(getattr(cfg, "shx_text_fidelity", DEFAULT_SHX_FIDELITY) or DEFAULT_SHX_FIDELITY).strip().lower()
    if raw not in SUPPORTED_SHX_FIDELITY:
        raw = DEFAULT_SHX_FIDELITY
    if raw == "exact":
        return "exact"
    if bool(getattr(cfg, "keep_shx_strokes", False)):
        return "strokes"
    return raw


@dataclass
class EngineConfig:
    """
    转换配置（OCR 固定使用内置 RapidOCR；如需接入其他 OCR 引擎，开发者直接修改源码接入）：
    - user_scale: 手动指定比例（毫米/磅）；None 时按尺寸标注自动 1:1 标定
    - dxf_version: 输出 DXF 版本："AC1032"（默认，AutoCAD 2018，UTF-8）、"AC1015"（AutoCAD 2000，GBK）、
      "AC1009"（旧版 R12，GBK，现代 AutoCAD 可能存在兼容性风险）
    - use_lwpolyline: 使用 LWPOLYLINE 轻量多段线（现代 DXF 默认启用；AC1009 下自动降阶为 POLYLINE）
    - standard_layers: 按文字/标注/轮廓/图框四个标准图层输出（False 时保留 PDF 原始图层名）
    - layer_naming: 标准图层命名："zh"（文字/标注/轮廓/图框）、"en"（TEXT/DIM/CONTOUR/FRAME）、
      "bilingual"（TEXT-文字/DIM-标注/CONTOUR-轮廓/FRAME-图框）
    - shx_text_fidelity: SHX 单线矢量文字保真策略：
      "exact"（精确矢量保真，不调用 OCR：全部独立 SHX 矢量笔画按原始坐标与颜色 1:1 写出为 LINE/LWPOLYLINE 并归入文字图层；原生 DIMENSION 内的 SHX 数字仅做纯几何拓扑语义解码，并在匿名块 *D{k} 内保留精确矢量笔画；PDF 内嵌 TTF/Type0 文本仍输出为可编辑 TEXT）、
      "balanced"（默认：短标签/可靠结果按原字高与分箱坐标精确转 TEXT；多行长段中文说明、低置信或字宽偏差过大时保真保留原始 SHX 笔画）、
      "strokes"（全部独立 SHX 文字保留原始矢量笔画，100% 忠实原图外观）、
      "ocr"（兼容旧行为：尽量将所有 SHX 簇转为 OCR TEXT）
    - keep_shx_strokes: True 时等同于 shx_text_fidelity="strokes"，直接保留全部独立 SHX 矢量笔画
    """
    standard_layers: bool = os.environ.get("STANDARD_LAYERS", "1").lower() in ("1", "true", "yes")
    layer_naming: str = os.environ.get("LAYER_NAMING", "zh")
    user_scale: float = None
    dxf_version: str = os.environ.get("DXF_VERSION", DEFAULT_DXF_VERSION)
    use_lwpolyline: bool = os.environ.get("DXF_LWPOLYLINE", "1").lower() in ("1", "true", "yes")
    shx_text_fidelity: str = os.environ.get("SHX_TEXT_FIDELITY", DEFAULT_SHX_FIDELITY)
    keep_shx_strokes: bool = os.environ.get("KEEP_SHX_STROKES", "0").lower() in ("1", "true", "yes")
    output_dir: str = None
