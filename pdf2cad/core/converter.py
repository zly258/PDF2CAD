# -*- coding: utf-8 -*-
# PDF2CAD — 打印 PDF 图纸转 DXF
# Copyright (C) 2026 zhangly1403 <zhangly1403@qq.com>
#
# 本程序为自由软件：您可依据 GNU 通用公共许可证（GPL）第 3 版或您选择的
# 任何更新版本条款重新分发和/或修改它。
#
# 本程序基于“有用”之目的分发，但不提供任何担保，甚至不含适销性或
# 特定用途适用性的默示担保。详见 GNU 通用公共许可证。
#
# 您应已随本程序收到 GNU 通用公共许可证副本；若无，请见
# <https://www.gnu.org/licenses/>。
"""统一转换入口：仅支持打印版（矢量）PDF；不支持图片与扫描版 PDF。"""
import os

from .config import EngineConfig
from .vector_pdf import convert_vector_pdf_to_dxf


def convert_pdf_to_dxf(pdf_path, out_dxf_path, config: EngineConfig = None):
    """打印版（矢量）PDF 转 DXF。扫描版 PDF 无矢量内容时会抛出明确错误。"""
    return convert_vector_pdf_to_dxf(pdf_path, out_dxf_path, config=config or EngineConfig())


def convert_any_to_dxf(input_path, output_dxf_path, config: EngineConfig = None):
    """转换入口。仅接受 .pdf 输入（打印版矢量 PDF），其余扩展名直接报错。"""
    cfg = config or EngineConfig()
    ext = os.path.splitext(input_path)[1].lower()
    if ext != ".pdf":
        raise ValueError(
            f"仅支持打印版 PDF 输入（收到: {os.path.basename(input_path)}）。\n"
            f"本程序不再支持图片（JPG/PNG 等）与扫描版 PDF，请先确认图纸为打印/导出的矢量 PDF。"
        )
    return convert_vector_pdf_to_dxf(input_path, output_dxf_path, config=cfg)
