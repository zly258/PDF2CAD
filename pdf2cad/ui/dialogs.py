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
"""转换参数设置与关于对话框（纯原生 PySide6，零 QSS）。"""
from html import escape

from PySide6.QtCore import Qt, QUrl
from PySide6.QtGui import QPixmap, QDesktopServices, QFont
import os
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
)

from ..core.config import EngineConfig, resolve_shx_fidelity
from ..version import __version__
from . import i18n
from .i18n import (
    AUTHOR_NAME,
    AUTHOR_URL,
    EMAIL,
    LICENSE_URL,
    SPONSOR_URL,
)


def _link_html(url: str, text: str) -> str:
    return f'<a href="{escape(url, quote=True)}">{escape(text)}</a>'


class SettingsDialog(QDialog):
    """转换参数配置对话框（图纸比例、DXF 版本、标准图层与 SHX 保真模式）。"""

    def __init__(self, cfg: EngineConfig, parent=None):
        super().__init__(parent)
        self.cfg = cfg
        self.setMinimumWidth(520)

        root_layout = QVBoxLayout(self)
        root_layout.setContentsMargins(14, 14, 14, 14)
        root_layout.setSpacing(12)

        self.group_output = QGroupBox("", self)
        form = QFormLayout(self.group_output)
        form.setContentsMargins(12, 14, 12, 12)
        form.setSpacing(10)
        form.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.ExpandingFieldsGrow)

        # 比例系数
        self.lbl_scale = QLabel(self.group_output)
        self.edit_scale = QLineEdit(self.group_output)
        if cfg.user_scale is not None:
            self.edit_scale.setText(str(cfg.user_scale))
        self.edit_scale.setMinimumWidth(160)
        form.addRow(self.lbl_scale, self.edit_scale)

        # 多页 PDF 页码选择
        self.lbl_pages = QLabel(self.group_output)
        self.edit_pages = QLineEdit(self.group_output)
        cur_pages = getattr(cfg, "pages", None)
        if cur_pages:
            self.edit_pages.setText(str(cur_pages))
        self.edit_pages.setMinimumWidth(160)
        form.addRow(self.lbl_pages, self.edit_pages)

        # DXF 版本
        self.lbl_dxf_version = QLabel(self.group_output)
        self.combo_ver = QComboBox(self.group_output)
        self.combo_ver.addItem("", "AC1032")
        self.combo_ver.addItem("", "AC1015")
        self.combo_ver.addItem("", "AC1009")
        cur_ver = str(getattr(cfg, "dxf_version", "AC1032")).upper()
        ver_idx = self.combo_ver.findData(cur_ver)
        self.combo_ver.setCurrentIndex(ver_idx if ver_idx >= 0 else 0)
        form.addRow(self.lbl_dxf_version, self.combo_ver)

        # LWPOLYLINE
        self.chk_lw = QCheckBox(self.group_output)
        self.chk_lw.setChecked(bool(getattr(cfg, "use_lwpolyline", True)))
        form.addRow("", self.chk_lw)

        # 标准图层
        self.chk_std = QCheckBox(self.group_output)
        self.chk_std.setChecked(bool(getattr(cfg, "standard_layers", True)))
        form.addRow("", self.chk_std)

        # 图层命名
        self.lbl_naming = QLabel(self.group_output)
        self.combo_naming = QComboBox(self.group_output)
        self.combo_naming.addItem("", "zh")
        self.combo_naming.addItem("", "en")
        self.combo_naming.addItem("", "bilingual")
        cur_naming = str(getattr(cfg, "layer_naming", "zh") or "zh").strip().lower()
        naming_idx = self.combo_naming.findData(cur_naming)
        self.combo_naming.setCurrentIndex(naming_idx if naming_idx >= 0 else 0)
        form.addRow(self.lbl_naming, self.combo_naming)

        # SHX 保真模式（exact / balanced / strokes / ocr）
        self.lbl_shx_mode = QLabel(self.group_output)
        self.combo_shx = QComboBox(self.group_output)
        self.combo_shx.addItem("", "exact")
        self.combo_shx.addItem("", "balanced")
        self.combo_shx.addItem("", "strokes")
        self.combo_shx.addItem("", "ocr")
        cur_shx = resolve_shx_fidelity(cfg)
        shx_idx = self.combo_shx.findData(cur_shx)
        self.combo_shx.setCurrentIndex(shx_idx if shx_idx >= 0 else 1)
        form.addRow(self.lbl_shx_mode, self.combo_shx)

        root_layout.addWidget(self.group_output)

        # 按钮区
        self.button_box = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel,
            self,
        )
        self.button_box.accepted.connect(self._on_accept)
        self.button_box.rejected.connect(self.reject)
        root_layout.addWidget(self.button_box)

        # 联动状态
        self.combo_ver.currentIndexChanged.connect(self._sync_control_states)
        self.chk_std.toggled.connect(self._sync_control_states)
        self.retranslate_ui()
        self._sync_control_states()

    def retranslate_ui(self):
        """按当前界面语言刷新设置对话框的全部文案。"""
        t = i18n._t
        self.setWindowTitle(t("dlg_settings_title"))
        self.group_output.setTitle(t("box_output"))

        self.lbl_scale.setText(t("lbl_scale"))
        self.edit_scale.setPlaceholderText(t("scale_placeholder"))

        self.lbl_pages.setText(t("lbl_pages"))
        self.edit_pages.setPlaceholderText(t("pages_placeholder"))

        self.lbl_dxf_version.setText(t("lbl_dxf_version"))
        self.combo_ver.setItemText(0, t("ver_ac1032"))
        self.combo_ver.setItemText(1, t("ver_ac1015"))
        self.combo_ver.setItemText(2, t("ver_ac1009"))

        self.chk_lw.setText(t("lbl_lwpolyline"))
        self.chk_std.setText(t("lbl_std_layers"))

        self.lbl_naming.setText(t("lbl_naming"))
        self.combo_naming.setItemText(0, t("naming_zh"))
        self.combo_naming.setItemText(1, t("naming_en"))
        self.combo_naming.setItemText(2, t("naming_bi"))

        self.lbl_shx_mode.setText(t("lbl_shx_mode"))
        self.combo_shx.setItemText(0, t("shx_exact"))
        self.combo_shx.setItemText(1, t("shx_balanced"))
        self.combo_shx.setItemText(2, t("shx_strokes"))
        self.combo_shx.setItemText(3, t("shx_ocr"))

        ok_btn = self.button_box.button(QDialogButtonBox.StandardButton.Ok)
        cancel_btn = self.button_box.button(QDialogButtonBox.StandardButton.Cancel)
        if ok_btn is not None:
            ok_btn.setText(t("btn_ok"))
        if cancel_btn is not None:
            cancel_btn.setText(t("btn_cancel"))

    def showEvent(self, event):
        self.retranslate_ui()
        super().showEvent(event)
        try:
            from PySide6.QtCore import QTimer
            from .startup_notice import center_on_screen

            center_on_screen(self, self.parentWidget())
            QTimer.singleShot(0, lambda: center_on_screen(self, self.parentWidget()))
        except Exception:
            pass

    def _sync_control_states(self):
        is_r12 = self.combo_ver.currentData() == "AC1009"
        self.chk_lw.setEnabled(not is_r12)
        if is_r12:
            self.chk_lw.setChecked(False)
        self.combo_naming.setEnabled(self.chk_std.isChecked())

    def apply_to_config(self) -> bool:
        """校验并将界面参数写回内存 EngineConfig。"""
        sc_text = self.edit_scale.text().strip()
        if sc_text:
            try:
                val = float(sc_text)
                if val <= 0:
                    raise ValueError("scale must be positive")
                self.cfg.user_scale = val
            except ValueError:
                QMessageBox.warning(self, i18n._t("msg_warn_title"), i18n._t("msg_scale_invalid"))
                self.edit_scale.setFocus()
                self.edit_scale.selectAll()
                return False
        else:
            self.cfg.user_scale = None

        self.cfg.dxf_version = self.combo_ver.currentData() or "AC1032"
        self.cfg.use_lwpolyline = False if self.cfg.dxf_version == "AC1009" else self.chk_lw.isChecked()
        self.cfg.standard_layers = self.chk_std.isChecked()
        self.cfg.layer_naming = self.combo_naming.currentData() or "zh"
        pages_text = self.edit_pages.text().strip()
        self.cfg.pages = pages_text or None
        self.cfg.shx_text_fidelity = self.combo_shx.currentData() or "balanced"
        self.cfg.keep_shx_strokes = self.cfg.shx_text_fidelity == "strokes"
        return True

    def _on_accept(self):
        if self.apply_to_config():
            self.accept()


class AboutDialog(QDialog):
    """关于对话框：标题、版本、简介、作者、邮箱、开源、赞助（可点击链接）与免责声明。"""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumWidth(480)
        # 关于 / 启动提示界面允许使用 QSS 做柔和配色（其他界面仍保持原生）
        check_icon = os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets", "check_white.png")
        check_img = ("image: url('%s');" % check_icon.replace("\\", "/")) if os.path.isfile(check_icon) else ""
        self.setStyleSheet(
            "QLabel#qrBox { background: #FFFFFF; border: 1px solid #E5E7EB; border-radius: 8px; padding: 4px; }"
            "QCheckBox { color: #4B5563; font-size: 12px; spacing: 6px; }"
            "QCheckBox::indicator { width: 16px; height: 16px; border: 1px solid #CBD5E1;"
            " border-radius: 4px; background: #FFFFFF; }"
            "QCheckBox::indicator:hover { border-color: #93C5FD; }"
            "QCheckBox::indicator:checked { background: #3B82F6; border-color: #3B82F6; " + check_img + " }"
            "QPushButton { background: #FFFFFF; color: #374151; border: 1px solid #D1D5DB;"
            " border-radius: 6px; padding: 6px 16px; font-size: 12px; font-weight: 600; }"
            "QPushButton:hover { background: #F9FAFB; border-color: #9CA3AF; }"
            "QPushButton:pressed { background: #F3F4F6; }"
            "QPushButton:disabled { color: #9CA3AF; background: #F9FAFB; }"
            "QPushButton#checkNow { background: #3B82F6; color: #FFFFFF; border: none;"
            " border-radius: 6px; padding: 6px 14px; font-size: 12px; font-weight: 600; }"
            "QPushButton#checkNow:hover { background: #2563EB; }"
            "QPushButton#checkNow:pressed { background: #1D4ED8; }"
            "QPushButton#checkNow:disabled { background: #93C5FD; color: #FFFFFF; }"
        )

        layout = QVBoxLayout(self)
        layout.setContentsMargins(18, 16, 18, 14)
        layout.setSpacing(10)

        self.lbl_title = QLabel(self)
        title_font = QFont(self.font())
        title_font.setPointSize(max(title_font.pointSize() + 4, 13))
        title_font.setBold(True)
        self.lbl_title.setFont(title_font)
        layout.addWidget(self.lbl_title)

        self.lbl_ver = QLabel(f"v{__version__}", self)
        layout.addWidget(self.lbl_ver)

        self.lbl_intro = QLabel(self)
        self.lbl_intro.setWordWrap(True)
        layout.addWidget(self.lbl_intro)

        form = QFormLayout()
        form.setContentsMargins(0, 6, 0, 6)
        form.setSpacing(8)
        self.lbl_author_key = QLabel(self)
        self.lbl_email_key = QLabel(self)
        self.lbl_open_source_key = QLabel(self)
        self.lbl_sponsor_key = QLabel(self)

        self.lbl_author_val = self._make_link_label(AUTHOR_URL, AUTHOR_NAME)
        self.lbl_email_val = self._make_link_label(f"mailto:{EMAIL}", EMAIL)
        self.lbl_open_source_val = self._make_link_label(LICENSE_URL, "")
        self.lbl_sponsor_val = self._make_link_label(SPONSOR_URL, "")

        form.addRow(self.lbl_author_key, self.lbl_author_val)
        form.addRow(self.lbl_email_key, self.lbl_email_val)
        form.addRow(self.lbl_open_source_key, self.lbl_open_source_val)
        form.addRow(self.lbl_sponsor_key, self.lbl_sponsor_val)
        layout.addLayout(form)

        self.lbl_hint = QLabel(self)
        self.lbl_hint.setWordWrap(True)
        layout.addWidget(self.lbl_hint)

        # 赞助二维码（裁剪后的纯码图片）
        self.lbl_qr = QLabel(self)
        self.lbl_qr.setObjectName("qrBox")
        self.lbl_qr.setAlignment(Qt.AlignmentFlag.AlignCenter)
        qr_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets", "alipay_qr.png")
        if os.path.isfile(qr_path):
            pix = QPixmap(qr_path)
            if not pix.isNull():
                self.lbl_qr.setPixmap(pix.scaled(120, 120, Qt.AspectRatioMode.KeepAspectRatio,
                                                Qt.TransformationMode.SmoothTransformation))
        self.lbl_qr_caption = QLabel(self)
        self.lbl_qr_caption.setAlignment(Qt.AlignmentFlag.AlignCenter)
        qr_col = QVBoxLayout()
        qr_col.setSpacing(4)
        qr_col.addWidget(self.lbl_qr)
        qr_col.addWidget(self.lbl_qr_caption)
        layout.addLayout(qr_col)

        # 启动提示与更新设置（可恢复被关闭的提示 / 手动检查更新）
        self.lbl_pref_head = QLabel(self)
        layout.addWidget(self.lbl_pref_head)
        self.chk_update = QCheckBox(self)
        self.chk_sponsor = QCheckBox(self)
        try:
            from .startup_notice import StartupNoticeController, make_pdf2cad_notice_config

            self._notice_controller = getattr(parent, "_notice_controller", None)
            if self._notice_controller is None:
                self._notice_controller = StartupNoticeController(make_pdf2cad_notice_config(), self)
            st = self._notice_controller.state()
            self.chk_update.setChecked(st.get("update_check_enabled", True) is not False)
            self.chk_sponsor.setChecked(not bool(st.get("sponsor_dont_show")))
            self.chk_update.toggled.connect(self._on_update_toggle)
            self.chk_sponsor.toggled.connect(self._on_sponsor_toggle)
        except Exception:
            self._notice_controller = None
        layout.addWidget(self.chk_update)
        layout.addWidget(self.chk_sponsor)

        pref_row = QHBoxLayout()
        self.btn_check_now = QPushButton(self)
        self.btn_check_now.setObjectName("checkNow")
        self.btn_check_now.clicked.connect(self._on_check_now)
        self.lbl_check_status = QLabel(self)
        self.lbl_check_status.setWordWrap(True)
        pref_row.addWidget(self.btn_check_now)
        pref_row.addWidget(self.lbl_check_status, 1)
        layout.addLayout(pref_row)

        self.lbl_pref_hint = QLabel(self)
        self.lbl_pref_hint.setWordWrap(True)
        layout.addWidget(self.lbl_pref_hint)

        layout.addStretch(1)

        self.lbl_disclaimer = QLabel(self)
        self.lbl_disclaimer.setWordWrap(True)
        small_font = QFont(self.font())
        small_font.setPointSize(max(small_font.pointSize() - 1, 8))
        self.lbl_disclaimer.setFont(small_font)
        layout.addWidget(self.lbl_disclaimer)

        self.btn_box = QDialogButtonBox(QDialogButtonBox.StandardButton.Close, self)
        self.btn_box.rejected.connect(self.accept)
        layout.addWidget(self.btn_box)

        self.retranslate_ui()

    def retranslate_ui(self):
        """按当前界面语言刷新关于对话框的全部文案。"""
        t = i18n._t
        self.setWindowTitle(t("about_title").format(t("title")))
        self.lbl_title.setText(t("title"))
        self.lbl_intro.setText(t("about_intro"))

        self.lbl_author_key.setText(t("about_author"))
        self.lbl_email_key.setText(t("about_email"))
        self.lbl_open_source_key.setText(t("about_open_source"))
        self.lbl_sponsor_key.setText(t("about_sponsor"))

        self.lbl_open_source_val.setText(_link_html(LICENSE_URL, t("about_open_source_text")))
        self.lbl_sponsor_val.setText(_link_html(SPONSOR_URL, t("about_sponsor_text")))

        self.lbl_hint.setText(t("about_sponsor_hint"))
        self.lbl_disclaimer.setText(t("about_disclaimer"))
        zh = i18n.current_language() == "zh"
        self.lbl_qr_caption.setText("支付宝扫码赞助" if zh else "Scan with Alipay to sponsor")
        self.lbl_pref_head.setText("启动提示与更新" if zh else "Startup notices & updates")
        self.chk_update.setText("启动时检查更新（发现新版本时提示）" if zh else "Check for updates on startup")
        self.chk_sponsor.setText("显示赞助提示（每 7 天最多一次）" if zh else "Show sponsor prompt (at most once a week)")
        self.btn_check_now.setText("立即检查更新" if zh else "Check now")
        self.lbl_pref_hint.setText(
            "关闭自动提示后，可随时在此重新开启或手动检查更新。启动窗口的「不再显示」仅关闭赞助提示，更新仍会提示。"
            if zh else
            "Turn prompts back on or check manually here anytime. The startup checkbox only hides sponsor prompts; update notices still appear.")
        self._refresh_check_status()

        close_btn = self.btn_box.button(QDialogButtonBox.StandardButton.Close)
        if close_btn is not None:
            close_btn.setText(t("about_close"))

    def showEvent(self, event):
        self.retranslate_ui()
        super().showEvent(event)
        try:
            from PySide6.QtCore import QTimer
            from .startup_notice import center_on_screen

            center_on_screen(self, self.parentWidget())
            QTimer.singleShot(0, lambda: center_on_screen(self, self.parentWidget()))
        except Exception:
            pass

    def _refresh_check_status(self, custom: str = None) -> None:
        if custom is not None:
            self.lbl_check_status.setText(custom)
            return
        zh = i18n.current_language() == "zh"
        last = 0
        try:
            if self._notice_controller is not None:
                last = float(self._notice_controller.state().get("last_update_check_utc") or 0)
        except Exception:
            last = 0
        if last <= 0:
            self.lbl_check_status.setText("尚未检查" if zh else "Never checked")
        else:
            from datetime import datetime

            text = datetime.fromtimestamp(last).strftime("%Y-%m-%d %H:%M")
            self.lbl_check_status.setText(("上次检查：" if zh else "Last check: ") + text)

    def _on_update_toggle(self, checked: bool) -> None:
        if self._notice_controller is None:
            return
        try:
            st = self._notice_controller.state()
            st["update_check_enabled"] = bool(checked)
            if checked:
                st["last_update_check_utc"] = 0
            from .startup_notice import save_state

            save_state(self._notice_controller.state_path, st)
        except Exception:
            pass

    def _on_sponsor_toggle(self, checked: bool) -> None:
        if self._notice_controller is None:
            return
        try:
            st = self._notice_controller.state()
            st["sponsor_dont_show"] = not bool(checked)
            if checked:
                st["last_sponsor_shown_utc"] = 0
            from .startup_notice import save_state

            save_state(self._notice_controller.state_path, st)
        except Exception:
            pass

    def _on_check_now(self) -> None:
        if self._notice_controller is None:
            return
        zh = i18n.current_language() == "zh"
        self.btn_check_now.setEnabled(False)
        self._refresh_check_status("正在检查更新…" if zh else "Checking for updates…")
        self._notice_controller.check_now(parent=self, on_status=self._on_check_status)

    def _on_check_status(self, msg: str) -> None:
        self.lbl_check_status.setText(msg)
        if "发现新版本" in msg or "New version" in msg:
            self.btn_check_now.setEnabled(True)
        else:
            self.btn_check_now.setEnabled(True)

    def _make_link_label(self, url: str, text: str) -> QLabel:
        lbl = QLabel(_link_html(url, text), self)
        lbl.setTextFormat(Qt.TextFormat.RichText)
        lbl.setTextInteractionFlags(Qt.TextInteractionFlag.TextBrowserInteraction)
        lbl.linkActivated.connect(lambda target: QDesktopServices.openUrl(QUrl(target)))
        return lbl


def show_about_dialog(parent=None) -> int:
    """弹出关于对话框。"""
    dlg = AboutDialog(parent=parent)
    return dlg.exec()
