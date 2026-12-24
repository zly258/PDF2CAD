# -*- coding: utf-8 -*-
"""UI 纯逻辑单元测试（版本号比较、更新检查静默容错、GUI 配置持久化、零 QSS 与 CLI 解耦）。"""
import json
import os
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from pdf2cad.ui import i18n
from pdf2cad.ui import updater


class TestUpdaterLogic(unittest.TestCase):
    def test_parse_and_compare_semver(self):
        self.assertEqual(updater.parse_version("1.1.5"), ((1, 1, 5), None))
        self.assertEqual(updater.parse_version("v1.1.6"), ((1, 1, 6), None))
        self.assertEqual(updater.parse_version("V2.0.0-beta.1"), ((2, 0, 0), "beta.1"))
        self.assertEqual(updater.parse_version("invalid"), ((), None))

        # 正常升级场景
        self.assertTrue(updater.is_newer_version("1.1.6", "1.1.5"))
        self.assertTrue(updater.is_newer_version("v1.2.0", "1.1.9"))
        self.assertTrue(updater.is_newer_version("2.0", "1.9.9"))
        self.assertTrue(updater.is_newer_version("1.1.6", "1.1.6-rc.1"))

        # 同版本、降级或非法版本均不提示更新
        self.assertFalse(updater.is_newer_version("1.1.5", "1.1.5"))
        self.assertFalse(updater.is_newer_version("v1.1.5", "1.1.5"))
        self.assertFalse(updater.is_newer_version("1.1.4", "1.1.5"))
        self.assertFalse(updater.is_newer_version("1.1.6-rc.1", "1.1.6"))
        self.assertFalse(updater.is_newer_version("", "1.1.5"))
        self.assertFalse(updater.is_newer_version("not-a-ver", "1.1.5"))

    def test_check_for_update_success_and_silent_failure(self):
        payload = json.dumps({
            "tag_name": "v1.2.0",
            "html_url": "https://github.com/zly258/PDF2CAD/releases/tag/v1.2.0",
        }).encode("utf-8")

        class _FakeResp:
            status = 200

            def read(self):
                return payload

            def __enter__(self):
                return self

            def __exit__(self, *args):
                return False

        with patch("urllib.request.urlopen", return_value=_FakeResp()):
            res = updater.check_for_update(current_version="1.1.5")
            self.assertIsNotNone(res)
            self.assertTrue(res["has_update"])
            self.assertEqual(res["latest_version"], "1.2.0")
            self.assertEqual(res["url"], updater.GITHUB_RELEASES_PAGE_URL)

            res_same = updater.check_for_update(current_version="1.2.0")
            self.assertIsNotNone(res_same)
            self.assertFalse(res_same["has_update"])

        # 网络异常必须静默返回 None，不得抛异常
        with patch("urllib.request.urlopen", side_effect=OSError("network unreachable")):
            self.assertIsNone(updater.check_for_update(current_version="1.1.5"))


class TestGuiConfigPersistence(unittest.TestCase):
    def setUp(self):
        self._orig_lang = i18n._STATE["lang"]

    def tearDown(self):
        i18n._STATE["lang"] = self._orig_lang

    def test_save_load_and_language_persistence(self):
        with tempfile.TemporaryDirectory() as td:
            cfg_path = os.path.join(td, "nested", "gui.json")

            # 文件不存在时安全返回空 dict，默认语言为 zh
            self.assertEqual(i18n.load_gui_config(config_path=cfg_path), {})
            self.assertEqual(i18n.apply_saved_language(config_path=cfg_path), "zh")
            self.assertEqual(i18n.current_language(), "zh")

            # 切换并持久化为 en
            i18n.set_language("en", config_path=cfg_path)
            self.assertTrue(os.path.isfile(cfg_path))
            saved = i18n.load_gui_config(config_path=cfg_path)
            self.assertEqual(saved.get("language"), "en")
            self.assertEqual(i18n._t("btn_start"), "Start Conversion")

            # 模拟重启恢复
            i18n._STATE["lang"] = "zh"
            self.assertEqual(i18n.apply_saved_language(config_path=cfg_path), "en")

            # 非法语言值被忽略
            i18n.set_language("fr", config_path=cfg_path)
            self.assertEqual(i18n.current_language(), "en")

            # 损坏 JSON 文件时回落默认中文
            with open(cfg_path, "w", encoding="utf-8") as fh:
                fh.write("{corrupted json")
            self.assertEqual(i18n.load_gui_config(config_path=cfg_path), {})
            self.assertEqual(i18n.apply_saved_language(config_path=cfg_path), "zh")

    def test_no_qss_and_cli_does_not_import_pyside6(self):
        ui_dir = os.path.dirname(os.path.abspath(i18n.__file__))
        qss_allowed = {"startup_notice.py", "dialogs.py"}  # 启动提示与关于窗口允许柔和 QSS
        for fn in os.listdir(ui_dir):
            if fn.endswith(".py"):
                content = open(os.path.join(ui_dir, fn), "r", encoding="utf-8").read()
                if fn not in qss_allowed:
                    self.assertNotIn("setStyleSheet", content, f"{fn} 不得包含 setStyleSheet/QSS")

        # CLI 路径不导入 PySide6
        code = (
            "import sys; "
            "import pdf2cad.cli; "
            "assert 'PySide6' not in sys.modules, 'CLI 不得导入 PySide6'"
        )
        subprocess.run([sys.executable, "-c", code], check=True)


class TestGuiI18nOffscreen(unittest.TestCase):
    """PySide6 offscreen 回归测试：覆盖表格状态列、设置分组标题与关于对话框双语联动。"""

    @classmethod
    def setUpClass(cls):
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        from PySide6.QtWidgets import QApplication
        cls._app = QApplication.instance() or QApplication([])

    def setUp(self):
        self._orig_lang = i18n._STATE["lang"]
        self._orig_config_path = i18n.CONFIG_PATH
        self._tmpdir = tempfile.TemporaryDirectory()
        i18n.CONFIG_PATH = os.path.join(self._tmpdir.name, "gui.json")
        i18n._STATE["lang"] = "zh"

    def tearDown(self):
        i18n._STATE["lang"] = self._orig_lang
        i18n.CONFIG_PATH = self._orig_config_path
        self._tmpdir.cleanup()

    def _make_dummy_pdfs(self, count: int):
        paths = []
        for idx in range(count):
            fp = os.path.join(self._tmpdir.name, f"drawing_{idx + 1}.pdf")
            with open(fp, "wb") as fh:
                fh.write(b"%PDF-1.4\n%%EOF\n")
            paths.append(fp)
        return paths

    def test_table_status_column_retranslates_all_states(self):
        from pdf2cad.ui.app import create_main_window

        win = create_main_window(auto_check_update=False)
        try:
            pdfs = self._make_dummy_pdfs(6)
            win.add_files_to_list(pdfs)

            out_dxf = os.path.join(self._tmpdir.name, "drawing_2_20261224_080851.dxf")
            win.update_row_status(0, "已完成")
            win.update_row_status(1, "已完成 -> drawing_2_20261224_080851.dxf", out_dxf)
            # row 2 保持默认「待转换」
            win.update_row_status(3, "正在转换...")
            win.update_row_status(4, "失败: bad pdf")
            win.update_row_status(5, "已停止")

            self.assertEqual(win.table.item(0, 3).text(), "已完成")
            self.assertEqual(win.table.item(1, 3).text(), "已完成 -> drawing_2_20261224_080851.dxf")
            self.assertEqual(win.table.item(2, 3).text(), "待转换")
            self.assertEqual(win.table.item(3, 3).text(), "正在转换...")
            self.assertEqual(win.table.item(4, 3).text(), "失败: bad pdf")
            self.assertEqual(win.table.item(5, 3).text(), "已停止")

            # 切换为 English，所有状态行、表头、按钮、菜单与状态栏应同步更新
            win.on_switch_language("en")
            self.assertEqual(win.table.item(0, 3).text(), "Done")
            self.assertEqual(win.table.item(1, 3).text(), "Done -> drawing_2_20261224_080851.dxf")
            self.assertEqual(win.table.item(2, 3).text(), "Pending")
            self.assertEqual(win.table.item(3, 3).text(), "Converting...")
            self.assertEqual(win.table.item(4, 3).text(), "Failed: bad pdf")
            self.assertEqual(win.table.item(5, 3).text(), "Stopped")
            self.assertEqual(win.table.horizontalHeaderItem(1).text(), "Drawing File")
            self.assertEqual(win.btn_start.text(), "Start Conversion")
            self.assertEqual(win.statusBar().currentMessage(), i18n.STR["en"]["ready"])
            self.assertTrue(win.act_lang_en.isChecked())

            # 切回中文，所有状态行与界面文案恢复
            win.on_switch_language("zh")
            self.assertEqual(win.table.item(0, 3).text(), "已完成")
            self.assertEqual(win.table.item(1, 3).text(), "已完成 -> drawing_2_20261224_080851.dxf")
            self.assertEqual(win.table.item(2, 3).text(), "待转换")
            self.assertEqual(win.table.item(3, 3).text(), "正在转换...")
            self.assertEqual(win.table.item(4, 3).text(), "失败: bad pdf")
            self.assertEqual(win.table.item(5, 3).text(), "已停止")
            self.assertEqual(win.table.horizontalHeaderItem(1).text(), "图纸文件名")
            self.assertEqual(win.btn_start.text(), "开始转换")
            self.assertTrue(win.act_lang_zh.isChecked())
        finally:
            win.close()

    def test_settings_dialog_group_title_and_i18n(self):
        from PySide6.QtWidgets import QDialogButtonBox
        from pdf2cad.ui.app import create_main_window
        from pdf2cad.ui.dialogs import SettingsDialog

        win = create_main_window(auto_check_update=False)
        try:
            # 英文下分组标题不应出现被 Qt 吞掉 '&' 导致的拼接错觉
            win.on_switch_language("en")
            dlg_en = SettingsDialog(win.cfg, parent=win)
            try:
                self.assertEqual(dlg_en.windowTitle(), "Conversion Settings")
                self.assertEqual(dlg_en.group_output.title(), "Drawing Scale and DXF Output")
                self.assertNotIn("&", dlg_en.group_output.title())
                self.assertEqual(dlg_en.lbl_scale.text(), "Scale (empty = auto 1:1):")
                self.assertEqual(
                    dlg_en.button_box.button(QDialogButtonBox.StandardButton.Ok).text(),
                    "Save",
                )

                # 切换中文后，已打开对话框重绘且不丢失下拉选项
                dlg_en.combo_ver.setCurrentIndex(1)
                win.on_switch_language("zh")
                self.assertEqual(dlg_en.windowTitle(), "转换参数设置")
                self.assertEqual(dlg_en.group_output.title(), "图纸比例与 DXF 输出参数")
                self.assertEqual(dlg_en.combo_ver.currentData(), "AC1015")
                self.assertEqual(
                    dlg_en.button_box.button(QDialogButtonBox.StandardButton.Ok).text(),
                    "保存设置",
                )
            finally:
                dlg_en.close()
        finally:
            win.close()

    def test_about_dialog_follows_current_language(self):
        from PySide6.QtWidgets import QDialogButtonBox
        from pdf2cad.ui.app import create_main_window
        from pdf2cad.ui.dialogs import AboutDialog

        win = create_main_window(auto_check_update=False)
        try:
            # 中文主界面下打开关于对话框，全部文案必须为中文
            dlg_zh = AboutDialog(parent=win)
            try:
                self.assertEqual(dlg_zh.windowTitle(), "关于 - 打印PDF图纸转DXF")
                self.assertEqual(dlg_zh.lbl_title.text(), "打印PDF图纸转DXF")
                self.assertIn("完全可编辑的 AutoCAD DXF", dlg_zh.lbl_intro.text())
                self.assertEqual(dlg_zh.lbl_author_key.text(), "作者：")
                self.assertEqual(dlg_zh.lbl_email_key.text(), "邮箱：")
                self.assertEqual(dlg_zh.lbl_open_source_key.text(), "开源：")
                self.assertEqual(dlg_zh.lbl_sponsor_key.text(), "赞助：")
                self.assertIn("GPL-3.0 许可证", dlg_zh.lbl_open_source_val.text())
                self.assertIn("爱发电", dlg_zh.lbl_sponsor_val.text())
                self.assertTrue(dlg_zh.lbl_disclaimer.text().startswith("声明："))
                self.assertEqual(
                    dlg_zh.btn_box.button(QDialogButtonBox.StandardButton.Close).text(),
                    "关闭",
                )
            finally:
                dlg_zh.close()

            # 切换为英文后再次打开，全部文案必须为英文
            win.on_switch_language("en")
            dlg_en = AboutDialog(parent=win)
            try:
                self.assertEqual(dlg_en.windowTitle(), "About - Print PDF Drawings to DXF")
                self.assertEqual(dlg_en.lbl_title.text(), "Print PDF Drawings to DXF")
                self.assertIn("fully editable AutoCAD DXF", dlg_en.lbl_intro.text())
                self.assertEqual(dlg_en.lbl_author_key.text(), "Author:")
                self.assertEqual(dlg_en.lbl_email_key.text(), "Email:")
                self.assertEqual(dlg_en.lbl_open_source_key.text(), "Open Source:")
                self.assertEqual(dlg_en.lbl_sponsor_key.text(), "Sponsor:")
                self.assertIn("GPL-3.0 License", dlg_en.lbl_open_source_val.text())
                self.assertIn("Afdian", dlg_en.lbl_sponsor_val.text())
                self.assertTrue(dlg_en.lbl_disclaimer.text().startswith("Disclaimer:"))
                self.assertEqual(
                    dlg_en.btn_box.button(QDialogButtonBox.StandardButton.Close).text(),
                    "Close",
                )
            finally:
                dlg_en.close()

            # 切回中文后再次打开恢复为中文
            win.on_switch_language("zh")
            dlg_zh_again = AboutDialog(parent=win)
            try:
                self.assertEqual(dlg_zh_again.windowTitle(), "关于 - 打印PDF图纸转DXF")
                self.assertEqual(dlg_zh_again.lbl_author_key.text(), "作者：")
            finally:
                dlg_zh_again.close()
        finally:
            win.close()


if __name__ == "__main__":
    unittest.main()
