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
        for fn in os.listdir(ui_dir):
            if fn.endswith(".py"):
                content = open(os.path.join(ui_dir, fn), "r", encoding="utf-8").read()
                self.assertNotIn("setStyleSheet", content, f"{fn} 不得包含 setStyleSheet/QSS")

        # CLI 路径不导入 PySide6
        code = (
            "import sys; "
            "import pdf2cad.cli; "
            "assert 'PySide6' not in sys.modules, 'CLI 不得导入 PySide6'"
        )
        subprocess.run([sys.executable, "-c", code], check=True)


if __name__ == "__main__":
    unittest.main()
