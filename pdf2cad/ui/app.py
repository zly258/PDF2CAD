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
"""纯原生风格 PySide6 桌面 GUI（零 QSS，中文 / 英文双语，支持自动检查更新）。

语言规则：
- 默认中文（简体）；通过菜单「语言 -> English」即时切换并持久化；
- 语言选择写入 `~/.pdf2cad/gui.json`，下次启动自动恢复上次选择。
"""
import os
import sys
import threading
from dataclasses import replace
from datetime import datetime

from ..core.config import get_pdf_page_count, parse_page_selection, resolve_shx_fidelity
from .convert_api import (
    EngineConfig,
    convert_any_to_dxf,
    convert_batch_to_dxf,
    convert_pdf_pages_to_dxfs,
    resolve_default_workers,
)
from .helpers import (
    SUPPORTED_EXTS,
    _collect_input_files_from_folder,
    _open_folder_in_explorer,
    generate_timestamped_dxf_path,
)
from .i18n import (
    AUTHOR_NAME,
    AUTHOR_URL,
    CONFIG_DIR,
    CONFIG_PATH,
    EMAIL,
    LICENSE_NAME,
    LICENSE_URL,
    PROJECT_URL,
    SPONSOR_URL,
    STR,
    _STATE,
    _t,
    apply_saved_language,
    current_language,
    load_gui_config,
    save_gui_config,
    set_language,
    usage_text,
)
from .updater import (
    GITHUB_RELEASES_API_URL,
    GITHUB_RELEASES_PAGE_URL,
    create_update_thread,
)
from ..version import __copyright__, __version__

__all__ = [
    "AUTHOR_NAME",
    "AUTHOR_URL",
    "CONFIG_DIR",
    "CONFIG_PATH",
    "EMAIL",
    "GITHUB_RELEASES_API_URL",
    "GITHUB_RELEASES_PAGE_URL",
    "LICENSE_NAME",
    "LICENSE_URL",
    "PROJECT_URL",
    "SPONSOR_URL",
    "STR",
    "SUPPORTED_EXTS",
    "_STATE",
    "_t",
    "apply_saved_language",
    "current_language",
    "load_gui_config",
    "save_gui_config",
    "set_language",
    "usage_text",
    "create_main_window",
    "launch",
]


def _extract_dropped_paths(mime_data) -> list:
    """从 Qt 拖拽 MimeData 中提取有效的 PDF 文件路径（含递归扫描文件夹）。"""
    if not mime_data or not mime_data.hasUrls():
        return []
    added = []
    for url in mime_data.urls():
        if not url.isLocalFile():
            continue
        p = url.toLocalFile()
        if os.path.isdir(p):
            added.extend(_collect_input_files_from_folder(p))
        elif os.path.isfile(p) and os.path.splitext(p)[1].lower() in SUPPORTED_EXTS:
            added.append(os.path.abspath(p))
    return added


def _has_droppable_urls(mime_data) -> bool:
    """判断拖拽内容是否包含本地文件或文件夹。"""
    if not mime_data or not mime_data.hasUrls():
        return False
    for url in mime_data.urls():
        if not url.isLocalFile():
            continue
        p = url.toLocalFile()
        if os.path.isdir(p) or (os.path.isfile(p) and os.path.splitext(p)[1].lower() in SUPPORTED_EXTS):
            return True
    return False


def _infer_row_state(status_text: str, out_path: str = ""):
    """从状态文案与输出路径推断逻辑状态 (state, detail)，以便语言切换时无损重绘。"""
    if out_path:
        return "done", os.path.basename(out_path)
    txt = (status_text or "").strip()
    if not txt:
        return "pending", ""

    zh_str = STR["zh"]
    en_str = STR["en"]
    if txt in (zh_str["pending"], en_str["pending"]):
        return "pending", ""
    if txt in (zh_str["converting"], en_str["converting"], "转换中", "转换中..."):
        return "converting", ""
    if txt in (zh_str["stopped_row"], en_str["stopped_row"]):
        return "stopped", ""
    if txt in (zh_str["done"], en_str["done"]):
        return "done", ""
    if txt in (zh_str["failed"], en_str["failed"]):
        return "failed", ""

    for prefix in ("已完成 -> ", "Done -> "):
        if txt.startswith(prefix):
            return "done", txt[len(prefix):]
    for prefix in ("失败: ", "失败：", "Failed: "):
        if txt.startswith(prefix):
            return "failed", txt[len(prefix):]
    return "custom", txt


def _format_row_status(item: dict) -> str:
    """按当前界面语言格式化文件列表状态列文案。"""
    state = item.get("state")
    detail = item.get("detail", "")
    if state == "pending":
        return _t("pending")
    if state in ("converting", "running"):
        return _t("converting")
    if state == "stopped":
        return _t("stopped_row")
    if state == "done":
        target = os.path.basename(item["out_path"]) if item.get("out_path") else detail
        return _t("done_row").format(target) if target else _t("done")
    if state == "failed":
        return _t("failed_row").format(detail) if detail else _t("failed")
    return item.get("status", "")


def create_main_window(prefill_paths=None, auto_check_update: bool = True):
    """构造 PySide6 主窗口实例（需在已有 QApplication 时调用，便于无头布局自检）。"""
    from PySide6.QtCore import Qt, QThread, QTimer, QUrl, Signal
    from PySide6.QtGui import QAction, QActionGroup, QDesktopServices, QFont, QKeySequence
    from PySide6.QtWidgets import (
        QAbstractItemView,
        QDialog,
        QFileDialog,
        QHBoxLayout,
        QHeaderView,
        QLabel,
        QMainWindow,
        QMessageBox,
        QPlainTextEdit,
        QProgressBar,
        QPushButton,
        QSplitter,
        QTableWidget,
        QTableWidgetItem,
        QVBoxLayout,
        QWidget,
    )

    from .dialogs import SettingsDialog, show_about_dialog

    class ConversionWorker(QThread):
        """后台批量转换工作线程：复用 converter.convert_batch_to_dxf 进程池并行加速，仅通过 Signal 与主线程 UI 通信。"""

        log_message = Signal(str)
        row_status = Signal(int, str, str)
        status_message = Signal(str)
        progress_changed = Signal(int)
        batch_finished = Signal(int, int, str)
        batch_stopped = Signal(int, int, int)

        def __init__(self, tasks, cfg_snapshot: EngineConfig, batch_ts: str, workers: int = 0, parent=None):
            super().__init__(parent)
            self._tasks = list(tasks)
            self._cfg = cfg_snapshot
            self._batch_ts = batch_ts
            self._workers = int(workers) if workers is not None else 0
            self._stop_event = threading.Event()

        def effective_workers(self) -> int:
            if self._workers > 0:
                return self._workers
            return resolve_default_workers(resolve_shx_fidelity(self._cfg))

        def request_stop(self):
            self._stop_event.set()

        def _prepare_file_page_tasks(self, task):
            row_idx, src_path, pages_spec, page_count = task
            if page_count <= 0:
                page_count = get_pdf_page_count(src_path) or 1
            selected = parse_page_selection(pages_spec, page_count)
            page_tasks = []
            for p_idx in selected:
                page_no = p_idx + 1
                suffix = page_no if page_count > 1 else None
                out_dxf = generate_timestamped_dxf_path(
                    src_path, batch_ts=self._batch_ts, page_no=suffix
                )
                page_tasks.append((src_path, out_dxf, str(page_no)))
            return page_tasks

        def _emit_row_success(self, seq_i, total_n, row_idx, batch_results):
            outputs = []
            for item in batch_results:
                out_dxf = item["output"]
                st = item["stats"]
                outputs.append(out_dxf)
                self.log_message.emit(
                    _t("log_ok").format(
                        seq_i,
                        total_n,
                        out_dxf,
                        st.get("native_dimensions_assembled", 0),
                        st.get("annotation_blocks_assembled", 0),
                        st.get("circles", 0),
                        st.get("arcs", 0),
                    )
                )
                # 预检/质量报告/警告进日志：用户能看到比例来源、丢弃计数与风险提示
                try:
                    from ..core.preflight import format_quality_report

                    report = format_quality_report(st)
                    if report:
                        for line in report.splitlines():
                            self.log_message.emit(f"    {line}")
                except Exception:
                    pass
            if not outputs:
                raise ValueError(_t("msg_invalid_pages"))
            first_name = os.path.basename(outputs[0])
            status_text = _t("done_row").format(first_name)
            if len(outputs) > 1:
                more = f" 等 {len(outputs)} 个文件" if current_language() == "zh" else f" (+{len(outputs) - 1} more)"
                status_text = _t("done_row").format(first_name + more)
            self.row_status.emit(row_idx, status_text, outputs[0])

        def run(self):
            ok_cnt = 0
            done_cnt = 0
            total_n = len(self._tasks)
            eff_workers = self.effective_workers()
            self.log_message.emit(_t("log_batch").format(self._batch_ts, total_n))

            # 多文件且开启并发时按 wave 批次提交给 convert_batch_to_dxf 进程池，兼顾实时进度与中止响应
            wave_size = eff_workers if (eff_workers > 1 and total_n >= 2) else 1
            idx = 0
            while idx < total_n:
                if self._stop_event.is_set():
                    skipped_cnt = total_n - idx
                    for remain in self._tasks[idx:]:
                        self.row_status.emit(remain[0], _t("stopped_row"), "")
                    stop_msg = _t("log_stopped").format(ok_cnt, total_n, skipped_cnt)
                    self.log_message.emit(stop_msg)
                    self.status_message.emit(stop_msg)
                    self.batch_stopped.emit(ok_cnt, total_n, skipped_cnt)
                    return

                wave = self._tasks[idx:idx + wave_size]
                if len(wave) == 1:
                    seq_i = idx + 1
                    task = wave[0]
                    row_idx, src_path, _, _ = task
                    self.row_status.emit(row_idx, _t("converting"), "")
                    self.status_message.emit(
                        _t("status_converting").format(seq_i, total_n, os.path.basename(src_path))
                    )
                    try:
                        page_tasks = self._prepare_file_page_tasks(task)
                        if not page_tasks:
                            raise ValueError(_t("msg_invalid_pages"))
                        batch_res = convert_batch_to_dxf(page_tasks, config=self._cfg, workers=eff_workers)
                        self._emit_row_success(seq_i, total_n, row_idx, batch_res)
                        ok_cnt += 1
                    except Exception as exc:
                        self.row_status.emit(row_idx, _t("failed_row").format(exc), "")
                        self.log_message.emit(_t("log_fail").format(seq_i, total_n, src_path, exc))
                    done_cnt += 1
                    self.progress_changed.emit(int(round(done_cnt * 100.0 / total_n)))
                    idx += 1
                    continue

                # 多文件并发 wave：先展开各文件页任务，统一交由 convert_batch_to_dxf 进程池执行
                wave_entries = []
                flat_tasks = []
                for offset, task in enumerate(wave):
                    seq_i = idx + offset + 1
                    row_idx, src_path, _, _ = task
                    self.row_status.emit(row_idx, _t("converting"), "")
                    self.status_message.emit(
                        _t("status_converting").format(seq_i, total_n, os.path.basename(src_path))
                    )
                    try:
                        ptasks = self._prepare_file_page_tasks(task)
                        if not ptasks:
                            raise ValueError(_t("msg_invalid_pages"))
                        start_pos = len(flat_tasks)
                        flat_tasks.extend(ptasks)
                        wave_entries.append((seq_i, row_idx, src_path, start_pos, len(flat_tasks), ptasks, None))
                    except Exception as exc:
                        wave_entries.append((seq_i, row_idx, src_path, -1, -1, [], exc))

                wave_batch_ok = False
                batch_res_all = None
                if flat_tasks:
                    try:
                        batch_res_all = convert_batch_to_dxf(flat_tasks, config=self._cfg, workers=eff_workers)
                        wave_batch_ok = True
                    except Exception:
                        wave_batch_ok = False

                for seq_i, row_idx, src_path, s_pos, e_pos, ptasks, prep_exc in wave_entries:
                    if prep_exc is not None:
                        self.row_status.emit(row_idx, _t("failed_row").format(prep_exc), "")
                        self.log_message.emit(_t("log_fail").format(seq_i, total_n, src_path, prep_exc))
                    elif wave_batch_ok and batch_res_all is not None:
                        try:
                            self._emit_row_success(seq_i, total_n, row_idx, batch_res_all[s_pos:e_pos])
                            ok_cnt += 1
                        except Exception as exc:
                            self.row_status.emit(row_idx, _t("failed_row").format(exc), "")
                            self.log_message.emit(_t("log_fail").format(seq_i, total_n, src_path, exc))
                    else:
                        # 某文件在并发批次中失败时，单文件隔离重试以定位失败行而不拖累同批其它文件
                        try:
                            single_res = convert_batch_to_dxf(ptasks, config=self._cfg, workers=1)
                            self._emit_row_success(seq_i, total_n, row_idx, single_res)
                            ok_cnt += 1
                        except Exception as exc:
                            self.row_status.emit(row_idx, _t("failed_row").format(exc), "")
                            self.log_message.emit(_t("log_fail").format(seq_i, total_n, src_path, exc))
                    done_cnt += 1
                    self.progress_changed.emit(int(round(done_cnt * 100.0 / total_n)))

                idx += len(wave)

            self.status_message.emit(_t("done_summary").format(ok_cnt, total_n, self._batch_ts))
            self.batch_finished.emit(ok_cnt, total_n, self._batch_ts)

    class FileTableWidget(QTableWidget):
        """支持文件拖拽的文件列表控件（纯原生外观）。"""

        files_dropped = Signal(list)

        def __init__(self, parent=None):
            super().__init__(0, 6, parent)
            self.setAcceptDrops(True)
            self.viewport().setAcceptDrops(True)
            self.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
            self.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
            self.setEditTriggers(
                QAbstractItemView.EditTrigger.DoubleClicked
                | QAbstractItemView.EditTrigger.EditKeyPressed
                | QAbstractItemView.EditTrigger.SelectedClicked
            )
            self.setAlternatingRowColors(True)
            self.setShowGrid(True)
            self.verticalHeader().setVisible(False)
            self.setWordWrap(False)

            header = self.horizontalHeader()
            header.setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
            header.setSectionResizeMode(1, QHeaderView.ResizeMode.Interactive)
            header.setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)
            header.setSectionResizeMode(3, QHeaderView.ResizeMode.Interactive)
            header.setSectionResizeMode(4, QHeaderView.ResizeMode.Interactive)
            header.setSectionResizeMode(5, QHeaderView.ResizeMode.Stretch)
            header.setStretchLastSection(True)
            self.setColumnWidth(1, 200)
            self.setColumnWidth(3, 110)
            self.setColumnWidth(4, 200)

        def dragEnterEvent(self, event):
            if _has_droppable_urls(event.mimeData()):
                event.acceptProposedAction()
            else:
                event.ignore()

        def dragMoveEvent(self, event):
            if _has_droppable_urls(event.mimeData()):
                event.acceptProposedAction()
            else:
                event.ignore()

        def dropEvent(self, event):
            added = _extract_dropped_paths(event.mimeData())
            if added:
                self.files_dropped.emit(added)
                event.acceptProposedAction()
            else:
                event.ignore()

    class MainWindow(QMainWindow):
        """PDF2CAD 原生风格主窗口。"""

        def __init__(self, initial_paths=None, enable_auto_update: bool = True):
            super().__init__()
            self.cfg = EngineConfig()
            self.file_items = []  # [{'path': str, 'out_path': str, 'status': str, 'state': str}]
            self._converting = False
            self._worker = None
            self._update_thread = None
            self._update_dismissed = False

            self.resize(900, 600)
            self.setMinimumSize(720, 480)
            self.setAcceptDrops(True)

            self._build_menus()
            self._build_central_ui()
            self._build_statusbar()
            self._retranslate_ui()
            self._update_controls_enabled()

            if initial_paths:
                self.add_files_to_list(initial_paths)

            self._notice_controller = None
            if enable_auto_update:
                # 统一启动提示：GitHub Release 更新检查 + 每周赞助提示（同一窗口，异步不阻塞）
                try:
                    from .startup_notice import StartupNoticeController, make_pdf2cad_notice_config

                    self._notice_controller = StartupNoticeController(
                        make_pdf2cad_notice_config(), self)
                    self._notice_controller.schedule_startup_check(1200, parent=self)
                except Exception:
                    self._notice_controller = None

        # ---------------- 菜单栏 ----------------
        def _build_menus(self):
            menubar = self.menuBar()

            self.menu_file = menubar.addMenu("")
            self.act_add_files = QAction(self)
            self.act_add_files.setShortcut(QKeySequence("Ctrl+O"))
            self.act_add_files.triggered.connect(self.on_add_files)
            self.menu_file.addAction(self.act_add_files)

            self.act_add_folder = QAction(self)
            self.act_add_folder.setShortcut(QKeySequence("Ctrl+D"))
            self.act_add_folder.triggered.connect(self.on_add_folder)
            self.menu_file.addAction(self.act_add_folder)

            self.act_remove_sel = QAction(self)
            self.act_remove_sel.setShortcut(QKeySequence(QKeySequence.StandardKey.Delete))
            self.act_remove_sel.triggered.connect(self.on_remove_selected)
            self.menu_file.addAction(self.act_remove_sel)

            self.act_clear_list = QAction(self)
            self.act_clear_list.triggered.connect(self.on_clear_list)
            self.menu_file.addAction(self.act_clear_list)

            self.act_open_dir = QAction(self)
            self.act_open_dir.triggered.connect(self.on_open_selected_dir)
            self.menu_file.addAction(self.act_open_dir)

            self.menu_file.addSeparator()

            self.act_start = QAction(self)
            self.act_start.setShortcut(QKeySequence("F5"))
            self.act_start.triggered.connect(self.on_start_convert)
            self.menu_file.addAction(self.act_start)

            self.act_stop = QAction(self)
            self.act_stop.triggered.connect(self.on_stop_convert)
            self.menu_file.addAction(self.act_stop)

            self.menu_file.addSeparator()

            self.act_exit = QAction(self)
            self.act_exit.setShortcut(QKeySequence("Ctrl+Q"))
            self.act_exit.triggered.connect(self.close)
            self.menu_file.addAction(self.act_exit)

            # 设置菜单
            self.menu_settings = menubar.addMenu("")
            self.act_settings = QAction(self)
            self.act_settings.setShortcut(QKeySequence("Ctrl+P"))
            self.act_settings.triggered.connect(self.on_open_settings)
            self.menu_settings.addAction(self.act_settings)

            # 语言菜单（互斥单选）
            self.menu_lang = menubar.addMenu("")
            self.lang_group = QActionGroup(self)
            self.lang_group.setExclusive(True)

            self.act_lang_zh = QAction(self)
            self.act_lang_zh.setCheckable(True)
            self.act_lang_zh.setData("zh")
            self.lang_group.addAction(self.act_lang_zh)
            self.menu_lang.addAction(self.act_lang_zh)

            self.act_lang_en = QAction(self)
            self.act_lang_en.setCheckable(True)
            self.act_lang_en.setData("en")
            self.lang_group.addAction(self.act_lang_en)
            self.menu_lang.addAction(self.act_lang_en)

            if current_language() == "zh":
                self.act_lang_zh.setChecked(True)
            else:
                self.act_lang_en.setChecked(True)

            self.act_lang_zh.triggered.connect(lambda: self.on_switch_language("zh"))
            self.act_lang_en.triggered.connect(lambda: self.on_switch_language("en"))

            # 帮助菜单
            self.menu_help = menubar.addMenu("")
            self.act_usage = QAction(self)
            self.act_usage.setShortcut(QKeySequence(QKeySequence.StandardKey.HelpContents))
            self.act_usage.triggered.connect(self.on_show_usage)
            self.menu_help.addAction(self.act_usage)

            self.act_check_update = QAction(self)
            self.act_check_update.triggered.connect(self.on_manual_check_update)
            self.menu_help.addAction(self.act_check_update)

            self.menu_help.addSeparator()

            self.act_about = QAction(self)
            self.act_about.triggered.connect(self.on_show_about)
            self.menu_help.addAction(self.act_about)

        # ---------------- 主体布局 ----------------
        def _build_central_ui(self):
            central = QWidget(self)
            self.setCentralWidget(central)

            main_layout = QVBoxLayout(central)
            main_layout.setContentsMargins(10, 10, 10, 8)
            main_layout.setSpacing(8)

            # 顶部操作按钮栏
            btn_bar = QHBoxLayout()
            btn_bar.setContentsMargins(0, 0, 0, 0)
            btn_bar.setSpacing(6)

            self.btn_add = QPushButton(central)
            self.btn_add_dir = QPushButton(central)
            self.btn_remove = QPushButton(central)
            self.btn_clear = QPushButton(central)
            self.btn_open_dir = QPushButton(central)
            self.btn_start = QPushButton(central)
            self.btn_stop = QPushButton(central)

            start_font = QFont(self.btn_start.font())
            start_font.setBold(True)
            self.btn_start.setFont(start_font)

            self.btn_add.clicked.connect(self.on_add_files)
            self.btn_add_dir.clicked.connect(self.on_add_folder)
            self.btn_remove.clicked.connect(self.on_remove_selected)
            self.btn_clear.clicked.connect(self.on_clear_list)
            self.btn_open_dir.clicked.connect(self.on_open_selected_dir)
            self.btn_start.clicked.connect(self.on_start_convert)
            self.btn_stop.clicked.connect(self.on_stop_convert)

            btn_bar.addWidget(self.btn_add)
            btn_bar.addWidget(self.btn_add_dir)
            btn_bar.addWidget(self.btn_remove)
            btn_bar.addWidget(self.btn_clear)
            btn_bar.addStretch(1)
            btn_bar.addWidget(self.btn_open_dir)
            btn_bar.addWidget(self.btn_start)
            btn_bar.addWidget(self.btn_stop)
            main_layout.addLayout(btn_bar)

            # 中部文件列表 + 底部进度与日志区（QSplitter 可自由调节比例）
            self.splitter = QSplitter(Qt.Orientation.Vertical, central)
            self.splitter.setChildrenCollapsible(False)

            self.table = FileTableWidget(self.splitter)
            self.table.files_dropped.connect(self._on_files_dropped)
            self.table.cellDoubleClicked.connect(self._on_table_double_click)
            self.table.itemChanged.connect(self._on_table_item_changed)
            self.splitter.addWidget(self.table)

            bottom_pane = QWidget(self.splitter)
            bottom_layout = QVBoxLayout(bottom_pane)
            bottom_layout.setContentsMargins(0, 4, 0, 0)
            bottom_layout.setSpacing(6)

            self.progress_bar = QProgressBar(bottom_pane)
            self.progress_bar.setRange(0, 100)
            self.progress_bar.setValue(0)
            self.progress_bar.setTextVisible(True)
            bottom_layout.addWidget(self.progress_bar)

            self.txt_log = QPlainTextEdit(bottom_pane)
            self.txt_log.setReadOnly(True)
            self.txt_log.setLineWrapMode(QPlainTextEdit.LineWrapMode.NoWrap)
            self.txt_log.setMaximumBlockCount(5000)
            self.txt_log.setMinimumHeight(100)
            bottom_layout.addWidget(self.txt_log, 1)

            self.splitter.addWidget(bottom_pane)
            self.splitter.setStretchFactor(0, 3)
            self.splitter.setStretchFactor(1, 1)
            self.splitter.setSizes([380, 140])

            main_layout.addWidget(self.splitter, 1)

        def _build_statusbar(self):
            sb = self.statusBar()
            self.lbl_status_right = QLabel(self)
            sb.addPermanentWidget(self.lbl_status_right)
            sb.showMessage(_t("ready"))

        # ---------------- 双语刷新 ----------------
        def _retranslate_ui(self):
            self.setWindowTitle(_t("title"))

            self.menu_file.setTitle(_t("menu_file"))
            self.act_add_files.setText(_t("add_files"))
            self.act_add_files.setStatusTip(_t("add_files_help"))
            self.act_add_folder.setText(_t("add_folder"))
            self.act_add_folder.setStatusTip(_t("add_folder_help"))
            self.act_remove_sel.setText(_t("remove_sel"))
            self.act_remove_sel.setStatusTip(_t("remove_sel_help"))
            self.act_clear_list.setText(_t("clear_list"))
            self.act_clear_list.setStatusTip(_t("clear_list_help"))
            self.act_open_dir.setText(_t("open_dir"))
            self.act_open_dir.setStatusTip(_t("open_dir_help"))
            self.act_start.setText(_t("start_convert"))
            self.act_start.setStatusTip(_t("start_convert_help"))
            self.act_stop.setText(_t("stop_convert"))
            self.act_stop.setStatusTip(_t("btn_stop_help"))
            self.act_exit.setText(_t("exit"))
            self.act_exit.setStatusTip(_t("exit_help"))

            self.menu_settings.setTitle(_t("menu_settings"))
            self.act_settings.setText(_t("settings"))
            self.act_settings.setStatusTip(_t("settings_help"))

            self.menu_lang.setTitle(_t("menu_lang"))
            self.act_lang_zh.setText(_t("lang_zh"))
            self.act_lang_en.setText(_t("lang_en"))
            if current_language() == "zh":
                self.act_lang_zh.setChecked(True)
            else:
                self.act_lang_en.setChecked(True)

            self.menu_help.setTitle(_t("menu_help"))
            self.act_usage.setText(_t("usage"))
            self.act_usage.setStatusTip(_t("usage_help"))
            self.act_check_update.setText(_t("check_update"))
            self.act_check_update.setStatusTip(_t("check_update_help"))
            self.act_about.setText(_t("about"))
            self.act_about.setStatusTip(_t("about_help"))

            self.btn_add.setText(_t("btn_add"))
            self.btn_add_dir.setText(_t("btn_add_dir"))
            self.btn_remove.setText(_t("btn_remove"))
            self.btn_clear.setText(_t("btn_clear"))
            self.btn_open_dir.setText(_t("btn_open_dir"))
            self.btn_start.setText(_t("btn_start"))
            self.btn_stop.setText(_t("btn_stop"))
            self.btn_stop.setToolTip(_t("btn_stop_help"))

            self.table.setHorizontalHeaderLabels([
                _t("col0"),
                _t("col1"),
                _t("col_pages_count"),
                _t("col_pages"),
                _t("col2"),
                _t("col3"),
            ])
            # 刷新所有已存在行的状态列与页码列文案
            for row_idx, item in enumerate(self.file_items):
                page_cell = self.table.item(row_idx, 3)
                if page_cell is not None and not item.get("pages"):
                    self.table.blockSignals(True)
                    page_cell.setText(_t("pages_all"))
                    self.table.blockSignals(False)
                cell = self.table.item(row_idx, 5)
                if cell is not None and cell.text() != item.get("status"):
                    inferred_state, inferred_detail = _infer_row_state(
                        cell.text(), item.get("out_path", "")
                    )
                    if inferred_state != "custom":
                        item["state"] = inferred_state
                        item["detail"] = inferred_detail
                if item.get("state") != "custom":
                    item["status"] = _format_row_status(item)
                    if cell is not None:
                        cell.setText(item["status"])

            self.lbl_status_right.setText(_t("statusbar_right").format(__version__, __copyright__))
            if not self._converting:
                self.statusBar().showMessage(_t("ready"))

            # 若存在已打开的子对话框（设置/关于），同步刷新其文案
            for dlg in self.findChildren(QDialog):
                if hasattr(dlg, "retranslate_ui"):
                    dlg.retranslate_ui()

        def on_switch_language(self, new_lang: str):
            if new_lang == current_language():
                return
            if self._converting:
                QMessageBox.warning(self, _t("msg_warn_title"), _t("msg_lang_busy"))
                if current_language() == "zh":
                    self.act_lang_zh.setChecked(True)
                else:
                    self.act_lang_en.setChecked(True)
                return
            set_language(new_lang)
            self._retranslate_ui()

        # ---------------- 拖拽支持（整窗） ----------------
        def dragEnterEvent(self, event):
            if not self._converting and _has_droppable_urls(event.mimeData()):
                event.acceptProposedAction()
            else:
                event.ignore()

        def dropEvent(self, event):
            if self._converting:
                event.ignore()
                return
            added = _extract_dropped_paths(event.mimeData())
            if added:
                self.add_files_to_list(added)
                event.acceptProposedAction()
            else:
                event.ignore()

        def _on_files_dropped(self, paths):
            if not self._converting and paths:
                self.add_files_to_list(paths)

        # ---------------- 文件列表操作 ----------------
        def add_files_to_list(self, paths):
            existing = {it["path"] for it in self.file_items}
            added_cnt = 0
            for p in paths:
                ap = os.path.abspath(p)
                if os.path.isfile(ap) and ap not in existing:
                    existing.add(ap)
                    self.file_items.append({
                        "path": ap,
                        "out_path": "",
                        "status": _t("pending"),
                        "state": "pending",
                        "detail": "",
                        "page_count": get_pdf_page_count(ap),
                        "pages": None,
                    })
                    added_cnt += 1
            self._rebuild_table()
            self.statusBar().showMessage(_t("list_total").format(len(self.file_items), added_cnt))

        def _rebuild_table(self):
            self.table.blockSignals(True)
            try:
                self.table.setRowCount(len(self.file_items))
                for row_idx, it in enumerate(self.file_items):
                    pc = int(it.get("page_count") or 0)
                    c0 = QTableWidgetItem(str(row_idx + 1))
                    c0.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                    c1 = QTableWidgetItem(os.path.basename(it["path"]))
                    c_pc = QTableWidgetItem(str(pc) if pc > 0 else "?")
                    c_pc.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                    pages_txt = it.get("pages") or _t("pages_all")
                    c_pages = QTableWidgetItem(pages_txt)
                    c_pages.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                    c2 = QTableWidgetItem(os.path.dirname(it["path"]))
                    c3 = QTableWidgetItem(it["status"])
                    for itm in (c0, c1, c_pc, c_pages, c2, c3):
                        itm.setFlags(itm.flags() & ~Qt.ItemFlag.ItemIsEditable)
                    c_pages.setFlags(
                        Qt.ItemFlag.ItemIsSelectable
                        | Qt.ItemFlag.ItemIsEnabled
                        | Qt.ItemFlag.ItemIsEditable
                    )
                    c_pages.setToolTip(_t("pages_tooltip"))
                    self.table.setItem(row_idx, 0, c0)
                    self.table.setItem(row_idx, 1, c1)
                    self.table.setItem(row_idx, 2, c_pc)
                    self.table.setItem(row_idx, 3, c_pages)
                    self.table.setItem(row_idx, 4, c2)
                    self.table.setItem(row_idx, 5, c3)
            finally:
                self.table.blockSignals(False)

        def _on_table_item_changed(self, cell):
            """处理文件列表「页码」列编辑：支持 全部 / 单页 / 列表 / 范围，并做范围校验。"""
            if cell is None or cell.column() != 3:
                return
            row_idx = cell.row()
            if not (0 <= row_idx < len(self.file_items)):
                return
            item = self.file_items[row_idx]
            raw = (cell.text() or "").strip()
            all_tokens = {_t("pages_all"), "全部", "all", "ALL", "All"}
            if not raw or raw in all_tokens:
                item["pages"] = None
                new_text = _t("pages_all")
            else:
                text = raw.replace("，", ",")
                pc = int(item.get("page_count") or 0)
                try:
                    if pc > 0:
                        parse_page_selection(text, pc)
                    item["pages"] = text
                    new_text = text
                except ValueError as exc:
                    self.table.blockSignals(True)
                    cell.setText(item.get("pages") or _t("pages_all"))
                    self.table.blockSignals(False)
                    QMessageBox.warning(self, _t("msg_warn_title"), str(exc))
                    return
            if cell.text() != new_text:
                self.table.blockSignals(True)
                cell.setText(new_text)
                self.table.blockSignals(False)

        def on_add_files(self):
            if self._converting:
                return
            paths, _ = QFileDialog.getOpenFileNames(
                self,
                _t("dlg_add_files"),
                "",
                _t("file_filter"),
            )
            if paths:
                self.add_files_to_list(paths)

        def on_add_folder(self):
            if self._converting:
                return
            folder = QFileDialog.getExistingDirectory(self, _t("dlg_add_folder"))
            if not folder:
                return
            files = _collect_input_files_from_folder(folder)
            if not files:
                QMessageBox.warning(self, _t("msg_warn_title"), _t("msg_no_files"))
                return
            self.add_files_to_list(files)

        def on_remove_selected(self):
            if self._converting:
                return
            selected_rows = sorted(
                {idx.row() for idx in self.table.selectionModel().selectedRows()},
                reverse=True,
            )
            if not selected_rows:
                return
            for r in selected_rows:
                if 0 <= r < len(self.file_items):
                    self.file_items.pop(r)
            self._rebuild_table()
            self.statusBar().showMessage(_t("removed").format(len(selected_rows), len(self.file_items)))

        def on_clear_list(self):
            if self._converting:
                return
            self.file_items.clear()
            self.table.setRowCount(0)
            self.progress_bar.setValue(0)
            self.statusBar().showMessage(_t("cleared"))

        def _on_table_double_click(self, row_idx, col_idx):
            if col_idx == 3:
                return
            if 0 <= row_idx < len(self.file_items):
                item = self.file_items[row_idx]
                target = item.get("out_path") or item["path"]
                _open_folder_in_explorer(target)

        def on_open_selected_dir(self):
            rows = self.table.selectionModel().selectedRows()
            if rows:
                row_idx = rows[0].row()
                if 0 <= row_idx < len(self.file_items):
                    target = self.file_items[row_idx].get("out_path") or self.file_items[row_idx]["path"]
                    _open_folder_in_explorer(target)
                    return
            if self.file_items:
                target = self.file_items[0].get("out_path") or self.file_items[0]["path"]
                _open_folder_in_explorer(target)

        # ---------------- 对话框 ----------------
        def on_open_settings(self):
            dlg = SettingsDialog(self.cfg, parent=self)
            if dlg.exec() == SettingsDialog.DialogCode.Accepted:
                self.statusBar().showMessage(_t("updated_settings"))

        def on_show_usage(self):
            QMessageBox.information(self, _t("usage_title"), usage_text())

        def on_show_about(self):
            show_about_dialog(parent=self)

        # ---------------- 批量转换执行 ----------------
        def _update_controls_enabled(self):
            busy = self._converting
            self.btn_start.setEnabled(not busy)
            self.btn_stop.setEnabled(busy)
            self.btn_add.setEnabled(not busy)
            self.btn_add_dir.setEnabled(not busy)
            self.btn_remove.setEnabled(not busy)
            self.btn_clear.setEnabled(not busy)

            self.act_start.setEnabled(not busy)
            self.act_stop.setEnabled(busy)
            self.act_add_files.setEnabled(not busy)
            self.act_add_folder.setEnabled(not busy)
            self.act_remove_sel.setEnabled(not busy)
            self.act_clear_list.setEnabled(not busy)

        def append_log(self, msg: str):
            self.txt_log.appendPlainText(msg)

        def update_row_status(
            self,
            row_idx: int,
            status_text: str,
            out_path: str = "",
            state: str = None,
            detail: str = "",
        ):
            if 0 <= row_idx < len(self.file_items):
                item = self.file_items[row_idx]
                if out_path:
                    item["out_path"] = out_path
                if state is None:
                    inferred_state, inferred_detail = _infer_row_state(status_text, out_path)
                    item["state"] = inferred_state
                    item["detail"] = detail or inferred_detail
                else:
                    item["state"] = state
                    item["detail"] = detail or (os.path.basename(out_path) if out_path else "")

                rendered = _format_row_status(item) if item["state"] != "custom" else status_text
                item["status"] = rendered
                cell = self.table.item(row_idx, 5)
                if cell is not None:
                    cell.setText(rendered)

        def on_start_convert(self):
            if self._converting:
                return
            if not self.file_items:
                QMessageBox.warning(self, _t("msg_warn_title"), _t("msg_need_files"))
                return

            self._converting = True
            self._update_controls_enabled()
            self.progress_bar.setValue(0)

            batch_ts = datetime.now().strftime("%Y%m%d_%H%M%S")
            tasks = [
                (idx, it["path"], it.get("pages"), int(it.get("page_count") or 0))
                for idx, it in enumerate(self.file_items)
            ]
            cfg_snapshot = EngineConfig(
                user_scale=self.cfg.user_scale,
                dxf_version=self.cfg.dxf_version,
                use_lwpolyline=self.cfg.use_lwpolyline,
                standard_layers=self.cfg.standard_layers,
                layer_naming=self.cfg.layer_naming,
                shx_text_fidelity=self.cfg.shx_text_fidelity,
                shx_block_exact=bool(getattr(self.cfg, "shx_block_exact", True)),
                contour_polyline_rebuild=bool(getattr(self.cfg, "contour_polyline_rebuild", True)),
                overkill_dedup=bool(getattr(self.cfg, "overkill_dedup", True)),
                cid_font_fallback=bool(getattr(self.cfg, "cid_font_fallback", True)),
                arch_true_scale=bool(getattr(self.cfg, "arch_true_scale", True)),
                keep_shx_strokes=self.cfg.keep_shx_strokes,
                pages=getattr(self.cfg, "pages", None),
            )

            gui_workers = int(load_gui_config().get('workers', 0) or 0)
            worker = ConversionWorker(tasks, cfg_snapshot, batch_ts, workers=gui_workers, parent=self)
            worker.log_message.connect(self.append_log)
            worker.row_status.connect(self.update_row_status)
            worker.status_message.connect(self.statusBar().showMessage)
            worker.progress_changed.connect(self.progress_bar.setValue)
            worker.batch_finished.connect(self._on_batch_finished)
            worker.batch_stopped.connect(self._on_batch_stopped)
            worker.finished.connect(self._on_worker_finished)
            self._worker = worker
            worker.start()

        def on_stop_convert(self):
            if self._worker is not None and self._worker.isRunning():
                self._worker.request_stop()
                self.btn_stop.setEnabled(False)
                self.act_stop.setEnabled(False)

        def _on_batch_finished(self, ok_cnt: int, total_n: int, batch_ts: str):
            QMessageBox.information(
                self,
                _t("dlg_done_title"),
                _t("dlg_done").format(ok_cnt, total_n, batch_ts),
            )

        def _on_batch_stopped(self, ok_cnt: int, total_n: int, skipped_cnt: int):
            QMessageBox.warning(
                self,
                _t("dlg_stopped_title"),
                _t("dlg_stopped").format(ok_cnt, total_n, skipped_cnt),
            )

        def _on_worker_finished(self):
            self._converting = False
            self._update_controls_enabled()
            if self._worker is not None:
                self._worker.deleteLater()
                self._worker = None

        # ---------------- 自动检查更新 ----------------
        def _start_auto_update_check(self):
            if self._update_dismissed:
                return
            self._launch_update_check(manual=False)

        def on_manual_check_update(self):
            self.statusBar().showMessage(_t("update_checking"))
            self._launch_update_check(manual=True)

        def _launch_update_check(self, manual: bool = False):
            if self._update_thread is not None and self._update_thread.isRunning():
                return
            thread = create_update_thread(
                current_version=__version__,
                manual=manual,
                parent=self,
            )
            thread.check_finished.connect(self._on_update_check_finished)
            thread.finished.connect(self._on_update_thread_finished)
            self._update_thread = thread
            thread.start()

        def _on_update_check_finished(self, result, manual: bool):
            if result is None:
                # 网络异常静默，不弹出错误框干扰用户
                if manual:
                    self.statusBar().showMessage(_t("update_network_silent"))
                return

            if result.get("has_update"):
                if not manual and self._update_dismissed:
                    return
                latest = result.get("latest_version") or result.get("tag_name") or ""
                ans = QMessageBox.question(
                    self,
                    _t("update_title"),
                    _t("update_prompt").format(latest, __version__),
                    QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                    QMessageBox.StandardButton.Yes,
                )
                if ans == QMessageBox.StandardButton.Yes:
                    QDesktopServices.openUrl(QUrl(GITHUB_RELEASES_PAGE_URL))
                else:
                    self._update_dismissed = True
            elif manual:
                QMessageBox.information(
                    self,
                    _t("update_latest_title"),
                    _t("update_latest_msg").format(__version__),
                )
                self.statusBar().showMessage(_t("ready"))

        def _on_update_thread_finished(self):
            if self._update_thread is not None:
                self._update_thread.deleteLater()
                self._update_thread = None

        # ---------------- 退出生命周期安全 ----------------
        def closeEvent(self, event):
            if self._worker is not None and self._worker.isRunning():
                self._worker.request_stop()
                self._worker.wait(5000)
            if self._update_thread is not None and self._update_thread.isRunning():
                self._update_thread.wait(2000)
            super().closeEvent(event)

    return MainWindow(initial_paths=prefill_paths, enable_auto_update=auto_check_update)


def launch(prefill_paths=None):
    """启动 PySide6 纯原生桌面界面。

    prefill_paths: 可选，启动时预填进文件列表的图纸绝对路径（供 `pdf2cad --gui 文件...` 使用）。
    """
    try:
        from PySide6.QtWidgets import QApplication
    except ImportError as exc:
        raise RuntimeError(
            "当前环境未安装 PySide6，请先执行 `pip install PySide6` 后再启动 GUI。"
        ) from exc

    apply_saved_language()
    app = QApplication.instance()
    created_app = app is None
    if app is None:
        app = QApplication(sys.argv)
    app.setApplicationName("PDF2CAD")
    app.setApplicationVersion(__version__)
    try:
        from .light_theme import apply_light_color_scheme

        apply_light_color_scheme(app)
    except Exception:
        pass

    win = create_main_window(prefill_paths=prefill_paths, auto_check_update=True)
    win.show()
    if created_app:
        return app.exec()
    return 0
