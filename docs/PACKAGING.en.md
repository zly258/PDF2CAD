# PDF2CAD Configuration & Packaging

[简体中文](./PACKAGING.md) | [Back to README](../README.en.md)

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
