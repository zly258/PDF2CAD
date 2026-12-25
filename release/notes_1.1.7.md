[简体中文](#简体中文) | [English](#english)

## 简体中文

PDF2CAD v1.1.7 聚焦多页 PDF 的按页转换体验：文件列表显示总页数与可编辑的转换页码，默认转换全部页，每页输出一个独立 DXF 文件并附加页码后缀；同时 README 增加 Gitee 镜像地址。

### 核心亮点

- 文件列表新增「总页数」与「转换页码」两列：添加文件时自动读取页数，页码列默认「全部」，双击即可输入 2、1,3、1,3-5 等
- 多页 PDF 按页拆分输出：每个选中页生成一个独立 DXF 文件，文件名附加 `_pN` 后缀（如 `图纸名_p2_20261225_090000.dxf`），其余页不转换
- 命令行新增 `--pages`，Python API 新增 `EngineConfig.pages`，GUI 与 CLI 行为一致
- README 中英文均增加 Gitee 镜像仓库地址，国内访问更稳定

### 新增

- 新增页码选择解析与校验（1 起始，支持单页 `2`、列表 `1,3`、范围 `1,3-5`，支持中文逗号与去重排序；越界或格式错误给出明确提示）。
- 新增按页独立输出与 `_pN` 页码后缀命名，批量并行转换同样支持按页拆分。
- 新增页码解析、多页端到端转换、CLI `--pages`、GUI 页数列与编辑的回归测试，测试总数 59 项。

### 变更

- 多页 PDF 默认转换行为由「多页横向平铺合并为一个 DXF」调整为「每个选中页输出一个独立 DXF 文件」，单页 PDF 保持原有命名规则不变。
- GUI 文件列表由 4 列扩展为 6 列：序号、图纸文件名、总页数、转换页码、源文件目录、状态 / 生成 DXF 文件。
- README 增加 Gitee 镜像仓库链接（`https://gitee.com/zhangly258/PDF2CAD`）。

### 修复

- 修复多页 PDF 只能合并输出、无法单独使用某一页内容的问题：现在可指定任意页单独转换，并输出带页码后缀的独立文件。

### 发布产物与校验

| 文件 | 平台 / 目标环境 | 说明 |
|---|---|---|
| `PDF2CAD-1.1.7-win64.7z` | Windows 10/11 x64 | 便携版 Windows 构建：用 7-Zip 解压后运行 `PDF2CAD.exe`，无需 Python。 |
| `PDF2CAD-1.1.7-source.7z` | 源代码 | 完整源代码。 |

```text
baac18dbaa1946269e5fbbc0a39887891dc3a5d81892aa1ec9e6c42df9c28f7e  PDF2CAD-1.1.7-win64.7z
3ac7ab57641f224b6cf0026ce8371dc00984d1d1f41a1b93952263f3d83322f7  PDF2CAD-1.1.7-source.7z
```


---

## English

PDF2CAD v1.1.7 focuses on multi-page PDF conversion: the file list shows total pages and an editable page selection column, converting all pages by default with one DXF file per page and a page suffix; the README now also lists the Gitee mirror.

### Highlights

- The file list gains "Total Pages" and "Pages" columns: page counts are read automatically, Pages defaults to All, and double-click lets you enter 2, 1,3, 1,3-5, etc.
- Multi-page PDFs are split per page: each selected page becomes its own DXF file with a `_pN` suffix (e.g. `drawing_p2_20261225_090000.dxf`), and other pages are skipped
- CLI adds `--pages` and the Python API adds `EngineConfig.pages`, matching the GUI behavior
- Both Chinese and English READMEs now list the Gitee mirror repository for faster access in China

### Added

- Page-selection parsing and validation (1-based; supports `2`, `1,3`, `1,3-5`, Chinese commas, de-duplication and sorting; clear errors for out-of-range or invalid input).
- Per-page independent output with `_pN` suffix naming, supported by parallel batch conversion as well.
- Regression tests for page parsing, multi-page end-to-end conversion, CLI `--pages`, and the GUI page columns/editing; 59 tests in total.

### Changed

- Default multi-page behavior changes from tiling all pages into one DXF to writing one DXF per selected page; single-page PDFs keep the original naming rule.
- The GUI file list expands from 4 to 6 columns: #, Drawing File, Total Pages, Pages, Source Folder, Status / Generated DXF.
- READMEs add the Gitee mirror link (`https://gitee.com/zhangly258/PDF2CAD`).

### Fixed

- Fixed multi-page PDFs only being output as one merged DXF, making it impossible to use a single page alone: any page can now be converted separately into its own file with a page suffix.

### Assets & Verification

| File | Platform / Target | Notes |
|---|---|---|
| `PDF2CAD-1.1.7-win64.7z` | Windows 10/11 x64 | Portable Windows build: unpack with 7-Zip and run `PDF2CAD.exe`; no Python required. |
| `PDF2CAD-1.1.7-source.7z` | Source code | Complete source tree. |

```text
baac18dbaa1946269e5fbbc0a39887891dc3a5d81892aa1ec9e6c42df9c28f7e  PDF2CAD-1.1.7-win64.7z
3ac7ab57641f224b6cf0026ce8371dc00984d1d1f41a1b93952263f3d83322f7  PDF2CAD-1.1.7-source.7z
```
