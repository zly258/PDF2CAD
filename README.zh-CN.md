<h1 align="center">PDF2CAD</h1>

<p align="center">Convert printed (vector) PDF engineering drawings into editable CAD (DXF) with native dimensions, symbol blocks, and GBK/SHX font support. Printed PDFs only — no scanned or image input.</p>

<p align="center">
  <b>English</b> | <a href="./README.md">简体中文</a>
</p>

<p align="center">
  <img src="https://img.shields.io/badge/Python-3.9%2B-3776AB?style=flat-square" alt="Python 3.9+"> <img src="https://img.shields.io/badge/Platform-Windows%2010%2F11-4B5563?style=flat-square" alt="Platform: Windows 10/11"> <img src="https://img.shields.io/badge/Version-1.1.6-F59E0B?style=flat-square" alt="Version 1.1.6"> <a href="./LICENSE"><img src="https://img.shields.io/badge/License-GPL--3.0-22C55E?style=flat-square" alt="License: GPL-3.0"></a>
</p>

PDF2CAD converts printed or exported vector PDFs into editable DXF files while reconstructing dimensions, engineering symbols, tables, and geometric contours. Scanned PDFs and image files are NOT supported — the input must contain vector content. The native PySide6 desktop interface (`pdf2cad.ui`) is decoupled from the conversion engine (`pdf2cad.core` and `pdf2cad.ocr`), allowing standalone library usage, CLI batch processing, and single-command Windows executable packaging.

## Screenshots

<table>
  <tr>
    <td><img src="docs/gui_main_en.png" alt="Main window (English)" width="420"></td>
    <td><img src="docs/gui_settings_en.png" alt="Conversion settings (English)" width="420"></td>
  </tr>
  <tr>
    <td align="center">Main window (English)</td>
    <td align="center">Conversion settings (English)</td>
  </tr>
  <tr>
    <td><img src="docs/gui_main_zh.png" alt="Main window (Chinese)" width="420"></td>
    <td><img src="docs/gui_settings_zh.png" alt="Conversion settings (Chinese)" width="420"></td>
  </tr>
  <tr>
    <td align="center">主界面（简体中文）</td>
    <td align="center">转换参数设置（简体中文）</td>
  </tr>
</table>

## Highlights

| Highlight | Why it matters |
|---|---|
| Zero-garbage Chinese and symbol encoding | Defaults to AutoCAD 2018 (`AC1032`) UTF-8 DXF bound to `txt.shx` and `gbcbig.shx` fonts, escaping characters outside GB2312 as `\U+XXXX`. |
| Native CAD dimensions and blocks | Reconstructs `DIMENSION` entities (linear, aligned, diameter, angular), weld/leader/slope/elevation/roughness/FCF/datum symbols, engineering tables, title blocks, and `HATCH_REGION` areas. |
| High-accuracy geometry and block reuse | Fits true circles, arcs, fillets, and intersection curves; reconstructs centerlines and arcs via SVD; deduplicates repeated symbol blocks with `INSERT` references. |
| Built-in OCR with SHX topology | Decodes pure digits and single-stroke engineering glyphs via built-in geometric topology; complex glyphs fall back to the bundled offline RapidOCR — no configuration needed. |
| Standard layers & review marking | Entities are grouped into four standard layers (text / dimension / contour / frame, zh / en / bilingual naming); unrecognized text is emitted red with `?` placeholders for manual review. |
| Bilingual desktop GUI and CLI | Ships a native-style drag-and-drop PySide6 GUI with automatic update checks (Simplified Chinese default / English, saved in `~/.pdf2cad/gui.json`) alongside a scriptable CLI and Python API. |

## Core Strengths: Dimensions, Text and Hatch

PDF2CAD's key differentiator is rebuilding the three most important engineering drawing primitives — **dimensions, text and hatch fills** — instead of merely exploding a PDF into loose line segments:

| Primitive | Conversion result | Compared with ordinary PDF-to-DXF |
|---|---|---|
| Dimensions | Rebuilt as native CAD `DIMENSION` entities (linear, aligned, diameter, angular, etc.) whose text remains editable; 1:1 millimetre scale is calibrated automatically from dimension values | Loose dimension lines, arrowheads and numbers with no editable dimension object |
| Text | Embedded PDF text is extracted as editable `TEXT`; SHX single-stroke shape text (title blocks and drawing area, horizontal and vertical) is restored to `TEXT` via stroke-topology decoding with bundled offline RapidOCR fallback; GBK + `txt.shx`/`gbcbig.shx` prevent mojibake, unrecognized glyphs are marked red with `?` | Text becomes meaningless polylines or loses Chinese characters |
| Hatch | Parallel hatch-line bundles, concrete aggregate polygons and `SOLID` fills are spatially clustered into `HATCH_REGION_k` blocks, so one click on any hatch line selects, moves or deletes the whole filled region | Hatch lines scatter into hundreds of independent line segments that are hard to select and maintain |

> Note: these capabilities target printed (vector) PDFs; scanned PDFs and images are out of scope. Complex overlapping or arbitrarily rotated SHX glyphs are still limited by offline OCR accuracy, and failed recognitions keep their original vector strokes instead of losing geometry.

## Architecture

The entry layer (`pdf2cad.cli` and `pdf2cad.ui`) invokes the conversion engine exclusively through `core.converter.convert_any_to_dxf`. `core/`, `ocr/`, and the CLI execution path do not import `PySide6`, so the GUI can be replaced or omitted in headless environments.

```text
┌─────────────────┐    ┌───────────────────┐    ┌───────────────────────┐    ┌─────────────────┐
│   Entry Layer   │    │  Dispatch Engine  │    │  Conversion Pipeline  │    │   DXF Output    │
│                 │    │                   │    │  (printed PDFs only)  │    │                 │
│ pdf2cad.cli     │───▶│ core.converter    │───▶│ core.vector_pdf       │───▶│ core.dxf_writer │
│ pdf2cad.ui (Qt) │    │ convert_any_to_dxf│    │ (geometry, contour,   │    │ + core.encoding │
│ via convert_api │    │                   │    │  annotations, blocks) │    │ GBK + SHX fonts │
└─────────────────┘    └───────────────────┘    └───────────────────────┘    └─────────────────┘
                                                            ▲
                                                            │ SHX topology (+ RapidOCR fallback)
                                                ┌─────────────────────────┐
                                                │ ocr.recognizer          │
                                                └─────────────────────────┘
```

Key package directories:

- `pdf2cad/core/`: Conversion engine (`config.py`, `encoding.py`, `geometry.py`, `text_extract.py`, `annotations.py`, `contour.py`, `blocks.py`, `vector_pdf.py`, `dxf_writer.py`, `converter.py`).
- `pdf2cad/ocr/`: `recognizer.py` (`UniversalTextRecognizer` with bundled RapidOCR and SHX topology; to integrate other OCR engines, developers extend the recognition chain in this module directly).
- `pdf2cad/ui/`: PySide6 GUI (`app.py`, `dialogs.py`, `updater.py`, `i18n.py`, `helpers.py`, `convert_api.py`).
- `packaging/`: PyInstaller build script (`build_exe.py`), spec (`pdf2cad.spec`), and runtime hook (`runtime_hook.py`).

## Quick Install

Install runtime dependencies from source:

```bash
pip install -r requirements.txt
```

Optional extras:

```bash
# Optional: editable package install with dev tools (pyinstaller, pyflakes)
pip install -e ".[dev]"
```

**Prerequisites:**

- Python 3.9 or higher.
- Windows 10/11 for the PySide6 GUI and PyInstaller executable build (`PySide6>=6.6`). The conversion engine (`pdf2cad.core` and `pdf2cad.ocr`) is cross-platform.

## Quick Start

Launch the desktop GUI (no arguments):

```bash
python -m pdf2cad
```

Drag and drop printed PDF files (or folders) into the file list and click **Start**. Converted DXF files are written next to the source drawings with a shared batch timestamp suffix (`drawing_YYYYMMDD_HHMMSS.dxf`), and progress is printed in the log pane.

Or convert a single drawing directly from the command line:

```bash
python -m pdf2cad drawing.pdf -o out.dxf
```

The command writes `out.dxf` and prints a JSON summary of reconstructed entities and conversion statistics.

## Commands and CLI Options

If installed as a package (`pip install -e .`), the `pdf2cad` and `pdf2cad-gui` console entry points are also available in addition to `python -m pdf2cad`.

```bash
# Single file with explicit output path
python -m pdf2cad drawing.pdf -o out.dxf

# Batch conversion for a directory (appends a shared YYYYMMDD_HHMMSS timestamp suffix)
python -m pdf2cad drawing_dir -o out_dir

# Select DXF version (default AC1032 AutoCAD 2018; optional AC1015 / AC1009)
python -m pdf2cad drawing.pdf -o out.dxf --dxf-version AC1032

# Keep the original PDF layer names instead of the four standard layers
python -m pdf2cad drawing.pdf -o out.dxf --keep-layers

# Standard layers named in English (or bilingual)
python -m pdf2cad drawing.pdf -o out.dxf --layer-naming en

```

| Flag | Default | Description |
|---|---|---|
| `input` | *(none)* | Input printed-PDF path(s) or folder(s). Launching with no input starts the GUI. |
| `-o`, `--output` | *(none)* | Output `.dxf` file path (single file) or output directory (batch). |
| `--scale` | `None` | Manual scale factor in mm/pt. Omit for automatic 1:1 calibration from dimensions. |
| `--dxf-version` | `AC1032` | Target DXF version: `AC1032` (default, AutoCAD 2018 UTF-8), `AC1015` (R2000), or `AC1009` (legacy R12). |
| `--lwpolyline` | `True` | Explicitly enable `LWPOLYLINE` (enabled by default in modern DXF; kept for legacy scripts). |
| `--keep-layers` | `False` | Keep the original PDF layer names; by default entities are grouped into four standard layers (text / dimension / contour / frame). |
| `--layer-naming` | `zh` | Naming of the standard layers: `zh` (Chinese), `en` (English), or `bilingual`. |
| `--gui` | `False` | Force launching the PySide6 GUI. |
| `-v`, `--version` | — | Print version and copyright information. |

### Output Naming

In GUI and batch CLI modes, all files converted in one run share a single timestamp suffix (`<name>_YYYYMMDD_HHMMSS.dxf`), written next to each source file (or inside `-o` when an output directory is specified) so repeated runs do not overwrite earlier outputs.

## Python API

```python
import pdf2cad

cfg = pdf2cad.EngineConfig()
stats = pdf2cad.convert_any_to_dxf("drawing.pdf", "out.dxf", config=cfg)
print(stats)
```

Public entry points exported by `pdf2cad`:

- `EngineConfig`: Dataclass for `standard_layers`, `layer_naming`, `user_scale`, `dxf_version`, `use_lwpolyline`, and `output_dir`.
- `convert_any_to_dxf(input_path, output_dxf_path, config=None)`: Only accepts `.pdf` inputs (printed vector PDFs); other extensions raise a clear error.
- `convert_pdf_to_dxf(pdf_path, out_dxf_path, config=None)`: Vector PDF pipeline. Raises an error when a page contains no vector content (scanned PDF).

## Configuration and Packaging

### Built-in Text Recognition

Bundled RapidOCR (ONNX Runtime, fully offline) with PP-OCRv4 models shipped with the package — no configuration needed. Pure digits and single-stroke engineering glyphs are decoded first by the built-in geometric topology parser without invoking an OCR model. To integrate other OCR engines, developers extend the recognition chain in `pdf2cad/ocr/recognizer.py` directly.

### Standard Layers and Review Marking

By default (`standard_layers=True`) all entities are re-grouped into four standard layers, with configurable naming (`layer_naming`: `zh` / `en` / `bilingual`):

| Layer (zh) | Layer (en) | Color | Contents |
|---|---|---|---|
| 文字 | TEXT | green | standalone text, table text |
| 标注 | DIM | yellow | dimensions, leaders, tolerance frames |
| 轮廓 | CONTOUR | white | part outlines, lines, circles, arcs, hatches |
| 图框 | FRAME | white | title block and sheet border |

Set `standard_layers=False` (CLI `--keep-layers`) to keep the original PDF layer names. Text that fails recognition is written in **red (ACI 1)** with `?` placeholders for undecoded glyphs — filter by color in CAD to locate and correct them manually; the conversion stats JSON reports the count as `unrecognized_texts`.

### Environment Variables and GUI Settings

- `STANDARD_LAYERS`: Set to `0` to disable standard-layer grouping by default.
- `LAYER_NAMING`: Default standard-layer naming (`zh` / `en` / `bilingual`).

- `DXF_LWPOLYLINE`: Set to `1`, `true`, or `yes` to enable `LWPOLYLINE` output by default.
- `PDF2CAD_SMOKE_PDF`: Optional path to a sample drawing used by `packaging/build_exe.py` for end-to-end smoke testing.
- `~/.pdf2cad/gui.json`: Stores GUI preferences such as the selected interface language (`Language` menu, Simplified Chinese by default).

### Building the Windows Executable

```bash
python -m venv .venv-build
.venv-build\Scripts\python -m pip install -r requirements.txt pyinstaller
.venv-build\Scripts\python packaging\build_exe.py
```

This produces a standalone onedir bundle at `dist/PDF2CAD/PDF2CAD.exe` (around 200–300 MB including PySide6 and OCR models) that runs without Python installed. `build_exe.py` also supports `--check` (environment check only) and `--clean-only`.

### Development Checks

```bash
python -m pyflakes pdf2cad app.py
python -m pdf2cad --version
```

## Community & Support

- Source repository and issue tracker: [zly258/PDF2CAD](https://github.com/zly258/PDF2CAD)
- Gitee mirror: [zhangly258/PDF2CAD](https://gitee.com/zhangly258/PDF2CAD) (better access in China)
- Author: [zly258](https://github.com/zly258)
- Sponsor: [爱发电 (Afdian)](https://ifdian.net/order/create?user_id=3db8e630e6dc11f1b37452540025c377)

## 启动提示、更新与赞助

- **下载渠道**：[GitHub Releases](https://github.com/zly258/PDF2CAD/releases)（主）｜ [Gitee 镜像](https://gitee.com/zhangly1403/PDF2CAD) ｜ [百度网盘（提取码 dnwm）](https://pan.baidu.com/s/{1iJSH0z4QNAA484NPdoNZqA}?pwd=dnwm)
- **问题反馈**：[zhangly1403@qq.com](mailto:zhangly1403@qq.com)
- **赞助支持**：支付宝扫码赞助（程序内「关于」窗口展示二维码）｜ [爱发电](https://ifdian.net/order/create?user_id=3db8e630e6dc11f1b37452540025c377)
- **启动提示规则**：首次启动显示赞助提示，之后每 7 天最多一次；勾选「不再显示赞助提示」仅关闭赞助提示，更新提示仍会正常显示；可在「关于」窗口中重新开启自动提示，或点击「立即检查更新」手动检查；断网/超时静默跳过，仅请求 GitHub Release API，无遥测。

## License

This project is licensed under the [GNU General Public License v3.0 (GPL-3.0)](./LICENSE).

Copyright (C) 2026 zhangly1403 <zhangly1403@gmail.com>
