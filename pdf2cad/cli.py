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
"""命令行入口：带参数走 CLI 批量/单文件转换，不带参数启动 PySide6 图形界面（与参考脚本 __main__ 同构）。"""
import argparse
import json
import multiprocessing
import os
import sys
from dataclasses import replace
from datetime import datetime

from .core.config import (
    DEFAULT_DXF_VERSION,
    DEFAULT_SHX_FIDELITY,
    EngineConfig,
    SUPPORTED_DXF_VERSIONS,
    SUPPORTED_SHX_FIDELITY,
    get_pdf_page_count,
    parse_page_selection,
)
from .core.converter import convert_any_to_dxf, convert_batch_to_dxf
from .ui.helpers import _collect_input_files_from_folder, add_page_suffix, generate_timestamped_dxf_path
from .version import GUI_TITLE, __copyright__, __version__


def main(argv=None):
    multiprocessing.freeze_support()
    parser = argparse.ArgumentParser(
        description=f"{GUI_TITLE} v{__version__} ({__copyright__})",
        epilog="不带参数运行时启动图形界面。"
    )
    parser.add_argument("-v", "--version", action="version", version=f"pdf2cad v{__version__} ({__copyright__})")
    parser.add_argument("input", nargs="*", help="输入打印版 PDF 路径，或包含 PDF 图纸的目录")
    parser.add_argument("-o", "--output", type=str, default=None, help="输出 .dxf 文件路径（单文件）或输出目录（批量）")
    parser.add_argument("--scale", type=float, default=None, help="手动指定比例（毫米/磅）；留空按尺寸标注自动 1:1 标定")
    parser.add_argument(
        "--dxf-version",
        type=str.upper,
        default=DEFAULT_DXF_VERSION,
        choices=list(SUPPORTED_DXF_VERSIONS),
        help="输出 DXF 版本：AC1032（默认，AutoCAD 2018 UTF-8）/ AC1015（R2000）/ AC1009（旧版 R12）",
    )
    parser.add_argument(
        "--lwpolyline",
        action="store_true",
        default=None,
        help="显式启用 LWPOLYLINE 轻量多段线（现代 DXF AC1032/AC1015 默认已启用，保留用于兼容旧脚本）",
    )
    parser.add_argument("--keep-layers", action="store_true", help="保留 PDF 原始图层名（默认按 文字/标注/轮廓/图框 标准图层输出）")
    parser.add_argument("--layer-naming", type=str, default="zh", choices=["zh", "en", "bilingual"], help="标准图层命名：zh=中文 / en=英文 / bilingual=双语（默认 zh）")
    parser.add_argument(
        "--shx-mode",
        type=str.lower,
        default=DEFAULT_SHX_FIDELITY,
        choices=list(SUPPORTED_SHX_FIDELITY),
        help="SHX 矢量文字处理模式：exact（精确矢量笔画，不走 OCR）/ balanced（默认，短标签转 TEXT，长段保真笔画）/ auto（按字体可信度自动分流：损坏子集字体走矢量块，健康字体保留可编辑 TEXT）/ strokes（仅保留独立笔画）/ ocr（强制 OCR）",
    )
    parser.add_argument(
        "--shx-exact",
        action="store_true",
        help="快捷开启 SHX 精确矢量保真模式（等同 --shx-mode exact，零 OCR 调用，1:1 保留原始 SHX 笔画）",
    )
    parser.add_argument(
        "--shx-block-exact",
        action=argparse.BooleanOptionalAction,
        default=True,
        help="exact 模式下将每个 SHX 词/行簇打包为独立 BLOCK + INSERT（默认开启；使用 --no-shx-block-exact 恢复散线输出）",
    )
    parser.add_argument(
        "--contour-polyline",
        action=argparse.BooleanOptionalAction,
        default=True,
        help="开启轮廓层度数=2 安全多段线重建（默认开启；使用 --no-contour-polyline 关闭）",
    )
    parser.add_argument(
        "--overkill",
        action=argparse.BooleanOptionalAction,
        default=True,
        help="开启轻量 OVERKILL 同层同几何去重与多段线覆盖散线清理（默认开启；使用 --no-overkill 关闭）",
    )
    parser.add_argument(
        "--cid-font-fallback",
        action=argparse.BooleanOptionalAction,
        default=True,
        help="开启子集化 CID 字体 ToUnicode 损坏自动检测与 1:1 字形矢量块降级（默认开启；使用 --no-cid-font-fallback 关闭）",
    )
    parser.add_argument(
        "--arch-true-scale",
        action=argparse.BooleanOptionalAction,
        default=True,
        help="开启 1:N 建筑标准出图比例自动还原为 1:1 真实毫米坐标（默认开启；使用 --no-arch-true-scale 保持纸面尺寸）",
    )
    parser.add_argument("--pages", type=str, default=None, help="多页 PDF 指定要转换的页码（1 起始），如 2 或 1,3-5；留空转换全部页，其余页不转换")
    parser.add_argument("-j", "--jobs", type=int, default=1, help="批量转换并发进程数（默认 1；0 表示自动按 CPU 核心数并行）")
    parser.add_argument("--gui", action="store_true", help="强制启动图形界面")
    args = parser.parse_args(argv)

    if args.input and not args.gui:
        dxf_ver = args.dxf_version
        if dxf_ver == "AC1009":
            print(
                "警告：已选择旧版 DXF R12 (AC1009)，部分现代 AutoCAD 版本可能存在打开兼容性风险；推荐使用默认 AC1032 (AutoCAD 2018)。",
                file=sys.stderr,
            )
            use_lw = False
        else:
            use_lw = True if args.lwpolyline is None else bool(args.lwpolyline)

        shx_mode = "exact" if args.shx_exact else args.shx_mode
        cfg = EngineConfig(
            user_scale=args.scale,
            dxf_version=dxf_ver,
            use_lwpolyline=use_lw,
            standard_layers=not args.keep_layers,
            layer_naming=args.layer_naming,
            shx_text_fidelity=shx_mode,
            shx_block_exact=args.shx_block_exact,
            contour_polyline_rebuild=args.contour_polyline,
            overkill_dedup=args.overkill,
            cid_font_fallback=args.cid_font_fallback,
            arch_true_scale=args.arch_true_scale,
            pages=args.pages,
        )
        # 兼容 `pdf2cad input.pdf output.dxf` 显式指定输出文件名调用
        compat_output = None
        cli_inputs = list(args.input)
        if len(cli_inputs) == 2 and os.path.isfile(cli_inputs[0]) and cli_inputs[1].lower().endswith(".dxf") and args.output is None:
            compat_output = cli_inputs[1]
            cli_inputs = [cli_inputs[0]]

        cli_files = []
        for item in cli_inputs:
            if os.path.isdir(item):
                cli_files.extend(_collect_input_files_from_folder(item))
            elif os.path.isfile(item):
                if not item.lower().endswith(".pdf"):
                    print(f"跳过 {item}：仅支持打印版 PDF（不支持图片/扫描版）")
                    continue
                cli_files.append(os.path.abspath(item))
        if not cli_files:
            parser.error("未找到有效的 PDF 文件或目录！（仅支持打印版 PDF，不支持图片与扫描版）")

        batch_ts = datetime.now().strftime("%Y%m%d_%H%M%S")
        single_out = compat_output or (
            args.output if (len(cli_files) == 1 and args.output and args.output.lower().endswith(".dxf")) else None
        )
        out_dir = None if single_out else (args.output if (args.output and os.path.isdir(args.output)) else None)

        # 多页 PDF：每个选中页输出一个独立 DXF（文件名加 _pN 后缀）；单页 PDF 沿用原命名
        tasks = []
        try:
            for fp in cli_files:
                page_count = get_pdf_page_count(fp)
                if page_count <= 0:
                    page_count = 1
                selected_pages = parse_page_selection(args.pages, page_count)
                for p_idx in selected_pages:
                    page_no = p_idx + 1
                    page_suffix = page_no if page_count > 1 else None
                    if single_out:
                        out_path = add_page_suffix(single_out, page_no) if page_suffix else single_out
                    else:
                        out_path = generate_timestamped_dxf_path(
                            fp, batch_ts=batch_ts, output_dir=out_dir, page_no=page_suffix
                        )
                    tasks.append((fp, out_path, str(page_no)))
        except ValueError as exc:
            parser.error(str(exc))

        if len(tasks) == 1 and single_out:
            src_path, out_path, page_spec = tasks[0]
            res = convert_any_to_dxf(src_path, out_path, config=replace(cfg, pages=page_spec))
            print(json.dumps(res, ensure_ascii=False, indent=2))
        else:
            batch_res = convert_batch_to_dxf(tasks, config=cfg, workers=args.jobs)
            print(json.dumps({"batch_timestamp": batch_ts, "batch_count": len(batch_res), "results": batch_res}, ensure_ascii=False, indent=2))
    else:
        from .ui.app import launch
        # `pdf2cad --gui 文件/目录...` 时把输入预填进图形界面列表
        prefill = []
        for item in args.input:
            if os.path.isdir(item):
                prefill.extend(_collect_input_files_from_folder(item))
            elif os.path.isfile(item) and item.lower().endswith(".pdf"):
                prefill.append(os.path.abspath(item))
        return launch(prefill_paths=prefill)
    return 0
