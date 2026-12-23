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
"""自动检查更新模块（纯标准库 urllib.request + json，零新增运行依赖）。"""
import json
import re
import urllib.request
from typing import Optional, Tuple

from ..version import __version__

GITHUB_RELEASES_API_URL = "https://api.github.com/repos/zly258/PDF2CAD/releases/latest"
GITHUB_RELEASES_PAGE_URL = "https://github.com/zly258/PDF2CAD/releases/latest"
DEFAULT_TIMEOUT = 4.0

_SEMVER_RE = re.compile(
    r"^\s*[vV]?(\d+(?:\.\d+)*)(?:-([0-9A-Za-z.-]+))?(?:\+[0-9A-Za-z.-]+)?\s*$"
)


def parse_version(version_str: str) -> Tuple[Tuple[int, ...], Optional[str]]:
    """解析语义化版本号为 (主版本数字元组, 预发布标识或None)。

    无法解析时返回 ((), None)。
    示例：
        "1.1.5"       -> ((1, 1, 5), None)
        "v1.2.0"      -> ((1, 2, 0), None)
        "v1.2.0-rc.1" -> ((1, 2, 0), "rc.1")
    """
    if not isinstance(version_str, str):
        return (), None
    m = _SEMVER_RE.match(version_str)
    if not m:
        return (), None
    nums = tuple(int(part) for part in m.group(1).split("."))
    prerelease = m.group(2)
    return nums, prerelease


def _compare_prerelease(pre_a: Optional[str], pre_b: Optional[str]) -> int:
    """比较预发布后缀：正式版（None）高于任何预发布版。返回 -1 / 0 / 1。"""
    if pre_a is None and pre_b is None:
        return 0
    if pre_a is None:
        return 1
    if pre_b is None:
        return -1
    parts_a = pre_a.split(".")
    parts_b = pre_b.split(".")
    for a, b in zip(parts_a, parts_b):
        if a == b:
            continue
        a_num = a.isdigit()
        b_num = b.isdigit()
        if a_num and b_num:
            return 1 if int(a) > int(b) else -1
        if a_num != b_num:
            # 按 SemVer 规范，纯数字标识符优先级低于非数字标识符
            return -1 if a_num else 1
        return 1 if a > b else -1
    if len(parts_a) != len(parts_b):
        return 1 if len(parts_a) > len(parts_b) else -1
    return 0


def is_newer_version(remote_version: str, local_version: str) -> bool:
    """判断远端版本号是否严格高于本地版本号。任一版本非法时返回 False。"""
    r_nums, r_pre = parse_version(remote_version)
    l_nums, l_pre = parse_version(local_version)
    if not r_nums or not l_nums:
        return False
    max_len = max(len(r_nums), len(l_nums))
    r_pad = r_nums + (0,) * (max_len - len(r_nums))
    l_pad = l_nums + (0,) * (max_len - len(l_nums))
    if r_pad != l_pad:
        return r_pad > l_pad
    return _compare_prerelease(r_pre, l_pre) > 0


def format_version_display(version_str: str) -> str:
    """规范化用于界面展示的版本号文本（去除前导 v/V 与首尾空白）。"""
    if not isinstance(version_str, str):
        return ""
    return version_str.strip().lstrip("vV")


def fetch_latest_release(
    api_url: str = GITHUB_RELEASES_API_URL,
    timeout: float = DEFAULT_TIMEOUT,
) -> Optional[dict]:
    """向 GitHub Releases API 查询最新发布信息；任何网络或解析异常均静默返回 None。"""
    req = urllib.request.Request(
        api_url,
        headers={
            "Accept": "application/vnd.github+json",
            "User-Agent": f"PDF2CAD/{__version__}",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            status = getattr(resp, "status", 200)
            if status != 200:
                return None
            raw = resp.read().decode("utf-8", errors="replace")
        data = json.loads(raw)
        if not isinstance(data, dict):
            return None
        tag_name = str(data.get("tag_name") or "").strip()
        if not tag_name:
            return None
        return {
            "tag_name": tag_name,
            "html_url": str(data.get("html_url") or GITHUB_RELEASES_PAGE_URL).strip() or GITHUB_RELEASES_PAGE_URL,
        }
    except Exception:
        return None


def check_for_update(
    current_version: str = __version__,
    api_url: str = GITHUB_RELEASES_API_URL,
    timeout: float = DEFAULT_TIMEOUT,
) -> Optional[dict]:
    """检查是否有更新版本。网络异常返回 None，正常返回包含 has_update 的字典。"""
    release = fetch_latest_release(api_url=api_url, timeout=timeout)
    if release is None:
        return None
    latest_tag = release["tag_name"]
    return {
        "has_update": is_newer_version(latest_tag, current_version),
        "latest_version": format_version_display(latest_tag),
        "tag_name": latest_tag,
        "current_version": format_version_display(current_version),
        "url": GITHUB_RELEASES_PAGE_URL,
    }


def create_update_thread(
    current_version: str = __version__,
    manual: bool = False,
    parent=None,
    api_url: str = GITHUB_RELEASES_API_URL,
    timeout: float = DEFAULT_TIMEOUT,
):
    """创建后台检查更新 QThread（惰性导入 PySide6，不影响无 GUI 环境的单测）。"""
    from PySide6.QtCore import QThread, Signal

    class _UpdateCheckThread(QThread):
        check_finished = Signal(object, bool)

        def __init__(self, cur_ver, is_manual, url, req_timeout, qparent=None):
            super().__init__(qparent)
            self._cur_ver = cur_ver
            self._is_manual = bool(is_manual)
            self._url = url
            self._timeout = req_timeout

        def run(self):
            result = check_for_update(
                current_version=self._cur_ver,
                api_url=self._url,
                timeout=self._timeout,
            )
            self.check_finished.emit(result, self._is_manual)

    return _UpdateCheckThread(current_version, manual, api_url, timeout, parent)
