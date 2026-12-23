[简体中文](#简体中文) | [English](#english)

## 简体中文

PDF2CAD v1.1.5 聚焦工程图纸视觉保真与精确还原：默认输出 AutoCAD 2018（AC1032 / UTF-8），支持建筑斜线尺寸端点与 SHX 精确矢量保真模式，显著改善给排水与建筑类图纸的标注、文字和几何效果。

### 核心亮点

- 默认输出 AutoCAD 2018（DXF AC1032 / UTF-8），完整句柄、BLOCK_RECORD、OBJECTS 根字典与 txt.shx/gbcbig.shx 国标字库绑定
- 新增建筑 45° 斜线尺寸端点识别，给排水/建筑图的尺寸可组装为原生 DIMENSION
- 新增不依赖 OCR 的 SHX 精确矢量保真模式（`--shx-exact`），按原 PDF 坐标 1:1 保留文字外形、字体、大小与位置
- 内嵌非 SHX 字体文本仍直接提取为可编辑 `TEXT`；默认 balanced 模式仍可用 OCR 生成可编辑 SHX 文字

### 新增

- 新增 `shx_text_fidelity` 配置（`exact` / `balanced` / `strokes` / `ocr`）、CLI `--shx-exact` / `--shx-mode` 与 GUI 设置下拉选择，并透传至批量并行转换。
- 新增 `--dxf-version` 参数（AC1032 默认 / AC1015 / AC1009）与 GUI DXF 版本选择。
- 新增建筑斜线标注、SHX 精确保真、视觉保真回归测试，测试总数 44 项。

### 变更

- 默认 DXF 版本由 R12 (AC1009) 升级为 AutoCAD 2018 (AC1032)，文件本体按 UTF-8 写出；TEXT 与 DIMENSION 子类结构按现代 DXF 规范补全。
- 建筑斜线端点配对识别与假阳性过滤同步加强，修复 SHX 拓扑中 6/9、N/4、× 等误判与紧凑 PDF 流颜色丢失问题。
- 长段中文 SHX 说明段落默认保留原始矢量笔画，消除 OCR 重写造成的行内空白与标点漂移。

### 修复

- 修复默认 R12 DXF 在部分 AutoCAD 环境报「文件无效」的问题。
- 修复建筑图纸中斜线尺寸散为 LINE+TEXT、误将标题栏人名识别为 DIMENSION 的问题。
- 修复 SHX 拓扑分类错误导致的 DN50→D450、2290→2260、9→6、Q235A→Q235_ 等数值与文字失真。
- 修复缩放比例在建筑图纸上被异常放大的问题，并修复紧凑 PDF 流中绿色填充颜色丢失的问题。

### 发布产物与校验

| 文件 | 平台 / 目标环境 | 说明 |
|---|---|---|
| `PDF2CAD-1.1.5-win64.7z` | Windows 10/11 x64 | 便携版 Windows 构建：用 7-Zip 解压后运行 `PDF2CAD.exe`，无需 Python。 |
| `PDF2CAD-1.1.5-source.7z` | 源代码 | 完整源代码。 |

```text
d0c6c5799ac5e127df8d52e9a8c48ef39bbd46e658490dab42094bf09502cf13  PDF2CAD-1.1.5-win64.7z
6c91170f31bd8be1badb40df7b0b59420da39eb55c80016f6975ae3579020e7e  PDF2CAD-1.1.5-source.7z
```


---

## English

PDF2CAD v1.1.5 focuses on visual fidelity and accurate reconstruction of engineering drawings: the default output is now AutoCAD 2018 (AC1032 / UTF-8), with architectural tick dimension support and an exact OCR-free SHX vector-stroke fidelity mode that significantly improves results on plumbing and architectural drawings.

### Highlights

- Default output is AutoCAD 2018 (DXF AC1032 / UTF-8), with complete handles, BLOCK_RECORD, OBJECTS root dictionary and txt.shx/gbcbig.shx font binding
- New 45° architectural tick dimension endpoint recognition so plumbing/architectural dimensions become native DIMENSION entities
- New OCR-free exact SHX vector-stroke fidelity mode (`--shx-exact`) preserving glyph shape, font, size and position 1:1 from the original PDF coordinates
- Embedded non-SHX fonts remain directly editable `TEXT`; the default balanced mode can still use OCR to produce editable SHX text

### Added

- New `shx_text_fidelity` setting (`exact` / `balanced` / `strokes` / `ocr`), CLI `--shx-exact` / `--shx-mode` and GUI selector, propagated to parallel batch conversion.
- New `--dxf-version` option (AC1032 default / AC1015 / AC1009) and GUI DXF version selector.
- Regression tests for architectural tick dimensions, exact SHX fidelity and visual fidelity; 44 tests in total.

### Changed

- Default DXF version upgraded from R12 (AC1009) to AutoCAD 2018 (AC1032), written in UTF-8; TEXT and DIMENSION subclass structures now follow the modern DXF specification.
- Stronger architectural tick-pair detection and false-positive filtering, plus fixes for SHX topology misclassifications (6/9, N/4, ×) and lost colors in compact PDF streams.
- Long Chinese SHX note paragraphs now keep their original vector strokes by default, eliminating OCR-induced spacing and punctuation drift.

### Fixed

- Fixed default R12 DXF files being rejected as invalid by certain AutoCAD installations.
- Fixed architectural tick dimensions falling apart into LINE+TEXT and false title-block names being assembled as DIMENSION entities.
- Fixed SHX topology errors causing DN50→D450, 2290→2260, 9→6 and Q235A→Q235_ distortions.
- Fixed abnormal auto-scale inflation on architectural drawings and lost green fill colors in compact PDF streams.

### Assets & Verification

| File | Platform / Target | Notes |
|---|---|---|
| `PDF2CAD-1.1.5-win64.7z` | Windows 10/11 x64 | Portable Windows build: unpack with 7-Zip and run `PDF2CAD.exe`; no Python required. |
| `PDF2CAD-1.1.5-source.7z` | Source code | Complete source tree. |

```text
d0c6c5799ac5e127df8d52e9a8c48ef39bbd46e658490dab42094bf09502cf13  PDF2CAD-1.1.5-win64.7z
6c91170f31bd8be1badb40df7b0b59420da39eb55c80016f6975ae3579020e7e  PDF2CAD-1.1.5-source.7z
```
