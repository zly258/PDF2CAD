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
from PySide6.QtGui import QDesktopServices, QFont
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QGroupBox,
    QLabel,
    QLineEdit,
    QMessageBox,
    QVBoxLayout,
)

from ..core.config import EngineConfig, resolve_shx_fidelity
from ..version import __version__
from .i18n import (
    AUTHOR_NAME,
    AUTHOR_URL,
    EMAIL,
    LICENSE_URL,
    SPONSOR_URL,
    _t,
)


class SettingsDialog(QDialog):
    """转换参数配置对话框（图纸比例、DXF 版本、标准图层与 SHX 保真模式）。"""

    def __init__(self, cfg: EngineConfig, parent=None):
        super().__init__(parent)
        self.cfg = cfg
        self.setWindowTitle(_t("dlg_settings_title"))
        self.setMinimumWidth(520)

        root_layout = QVBoxLayout(self)
        root_layout.setContentsMargins(14, 14, 14, 14)
        root_layout.setSpacing(12)

        group = QGroupBox(_t("box_output"), self)
        form = QFormLayout(group)
        form.setContentsMargins(12, 14, 12, 12)
        form.setSpacing(10)
        form.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.ExpandingFieldsGrow)

        # 比例系数
        self.edit_scale = QLineEdit(group)
        self.edit_scale.setPlaceholderText(_t("scale_placeholder"))
        if cfg.user_scale is not None:
            self.edit_scale.setText(str(cfg.user_scale))
        self.edit_scale.setMinimumWidth(160)
        form.addRow(_t("lbl_scale"), self.edit_scale)

        # DXF 版本
        self.combo_ver = QComboBox(group)
        self.combo_ver.addItem(_t("ver_ac1032"), "AC1032")
        self.combo_ver.addItem(_t("ver_ac1015"), "AC1015")
        self.combo_ver.addItem(_t("ver_ac1009"), "AC1009")
        cur_ver = str(getattr(cfg, "dxf_version", "AC1032")).upper()
        ver_idx = self.combo_ver.findData(cur_ver)
        self.combo_ver.setCurrentIndex(ver_idx if ver_idx >= 0 else 0)
        form.addRow(_t("lbl_dxf_version"), self.combo_ver)

        # LWPOLYLINE
        self.chk_lw = QCheckBox(_t("lbl_lwpolyline"), group)
        self.chk_lw.setChecked(bool(getattr(cfg, "use_lwpolyline", True)))
        form.addRow("", self.chk_lw)

        # 标准图层
        self.chk_std = QCheckBox(_t("lbl_std_layers"), group)
        self.chk_std.setChecked(bool(getattr(cfg, "standard_layers", True)))
        form.addRow("", self.chk_std)

        # 图层命名
        self.combo_naming = QComboBox(group)
        self.combo_naming.addItem(_t("naming_zh"), "zh")
        self.combo_naming.addItem(_t("naming_en"), "en")
        self.combo_naming.addItem(_t("naming_bi"), "bilingual")
        cur_naming = str(getattr(cfg, "layer_naming", "zh") or "zh").strip().lower()
        naming_idx = self.combo_naming.findData(cur_naming)
        self.combo_naming.setCurrentIndex(naming_idx if naming_idx >= 0 else 0)
        form.addRow(_t("lbl_naming"), self.combo_naming)

        # SHX 保真模式（exact / balanced / strokes / ocr）
        self.combo_shx = QComboBox(group)
        self.combo_shx.addItem(_t("shx_exact"), "exact")
        self.combo_shx.addItem(_t("shx_balanced"), "balanced")
        self.combo_shx.addItem(_t("shx_strokes"), "strokes")
        self.combo_shx.addItem(_t("shx_ocr"), "ocr")
        cur_shx = resolve_shx_fidelity(cfg)
        shx_idx = self.combo_shx.findData(cur_shx)
        self.combo_shx.setCurrentIndex(shx_idx if shx_idx >= 0 else 1)
        form.addRow(_t("lbl_shx_mode"), self.combo_shx)

        root_layout.addWidget(group)

        # 按钮区
        self.button_box = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel,
            self,
        )
        ok_btn = self.button_box.button(QDialogButtonBox.StandardButton.Ok)
        cancel_btn = self.button_box.button(QDialogButtonBox.StandardButton.Cancel)
        if ok_btn is not None:
            ok_btn.setText(_t("btn_ok"))
        if cancel_btn is not None:
            cancel_btn.setText(_t("btn_cancel"))
        self.button_box.accepted.connect(self._on_accept)
        self.button_box.rejected.connect(self.reject)
        root_layout.addWidget(self.button_box)

        # 联动状态
        self.combo_ver.currentIndexChanged.connect(self._sync_control_states)
        self.chk_std.toggled.connect(self._sync_control_states)
        self._sync_control_states()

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
                QMessageBox.warning(self, _t("msg_warn_title"), _t("msg_scale_invalid"))
                self.edit_scale.setFocus()
                self.edit_scale.selectAll()
                return False
        else:
            self.cfg.user_scale = None

        self.cfg.dxf_version = self.combo_ver.currentData() or "AC1032"
        self.cfg.use_lwpolyline = False if self.cfg.dxf_version == "AC1009" else self.chk_lw.isChecked()
        self.cfg.standard_layers = self.chk_std.isChecked()
        self.cfg.layer_naming = self.combo_naming.currentData() or "zh"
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
        self.setWindowTitle(_t("about_title").format(_t("title")))
        self.setMinimumWidth(480)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(18, 16, 18, 14)
        layout.setSpacing(10)

        lbl_title = QLabel(_t("title"), self)
        title_font = QFont(self.font())
        title_font.setPointSize(max(title_font.pointSize() + 4, 13))
        title_font.setBold(True)
        lbl_title.setFont(title_font)
        layout.addWidget(lbl_title)

        lbl_ver = QLabel(f"v{__version__}", self)
        layout.addWidget(lbl_ver)

        lbl_intro = QLabel(_t("about_intro"), self)
        lbl_intro.setWordWrap(True)
        layout.addWidget(lbl_intro)

        form = QFormLayout()
        form.setContentsMargins(0, 6, 0, 6)
        form.setSpacing(8)
        form.addRow(_t("about_author"), self._make_link_label(AUTHOR_URL, AUTHOR_NAME))
        form.addRow(_t("about_email"), self._make_link_label(f"mailto:{EMAIL}", EMAIL))
        form.addRow(_t("about_open_source"), self._make_link_label(LICENSE_URL, _t("about_open_source_text")))
        form.addRow(_t("about_sponsor"), self._make_link_label(SPONSOR_URL, _t("about_sponsor_text")))
        layout.addLayout(form)

        lbl_hint = QLabel(_t("about_sponsor_hint"), self)
        lbl_hint.setWordWrap(True)
        layout.addWidget(lbl_hint)

        layout.addStretch(1)

        lbl_disclaimer = QLabel(_t("about_disclaimer"), self)
        lbl_disclaimer.setWordWrap(True)
        small_font = QFont(self.font())
        small_font.setPointSize(max(small_font.pointSize() - 1, 8))
        lbl_disclaimer.setFont(small_font)
        layout.addWidget(lbl_disclaimer)

        btn_box = QDialogButtonBox(QDialogButtonBox.StandardButton.Close, self)
        close_btn = btn_box.button(QDialogButtonBox.StandardButton.Close)
        if close_btn is not None:
            close_btn.setText(_t("about_close"))
        btn_box.rejected.connect(self.accept)
        layout.addWidget(btn_box)

    def _make_link_label(self, url: str, text: str) -> QLabel:
        lbl = QLabel(f'<a href="{escape(url, quote=True)}">{escape(text)}</a>', self)
        lbl.setTextFormat(Qt.TextFormat.RichText)
        lbl.setTextInteractionFlags(Qt.TextInteractionFlag.TextBrowserInteraction)
        lbl.linkActivated.connect(lambda target: QDesktopServices.openUrl(QUrl(target)))
        return lbl


def show_about_dialog(parent=None) -> int:
    """弹出关于对话框。"""
    dlg = AboutDialog(parent=parent)
    return dlg.exec()
