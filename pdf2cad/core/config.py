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


@dataclass
class EngineConfig:
    """
    转换配置（OCR 固定使用内置 RapidOCR；如需接入其他 OCR 引擎，开发者直接修改源码接入）：
    - user_scale: 手动指定比例（毫米/磅）；None 时按尺寸标注自动 1:1 标定
    - use_lwpolyline: 使用 DXF R2000 LWPOLYLINE 精简文件体积
    - standard_layers: 按文字/标注/轮廓/图框四个标准图层输出（False 时保留 PDF 原始图层名）
    - layer_naming: 标准图层命名："zh"（文字/标注/轮廓/图框）、"en"（TEXT/DIM/CONTOUR/FRAME）、
      "bilingual"（TEXT-文字/DIM-标注/CONTOUR-轮廓/FRAME-图框）
    """
    standard_layers: bool = os.environ.get("STANDARD_LAYERS", "1").lower() in ("1", "true", "yes")
    layer_naming: str = os.environ.get("LAYER_NAMING", "zh")
    user_scale: float = None
    use_lwpolyline: bool = os.environ.get("DXF_LWPOLYLINE", "0").lower() in ("1", "true", "yes")
    output_dir: str = None
