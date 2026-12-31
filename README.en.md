<h1 align="center">PDF2CAD</h1>

<p align="center"><b>Recover editable DXF drawings when the original DWG is unavailable: vector PDF conversion with native dimensions, engineering text and symbol blocks, plus batch processing. Not for scans.</b></p>

<p align="center">
  <a href="./README.md">简体中文</a> | <a href="./README.en.md">English</a>
</p>

<p align="center">
  <a href="https://github.com/zly258/PDF2CAD/releases/latest"><img src="https://img.shields.io/github/v/release/zly258/PDF2CAD?style=flat-square&color=F59E0B&label=Release" alt="Latest Release"></a>
  <img src="https://img.shields.io/badge/Python-3.9%2B-3776AB?style=flat-square" alt="Python 3.9+">
  <img src="https://img.shields.io/badge/Platform-Windows%2010%2F11-4B5563?style=flat-square" alt="Windows 10/11">
  <img src="https://img.shields.io/badge/GUI-PySide6-41CD52?style=flat-square" alt="PySide6">
  <a href="./LICENSE"><img src="https://img.shields.io/badge/License-GPL--3.0-22C55E?style=flat-square" alt="License: GPL-3.0"></a>
</p>

<p align="center"><a href="./docs/images/social-preview-en.png"><img src="./docs/images/social-preview-en.png" width="820" alt="Actual PDF2CAD conversion from a vector drawing to native DXF geometry"></a></p>

<p align="center"><b><a href="./docs/QUICKSTART.en.md">10-minute quick start</a></b></p>

<p align="center"><b><a href="https://github.com/zly258/PDF2CAD/releases/latest">Download for Windows</a> · <a href="./docs/showcase/">Try a real conversion sample</a> · <a href="./docs/CLI_AND_API.en.md">CLI and Python API</a></b></p>

Recover editable CAD geometry from a printed or exported **vector PDF** when the original DWG is unavailable. PDF2CAD supports batch conversion, engineering text and geometry reconstruction, and a bilingual desktop UI.

**Not a scanner-to-CAD tool:** scanned PDF and JPG/PNG input are not supported. Check dimensions, text, and symbols before using recovered drawings for engineering.

**[Real engineering drawing validation](./docs/VALIDATION_REPORT.en.md)**: nine public DTU manufacturing drawings, 18 pages, 57 native dimensions with source numeric labels and no blank labels. Includes actual PDF/DXF details, per-dimension measurements, performance and failed cases. Not a manufacturing accuracy certification.

**[Chinese engineering drawing validation](./docs/CHINESE_VALIDATION.en.md)**: genuine machining, harness, circuitry and site plans, resource-aware CID text recovery, read-back and legacy-format checks.

**[Chinese mechanical and electrical retest](./docs/CHINESE_DETAIL_VALIDATION.en.md)**: real fabrication, harness and electrical drawings; oblique lettering, outline-only text and native dimension diagnostics.

**[Complex Chinese engineering drawing validation](./docs/COMPLEX_CHINESE_VALIDATION.en.md)**: complete steelwork and pump-station drawings, equipment sections; measured large-sheet performance and annotation limits.

**[Embedded font and CNC drawing validation](./docs/FONT_RECOVERY_VALIDATION.en.md)**: source-backed Unicode recovery for actual pump-station electrical drawings, specification punctuation and outline-dimension consistency, with open CNC manufacturing drawing read-back and comparison.

**[Complex drawing dimension and performance validation](./docs/OUTLINE_DIMENSION_VALIDATION.en.md)**: 16 actual sheets; 34 unverified candidates retained as source geometry, seven numeric disagreements removed from native dimensions. Exact block indexing reduces elapsed time by 59.2% on one dense sheet, with identical output bytes.

**[Native dimension association and multi-page scaling](./docs/METRIC_VALIDATION.en.md)**: actual PV drawing label-association corrections, per-page measurement-factor isolation, 10 engineering files/16 pages with independently measured dimensions and honest fallback.

**[Color, layer and dense-drawing fidelity verification](./docs/FIDELITY_VALIDATION.en.md)**: actual source RGB restored, Illustrator layer preservation, dense schematic speed and independently verified geometry/labels; 13 new full-source documents and honest hybrid-raster limitations.

[Cross-industry validation](./docs/INDUSTRY_VALIDATION.en.md): genuine engineering/open-hardware PDFs including architecture, industrial wiring/pneumatics, P&ID references, machining and robotics; independent DXF audit, comparisons and limitations.
## Real conversion: a plastics tensile testing machine

Actual engineering drawings from [Diego Víctor Saavedra Ravier’s open-hardware ASTM D638 tensile testing machine](https://github.com/diegura386/tensile-testing-machine-astm-d638) (CERN-OHL-S-2.0). The downloadable samples below were converted from the original PDFs and read back independently in ezdxf; see the [validation report](./docs/VALIDATION_REPORT.en.md) for the current code results.

**Moving crosshead assembly (MET-PMC-200):** exploded and orthographic views, section views, callouts, text and bill of materials.

<p align="center"><a href="./docs/showcase/tensile/MET-PMC-200-comparison-en.jpg"><img src="./docs/showcase/tensile/MET-PMC-200-comparison-en.jpg" width="820" alt="Original equipment assembly PDF versus actual generated DXF"></a></p>

**Grip pivot detail (MET-PMP-303):** dimensional, sectional and isometric views.

<p align="center"><a href="./docs/showcase/tensile/MET-PMP-303-comparison-en.jpg"><img src="./docs/showcase/tensile/MET-PMP-303-comparison-en.jpg" width="820" alt="Original dimensioned part PDF versus actual generated DXF"></a></p>

[Download original PDFs and actual DXFs: assembly](./docs/showcase/tensile/MET-PMC-200.zip) · [Detail](./docs/showcase/tensile/MET-PMP-303.zip) · [Source, license, reproducibility and limitations](./docs/showcase/tensile/README.md).

Both DXF audits reported zero errors. Some annotations are shifted or incomplete, tables were not reconstructed as native table objects, and the embedded raster preview of the part was excluded. Audit is not proof of dimensional or manufacturing accuracy.

## Standard drawing conversion: Queensland access chamber (outlined text)

Below is an actual conversion of standard drawing SD1307 "Cast in situ details for 1050 to 2100 diameter roadway type access chamber" from the Queensland Department of Transport and Main Roads, Australia. The drawing's text is outlined (no text layer); PDF2CAD converted it and ezdxf read it back with 9,588 entities, 29 native `DIMENSION` entities and 53 `TEXT` entities, plot scale detected by voting, zero audit errors.

<p align="center"><a href="./docs/showcase/queensland-sd1307-comparison-en.svg"><img src="./docs/showcase/queensland-sd1307-comparison-en.svg" width="820" alt="Queensland SD1307 access chamber standard drawing: original PDF versus DXF converted by PDF2CAD"></a></p>

Original drawing © The State of Queensland (Department of Transport and Main Roads), used under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/); [source](https://www.tmr.qld.gov.au/_/media/busind/techstdpubs/specifications-and-drawings/standard-drawings-roads/roadworks-drainage-culverts-and-geotechnical/sd1307.pdf?rev=43d9ac4c58a8496aaaff330851327dd3&sc_lang=en&extension=pdf&size=459052&hash=82F2D02D4FBEFD700B9EC5893A0F360C). Results vary by drawing type: outlined text, mixed raster/vector and scanned drawings behave differently. Always review dimensions and text before engineering use.

## Desktop interface

| Main window | Conversion settings |
|---|---|
| [<img src="./docs/images/readme-preview/gui_main_en.png" width="340" alt="Main window">](./docs/gui_main_en.png) | [<img src="./docs/images/readme-preview/gui_settings_en.png" width="340" alt="Settings">](./docs/gui_settings_en.png) |

## Highlights

| Capability | Value |
|---|---|
| Chinese & engineering symbols without mojibake | Outputs AutoCAD 2018 (`AC1032`) UTF-8 DXF with `txt.shx` / `gbcbig.shx`, escaping non-GB2312 chars as `\U+XXXX`. |
| Native dimensions & symbols | Rebuilds linear, aligned, diameter and angular `DIMENSION` entities, plus welds, leaders, slopes, elevations, roughness, FCF, datums, tables and `HATCH_REGION` hatches. |
| Accurate geometry fitting & block reuse | Fits true circles, arcs, fillets and intersections; SVD centerline/arc reconstruction; normalizes repeated symbols into reusable `INSERT` blocks. |
| Built-in OCR & SHX topology | Numeric and single-line engineering glyphs use the built-in topology engine, falling back to offline RapidOCR with no extra setup. |
| Standard layers & review marking | Entities are assigned to text/dimension/contour/frame layers (zh/en/bilingual naming); unrecognized text is marked with red `?`. |
| Bilingual desktop UI & CLI | PySide6 native UI (Chinese/English, drag & drop, auto update check) + batch CLI + Python API. |

## Architecture

Entry points (`pdf2cad.cli` and `pdf2cad.ui`) call the engine only through `core.converter.convert_any_to_dxf`; `core/`, `ocr/` and CLI paths never import `PySide6`.

```mermaid
flowchart TB
    Input["Vector PDF"]
    Entry["Desktop UI / CLI"]
    Parse["Vector geometry and text"]
    Features["Dimensions and blocks"]
    Writer["DXF writer / GBK / SHX"]
    Output["Editable DXF"]
    Entry --> Input
    Input --> Parse
    Parse --> Features
    Features --> Writer
    Writer --> Output
```

- `pdf2cad/core/`: conversion engine (`config.py`, `encoding.py`, `geometry.py`, `text_extract.py`, `annotations.py`, `contour.py`, `blocks.py`, `vector_pdf.py`, `dxf_writer.py`, `converter.py`).
- `pdf2cad/ocr/`: `recognizer.py` (built-in RapidOCR and SHX topology parser).
- `pdf2cad/ui/`: PySide6 UI (`app.py`, `dialogs.py`, `updater.py`, `i18n.py`, `helpers.py`, `convert_api.py`, `startup_notice.py`, `light_theme.py`).
- `packaging/`: PyInstaller build script, spec and runtime hook.

## Quick Install

**Option 1: Windows portable package (recommended)**

Download `PDF2CAD-<version>-win64.7z` from [GitHub Releases](https://github.com/zly258/PDF2CAD/releases/latest), extract and run `PDF2CAD.exe` (no Python required).

**Option 2: From source**

```bash
git clone https://github.com/zly258/PDF2CAD.git
cd PDF2CAD
pip install -r requirements.txt
python app.py             # GUI
python -m pdf2cad --help  # CLI
```

**Requirements**: Python 3.9+; Windows 10/11 (portable build needs no Python).

**Downloads**: [GitHub Releases](https://github.com/zly258/PDF2CAD/releases/latest) (primary) | [Baidu Netdisk (code `dnwm`)](https://pan.baidu.com/s/1iJSH0z4QNAA484NPdoNZqA?pwd=dnwm) | [Gitee mirror](https://gitee.com/zhangly258/PDF2CAD)

## Quick Start

1. Launch `PDF2CAD` and drag printed vector PDFs into the list (or use Add Files / Add Folder).
2. Open Settings to adjust drawing scale, DXF version, standard layers and SHX fidelity mode.
3. Click Start Conversion to produce `.dxf` files next to the inputs; unrecognized text is marked red `?` for manual review.
4. For batch processing, use the CLI as documented in [docs/CLI_AND_API.en.md](./docs/CLI_AND_API.en.md).

## Common Commands

| Task | Command |
|---|---|
| Single file | `python -m pdf2cad input.pdf -o out.dxf` |
| Batch folder | `python -m pdf2cad -i input_dir -o output_dir` |
| Launch GUI | `python app.py` or `python -m pdf2cad --gui` |
| Version | `python -m pdf2cad --version` |

Full options, Python API and packaging: [docs/CLI_AND_API.en.md](./docs/CLI_AND_API.en.md), [docs/PACKAGING.en.md](./docs/PACKAGING.en.md).

## Documentation

| Topic | Content | Link |
|---|---|---|
| CLI & Python API | All options, output naming rules, Python examples | [docs/CLI_AND_API.en.md](./docs/CLI_AND_API.en.md) / [中文](./docs/CLI_AND_API.md) |
| Configuration & packaging | Built-in OCR, standard layers, env vars, PyInstaller build | [docs/PACKAGING.en.md](./docs/PACKAGING.en.md) / [中文](./docs/PACKAGING.md) |
| Release notes | Version history | [release/notes.md](./release/notes.md) |

## Sponsor

If this tool is useful, consider sponsoring the author to support ongoing maintenance. **Completely voluntary; no features are locked.**

[View sponsors and acknowledgments](./docs/SPONSORS.md)

<p align="center">
  <img src="./docs/images/alipay_qr.png" width="150" alt="Scan with Alipay to sponsor">
</p>
<p align="center"><b>Scan with Alipay to sponsor</b> | <a href="https://ifdian.net/order/create?user_id=3db8e630e6dc11f1b37452540025c377">Sponsor via Afdian</a></p>

- **Feedback**: [zhangly1403@qq.com](mailto:zhangly1403@qq.com) | [GitHub Issues](https://github.com/zly258/PDF2CAD/issues)
- **Startup notice rules**: The sponsor prompt appears on first launch and at most once every 7 days. The "Don't show sponsor prompt again" checkbox only hides sponsor prompts; update notices still appear. Re-enable prompts or check manually in the About window. Only the GitHub Release API is requested; no telemetry.

## License

Licensed under the [GNU General Public License v3.0 (GPL-3.0)](./LICENSE).

Copyright (C) 2026 zhangly1403 <zhangly1403@qq.com>
