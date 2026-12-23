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
"""纯正 wxPython 极简桌面 GUI（中文 / 英文双语，默认中文，语言选择持久化记忆）。

语言规则：
- 默认中文（简体）；通过菜单 语言 -> English 即时切换并重建界面；
- 语言选择写入 `~/.pdf2cad/gui.json`，下次启动自动恢复上次选择。
"""
import json
import os
import sys
import threading
from datetime import datetime

from .convert_api import convert_any_to_dxf, EngineConfig
from ..version import __version__, __copyright__


# ==============================================================================
# 多语言状态与持久化（默认中文，切换后记住）
# ==============================================================================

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
        "menu_file": "File(&F)",
        "menu_settings": "Settin&gs(&S)",
        "menu_help": "Help(&H)",
        "menu_lang": "Language(&G)",
        "lang_en": "English",
        "lang_zh": "中文（简体）",
        "add_files": "Add &Files...\tCtrl+O",
        "add_files_help": "Add one or more printed (vector) PDF drawings to the list",
        "add_folder": "Add &Folder...\tCtrl+D",
        "add_folder_help": "Scan a folder and add every PDF drawing in it",
        "remove_sel": "&Remove Selected\tDel",
        "remove_sel_help": "Remove the selected drawings from the list",
        "clear_list": "&Clear List",
        "clear_list_help": "Clear the file list",
        "exit": "E&xit\tCtrl+Q",
        "exit_help": "Quit the program",
        "settings": "Conversion Settings(&S)...\tCtrl+P",
        "settings_help": "Configure drawing scale and DXF output options",
        "usage": "&Usage Guide\tF1",
        "usage_help": "Show the quick guide",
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
        "col2": "Source Folder",
        "col3": "Status / Generated DXF (batch timestamp)",
        "ready": "Ready — click \"Add Files...\" or drag printed PDFs into the list",
        "statusbar_right": "v{1}  |  {2}",
        "updated_settings": "Conversion settings updated",
        "list_total": "List has {0} file(s) ({1} added this time)",
        "removed": "Removed {0} item(s), {1} file(s) remain in the list",
        "cleared": "List cleared",
        "pending": "Pending",
        "converting": "Converting...",
        "done_row": "Done -> {0}",
        "failed_row": "Failed: {0}",
        "dlg_add_files": "Add printed PDF drawings (single or multi-select)",
        "wildcard": "Printed PDF drawings (*.pdf)|*.pdf|All files (*.*)|*.*",
        "dlg_add_folder": "Choose a folder containing drawings",
        "msg_warn_title": "Notice",
        "msg_no_files": "No PDF drawings found in the selected folder!",
        "msg_need_files": "Please click \"Add Files...\" or drag printed PDFs into the list first!",
        "msg_scale_invalid": "Scale must be a number (or leave it empty for automatic 1:1)!",
        "msg_lang_busy": "A conversion is running — please wait until it finishes before switching the language.",
        "log_batch": "=== Conversion batch [{0}] started ({1} file(s)) ===",
        "status_converting": "Converting [{0}/{1}]: {2}",
        "log_ok": "[{0}/{1}] OK: {2} (dimensions={3}, blocks={4}, circles={5}, arcs={6})",
        "log_fail": "[{0}/{1}] FAILED ({2}): {3}",
        "done_summary": "Conversion finished: {0}/{1} file(s) OK (timestamp suffix _{2}.dxf)",
        "dlg_done_title": "Conversion finished",
        "dlg_done": "Conversion finished!\nOK: {0} / {1} file(s)\nBatch timestamp suffix: _{2}.dxf",
        "dlg_settings_title": "Conversion Settings",
        "box_output": " Drawing scale & DXF output ",
        "lbl_scale": "Scale (empty = auto 1:1):",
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
        "shx_ocr": "Force OCR (convert all SHX to editable TEXT)",
        "btn_ok": "Save",
        "btn_cancel": "Cancel",
        "about_title": "About - {0}",
        "about_intro": "Converts printed/exported PDF drawings and scans into fully editable AutoCAD DXF — 1:1 true scale, native dimensions, offline OCR.",
        "about_author": "Author:",
        "about_email": "Email:",
        "about_disclaimer": "Disclaimer: This program is distributed in the hope that it will be useful, but WITHOUT ANY WARRANTY; conversion results should be reviewed before engineering use.",
        "about_open_source": "Open Source:",
        "about_open_source_text": "GPL-3.0 License (free to use, modify and redistribute)",
        "about_sponsor": "Sponsor:",
        "about_sponsor_text": "爱发电 · ifdian.net",
        "about_sponsor_hint": "Sponsorship is entirely optional and never gates any feature.",
        "about_close": "Close",
        "usage_title": "Usage Guide",
    },
    "zh": {
        "title": "打印PDF图纸转DXF",
        "menu_file": "文件(&F)",
        "menu_settings": "设置(&S)",
        "menu_help": "帮助(&H)",
        "menu_lang": "语言(&G)",
        "lang_en": "English",
        "lang_zh": "中文（简体）",
        "add_files": "添加文件(&A)...\tCtrl+O",
        "add_files_help": "添加单张或多张打印版（矢量）PDF 图纸到列表",
        "add_folder": "添加文件夹(&D)...\tCtrl+D",
        "add_folder_help": "扫描文件夹并将全部 PDF 图纸加入列表",
        "remove_sel": "移除选中(&R)\tDel",
        "remove_sel_help": "从列表中移除选中的图纸",
        "clear_list": "清空列表(&C)",
        "clear_list_help": "清空待转换文件列表",
        "exit": "退出(&X)\tCtrl+Q",
        "exit_help": "关闭程序",
        "settings": "转换参数设置(&S)...\tCtrl+P",
        "settings_help": "配置图纸比例与 DXF 输出选项",
        "usage": "使用说明(&U)\tF1",
        "usage_help": "查看操作说明",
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
        "col2": "源文件目录",
        "col3": "状态 / 生成 DXF 文件（统一时间后缀）",
        "ready": "就绪 — 请点击“添加文件”或直接拖拽打印版 PDF 到列表中",
        "statusbar_right": "v{1}  |  {2}",
        "updated_settings": "已更新转换参数设置",
        "list_total": "列表共有 {0} 个图纸文件（本次新增 {1} 个）",
        "removed": "已移除 {0} 项，当前列表剩余 {1} 个文件",
        "cleared": "列表已清空",
        "pending": "待转换",
        "converting": "正在转换...",
        "done_row": "已完成 -> {0}",
        "failed_row": "失败: {0}",
        "dlg_add_files": "添加打印版 PDF 图纸（可单选或多选）",
        "wildcard": "打印版 PDF 图纸 (*.pdf)|*.pdf|所有文件 (*.*)|*.*",
        "dlg_add_folder": "选择包含图纸的文件夹",
        "msg_warn_title": "提示",
        "msg_no_files": "所选文件夹下未找到 PDF 图纸！",
        "msg_need_files": "请先点击“添加文件”或拖拽打印版 PDF 到列表中！",
        "msg_scale_invalid": "比例系数必须为数字（或留空自动按 1:1 计算）！",
        "msg_lang_busy": "正在转换图纸，请等待转换完成后再切换语言。",
        "log_batch": "=== 开始转换批次 [{0}]（共 {1} 个文件） ===",
        "status_converting": "正在转换 [{0}/{1}]: {2}",
        "log_ok": "[{0}/{1}] 成功: {2} (尺寸标注={3}, 块引用={4}, 圆={5}, 圆弧={6})",
        "log_fail": "[{0}/{1}] 失败 ({2}): {3}",
        "done_summary": "转换完成：成功 {0}/{1} 个文件（时间后缀 _{2}.dxf）",
        "dlg_done_title": "转换完成",
        "dlg_done": "转换完成！\n成功：{0} / {1} 个文件\n统一时间后缀：_{2}.dxf",
        "dlg_settings_title": "转换参数设置",
        "box_output": " 图纸比例与 DXF 输出参数 ",
        "lbl_scale": "比例系数 (留空自动1:1)：",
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
        "shx_ocr": "强制 OCR（全部 SHX 转为可编辑 TEXT）",
        "btn_ok": "保存设置",
        "btn_cancel": "取消",
        "about_title": "关于 - {0}",
        "about_intro": "将打印/导出的 PDF 图纸与扫描件转换为完全可编辑的 AutoCAD DXF —— 1:1 真实比例、原生尺寸标注、离线 OCR。",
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
    },
}


def _t(key):
    """取当前语言的文案；缺键时回落英文，再缺则返回键名。"""
    return STR.get(_STATE["lang"], STR["en"]).get(key, STR["en"].get(key, key))


def current_language():
    """当前界面语言（'en' / 'zh'）。"""
    return _STATE["lang"]


def load_gui_config():
    """读取 GUI 持久化配置（不存在或损坏时返回空 dict，保持默认中文）。"""
    try:
        with open(CONFIG_PATH, "r", encoding="utf-8") as fh:
            data = json.load(fh)
        if isinstance(data, dict):
            return data
    except Exception:
        pass
    return {}


def save_gui_config(data):
    """写入 GUI 持久化配置；失败静默（不影响转换功能）。"""
    try:
        os.makedirs(CONFIG_DIR, exist_ok=True)
        with open(CONFIG_PATH, "w", encoding="utf-8") as fh:
            json.dump(data, fh, ensure_ascii=False, indent=2)
    except Exception:
        pass


def apply_saved_language():
    """启动时恢复上次语言；无记录或值非法则保持默认中文。"""
    saved = load_gui_config().get("language")
    _STATE["lang"] = saved if saved in ("en", "zh") else "zh"
    return _STATE["lang"]


def set_language(lang):
    """切换语言并持久化（下次启动自动恢复）。"""
    if lang not in ("en", "zh"):
        return
    _STATE["lang"] = lang
    cfg = load_gui_config()
    cfg["language"] = lang
    save_gui_config(cfg)


def usage_text():
    """使用说明对话框文案（跟随当前语言）。"""
    if _STATE["lang"] == "zh":
        return (
            "【快速使用说明】\n\n"
            "1. 添加图纸：点击主界面“添加文件”（支持单选或框选多个 PDF/图片）或“添加文件夹”，也可直接将文件/文件夹拖拽到文件列表中。\n"
            "2. 开始转换：无需区分单个或批量，直接点击“开始转换”，程序会依次转换列表中的全部图纸，\n"
            "   并在源图纸同目录下生成带统一批次时间戳后缀的 DXF 文件（例如：`轴承座_20261024_214500.dxf`）。\n"
            "3. 文字识别：内置 RapidOCR 离线引擎（基于 ONNXRuntime，轻量高速），无需任何配置。\n"
            "4. 转换参数（菜单【设置】）：可配置图纸比例与 DXF 输出选项。"
        )
    return (
        "[Quick Guide]\n\n"
        "1. Add drawings: click \"Add Files...\" (single or multi-select PDF/images) or \"Add Folder...\",\n"
        "   or drag files / folders straight into the list.\n"
        "2. Convert: no single/batch switch — just click \"Start Conversion\". Every drawing in the list\n"
        "   is converted in order, producing DXF files with a shared batch timestamp suffix next to the\n"
        "   sources (e.g. `bearing_20261024_214500.dxf`).\n"
        "3. Text recognition: built-in RapidOCR offline engine (ONNXRuntime based, lightweight and fast),\n"
        "   no configuration needed.\n"
        "4. Conversion settings (menu \"Settings\"): configure drawing scale and DXF output options."
    )


SUPPORTED_EXTS = (".pdf",)  # 仅支持打印版（矢量）PDF


def DIP(value):
    """逻辑像素 → 设备像素（高 DPI 缩放屏上避免控件截断/遮挡）。

    wx 4.3 无顶层 wx.FromDIP：优先取活动窗口的 FromDIP；App 未建或无窗口时
    按系统 DPI（GetDpiForSystem/GetDeviceCaps）手工换算，96dpi 下为恒等。
    """
    import wx
    win = wx.GetApp().GetTopWindow() if wx.GetApp() else None
    if win is not None:
        try:
            return win.FromDIP(value)
        except Exception:
            pass
    try:
        dpi = wx.GetApp().GetTopWindow().GetDPI() if wx.GetApp() else 0
    except Exception:
        dpi = 0
    if not dpi:
        try:
            if sys.platform.startswith("win"):
                import ctypes
                dpi = ctypes.windll.user32.GetDpiForSystem()
            else:
                dpi = 96
        except Exception:
            dpi = 96
    factor = max(1.0, float(dpi) / 96.0)
    if isinstance(value, (tuple, list)):
        return type(value)(int(round(v * factor)) for v in value)
    return int(round(value * factor))


def _enable_windows_high_dpi():
    """在 Windows 下开启高分屏 DPI 感知，消除字体与控件发虚。

    注意：开启 DPI 感知后 wx 的逻辑像素不再随系统缩放自动换算，
    所有固定像素尺寸（窗口、按钮、字体、列宽）必须经 DIP() 包裹，
    否则在 150%/200% 缩放屏上会出现按钮截断、对话框拥挤等遮挡问题。
    """
    if sys.platform.startswith("win"):
        try:
            import ctypes
            ctypes.windll.shcore.SetProcessDpiAwareness(1)
        except Exception:
            try:
                import ctypes
                ctypes.windll.user32.SetProcessDPIAware()
            except Exception:
                pass


def _collect_input_files_from_folder(folder_path):
    """扫描指定文件夹下的所有支持图纸文件（排除已生成的 .dxf）。"""
    if not folder_path or not os.path.isdir(folder_path):
        return []
    files = []
    for fn in sorted(os.listdir(folder_path)):
        full_p = os.path.join(folder_path, fn)
        if os.path.isfile(full_p) and os.path.splitext(fn)[1].lower() in SUPPORTED_EXTS:
            files.append(os.path.abspath(full_p))
    return files


def generate_timestamped_dxf_path(input_path: str, batch_ts: str = None, output_dir: str = None) -> str:
    """生成带统一批次时间戳后缀的 DXF 输出路径（如 `图纸名_20261024_214500.dxf`）。"""
    ts = batch_ts or datetime.now().strftime("%Y%m%d_%H%M%S")
    stem = os.path.splitext(os.path.basename(input_path))[0]
    out_name = f"{stem}_{ts}.dxf"
    target_dir = output_dir if (output_dir and os.path.isdir(output_dir)) else os.path.dirname(os.path.abspath(input_path))
    return os.path.join(target_dir, out_name)


def _open_folder_in_explorer(path_str):
    """在系统文件管理器中打开输出目录。"""
    if not path_str:
        return
    target_dir = path_str if os.path.isdir(path_str) else os.path.dirname(os.path.abspath(path_str))
    if not os.path.isdir(target_dir):
        return
    try:
        if sys.platform.startswith("win"):
            os.startfile(target_dir)
        elif sys.platform == "darwin":
            import subprocess
            subprocess.Popen(["open", target_dir])
        else:
            import subprocess
            subprocess.Popen(["xdg-open", target_dir])
    except Exception:
        pass


def show_about_dialog(parent=None):
    """关于对话框（简化版）：标题、版本、简介、作者、邮箱、声明、开源、赞助。"""
    import wx
    import wx.adv

    dlg = wx.Dialog(parent, title=_t("about_title").format(_t("title")),
                    size=DIP((520, 380)), style=wx.DEFAULT_DIALOG_STYLE)
    font_title = wx.Font(DIP(15), wx.FONTFAMILY_DEFAULT, wx.FONTSTYLE_NORMAL, wx.FONTWEIGHT_BOLD, False, "Microsoft YaHei")
    font_ver = wx.Font(DIP(10), wx.FONTFAMILY_DEFAULT, wx.FONTSTYLE_NORMAL, wx.FONTWEIGHT_NORMAL, False, "Microsoft YaHei")
    font_normal = wx.Font(DIP(10), wx.FONTFAMILY_DEFAULT, wx.FONTSTYLE_NORMAL, wx.FONTWEIGHT_NORMAL, False, "Microsoft YaHei")
    font_small = wx.Font(DIP(9), wx.FONTFAMILY_DEFAULT, wx.FONTSTYLE_NORMAL, wx.FONTWEIGHT_NORMAL, False, "Microsoft YaHei")
    dlg.SetFont(font_normal)

    panel = wx.Panel(dlg)
    vbox = wx.BoxSizer(wx.VERTICAL)

    # 标题 + 版本
    lbl_name = wx.StaticText(panel, label=_t("title"))
    lbl_name.SetFont(font_title)
    vbox.Add(lbl_name, 0, wx.ALL, DIP(16))
    lbl_ver = wx.StaticText(panel, label=f"v{__version__}")
    lbl_ver.SetFont(font_ver)
    lbl_ver.SetForegroundColour(wx.SystemSettings.GetColour(wx.SYS_COLOUR_GRAYTEXT))
    vbox.Add(lbl_ver, 0, wx.LEFT | wx.RIGHT | wx.BOTTOM, DIP(16))

    # 简介
    lbl_intro = wx.StaticText(panel, label=_t("about_intro"))
    lbl_intro.Wrap(DIP(480))
    vbox.Add(lbl_intro, 0, wx.LEFT | wx.RIGHT | wx.BOTTOM, DIP(16))

    # 作者 / 邮箱 / 开源 / 赞助（可点击链接）
    def _add_link_row(label, url, text):
        row = wx.BoxSizer(wx.HORIZONTAL)
        lbl = wx.StaticText(panel, label=label)
        lbl.SetFont(font_normal)
        row.Add(lbl, 0, wx.ALIGN_CENTER_VERTICAL | wx.RIGHT, DIP(4))
        link = wx.adv.HyperlinkCtrl(panel, wx.ID_ANY, text, url)
        link.SetFont(font_normal)
        row.Add(link, 1, wx.ALIGN_CENTER_VERTICAL)
        vbox.Add(row, 0, wx.EXPAND | wx.LEFT | wx.RIGHT | wx.BOTTOM, DIP(10))

    _add_link_row(_t("about_author"), AUTHOR_URL, AUTHOR_NAME)
    _add_link_row(_t("about_email"), f"mailto:{EMAIL}", EMAIL)
    _add_link_row(_t("about_open_source"), LICENSE_URL, _t("about_open_source_text"))
    _add_link_row(_t("about_sponsor"), SPONSOR_URL, _t("about_sponsor_text"))

    hint = wx.StaticText(panel, label=_t("about_sponsor_hint"))
    hint.SetFont(font_small)
    hint.SetForegroundColour(wx.SystemSettings.GetColour(wx.SYS_COLOUR_GRAYTEXT))
    vbox.Add(hint, 0, wx.LEFT | wx.RIGHT | wx.BOTTOM, DIP(10))

    # 免责声明（置底灰色小字）
    vbox.AddStretchSpacer(1)
    lbl_disclaimer = wx.StaticText(panel, label=_t("about_disclaimer"))
    lbl_disclaimer.SetFont(font_small)
    lbl_disclaimer.SetForegroundColour(wx.SystemSettings.GetColour(wx.SYS_COLOUR_GRAYTEXT))
    lbl_disclaimer.Wrap(DIP(480))
    vbox.Add(lbl_disclaimer, 0, wx.EXPAND | wx.ALL, DIP(16))

    btn_row = wx.BoxSizer(wx.HORIZONTAL)
    btn_close = wx.Button(panel, wx.ID_OK, label=_t("about_close"), size=DIP((-1, 30)))
    btn_row.AddStretchSpacer(1)
    btn_row.Add(btn_close, 0)
    vbox.Add(btn_row, 0, wx.EXPAND | wx.ALL, DIP(12))

    panel.SetSizer(vbox)
    dlg.SetEscapeId(wx.ID_OK)
    dlg.CentreOnParent()
    try:
        dlg.ShowModal()
    finally:
        dlg.Destroy()


def launch(prefill_paths=None):
    """启动 wxPython 极简桌面界面（主界面：文件列表 + 一键开始转换；菜单：文件 / 设置 / 语言 / 帮助）。

    prefill_paths: 可选，启动时预填进文件列表的图纸绝对路径（供 `pdf2cad --gui 文件...` 使用）。
    """
    try:
        import wx
    except ImportError as exc:
        raise RuntimeError("当前环境未安装 wxPython，请先执行 `pip install wxPython -f https://extras.wxpython.org/wxPython/4.x/` 后再启动 GUI。") from exc

    apply_saved_language()
    _enable_windows_high_dpi()
    app = wx.App(False)

    class FileDropTarget(wx.FileDropTarget):
        """支持直接将 PDF/图像文件或文件夹拖拽进主界面列表。"""
        def __init__(self, frame):
            super().__init__()
            self.frame = frame

        def OnDropFiles(self, x, y, filenames):
            added = []
            for p in filenames:
                if os.path.isdir(p):
                    added.extend(_collect_input_files_from_folder(p))
                elif os.path.isfile(p) and os.path.splitext(p)[1].lower() in SUPPORTED_EXTS:
                    added.append(os.path.abspath(p))
            if added:
                self.frame.add_files_to_list(added)
            return True

    class SettingsDialog(wx.Dialog):
        """菜单【设置】弹出的转换参数配置对话框（图纸比例、标准图层与 DXF 输出选项）。"""
        def __init__(self, parent, cfg: EngineConfig):
            super().__init__(parent, title=_t("dlg_settings_title"), size=DIP((540, 320)), style=wx.DEFAULT_DIALOG_STYLE)
            self.cfg = cfg
            font_normal = wx.Font(DIP(10), wx.FONTFAMILY_DEFAULT, wx.FONTSTYLE_NORMAL, wx.FONTWEIGHT_NORMAL, False, "Microsoft YaHei")
            font_bold = wx.Font(DIP(10), wx.FONTFAMILY_DEFAULT, wx.FONTSTYLE_NORMAL, wx.FONTWEIGHT_BOLD, False, "Microsoft YaHei")
            self.SetFont(font_normal)

            panel = wx.Panel(self)
            vbox = wx.BoxSizer(wx.VERTICAL)

            box_output = wx.StaticBox(panel, label=_t("box_output"))
            box_output.SetFont(font_bold)
            s_output = wx.StaticBoxSizer(box_output, wx.VERTICAL)

            # StaticBoxSizer 内的控件必须以 StaticBox 为父级，否则 wx 报归属告警（可能引发绘制遮挡）
            grid = wx.FlexGridSizer(rows=1, cols=2, vgap=DIP(8), hgap=DIP(8))
            grid.AddGrowableCol(1, 1)

            sc_val = "" if cfg.user_scale is None else str(cfg.user_scale)
            self.txt_scale = wx.TextCtrl(box_output, value=sc_val, size=DIP((150, -1)))
            grid.Add(wx.StaticText(box_output, label=_t("lbl_scale")), 0, wx.ALIGN_CENTER_VERTICAL)
            grid.Add(self.txt_scale, 0, wx.ALIGN_LEFT)

            ver_row = wx.BoxSizer(wx.HORIZONTAL)
            ver_row.Add(wx.StaticText(box_output, label=_t("lbl_dxf_version")), 0, wx.ALIGN_CENTER_VERTICAL | wx.RIGHT, DIP(8))
            self.choice_ver = wx.Choice(box_output, choices=[_t("ver_ac1032"), _t("ver_ac1015"), _t("ver_ac1009")])
            cur_ver = str(getattr(cfg, "dxf_version", "AC1032")).upper()
            self.choice_ver.SetSelection({"AC1032": 0, "AC1015": 1, "AC1009": 2}.get(cur_ver, 0))
            ver_row.Add(self.choice_ver, 0, wx.ALIGN_CENTER_VERTICAL)

            self.chk_lw = wx.CheckBox(box_output, label=_t("lbl_lwpolyline"))
            self.chk_lw.SetValue(bool(getattr(cfg, "use_lwpolyline", True)))

            self.chk_std = wx.CheckBox(box_output, label=_t("lbl_std_layers"))
            self.chk_std.SetValue(bool(getattr(cfg, "standard_layers", True)))

            naming_row = wx.BoxSizer(wx.HORIZONTAL)
            naming_row.Add(wx.StaticText(box_output, label=_t("lbl_naming")), 0, wx.ALIGN_CENTER_VERTICAL | wx.RIGHT, DIP(8))
            self.choice_naming = wx.Choice(box_output, choices=[_t("naming_zh"), _t("naming_en"), _t("naming_bi")])
            cur_naming = getattr(cfg, "layer_naming", "zh")
            self.choice_naming.SetSelection({"zh": 0, "en": 1, "bilingual": 2}.get(cur_naming, 0))
            naming_row.Add(self.choice_naming, 0, wx.ALIGN_CENTER_VERTICAL)

            shx_row = wx.BoxSizer(wx.HORIZONTAL)
            shx_row.Add(wx.StaticText(box_output, label=_t("lbl_shx_mode")), 0, wx.ALIGN_CENTER_VERTICAL | wx.RIGHT, DIP(8))
            self.choice_shx = wx.Choice(box_output, choices=[_t("shx_exact"), _t("shx_balanced"), _t("shx_ocr")])
            cur_shx = str(getattr(cfg, "shx_text_fidelity", "balanced") or "balanced").strip().lower()
            self.choice_shx.SetSelection({"exact": 0, "strokes": 0, "balanced": 1, "ocr": 2}.get(cur_shx, 1))
            shx_row.Add(self.choice_shx, 1, wx.ALIGN_CENTER_VERTICAL)

            s_output.Add(grid, 0, wx.EXPAND | wx.ALL, DIP(8))
            s_output.Add(ver_row, 0, wx.LEFT | wx.RIGHT | wx.BOTTOM, DIP(8))
            s_output.Add(self.chk_lw, 0, wx.LEFT | wx.RIGHT | wx.BOTTOM, DIP(8))
            s_output.Add(self.chk_std, 0, wx.LEFT | wx.RIGHT | wx.BOTTOM, DIP(8))
            s_output.Add(naming_row, 0, wx.LEFT | wx.RIGHT | wx.BOTTOM, DIP(8))
            s_output.Add(shx_row, 0, wx.EXPAND | wx.LEFT | wx.RIGHT | wx.BOTTOM, DIP(8))
            vbox.Add(s_output, 1, wx.EXPAND | wx.LEFT | wx.RIGHT | wx.TOP, 10)

            btn_row = wx.BoxSizer(wx.HORIZONTAL)
            btn_ok = wx.Button(panel, wx.ID_OK, label=_t("btn_ok"), size=DIP((-1, 30)))
            btn_ok.SetFont(font_bold)
            btn_cancel = wx.Button(panel, wx.ID_CANCEL, label=_t("btn_cancel"), size=DIP((-1, 30)))
            btn_row.AddStretchSpacer(1)
            btn_row.Add(btn_ok, 0, wx.RIGHT, DIP(8))
            btn_row.Add(btn_cancel, 0)
            vbox.Add(btn_row, 0, wx.EXPAND | wx.ALL, 12)

            panel.SetSizer(vbox)
            self.CentreOnParent()

        def apply_to_config(self) -> bool:
            sc_s = self.txt_scale.GetValue().strip()
            if sc_s:
                try:
                    self.cfg.user_scale = float(sc_s)
                except ValueError:
                    wx.MessageBox(_t("msg_scale_invalid"), _t("msg_warn_title"), wx.OK | wx.ICON_WARNING, self)
                    return False
            else:
                self.cfg.user_scale = None

            self.cfg.dxf_version = ("AC1032", "AC1015", "AC1009")[self.choice_ver.GetSelection() if self.choice_ver.GetSelection() >= 0 else 0]
            self.cfg.use_lwpolyline = self.chk_lw.GetValue() if self.cfg.dxf_version != "AC1009" else False
            self.cfg.standard_layers = self.chk_std.GetValue()
            self.cfg.layer_naming = ("zh", "en", "bilingual")[self.choice_naming.GetSelection() if self.choice_naming.GetSelection() >= 0 else 0]
            self.cfg.shx_text_fidelity = ("exact", "balanced", "ocr")[self.choice_shx.GetSelection() if self.choice_shx.GetSelection() >= 0 else 1]
            self.cfg.keep_shx_strokes = False
            return True

    class MainFrame(wx.Frame):
        def __init__(self, prefill_paths=None):
            super().__init__(None, title=_t("title"), size=DIP((800, 540)))
            self.SetMinSize(DIP((700, 460)))
            self.cfg = EngineConfig()
            self.file_items = []  # list of dicts: {'path': str, 'out_path': str, 'status': str}
            self._converting = False
            self._stop_event = threading.Event()

            font_normal = wx.Font(DIP(10), wx.FONTFAMILY_DEFAULT, wx.FONTSTYLE_NORMAL, wx.FONTWEIGHT_NORMAL, False, "Microsoft YaHei")
            font_bold = wx.Font(DIP(10), wx.FONTFAMILY_DEFAULT, wx.FONTSTYLE_NORMAL, wx.FONTWEIGHT_BOLD, False, "Microsoft YaHei")
            self.SetFont(font_normal)

            # 1. 顶部菜单栏：文件(F) / 设置(S) / 语言(G) / 帮助(H) -> 关于(A)
            menubar = wx.MenuBar()

            file_menu = wx.Menu()
            m_add_files = file_menu.Append(wx.ID_OPEN, _t("add_files"), _t("add_files_help"))
            m_add_folder = file_menu.Append(wx.ID_ANY, _t("add_folder"), _t("add_folder_help"))
            m_remove_sel = file_menu.Append(wx.ID_DELETE, _t("remove_sel"), _t("remove_sel_help"))
            m_clear_list = file_menu.Append(wx.ID_CLEAR, _t("clear_list"), _t("clear_list_help"))
            file_menu.AppendSeparator()
            m_exit = file_menu.Append(wx.ID_EXIT, _t("exit"), _t("exit_help"))

            settings_menu = wx.Menu()
            m_settings = settings_menu.Append(wx.ID_PREFERENCES, _t("settings"), _t("settings_help"))

            lang_menu = wx.Menu()
            self.m_lang_en = lang_menu.AppendRadioItem(wx.ID_ANY, _t("lang_en"))
            self.m_lang_zh = lang_menu.AppendRadioItem(wx.ID_ANY, _t("lang_zh"))
            if _STATE["lang"] == "zh":
                self.m_lang_zh.Check(True)
            else:
                self.m_lang_en.Check(True)

            help_menu = wx.Menu()
            m_usage = help_menu.Append(wx.ID_HELP, _t("usage"), _t("usage_help"))
            help_menu.AppendSeparator()
            m_about = help_menu.Append(wx.ID_ABOUT, _t("about"), _t("about_help"))

            menubar.Append(file_menu, _t("menu_file"))
            menubar.Append(settings_menu, _t("menu_settings"))
            menubar.Append(lang_menu, _t("menu_lang"))
            menubar.Append(help_menu, _t("menu_help"))
            self.SetMenuBar(menubar)

            # 2. 极简主界面：顶部工具栏 + 中部文件列表 + 底部进度条与日志区
            panel = wx.Panel(self)
            panel.SetBackgroundColour(wx.Colour(246, 248, 250))
            main_sizer = wx.BoxSizer(wx.VERTICAL)

            # 顶部操作栏
            top_bar = wx.BoxSizer(wx.HORIZONTAL)
            # 宽度 -1 交由 wx 按文字内容自适应（中英文都贴合文本，不再固定像素导致放不下/过宽）；
            # 高度统一 DIP(32) 保持视觉一致
            self.btn_add = wx.Button(panel, label=_t("btn_add"), size=DIP((-1, 32)))
            self.btn_add_dir = wx.Button(panel, label=_t("btn_add_dir"), size=DIP((-1, 32)))
            self.btn_remove = wx.Button(panel, label=_t("btn_remove"), size=DIP((-1, 32)))
            self.btn_clear = wx.Button(panel, label=_t("btn_clear"), size=DIP((-1, 32)))
            self.btn_open_dir = wx.Button(panel, label=_t("btn_open_dir"), size=DIP((-1, 32)))
            self.btn_start = wx.Button(panel, label=_t("btn_start"), size=DIP((-1, 32)))
            self.btn_stop = wx.Button(panel, label=_t("btn_stop"), size=DIP((-1, 32)))
            self.btn_start.SetFont(font_bold)

            top_bar.Add(self.btn_add, 0, wx.RIGHT, DIP(6))
            top_bar.Add(self.btn_add_dir, 0, wx.RIGHT, DIP(6))
            top_bar.Add(self.btn_remove, 0, wx.RIGHT, DIP(6))
            top_bar.Add(self.btn_clear, 0, wx.RIGHT, DIP(6))
            top_bar.AddStretchSpacer(1)
            top_bar.Add(self.btn_open_dir, 0, wx.RIGHT, DIP(8))
            top_bar.Add(self.btn_start, 0, wx.RIGHT, DIP(6))
            top_bar.Add(self.btn_stop, 0)
            main_sizer.Add(top_bar, 0, wx.EXPAND | wx.LEFT | wx.RIGHT | wx.TOP, 12)

            # 中部文件列表（支持单选/多选/拖拽文件，不区分单个或批量）
            self.list_ctrl = wx.ListCtrl(panel, style=wx.LC_REPORT | wx.BORDER_SUNKEN)
            self.list_ctrl.InsertColumn(0, _t("col0"), width=DIP(52))
            self.list_ctrl.InsertColumn(1, _t("col1"), width=DIP(200))
            self.list_ctrl.InsertColumn(2, _t("col2"), width=DIP(225))
            self.list_ctrl.InsertColumn(3, _t("col3"), width=DIP(225))
            self.list_ctrl.SetDropTarget(FileDropTarget(self))
            main_sizer.Add(self.list_ctrl, 1, wx.EXPAND | wx.LEFT | wx.RIGHT | wx.TOP, 10)

            # 进度条与日志区
            prog_row = wx.BoxSizer(wx.HORIZONTAL)
            self.gauge = wx.Gauge(panel, range=100, style=wx.GA_HORIZONTAL | wx.GA_SMOOTH)
            prog_row.Add(self.gauge, 1, wx.EXPAND)
            main_sizer.Add(prog_row, 0, wx.EXPAND | wx.LEFT | wx.RIGHT | wx.TOP, 8)

            self.txt_log = wx.TextCtrl(panel, size=DIP((-1, 105)), style=wx.TE_MULTILINE | wx.TE_READONLY | wx.HSCROLL)
            main_sizer.Add(self.txt_log, 0, wx.EXPAND | wx.ALL, 12)

            panel.SetSizer(main_sizer)

            # 底部状态栏：单字段，仅显示版权信息（整行独占，不再截断）
            self.statusbar = self.CreateStatusBar(1)
            self.statusbar.SetStatusWidths([-1])
            self._refresh_statusbar()

            # 绑定事件
            self.Bind(wx.EVT_MENU, self.on_add_files, m_add_files)
            self.Bind(wx.EVT_MENU, self.on_add_folder, m_add_folder)
            self.Bind(wx.EVT_MENU, self.on_remove_selected, m_remove_sel)
            self.Bind(wx.EVT_MENU, self.on_clear_list, m_clear_list)
            self.Bind(wx.EVT_MENU, lambda e: self.Close(), m_exit)

            self.Bind(wx.EVT_MENU, self.on_open_settings, m_settings)

            self.Bind(wx.EVT_MENU, self.on_switch_language, self.m_lang_en)
            self.Bind(wx.EVT_MENU, self.on_switch_language, self.m_lang_zh)

            self.Bind(wx.EVT_MENU, lambda e: wx.MessageBox(usage_text(), _t("usage_title"), wx.OK | wx.ICON_INFORMATION, self), m_usage)
            self.Bind(wx.EVT_MENU, lambda e: show_about_dialog(self), m_about)

            self.btn_add.Bind(wx.EVT_BUTTON, self.on_add_files)
            self.btn_add_dir.Bind(wx.EVT_BUTTON, self.on_add_folder)
            self.btn_remove.Bind(wx.EVT_BUTTON, self.on_remove_selected)
            self.btn_clear.Bind(wx.EVT_BUTTON, self.on_clear_list)
            self.btn_open_dir.Bind(wx.EVT_BUTTON, self.on_open_selected_dir)
            self.btn_start.Bind(wx.EVT_BUTTON, self.on_start_convert)
            self.btn_stop.Bind(wx.EVT_BUTTON, self.on_stop_convert)
            self.btn_stop.Enable(False)  # 初始不可用，仅转换进行中启用
            self.btn_stop.SetToolTip(_t("btn_stop_help"))

            # CLI 预填的图纸文件（pdf2cad --gui a.pdf b/）
            if prefill_paths:
                self.add_files_to_list(prefill_paths)
            self.list_ctrl.Bind(wx.EVT_LIST_ITEM_ACTIVATED, self.on_open_selected_dir)

            self.Centre()

        # ---------------- 语言切换（立即重建界面，选择持久化） ----------------
        def on_switch_language(self, event):
            # 菜单事件的 GetEventObject() 不是 wx.MenuItem，必须按菜单项 ID 判别
            new_lang = "zh" if event.GetId() == self.m_lang_zh.GetId() else "en"
            if new_lang == _STATE["lang"]:
                return
            if self._converting:
                # 转换进行中禁止重建窗口，避免工作线程 CallAfter 悬挂到已销毁窗口
                wx.MessageBox(_t("msg_lang_busy"), _t("msg_warn_title"), wx.OK | wx.ICON_WARNING, self)
                if _STATE["lang"] == "zh":
                    self.m_lang_zh.Check(True)
                else:
                    self.m_lang_en.Check(True)
                return
            set_language(new_lang)  # 写入 ~/.pdf2cad/gui.json，下次启动自动恢复
            wx.CallAfter(self._reopen_with_new_language)

        def _reopen_with_new_language(self):
            carried = [it['path'] for it in self.file_items]
            new_frame = MainFrame(prefill_paths=carried)
            new_frame.Show()
            self.Destroy()

        # ---------------- 状态栏 ----------------
        def _refresh_statusbar(self, *_ignored):
            # 状态栏固定只显示版权信息；操作提示与进度由文件列表、进度条与日志区承担
            self.statusbar.SetStatusText(__copyright__, 0)

        def on_open_settings(self, event):
            with SettingsDialog(self, self.cfg) as dlg:
                if dlg.ShowModal() == wx.ID_OK:
                    if dlg.apply_to_config():
                        self._refresh_statusbar(_t("updated_settings"))

        # ---------------- 文件列表操作 ----------------
        def add_files_to_list(self, paths):
            existing = {it['path'] for it in self.file_items}
            added_cnt = 0
            for p in paths:
                ap = os.path.abspath(p)
                if os.path.isfile(ap) and ap not in existing:
                    existing.add(ap)
                    self.file_items.append({'path': ap, 'out_path': '', 'status': _t("pending")})
                    added_cnt += 1
            self._rebuild_list_ui()
            self._refresh_statusbar(_t("list_total").format(len(self.file_items), added_cnt))

        def _rebuild_list_ui(self):
            self.list_ctrl.DeleteAllItems()
            for idx, it in enumerate(self.file_items, start=1):
                row = self.list_ctrl.InsertItem(idx - 1, str(idx))
                self.list_ctrl.SetItem(row, 1, os.path.basename(it['path']))
                self.list_ctrl.SetItem(row, 2, os.path.dirname(it['path']))
                self.list_ctrl.SetItem(row, 3, it['status'])

        def on_add_files(self, event):
            with wx.FileDialog(self, _t("dlg_add_files"), wildcard=_t("wildcard"), style=wx.FD_OPEN | wx.FD_FILE_MUST_EXIST | wx.FD_MULTIPLE) as dlg:
                if dlg.ShowModal() == wx.ID_OK:
                    self.add_files_to_list(dlg.GetPaths())

        def on_add_folder(self, event):
            with wx.DirDialog(self, _t("dlg_add_folder"), style=wx.DD_DEFAULT_STYLE) as dlg:
                if dlg.ShowModal() == wx.ID_OK:
                    files = _collect_input_files_from_folder(dlg.GetPath())
                    if not files:
                        wx.MessageBox(_t("msg_no_files"), _t("msg_warn_title"), wx.OK | wx.ICON_WARNING, self)
                        return
                    self.add_files_to_list(files)

        def on_remove_selected(self, event):
            sel_indices = []
            idx = self.list_ctrl.GetFirstSelected()
            while idx != -1:
                sel_indices.append(idx)
                idx = self.list_ctrl.GetNextSelected(idx)
            if not sel_indices:
                return
            for i in sorted(sel_indices, reverse=True):
                if 0 <= i < len(self.file_items):
                    self.file_items.pop(i)
            self._rebuild_list_ui()
            self._refresh_statusbar(_t("removed").format(len(sel_indices), len(self.file_items)))

        def on_clear_list(self, event):
            self.file_items.clear()
            self.list_ctrl.DeleteAllItems()
            self.gauge.SetValue(0)
            self._refresh_statusbar(_t("cleared"))

        def on_open_selected_dir(self, event):
            idx = self.list_ctrl.GetFirstSelected()
            if idx != -1 and 0 <= idx < len(self.file_items):
                target = self.file_items[idx].get('out_path') or self.file_items[idx]['path']
                _open_folder_in_explorer(target)
            elif self.file_items:
                target = self.file_items[0].get('out_path') or self.file_items[0]['path']
                _open_folder_in_explorer(target)

        # ---------------- 转换执行 ----------------
        def append_log(self, msg):
            self.txt_log.AppendText(msg + "\n")

        def update_row_status(self, row_idx, status_text, out_path=""):
            if 0 <= row_idx < len(self.file_items):
                self.file_items[row_idx]['status'] = status_text
                if out_path:
                    self.file_items[row_idx]['out_path'] = out_path
                if row_idx < self.list_ctrl.GetItemCount():
                    self.list_ctrl.SetItem(row_idx, 3, status_text)

        def _re_enable_buttons(self):
            self._converting = False
            self.btn_start.Enable(True)
            self.btn_stop.Enable(False)
            self.btn_add.Enable(True)
            self.btn_add_dir.Enable(True)
            self.btn_remove.Enable(True)
            self.btn_clear.Enable(True)

        def on_stop_convert(self, event):
            """请求停止批次：当前文件跑完后，剩余文件保持待转换。"""
            self._stop_event.set()
            self.btn_stop.Enable(False)

        def on_start_convert(self, event):
            if not self.file_items:
                wx.MessageBox(_t("msg_need_files"), _t("msg_warn_title"), wx.OK | wx.ICON_WARNING, self)
                return

            self._converting = True
            self._stop_event.clear()
            self.btn_start.Enable(False)
            self.btn_stop.Enable(True)
            self.btn_add.Enable(False)
            self.btn_add_dir.Enable(False)
            self.btn_remove.Enable(False)
            self.btn_clear.Enable(False)
            self.gauge.SetValue(0)

            # 同一批次所有文件共享统一的时间戳后缀 (_YYYYMMDD_HHMMSS.dxf)
            batch_ts = datetime.now().strftime("%Y%m%d_%H%M%S")
            tasks = [(idx, it['path']) for idx, it in enumerate(self.file_items)]
            cfg_snapshot = EngineConfig(
                user_scale=self.cfg.user_scale,
                dxf_version=self.cfg.dxf_version,
                use_lwpolyline=self.cfg.use_lwpolyline,
                standard_layers=self.cfg.standard_layers,
                layer_naming=self.cfg.layer_naming,
                shx_text_fidelity=self.cfg.shx_text_fidelity,
                keep_shx_strokes=self.cfg.keep_shx_strokes,
            )

            def worker():
                ok_cnt = 0
                skipped_cnt = 0
                total_n = len(tasks)
                wx.CallAfter(self.append_log, _t("log_batch").format(batch_ts, total_n))
                try:
                    for seq_i, (row_idx, src_path) in enumerate(tasks, start=1):
                        if self._stop_event.is_set():
                            skipped_cnt = total_n - seq_i + 1
                            for remain_idx, _ in tasks[seq_i - 1:]:
                                wx.CallAfter(self.update_row_status, remain_idx, _t("stopped_row"))
                            wx.CallAfter(self.append_log, _t("log_stopped").format(ok_cnt, total_n, skipped_cnt))
                            wx.CallAfter(self._refresh_statusbar, _t("log_stopped").format(ok_cnt, total_n, skipped_cnt))
                            wx.CallAfter(
                                wx.MessageBox,
                                _t("dlg_stopped").format(ok_cnt, total_n, skipped_cnt),
                                _t("dlg_stopped_title"),
                                wx.OK | wx.ICON_WARNING,
                                self,
                            )
                            return
                        out_dxf = generate_timestamped_dxf_path(src_path, batch_ts=batch_ts)
                        out_name = os.path.basename(out_dxf)
                        wx.CallAfter(self.update_row_status, row_idx, _t("converting"))
                        wx.CallAfter(self._refresh_statusbar, _t("status_converting").format(seq_i, total_n, os.path.basename(src_path)))
                        try:
                            st = convert_any_to_dxf(src_path, out_dxf, config=cfg_snapshot)
                            ok_cnt += 1
                            wx.CallAfter(self.update_row_status, row_idx, _t("done_row").format(out_name), out_dxf)
                            wx.CallAfter(
                                self.append_log,
                                _t("log_ok").format(
                                    seq_i, total_n, out_dxf,
                                    st.get('native_dimensions_assembled', 0),
                                    st.get('annotation_blocks_assembled', 0),
                                    st.get('circles', 0), st.get('arcs', 0),
                                )
                            )
                        except Exception as file_ex:
                            wx.CallAfter(self.update_row_status, row_idx, _t("failed_row").format(file_ex))
                            wx.CallAfter(self.append_log, _t("log_fail").format(seq_i, total_n, src_path, file_ex))
                        pct = int(round(seq_i * 100.0 / total_n))
                        wx.CallAfter(self.gauge.SetValue, pct)

                    wx.CallAfter(self._refresh_statusbar, _t("done_summary").format(ok_cnt, total_n, batch_ts))
                    wx.CallAfter(
                        wx.MessageBox,
                        _t("dlg_done").format(ok_cnt, total_n, batch_ts),
                        _t("dlg_done_title"),
                        wx.OK | wx.ICON_INFORMATION,
                        self,
                    )
                finally:
                    wx.CallAfter(self._re_enable_buttons)

            threading.Thread(target=worker, daemon=True).start()

    frame = MainFrame(prefill_paths=prefill_paths)
    frame.Show()
    app.MainLoop()
