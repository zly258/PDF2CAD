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
"""PDF2CAD — 打印 PDF 图纸转 DXF 智能识别与原生重绘引擎。

仅支持打印版（矢量）PDF；不支持图片与扫描版 PDF。

公开 API：
    convert_any_to_dxf(输入路径, 输出.dxf, EngineConfig) -> dict 统计信息
    EngineConfig / convert_pdf_to_dxf
"""
from .core.config import EngineConfig
from .core.converter import convert_any_to_dxf, convert_pdf_to_dxf
from .core.preflight import format_quality_report, preflight_pdf
from .version import APP_NAME, APP_TITLE, __author__, __copyright__, __version__

__all__ = [
    "EngineConfig",
    "convert_any_to_dxf",
    "convert_pdf_to_dxf",
    "preflight_pdf",
    "format_quality_report",
    "APP_NAME",
    "APP_TITLE",
    "__version__",
    "__author__",
    "__copyright__",
]
