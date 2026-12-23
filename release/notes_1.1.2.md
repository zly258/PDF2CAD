[简体中文](#简体中文) | [English](#english)

## 简体中文

PDF2CAD v1.1.2 聚焦大图纸转换效率与 SHX 文字识别质量：修复图例小符号导致尺度锚点失真、多行文字被震碎的问题，并加快轮廓缝合、圆弧拟合与 OCR 检测速度。

### 核心亮点

- 无成对尺寸标注的图纸改用动态虚拟尺度锚点，避免图例微小三角把字高门槛拉塌、导致整段说明被拆成碎片
- 水平/竖直 SHX 聚类拆分并加入表格竖线/横线阻断，多行说明不再跨行粘连，跨单元格文字不再误合并
- 限制 RapidOCR DBNet 检测输入边长，并对超宽长句自适应放宽，普通小簇识别更快、整行长句不漏检
- 轮廓缝合改用空间哈希、圆弧拟合改用闭式解，大图纸非 OCR 阶段显著提速

### 新增

- 新增 SHX 尺度锚点、多行段落不粘连、表格线阻断、退化细线与密集填充拦截、超宽长句自适应检测、轮廓缝合线性化等回归测试，测试总数 24 项。

### 变更

- SHX 候选簇过滤改用独立的宽高下限与长宽比上限，并增加笔画数上限，减少非文字几何进入 OCR。
- 水平与竖直聚类分两阶段执行：先水平成行，仅对无水平邻接的孤立字形再做 90° 竖直聚类。
- `PDF2CAD_RAPID_DET_LIMIT` 环境变量可覆盖 DBNet 检测输入边长（默认 320，设为 0 关闭）。
- 版本号统一为 v1.1.2。

### 修复

- 修复图例中 1pt 级微小实心三角形把尺度锚点拉低，导致中文 SHX 说明被震碎为单字碎片、大量笔画残留在轮廓层被误拟合为假圆弧的问题。
- 修复多行水平说明被竖直聚类粘连成巨块后整块丢弃、文字漏识别的问题。
- 修复退化双点细线与密集填充图块漏入 OCR 候选簇的问题。

### 发布产物与校验

| 文件 | 平台 / 目标环境 | 说明 |
|---|---|---|
| `PDF2CAD-1.1.2-win64.7z` | Windows 10/11 x64 | 便携版 Windows 构建：用 7-Zip 解压后运行 `PDF2CAD.exe`，无需 Python。 |
| `PDF2CAD-1.1.2-source.7z` | 源代码 | 完整源代码。 |

```text
67af96e327d2baae7198b3bee30a6e361aa32d574e33ce226b3744a7bf665f53  PDF2CAD-1.1.2-win64.7z
0f15ecba5cd0f293d63848117975abe47b5831de1a4c1701dda3e32a9bba5b95  PDF2CAD-1.1.2-source.7z
```


---

## English

PDF2CAD v1.1.2 focuses on large-drawing performance and SHX text quality: it fixes scale-anchor distortion caused by tiny legend symbols, prevents multi-line text from being fragmented, and speeds up contour stitching, arc fitting and OCR detection.

### Highlights

- Drawings without paired dimensions now use an adaptive virtual scale anchor, so tiny legend triangles no longer lower the glyph-height threshold and shatter whole paragraphs
- Horizontal and vertical SHX clustering are separated with table vertical/horizontal line barriers, so multi-line notes do not merge across rows and text across table cells is not wrongly merged
- RapidOCR DBNet detection input is capped, with adaptive widening for very long single lines, making small clusters faster without missing long lines
- Contour stitching now uses a spatial hash and arc fitting a closed-form solution, significantly speeding up the non-OCR stage on large drawings

### Added

- Regression tests for the SHX scale anchor, multi-line paragraph separation, table-line barriers, degenerate thin lines and dense fill rejection, adaptive detection for very wide lines, and linear contour stitching; 24 tests in total.

### Changed

- SHX candidate filtering now uses independent width/height lower bounds, an aspect-ratio upper bound, and a stroke-count cap to keep non-text geometry out of OCR.
- Horizontal and vertical clustering run in two stages: build horizontal lines first, then apply 90° vertical clustering only to isolated glyphs with no horizontal neighbour.
- The `PDF2CAD_RAPID_DET_LIMIT` environment variable overrides the DBNet detection input size (default 320; set to 0 to disable).
- Version unified as v1.1.2.

### Fixed

- Fixed tiny ~1pt solid triangles in legends lowering the scale anchor, which shattered Chinese SHX notes into single-glyph fragments and left many strokes in the contour layer to be misfitted as false arcs.
- Fixed multi-line horizontal notes being merged into a giant block by vertical clustering and then discarded, causing missed text.
- Fixed degenerate two-point thin lines and dense fill blocks leaking into OCR candidate clusters.

### Assets & Verification

| File | Platform / Target | Notes |
|---|---|---|
| `PDF2CAD-1.1.2-win64.7z` | Windows 10/11 x64 | Portable Windows build: unpack with 7-Zip and run `PDF2CAD.exe`; no Python required. |
| `PDF2CAD-1.1.2-source.7z` | Source code | Complete source tree. |

```text
67af96e327d2baae7198b3bee30a6e361aa32d574e33ce226b3744a7bf665f53  PDF2CAD-1.1.2-win64.7z
0f15ecba5cd0f293d63848117975abe47b5831de1a4c1701dda3e32a9bba5b95  PDF2CAD-1.1.2-source.7z
```
