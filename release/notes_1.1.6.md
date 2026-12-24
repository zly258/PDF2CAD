[简体中文](#简体中文) | [English](#english)

## 简体中文

PDF2CAD v1.1.6 将桌面界面完整迁移到原生 PySide6，新增自动检查更新提示，并继续完善多语言与文字保真能力。

### 核心亮点

- 桌面界面从 wxPython 迁移到 **PySide6**：纯原生控件风格、零 QSS，布局合理（顶部按钮栏 + 文件列表 + 进度/日志区），支持拖拽添加、多选删除、双击打开目录
- 新增**自动检查更新**：启动后异步查询 GitHub Releases，发现新版本弹出原生提示，可直接跳转下载页；「帮助 → 检查更新」可手动触发
- 中/英文双语完整切换：菜单、按钮、表格状态列、设置与关于对话框全部跟随当前语言并持久化到 `~/.pdf2cad/gui.json`
- 延续 v1.1.5 能力：默认 DXF 2018（AC1032 / UTF-8）、建筑斜线尺寸标注、SHX 精确矢量保真模式（`--shx-exact`，不通过 OCR）

### 新增

- 新增 `pdf2cad/ui/updater.py`：基于标准库 `urllib.request` 的异步更新检查与语义化版本比较。
- 新增 GUI 语言状态同步逻辑与更新检查单元测试，测试总数 51 项。
- 安装包体积说明更新：PySide6 单目录约 237 MB。

### 变更

- `pdf2cad/ui` 拆分为 `i18n.py`（双语与配置持久化）、`dialogs.py`（设置/关于）、`updater.py`（更新检查）、`app.py`（主窗口与 QThread 批量转换），`pdf2cad.ui.launch()` 入口保持不变。
- `pyproject.toml` / `requirements.txt` / `packaging/pdf2cad.spec` / `packaging/build_exe.py`：运行期依赖由 wxPython 切换为 PySide6，打包配置同步更新。
- 语言切换时刷新文件表格状态列与已打开的子对话框文案。

### 修复

- 修复切换英文后表格状态列仍显示中文的问题。
- 修复设置对话框分组标题因 Qt 助记符（`&`）被吞而显示异常的问题。
- 修复关于对话框在中文界面下仍显示英文的问题。

### 发布产物与校验

| 文件 | 平台 / 目标环境 | 说明 |
|---|---|---|
| `PDF2CAD-1.1.6-win64.7z` | Windows 10/11 x64 | 便携版 Windows 构建：用 7-Zip 解压后运行 `PDF2CAD.exe`，无需 Python。 |
| `PDF2CAD-1.1.6-source.7z` | 源代码 | 完整源代码。 |

```text
2e9f03f438c1a75f9fb4834ce0df784c1e59ac2a73d1fe5c3ae37117afbd411b  PDF2CAD-1.1.6-win64.7z
8893d0c302e5e8a3d627386a4bc96680c7828ddb5486a54d68262b540106255e  PDF2CAD-1.1.6-source.7z
```


---

## English

PDF2CAD v1.1.6 fully migrates the desktop interface to native PySide6, adds an automatic update check, and continues to improve multilingual and text-fidelity support.

### Highlights

- GUI migrated from wxPython to **PySide6**: pure native widget style with zero QSS, sensible layout (top toolbar + file list + progress/log area), drag-and-drop, multi-select deletion, double-click to open a folder
- New **automatic update check**: queries GitHub Releases in the background after launch, prompts natively when a newer version is found, and can jump straight to the download page; also available via Help → Check for Updates
- Complete bilingual switching (Simplified Chinese / English): menus, buttons, table status cells, settings and about dialogs all follow the current language and persist to `~/.pdf2cad/gui.json`
- Carries on v1.1.5 capabilities: default DXF 2018 (AC1032 / UTF-8), architectural tick dimensions, exact SHX vector-stroke fidelity mode (`--shx-exact`, no OCR)

### Added

- New `pdf2cad/ui/updater.py`: async update check using the standard library `urllib.request` with semantic version comparison.
- New GUI language-sync and update-check unit tests; 51 tests in total.
- Package size note updated: PySide6 onedir bundle around 237 MB.

### Changed

- `pdf2cad/ui` split into `i18n.py` (bilingual dictionary and config persistence), `dialogs.py` (settings/about), `updater.py` (update check) and `app.py` (main window and QThread batch conversion); the `pdf2cad.ui.launch()` entry point is unchanged.
- `pyproject.toml` / `requirements.txt` / `packaging/pdf2cad.spec` / `packaging/build_exe.py`: runtime dependency switched from wxPython to PySide6; packaging configuration updated accordingly.
- Language switching now refreshes file-table status cells and open child dialogs.

### Fixed

- Fixed table status cells remaining in Chinese after switching to English.
- Fixed the settings group title rendering incorrectly because Qt's mnemonic (`&`) was swallowed.
- Fixed the About dialog staying in English on a Chinese interface.

### Assets & Verification

| File | Platform / Target | Notes |
|---|---|---|
| `PDF2CAD-1.1.6-win64.7z` | Windows 10/11 x64 | Portable Windows build: unpack with 7-Zip and run `PDF2CAD.exe`; no Python required. |
| `PDF2CAD-1.1.6-source.7z` | Source code | Complete source tree. |

```text
2e9f03f438c1a75f9fb4834ce0df784c1e59ac2a73d1fe5c3ae37117afbd411b  PDF2CAD-1.1.6-win64.7z
8893d0c302e5e8a3d627386a4bc96680c7828ddb5486a54d68262b540106255e  PDF2CAD-1.1.6-source.7z
```
