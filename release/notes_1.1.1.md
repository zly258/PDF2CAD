[简体中文](#简体中文) | [English](#english)

## 简体中文

PDF2CAD v1.1.1 聚焦 DXF 可打开性、识别准确性与转换效率：修复导致 AutoCAD 报「文件无效」的 DXF 结构缺陷，改善图形区 SHX 形文字识别，并优化转换性能与数字识别。

### 核心亮点

- 修复匿名标注块命名、补齐 R12 的 DIMSTYLE 与必需组码，并实现完整合法的 R2000（AC1015）LWPOLYLINE 结构
- 图形区横排与竖排 SHX 形文字可还原为可编辑 `TEXT`，不再只识别图签与标题栏
- 通过空间索引、闭式圆拟合、轻量文本解释器、缓冲写 DXF 与 OCR 缓存等手段降低大图转换耗时
- 修复文字重影去重误伤真实数字的问题，避免 88、66、55、11 等数值被截断

### 新增

- 新增 Windows 安全的批量并行转换接口 `convert_batch_to_dxf` 与 CLI `--jobs` / `-j` 参数（默认 1，单文件行为不变）。
- 新增 DXF 合法性、SHX 识别与批量并行转换回归测试，测试总数为 17 项。

### 变更

- 标注块名严格保留匿名块前缀 `*D…`，块内子图元图层统一汇总进 LAYER 表。
- `use_lwpolyline=True` 时输出完整合法的 R2000（AC1015）结构：句柄、`$HANDSEED`、`BLOCK_RECORD`、`100` 子类标记、`330` 所有者与 OBJECTS 根字典。
- 版本号统一为 v1.1.1。

### 修复

- 修复匿名标注块「匿名标志为 1 但块名不以 `*` 开头」导致 AutoCAD 报「DXF 输入无效，图形被放弃」的问题。
- 修复 `use_lwpolyline=True` 时虚假 R2000 结构（缺少句柄、子类标记、BLOCK_RECORD、OBJECTS）导致的文件无效。
- 修复缺少 DIMSTYLE 表与 DIMENSION 组码 3、块内图层缺失等结构缺陷。
- 修复图形区 SHX 形文字被 `near_shelf` 门控丢弃而回退为线条的问题，支持 2 点直线字形与 90° 竖排标注。
- 修复表格边框与粗线三角剖分被误判为尺寸箭头、产生大量假 DIMENSION 的问题。
- 修复文字重影去重把真实双位数字截断为单数字的问题。

### 发布产物与校验

| 文件 | 平台 / 目标环境 | 说明 |
|---|---|---|
| `PDF2CAD-1.1.1-win64.7z` | Windows 10/11 x64 | 便携版 Windows 构建：用 7-Zip 解压后运行 `PDF2CAD.exe`，无需 Python。 |
| `PDF2CAD-1.1.1-source.7z` | 源代码 | 完整源代码。 |

```text
f6c6020c98317898266c7b8b3ebf4f509c1f2a4be3d688ab8e5cff9e4b767dfc  PDF2CAD-1.1.1-win64.7z
e4255e43911838aae63f73d0bd18a5177a7944f630f04d965a19a422d2b36c0a  PDF2CAD-1.1.1-source.7z
```


---

## English

PDF2CAD v1.1.1 focuses on DXF validity, recognition accuracy and conversion speed: it fixes DXF structural defects that made AutoCAD report an invalid file, improves SHX shape-text recognition in the drawing area, and optimizes conversion performance and numeric recognition.

### Highlights

- Fixed anonymous dimension block naming, added the R12 DIMSTYLE table and required codes, and implemented a fully valid R2000 (AC1015) LWPOLYLINE structure
- Horizontal and vertical SHX shape text in the drawing area can be restored to editable `TEXT`, not only in title blocks
- Reduced large-drawing conversion time through spatial indexing, closed-form circle fitting, a lightweight text interpreter, buffered DXF writes and OCR caching
- Fixed duplicate-character deduplication that could truncate real values such as 88, 66, 55 and 11

### Added

- Windows-safe parallel batch conversion API `convert_batch_to_dxf` and CLI `--jobs` / `-j` (default 1; single-file behavior unchanged).
- Regression tests for DXF validity, SHX recognition and parallel batch conversion; 17 tests in total.

### Changed

- Dimension block names preserve the anonymous `*D…` prefix; sub-entity layers inside blocks are now collected into the LAYER table.
- `use_lwpolyline=True` now emits a fully valid R2000 (AC1015) structure: handles, `$HANDSEED`, `BLOCK_RECORD`, `100` subclass markers, `330` owner handles and the OBJECTS root dictionary.
- Version unified as v1.1.1.

### Fixed

- Fixed anonymous dimension blocks with the anonymous flag set but a name not starting with `*`, which made AutoCAD abort with "DXF input is invalid".
- Fixed the fake R2000 structure emitted with `use_lwpolyline=True` (missing handles, subclass markers, BLOCK_RECORD and OBJECTS) that produced unloadable files.
- Fixed the missing DIMSTYLE table and DIMENSION group code 3, plus missing block sub-layers.
- Fixed drawing-area SHX text being discarded by the `near_shelf` gate and falling back to lines; now supports 2-point line glyphs and 90° vertical labels.
- Fixed false dimension arrows caused by triangulated table borders/thick lines, eliminating large numbers of fake DIMENSION entities.
- Fixed duplicate-character deduplication truncating real multi-digit numbers.

### Assets & Verification

| File | Platform / Target | Notes |
|---|---|---|
| `PDF2CAD-1.1.1-win64.7z` | Windows 10/11 x64 | Portable Windows build: unpack with 7-Zip and run `PDF2CAD.exe`; no Python required. |
| `PDF2CAD-1.1.1-source.7z` | Source code | Complete source tree. |

```text
f6c6020c98317898266c7b8b3ebf4f509c1f2a4be3d688ab8e5cff9e4b767dfc  PDF2CAD-1.1.1-win64.7z
e4255e43911838aae63f73d0bd18a5177a7944f630f04d965a19a422d2b36c0a  PDF2CAD-1.1.1-source.7z
```
