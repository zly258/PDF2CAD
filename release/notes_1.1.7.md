[简体中文](#简体中文) | [English](#english)

## 简体中文

PDF2CAD v1.1.7 带来多页 PDF 按页转换、统一启动更新检查与每周赞助提示，并完成浅色主题适配与文档结构整理。

### 核心亮点

- 文件列表新增「总页数」与可编辑「转换页码」列（默认全部，支持 `2`、`1,3`、`1,3-5`），多页 PDF 按页拆分为独立 DXF 并附加 `_pN` 后缀
- 接入统一启动更新检查与每周赞助提示，启动提示与关于窗口支持二维码与提示设置
- 适配 Windows 深色模式：启动时强制浅色配色，启动提示与关于窗口统一居中到屏幕工作区
- 文档结构整理：README 精简，新增中英文 `docs/CLI_AND_API` 与 `docs/PACKAGING`，并补充 Gitee 镜像链接

### 新增

- 新增多页 PDF 页码选择：GUI 文件列表「转换页码」列双击可编辑，默认全部；CLI 新增 `--pages`；Python API 新增 `EngineConfig.pages`。
- 新增按页独立输出与 `_pN` 页码后缀命名，批量并行转换同样支持按页拆分。
- 新增统一启动提示窗口（更新检查、每周赞助提示）、关于窗口二维码与提示设置项。
- 新增中英文 `docs/CLI_AND_API.md`、`docs/CLI_AND_API.en.md`、`docs/PACKAGING.md`、`docs/PACKAGING.en.md`。
- 新增页码解析、多页端到端转换、CLI `--pages`、GUI 页数列等回归测试，测试总数 59 项。

### 变更

- 多页 PDF 默认转换行为由「多页横向平铺合并为一个 DXF」调整为「每个选中页输出一个独立 DXF 文件」，单页 PDF 保持原有命名规则不变。
- GUI 文件列表由 4 列扩展为 6 列：序号、图纸文件名、总页数、转换页码、源文件目录、状态 / 生成 DXF 文件。
- 英文 README 重命名为 `README.en.md`，README 精简并链接到拆分后的 CLI/API 与打包文档。
- README 与启动配置中的 Gitee 镜像链接更新为 `https://gitee.com/zhangly258/PDF2CAD`。

### 修复

- 修复多页 PDF 只能合并输出、无法单独使用某一页内容的问题：现在可指定任意页单独转换并输出带页码后缀的独立文件。
- 修复 Windows 深色模式下 PySide6 界面配色错乱的问题（启动时强制浅色配色）。
- 修复启动提示与关于窗口未居中、按钮与复选框样式不统一的问题。

### 发布产物与校验

| 文件 | 平台 / 目标环境 | 说明 |
|---|---|---|
| `PDF2CAD-1.1.7-win64.7z` | Windows 10/11 x64 | 便携版 Windows 构建：用 7-Zip 解压后运行 `PDF2CAD.exe`，无需 Python。 |
| `PDF2CAD-1.1.7-source.7z` | 源代码 | 完整源代码。 |

```text
c8f516cd5015b6b4d6ab0b9cc580ab1685465447d7122a5c318ddf473b5b7255  PDF2CAD-1.1.7-win64.7z
26c5b3c2811606cd99678063c6ac54ea8f6a5d8ec4bf319f99c9c1402cdc5bfc  PDF2CAD-1.1.7-source.7z
```


---

## English

PDF2CAD v1.1.7 brings multi-page PDF per-page conversion, a unified startup update check and weekly sponsor reminder, plus a light-theme fix and a cleaned-up documentation layout.

### Highlights

- The file list gains "Total Pages" and an editable "Pages" column (All by default; supports `2`, `1,3`, `1,3-5`); multi-page PDFs are split into one DXF per page with a `_pN` suffix
- Unified startup update check and weekly sponsor reminder, with QR codes and reminder settings in the startup notice and About dialog
- Windows dark-mode adaptation: light color scheme forced at startup; startup notice and About dialog centered on the screen work area
- Documentation cleanup: slimmer README, new bilingual `docs/CLI_AND_API` and `docs/PACKAGING`, plus the Gitee mirror link

### Added

- Multi-page PDF page selection: editable "Pages" column in the GUI file list (defaults to All), CLI `--pages`, and `EngineConfig.pages` in the Python API.
- Per-page independent output with `_pN` suffix naming, also supported by parallel batch conversion.
- Unified startup notice window (update check, weekly sponsor reminder), About dialog QR code and reminder settings.
- Bilingual docs `docs/CLI_AND_API.md`, `docs/CLI_AND_API.en.md`, `docs/PACKAGING.md`, `docs/PACKAGING.en.md`.
- Regression tests for page parsing, multi-page end-to-end conversion, CLI `--pages`, and the GUI page columns; 59 tests in total.

### Changed

- Default multi-page behavior changes from tiling all pages into one DXF to writing one DXF per selected page; single-page PDFs keep the original naming rule.
- The GUI file list expands from 4 to 6 columns: #, Drawing File, Total Pages, Pages, Source Folder, Status / Generated DXF.
- English README renamed to `README.en.md`; the README is slimmer and links to the split CLI/API and packaging docs.
- Gitee mirror links in the README and startup config updated to `https://gitee.com/zhangly258/PDF2CAD`.

### Fixed

- Fixed multi-page PDFs only being output as one merged DXF, making it impossible to use a single page alone: any page can now be converted separately into its own file with a page suffix.
- Fixed wrong PySide6 colors under Windows dark mode (light color scheme now forced at startup).
- Fixed startup notice and About dialog not being centered and inconsistent button/checkbox styling.

### Assets & Verification

| File | Platform / Target | Notes |
|---|---|---|
| `PDF2CAD-1.1.7-win64.7z` | Windows 10/11 x64 | Portable Windows build: unpack with 7-Zip and run `PDF2CAD.exe`; no Python required. |
| `PDF2CAD-1.1.7-source.7z` | Source code | Complete source tree. |

```text
c8f516cd5015b6b4d6ab0b9cc580ab1685465447d7122a5c318ddf473b5b7255  PDF2CAD-1.1.7-win64.7z
26c5b3c2811606cd99678063c6ac54ea8f6a5d8ec4bf319f99c9c1402cdc5bfc  PDF2CAD-1.1.7-source.7z
```
