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
import multiprocessing
import os
from dataclasses import replace

from .config import EngineConfig, resolve_shx_fidelity
from .vector_pdf import convert_vector_pdf_pages_to_dxfs, convert_vector_pdf_to_dxf


def resolve_default_workers(shx_mode=None, cpu_count=None) -> int:
    """根据 SHX 模式与 CPU 核心数计算推荐并发进程数。

    - exact / strokes 不加载 OCR 深度学习模型，内存占用低，默认开满可用 CPU 核心；
    - balanced / ocr 需加载 RapidOCR/ONNXRuntime 模型，保守使用 min(4, max(1, cpu // 2))。
    """
    cpus = int(cpu_count) if cpu_count is not None else (os.cpu_count() or 1)
    cpus = max(1, cpus)
    mode = str(shx_mode or "balanced").strip().lower()
    if mode in ("exact", "strokes"):
        return cpus
    return max(1, min(4, max(1, cpus // 2)))


def convert_pdf_to_dxf(pdf_path, out_dxf_path, config: EngineConfig = None):
    """打印版（矢量）PDF 转 DXF。扫描版 PDF 无矢量内容时会抛出明确错误。"""
    return convert_vector_pdf_to_dxf(pdf_path, out_dxf_path, config=config or EngineConfig())


def convert_pdf_pages_to_dxfs(pdf_path, page_output_pairs, config: EngineConfig = None):
    """单次读盘多页拆分转换：仅打开一次 PdfReader，跨页复用共享识别器 LRU 缓存。"""
    ext = os.path.splitext(pdf_path)[1].lower()
    if ext != ".pdf":
        raise ValueError(
            f"仅支持打印版 PDF 输入（收到: {os.path.basename(pdf_path)}）。\n"
            f"本程序不再支持图片（JPG/PNG 等）与扫描版 PDF，请先确认图纸为打印/导出的矢量 PDF。"
        )
    return convert_vector_pdf_pages_to_dxfs(pdf_path, page_output_pairs, config=config or EngineConfig())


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


def _cfg_to_dict(cfg: EngineConfig):
    return {
        "standard_layers": cfg.standard_layers,
        "layer_naming": cfg.layer_naming,
        "user_scale": cfg.user_scale,
        "dxf_version": cfg.dxf_version,
        "use_lwpolyline": cfg.use_lwpolyline,
        "shx_text_fidelity": cfg.shx_text_fidelity,
        "shx_block_exact": bool(getattr(cfg, "shx_block_exact", True)),
        "contour_polyline_rebuild": bool(getattr(cfg, "contour_polyline_rebuild", True)),
        "overkill_dedup": bool(getattr(cfg, "overkill_dedup", True)),
        "cid_font_fallback": bool(getattr(cfg, "cid_font_fallback", True)),
        "arch_true_scale": bool(getattr(cfg, "arch_true_scale", True)),
        "keep_shx_strokes": cfg.keep_shx_strokes,
        "pages": getattr(cfg, "pages", None),
        "output_dir": cfg.output_dir,
    }


def _parse_single_page_index(pages_override):
    """若 pages_override 是单个 1-based 页码字符串（如 '3'），返回 0-based 整数索引；否则返回 None。"""
    if pages_override is None:
        return None
    s = str(pages_override).strip()
    if s.isdigit():
        val = int(s)
        if val >= 1:
            return val - 1
    return None


def _convert_task_worker(task_tuple):
    """顶层可序列化批处理工作函数（兼容 Windows spawn 多进程与 PyInstaller）。"""
    input_path, output_dxf_path, cfg_dict = task_tuple
    cfg = EngineConfig(**cfg_dict)
    stats = convert_any_to_dxf(input_path, output_dxf_path, config=cfg)
    return {"input": input_path, "output": output_dxf_path, "stats": stats}


def _convert_pages_chunk_worker(chunk_tuple):
    """顶层可序列化单文件多页分块工作函数：每个子进程仅读盘一次 PdfReader 并共享跨页缓存。"""
    input_path, indexed_page_outputs, cfg_dict = chunk_tuple
    cfg = EngineConfig(**cfg_dict)
    page_pairs = [(p_idx, op) for _, p_idx, op in indexed_page_outputs]
    res_list = convert_pdf_pages_to_dxfs(input_path, page_pairs, config=cfg)
    return [(orig_i, res) for (orig_i, _, _), res in zip(indexed_page_outputs, res_list)]


def _run_serial_grouped(norm_pairs, cfg: EngineConfig):
    """串行执行批处理任务：同 PDF 多页拆分任务合并为单次读盘，严格保持返回顺序与输入一致。"""
    results = [None] * len(norm_pairs)
    # 收集同文件单页拆分任务以单次读盘执行
    by_pdf_single_page = {}
    standalone = []
    for idx, (ip, op, pg) in enumerate(norm_pairs):
        p_idx = _parse_single_page_index(pg)
        if p_idx is not None and os.path.splitext(ip)[1].lower() == ".pdf":
            by_pdf_single_page.setdefault(ip, []).append((idx, p_idx, op))
        else:
            standalone.append((idx, ip, op, pg))

    for ip, items in by_pdf_single_page.items():
        if len(items) >= 2:
            page_pairs = [(p_idx, op) for _, p_idx, op in items]
            chunk_res = convert_pdf_pages_to_dxfs(ip, page_pairs, config=cfg)
            for (orig_i, _, _), res in zip(items, chunk_res):
                results[orig_i] = res
        else:
            orig_i, p_idx, op = items[0]
            st = convert_any_to_dxf(ip, op, config=replace(cfg, pages=str(p_idx + 1)))
            results[orig_i] = {"input": ip, "output": op, "stats": st}

    for orig_i, ip, op, pg in standalone:
        t_cfg = cfg if pg is None else replace(cfg, pages=pg)
        st = convert_any_to_dxf(ip, op, config=t_cfg)
        results[orig_i] = {"input": ip, "output": op, "stats": st}

    return results


def convert_batch_to_dxf(file_pairs, config: EngineConfig = None, workers: int = 1):
    """批量转换多个 (input_pdf, output_dxf) 或 (input_pdf, output_dxf, pages_override) 任务。

    - 串行（workers=1）时，同 PDF 的多页拆分任务自动合并为单次读盘；
    - 并行（workers>1 且任务数>=2）时使用 ProcessPoolExecutor 加速，同 PDF 多页按进程数分块单次读盘；
    - 兼容 Windows spawn 与 PyInstaller 冻结环境，子进程启动失败时自动安全回退串行执行。
    """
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

    n_workers = int(workers) if workers is not None else 1
    if n_workers <= 0:
        n_workers = resolve_default_workers(resolve_shx_fidelity(cfg))
    if n_workers <= 1 or len(norm_pairs) <= 1:
        return _run_serial_grouped(norm_pairs, cfg)

    multiprocessing.freeze_support()
    from concurrent.futures import ProcessPoolExecutor

    base_dict = _cfg_to_dict(cfg)
    max_w = min(n_workers, len(norm_pairs))

    # 若全部任务属于同 PDF 多页拆分且页数 > max_w，按进程数分块使每个子进程只读盘一次
    single_pdf_items = {}
    other_tasks = []
    for idx, (ip, op, pg) in enumerate(norm_pairs):
        p_idx = _parse_single_page_index(pg)
        if p_idx is not None and os.path.splitext(ip)[1].lower() == ".pdf":
            single_pdf_items.setdefault(ip, []).append((idx, p_idx, op))
        else:
            cfg_dict = dict(base_dict)
            if pg is not None:
                cfg_dict["pages"] = pg
            other_tasks.append((idx, (ip, op, cfg_dict)))

    chunk_jobs = []
    for ip, items in single_pdf_items.items():
        if len(items) > max_w:
            # 均匀切分为 max_w 块，每块子进程单次读盘
            chunk_size = (len(items) + max_w - 1) // max_w
            for c_start in range(0, len(items), chunk_size):
                chunk_jobs.append((ip, items[c_start:c_start + chunk_size], dict(base_dict)))
        else:
            for orig_i, p_idx, op in items:
                cfg_dict = dict(base_dict)
                cfg_dict["pages"] = str(p_idx + 1)
                other_tasks.append((orig_i, (ip, op, cfg_dict)))

    try:
        results = [None] * len(norm_pairs)
        with ProcessPoolExecutor(max_workers=max_w) as ex:
            fut_chunks = [ex.submit(_convert_pages_chunk_worker, cj) for cj in chunk_jobs]
            fut_singles = [(orig_i, ex.submit(_convert_task_worker, t_arg)) for orig_i, t_arg in other_tasks]
            for fut in fut_chunks:
                for orig_i, res in fut.result():
                    results[orig_i] = res
            for orig_i, fut in fut_singles:
                results[orig_i] = fut.result()
        return results
    except Exception:
        # 冻结/受限环境下无法启动子进程时安全回退顺序执行
        return _run_serial_grouped(norm_pairs, cfg)
