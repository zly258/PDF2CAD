# PDF2CAD CLI & Python API

[简体中文](./CLI_AND_API.md) | [Back to README](../README.en.md)

## Commands and CLI Options

If installed as a package (`pip install -e .`), the `pdf2cad` and `pdf2cad-gui` console entry points are also available in addition to `python -m pdf2cad`.

```bash
# Single file with explicit output path
python -m pdf2cad drawing.pdf -o out.dxf

# Batch conversion for a directory (appends a shared YYYYMMDD_HHMMSS timestamp suffix)
python -m pdf2cad drawing_dir -o out_dir

# Select DXF version (default AC1032 AutoCAD 2018; optional AC1015 / AC1009)
python -m pdf2cad drawing.pdf -o out.dxf --dxf-version AC1032

# Convert only selected page(s) of a multi-page PDF (one DXF per page with a _pN suffix; others skipped)
python -m pdf2cad drawing.pdf -o out.dxf --pages 2   # writes out_p2.dxf only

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
| `--pages` | *(all pages)* | Page number(s) to convert in a multi-page PDF (1-based), e.g. `2`, `1,3`, `1,3-5`; each selected page is written as a separate DXF file with a `_pN` suffix, and other pages are skipped. |
| `--dxf-version` | `AC1032` | Target DXF version: `AC1032` (default, AutoCAD 2018 UTF-8), `AC1015` (R2000), or `AC1009` (legacy R12). |
| `--lwpolyline` | `True` | Explicitly enable `LWPOLYLINE` (enabled by default in modern DXF; kept for legacy scripts). |
| `--keep-layers` | `False` | Keep the original PDF layer names; by default entities are grouped into four standard layers (text / dimension / contour / frame). |
| `--layer-naming` | `zh` | Naming of the standard layers: `zh` (Chinese), `en` (English), or `bilingual`. |
| `--gui` | `False` | Force launching the PySide6 GUI. |
| `-v`, `--version` | — | Print version and copyright information. |

### Output Naming

In GUI and batch CLI modes, all files converted in one run share a single timestamp suffix (`<name>_YYYYMMDD_HHMMSS.dxf`), written next to each source file (or inside `-o` when an output directory is specified) so repeated runs do not overwrite earlier outputs.

Multi-page PDFs are split into one file per page by default: single-page PDFs use `<name>_YYYYMMDD_HHMMSS.dxf`; multi-page PDFs use `<name>_p<page>_YYYYMMDD_HHMMSS.dxf` (e.g. `drawing_p2_20261225_090000.dxf`); with explicit `-o out.dxf` the outputs are `out_p1.dxf`, `out_p2.dxf`, etc.

## Python API

```python
import pdf2cad

cfg = pdf2cad.EngineConfig()
stats = pdf2cad.convert_any_to_dxf("drawing.pdf", "out.dxf", config=cfg)
print(stats)
```

Public entry points exported by `pdf2cad`:

- `EngineConfig`: Dataclass for `standard_layers`, `layer_naming`, `user_scale`, `dxf_version`, `use_lwpolyline`, `shx_text_fidelity`, `pages`, and `output_dir`.
- `convert_any_to_dxf(input_path, output_dxf_path, config=None)`: Only accepts `.pdf` inputs (printed vector PDFs); other extensions raise a clear error.
- `convert_pdf_to_dxf(pdf_path, out_dxf_path, config=None)`: Vector PDF pipeline. Raises an error when a page contains no vector content (scanned PDF).
