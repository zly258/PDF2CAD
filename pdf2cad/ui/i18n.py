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
"""多语言文案、关于常量与 GUI 配置持久化（纯 Python，零 GUI 依赖）。"""
import json
import os

_STATE = {"lang": "zh"}
CONFIG_DIR = os.path.join(os.path.expanduser("~"), ".pdf2cad")
CONFIG_PATH = os.path.join(CONFIG_DIR, "gui.json")

# 关于对话框中的链接常量（全部为真实地址，避免出现占位符）
AUTHOR_NAME = "zly258 (zhangly1403)"
AUTHOR_URL = "https://github.com/zly258"
PROJECT_URL = "https://github.com/zly258/PDF2CAD"
EMAIL = "zhangly1403@qq.com"
LICENSE_NAME = "GPL-3.0 License"
LICENSE_URL = "https://www.gnu.org/licenses/gpl-3.0.html"
SPONSOR_URL = "https://ifdian.net/order/create?user_id=3db8e630e6dc11f1b37452540025c377"

STR = {
    "en": {
        "title": "Print PDF Drawings to DXF",
        "menu_file": "&File",
        "menu_settings": "&Settings",
        "menu_help": "&Help",
        "menu_lang": "Lan&guage",
        "lang_en": "English",
        "lang_zh": "中文（简体）",
        "add_files": "Add &Files...",
        "add_files_help": "Add one or more printed (vector) PDF drawings to the list",
        "add_folder": "Add &Folder...",
        "add_folder_help": "Scan a folder and add every PDF drawing in it",
        "remove_sel": "&Remove Selected",
        "remove_sel_help": "Remove the selected drawings from the list",
        "clear_list": "&Clear List",
        "clear_list_help": "Clear the file list",
        "open_dir": "&Open Folder",
        "open_dir_help": "Open the folder containing the selected drawing or generated DXF",
        "start_convert": "&Start Conversion",
        "start_convert_help": "Convert all PDF drawings in the list",
        "stop_convert": "S&top",
        "exit": "E&xit",
        "exit_help": "Quit the program",
        "settings": "Conversion &Settings...",
        "settings_help": "Configure drawing scale and DXF output options",
        "usage": "&Usage Guide",
        "usage_help": "Show the quick guide",
        "check_update": "Check for &Updates...",
        "check_update_help": "Check GitHub Releases for a newer version",
        "about": "&About",
        "about_help": "About this program and its copyright",
        "btn_add": "Add Files...",
        "btn_add_dir": "Add Folder...",
        "btn_remove": "Remove Selected",
        "btn_clear": "Clear List",
        "btn_open_dir": "Open Folder",
        "btn_start": "Start Conversion",
        "btn_stop": "Stop",
        "btn_stop_help": "Stop the batch after the file currently being converted finishes",
        "stopped_row": "Stopped",
        "log_stopped": "=== Batch stopped by user: {0}/{1} file(s) done, {2} skipped ===",
        "dlg_stopped_title": "Conversion stopped",
        "dlg_stopped": "Conversion stopped!\nOK: {0} / {1} file(s)\nSkipped: {2} file(s) (remain Pending)",
        "col0": "#",
        "col1": "Drawing File",
        "col_pages_count": "Total Pages",
        "col_pages": "Pages",
        "col2": "Source Folder",
        "col3": "Status / Generated DXF (batch timestamp)",
        "pages_all": "All",
        "pages_tooltip": "Double-click to edit pages to convert (e.g. 2 or 1,3-5); default All",
        "msg_invalid_pages": "Invalid page selection",
        "ready": "Ready — click \"Add Files...\" or drag printed PDFs into the list",
        "statusbar_right": "v{0}  |  {1}",
        "updated_settings": "Conversion settings updated",
        "list_total": "List has {0} file(s) ({1} added this time)",
        "removed": "Removed {0} item(s), {1} file(s) remain in the list",
        "cleared": "List cleared",
        "pending": "Pending",
        "converting": "Converting...",
        "done": "Done",
        "done_row": "Done -> {0}",
        "failed": "Failed",
        "failed_row": "Failed: {0}",
        "dlg_add_files": "Add printed PDF drawings (single or multi-select)",
        "file_filter": "Printed PDF drawings (*.pdf);;All files (*.*)",
        "dlg_add_folder": "Choose a folder containing drawings",
        "msg_warn_title": "Notice",
        "msg_no_files": "No PDF drawings found in the selected folder!",
        "msg_need_files": "Please click \"Add Files...\" or drag printed PDFs into the list first!",
        "msg_scale_invalid": "Scale must be a positive number (or leave it empty for automatic 1:1)!",
        "msg_lang_busy": "A conversion is running — please wait until it finishes before switching the language.",
        "log_batch": "=== Conversion batch [{0}] started ({1} file(s)) ===",
        "status_converting": "Converting [{0}/{1}]: {2}",
        "log_ok": "[{0}/{1}] OK: {2} (dimensions={3}, blocks={4}, circles={5}, arcs={6})",
        "log_fail": "[{0}/{1}] FAILED ({2}): {3}",
        "done_summary": "Conversion finished: {0}/{1} file(s) OK (timestamp suffix _{2}.dxf)",
        "dlg_done_title": "Conversion finished",
        "dlg_done": "Conversion finished!\nOK: {0} / {1} file(s)\nBatch timestamp suffix: _{2}.dxf",
        "dlg_settings_title": "Conversion Settings",
        "box_output": "Drawing Scale and DXF Output",
        "lbl_scale": "Scale (empty = auto 1:1):",
        "lbl_pages": "Pages (empty = all; e.g. 2 or 1,3-5):",
        "pages_placeholder": "e.g. 2 or 1,3-5 (only selected pages are converted)",
        "scale_placeholder": "Auto 1:1",
        "lbl_dxf_version": "DXF version:",
        "ver_ac1032": "DXF 2018 (AC1032, UTF-8, recommended)",
        "ver_ac1015": "DXF 2000 (AC1015, GBK)",
        "ver_ac1009": "DXF R12 (AC1009, legacy)",
        "lbl_lwpolyline": "Use LWPOLYLINE (enabled by default in modern DXF)",
        "lbl_std_layers": "Output standard layers (text / dimension / contour / frame)",
        "lbl_naming": "Layer naming:",
        "naming_zh": "Chinese",
        "naming_en": "English",
        "naming_bi": "Bilingual",
        "lbl_shx_mode": "SHX vector text:",
        "shx_exact": "Exact vector strokes (no OCR, 1:1 geometry)",
        "shx_balanced": "Balanced (default: short labels to TEXT)",
        "shx_strokes": "Keep strokes (preserve all SHX vector strokes)",
        "shx_ocr": "Force OCR (convert all SHX to editable TEXT)",
        "btn_ok": "Save",
        "btn_cancel": "Cancel",
        "about_title": "About - {0}",
        "about_intro": "Converts printed/exported PDF drawings into fully editable AutoCAD DXF — 1:1 true scale, native dimensions, offline OCR.",
        "about_author": "Author:",
        "about_email": "Email:",
        "about_disclaimer": "Disclaimer: This program is distributed in the hope that it will be useful, but WITHOUT ANY WARRANTY; conversion results should be reviewed before engineering use.",
        "about_open_source": "Open Source:",
        "about_open_source_text": "GPL-3.0 License (free to use, modify and redistribute)",
        "about_sponsor": "Sponsor:",
        "about_sponsor_text": "Afdian · ifdian.net",
        "about_sponsor_hint": "Sponsorship is entirely optional and never gates any feature.",
        "about_close": "Close",
        "usage_title": "Usage Guide",
        "update_title": "Update Available",
        "update_prompt": "A new version {0} is available (current: v{1}).\nGo to the download page?",
        "update_latest_title": "Check for Updates",
        "update_latest_msg": "You are already using the latest version (v{0}).",
        "update_checking": "Checking for updates...",
        "update_network_silent": "Update check skipped (unable to reach GitHub Releases).",
    },
    "zh": {
        "title": "打印PDF图纸转DXF",
        "menu_file": "文件(&F)",
        "menu_settings": "设置(&S)",
        "menu_help": "帮助(&H)",
        "menu_lang": "语言(&G)",
        "lang_en": "English",
        "lang_zh": "中文（简体）",
        "add_files": "添加文件(&A)...",
        "add_files_help": "添加单张或多张打印版（矢量）PDF 图纸到列表",
        "add_folder": "添加文件夹(&D)...",
        "add_folder_help": "扫描文件夹并将全部 PDF 图纸加入列表",
        "remove_sel": "移除选中(&R)",
        "remove_sel_help": "从列表中移除选中的图纸",
        "clear_list": "清空列表(&C)",
        "clear_list_help": "清空待转换文件列表",
        "open_dir": "打开所在目录(&O)",
        "open_dir_help": "在文件管理器中打开所选图纸或输出目录",
        "start_convert": "开始转换(&S)",
        "start_convert_help": "开始转换列表中的全部 PDF 图纸",
        "stop_convert": "停止(&T)",
        "exit": "退出(&X)",
        "exit_help": "关闭程序",
        "settings": "转换参数设置(&S)...",
        "settings_help": "配置图纸比例与 DXF 输出选项",
        "usage": "使用说明(&U)",
        "usage_help": "查看操作说明",
        "check_update": "检查更新(&C)...",
        "check_update_help": "从 GitHub Releases 检查是否有新版本",
        "about": "关于(&A)",
        "about_help": "查看软件说明与版权信息",
        "btn_add": "添加文件...",
        "btn_add_dir": "添加文件夹...",
        "btn_remove": "移除选中",
        "btn_clear": "清空列表",
        "btn_open_dir": "打开所在目录",
        "btn_start": "开始转换",
        "btn_stop": "停止",
        "btn_stop_help": "当前文件转换完成后停止，剩余文件不再转换",
        "stopped_row": "已停止",
        "log_stopped": "=== 批次已停止：已完成 {0}/{1} 个文件，跳过 {2} 个 ===",
        "dlg_stopped_title": "转换已停止",
        "dlg_stopped": "转换已停止！\n成功：{0} / {1} 个文件\n跳过：{2} 个文件（保持待转换）",
        "col0": "序号",
        "col1": "图纸文件名",
        "col_pages_count": "总页数",
        "col_pages": "转换页码",
        "col2": "源文件目录",
        "col3": "状态 / 生成 DXF 文件（统一时间后缀）",
        "pages_all": "全部",
        "pages_tooltip": "双击可编辑要转换的页码（如 2 或 1,3-5），默认全部",
        "msg_invalid_pages": "页码选择无效",
        "ready": "就绪 — 请点击“添加文件”或直接拖拽打印版 PDF 到列表中",
        "statusbar_right": "v{0}  |  {1}",
        "updated_settings": "已更新转换参数设置",
        "list_total": "列表共有 {0} 个图纸文件（本次新增 {1} 个）",
        "removed": "已移除 {0} 项，当前列表剩余 {1} 个文件",
        "cleared": "列表已清空",
        "pending": "待转换",
        "converting": "正在转换...",
        "done": "已完成",
        "done_row": "已完成 -> {0}",
        "failed": "失败",
        "failed_row": "失败: {0}",
        "dlg_add_files": "添加打印版 PDF 图纸（可单选或多选）",
        "file_filter": "打印版 PDF 图纸 (*.pdf);;所有文件 (*.*)",
        "dlg_add_folder": "选择包含图纸的文件夹",
        "msg_warn_title": "提示",
        "msg_no_files": "所选文件夹下未找到 PDF 图纸！",
        "msg_need_files": "请先点击“添加文件”或拖拽打印版 PDF 到列表中！",
        "msg_scale_invalid": "比例系数必须为正数（或留空自动按 1:1 计算）！",
        "msg_lang_busy": "正在转换图纸，请等待转换完成后再切换语言。",
        "log_batch": "=== 开始转换批次 [{0}]（共 {1} 个文件） ===",
        "status_converting": "正在转换 [{0}/{1}]: {2}",
        "log_ok": "[{0}/{1}] 成功: {2} (尺寸标注={3}, 块引用={4}, 圆={5}, 圆弧={6})",
        "log_fail": "[{0}/{1}] 失败 ({2}): {3}",
        "done_summary": "转换完成：成功 {0}/{1} 个文件（时间后缀 _{2}.dxf）",
        "dlg_done_title": "转换完成",
        "dlg_done": "转换完成！\n成功：{0} / {1} 个文件\n统一时间后缀：_{2}.dxf",
        "dlg_settings_title": "转换参数设置",
        "box_output": "图纸比例与 DXF 输出参数",
        "lbl_scale": "比例系数 (留空自动1:1)：",
        "lbl_pages": "页码（留空=全部，如 2 或 1,3-5）：",
        "pages_placeholder": "如 2 或 1,3-5（仅转换所选页）",
        "scale_placeholder": "留空自动 1:1",
        "lbl_dxf_version": "DXF 版本：",
        "ver_ac1032": "DXF 2018 (AC1032，UTF-8，推荐)",
        "ver_ac1015": "DXF 2000 (AC1015，GBK)",
        "ver_ac1009": "DXF R12 (AC1009，旧版兼容)",
        "lbl_lwpolyline": "使用 LWPOLYLINE 轻量多段线（现代 DXF 默认已启用）",
        "lbl_std_layers": "按标准图层输出 (文字/标注/轮廓/图框)",
        "lbl_naming": "图层命名：",
        "naming_zh": "中文",
        "naming_en": "英文",
        "naming_bi": "双语",
        "lbl_shx_mode": "SHX 矢量文字：",
        "shx_exact": "精确矢量笔画（不走 OCR，1:1 外形保真）",
        "shx_balanced": "平衡模式（默认：短标签转 TEXT，长段保留笔画）",
        "shx_strokes": "保留笔画（全部 SHX 保留原始矢量笔画）",
        "shx_ocr": "强制 OCR（全部 SHX 转为可编辑 TEXT）",
        "btn_ok": "保存设置",
        "btn_cancel": "取消",
        "about_title": "关于 - {0}",
        "about_intro": "将打印/导出的 PDF 图纸转换为完全可编辑的 AutoCAD DXF —— 1:1 真实比例、原生尺寸标注、离线 OCR。",
        "about_author": "作者：",
        "about_email": "邮箱：",
        "about_disclaimer": "声明：本程序按“现状”提供，不附带任何明示或默示担保；转换结果请在工程使用前人工复核。",
        "about_open_source": "开源：",
        "about_open_source_text": "GPL-3.0 许可证（可自由使用、修改与分发）",
        "about_sponsor": "赞助：",
        "about_sponsor_text": "爱发电 · ifdian.net",
        "about_sponsor_hint": "赞助完全自愿，不影响任何功能。",
        "about_close": "关闭",
        "usage_title": "使用说明",
        "update_title": "发现新版本",
        "update_prompt": "发现新版本 {0}（当前版本 v{1}），是否前往下载？",
        "update_latest_title": "检查更新",
        "update_latest_msg": "当前已是最新版本（v{0}）。",
        "update_checking": "正在检查更新...",
        "update_network_silent": "检查更新未完成（无法连接 GitHub Releases）。",
    },
}


def _t(key: str) -> str:
    """取当前语言的文案；缺键时回落英文，再缺则返回键名。"""
    return STR.get(_STATE["lang"], STR["en"]).get(key, STR["en"].get(key, key))


def current_language() -> str:
    """当前界面语言（'en' / 'zh'）。"""
    return _STATE["lang"]


def load_gui_config(config_path: str = None) -> dict:
    """读取 GUI 持久化配置（不存在或损坏时返回空 dict，保持默认中文）。"""
    path = config_path or CONFIG_PATH
    try:
        with open(path, "r", encoding="utf-8") as fh:
            data = json.load(fh)
        if isinstance(data, dict):
            return data
    except Exception:
        pass
    return {}


def save_gui_config(data: dict, config_path: str = None) -> None:
    """写入 GUI 持久化配置；失败静默（不影响转换功能）。"""
    path = config_path or CONFIG_PATH
    try:
        parent_dir = os.path.dirname(os.path.abspath(path))
        if parent_dir:
            os.makedirs(parent_dir, exist_ok=True)
        with open(path, "w", encoding="utf-8") as fh:
            json.dump(data, fh, ensure_ascii=False, indent=2)
    except Exception:
        pass


def apply_saved_language(config_path: str = None) -> str:
    """启动时恢复上次语言；无记录或值非法则保持默认中文。"""
    saved = load_gui_config(config_path=config_path).get("language")
    _STATE["lang"] = saved if saved in ("en", "zh") else "zh"
    return _STATE["lang"]


def set_language(lang: str, config_path: str = None) -> None:
    """切换语言并持久化（下次启动自动恢复）。"""
    if lang not in ("en", "zh"):
        return
    _STATE["lang"] = lang
    cfg = load_gui_config(config_path=config_path)
    cfg["language"] = lang
    save_gui_config(cfg, config_path=config_path)


def usage_text() -> str:
    """使用说明对话框文案（跟随当前语言）。"""
    if _STATE["lang"] == "zh":
        return (
            "【快速使用说明】\n\n"
            "1. 添加图纸：点击主界面“添加文件”（支持单选或多选打印版 PDF）或“添加文件夹”，也可直接将文件/文件夹拖拽到窗口中。\n"
            "2. 开始转换：无需区分单个或批量，直接点击“开始转换”，程序会依次转换列表中的全部图纸，\n"
            "   并在源图纸同目录下生成带统一批次时间戳后缀的 DXF 文件（例如：`轴承座_20261024_214500.dxf`）。\n"
            "3. 文字识别：内置 RapidOCR 离线引擎（基于 ONNXRuntime，轻量高速），无需任何配置。\n"
            "4. 转换参数（菜单【设置】）：可配置图纸比例、DXF 版本、标准图层与 SHX 矢量文字保真模式。"
        )
    return (
        "[Quick Guide]\n\n"
        "1. Add drawings: click \"Add Files...\" (single or multi-select printed PDFs) or \"Add Folder...\",\n"
        "   or drag files / folders straight into the window.\n"
        "2. Convert: no single/batch switch — just click \"Start Conversion\". Every drawing in the list\n"
        "   is converted in order, producing DXF files with a shared batch timestamp suffix next to the\n"
        "   sources (e.g. `bearing_20261024_214500.dxf`).\n"
        "3. Text recognition: built-in RapidOCR offline engine (ONNXRuntime based, lightweight and fast),\n"
        "   no configuration needed.\n"
        "4. Conversion settings (menu \"Settings\"): configure scale, DXF version, standard layers, and SHX text mode."
    )
