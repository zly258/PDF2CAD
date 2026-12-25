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


def _convert_task_worker(task_tuple):
    """顶层可序列化批处理工作函数（兼容 Windows spawn 多进程与 PyInstaller）。"""
    input_path, output_dxf_path, cfg_dict = task_tuple
    cfg = EngineConfig(**cfg_dict)
    stats = convert_any_to_dxf(input_path, output_dxf_path, config=cfg)
    return {"input": input_path, "output": output_dxf_path, "stats": stats}


def convert_batch_to_dxf(file_pairs, config: EngineConfig = None, workers: int = 1):
    """批量转换多个 (input_pdf, output_dxf) 任务；workers > 1 且任务数 >= 2 时使用进程池并行加速。"""
    cfg = config or EngineConfig()
    pairs = list(file_pairs)
    if not pairs:
        return []
    # 兼容 (input, output) 与 (input, output, pages_override) 两种任务格式
    norm_pairs = []
    for p in pairs:
        if len(p) >= 3:
            norm_pairs.append((p[0], p[1], p[2]))
        else:
            norm_pairs.append((p[0], p[1], None))

    def _cfg_for(pages_override):
        if pages_override is None:
            return cfg
        from dataclasses import replace
        return replace(cfg, pages=pages_override)

    n_workers = int(workers) if workers is not None else 1
    if n_workers <= 0:
        n_workers = min(len(norm_pairs), os.cpu_count() or 1)
    if n_workers <= 1 or len(norm_pairs) <= 1:
        out = []
        for ip, op, pg in norm_pairs:
            out.append({"input": ip, "output": op, "stats": convert_any_to_dxf(ip, op, config=_cfg_for(pg))})
        return out
    from concurrent.futures import ProcessPoolExecutor

    base_dict = {
        "standard_layers": cfg.standard_layers,
        "layer_naming": cfg.layer_naming,
        "user_scale": cfg.user_scale,
        "dxf_version": cfg.dxf_version,
        "use_lwpolyline": cfg.use_lwpolyline,
        "shx_text_fidelity": cfg.shx_text_fidelity,
        "keep_shx_strokes": cfg.keep_shx_strokes,
        "pages": getattr(cfg, "pages", None),
        "output_dir": cfg.output_dir,
    }
    task_args = []
    for ip, op, pg in norm_pairs:
        cfg_dict = dict(base_dict)
        if pg is not None:
            cfg_dict["pages"] = pg
        task_args.append((ip, op, cfg_dict))
    max_w = min(n_workers, len(task_args))
    try:
        with ProcessPoolExecutor(max_workers=max_w) as ex:
            return list(ex.map(_convert_task_worker, task_args))
    except Exception:
        # 冻结/受限环境下无法启动子进程时安全回退顺序执行
        out = []
        for ip, op, pg in norm_pairs:
            out.append({"input": ip, "output": op, "stats": convert_any_to_dxf(ip, op, config=_cfg_for(pg))})
        return out
