# PDF2CAD · 10-minute quick start

[简体中文](QUICKSTART.md) · [Home](../README.en.md) · [Windows portable download](https://github.com/zly258/PDF2CAD/releases/latest)

Convert plot-generated vector PDFs into editable DXF, retaining lines, arcs, text and native dimensions where recognition succeeds. This is not a general scanned-image-to-CAD tool. Download and large-drawing conversion times are not included.

## 0–2 minutes: download and prepare a drawing

1. Download the Windows portable package from [Latest Release](https://github.com/zly258/PDF2CAD/releases/latest); extract it completely and launch `PDF2CAD.exe`. No separate Python installation is required.
2. Download and extract the [real equipment assembly case](showcase/tensile/MET-PMC-200.zip). Use the original PDF as input; keep the included converted DXF and validation report for comparison.
3. For your own PDF, zoom in to inspect the lines and text. Vector linework generally stays sharp; scanned raster-only pages are outside the current engine's scope.

<p align="center"><img src="gui_main_en.png" width="800" alt="Actual PDF2CAD English main window"></p>

## 2–5 minutes: add, configure and convert

1. Drag the original PDF into the main window or add a file/folder using the controls.
2. Open Settings and check the output location, layer naming, DXF format and scale. Start with defaults and automatic scale detection; specify a manual scale only when the intended scale is known.
3. Click Start Conversion and wait for completion. Review the report and output status. The GUI writes timestamped DXF files to the source or selected directory; multi-page PDFs are split by page, avoiding overwriting prior results.

<p align="center"><img src="gui_settings_en.png" width="800" alt="Actual PDF2CAD English settings window"></p>

## 5–8 minutes: inspect your result in CAD

1. Open the new DXF in AutoCAD or a compatible DXF application, side by side with the original PDF.
2. Check outlines, holes, arcs and all views. Measure at least two known dimensions in different directions using `DIST`; confirm scale before editing. If necessary, adjust the scale and reconvert.
3. Check whether DIMENSION and TEXT entities are editable, and compare text, marks, technical notes, dimensions and arrows. Red `?` characters indicate unrecognized text, but are not a complete error inventory.
4. Compare the existing equipment example: the MET-PMC-200 moving crosshead assembly conversion produced **10 native dimensions, 239 editable text entities and zero DXF structural audit errors**. These are recorded results for that specific conversion, not fixed expected counts for all drawings.

<p align="center"><img src="showcase/tensile/MET-PMC-200-comparison-en.jpg" width="800" alt="Actual original PDF and converted DXF comparison for the moving crosshead assembly"></p>

Original drawing by Diego Víctor Saavedra Ravier, hardware license CERN-OHL-S-2.0. See [source, license and verification](showcase/tensile/README.md). A clean DXF audit is not a guarantee of complete recognition; native tables, some text and embedded raster images may not be reconstructed.

## 8–10 minutes: batch conversion and handoff

- Add a folder of PDFs, confirm the destination, then run batch conversion.
- To automate it in a Python environment with source dependencies installed, run `python -m pdf2cad drawing.pdf -o out.dxf` or `python -m pdf2cad drawing_dir -o out_dir`.
- Keep the source PDF, output DXF and verification results. Before manufacturing or project handoff, an engineer must inspect dimensions, symbols, view scale and omissions.

Next: [CLI and Python API](CLI_AND_API.en.md) · [Configuration and packaging](PACKAGING.en.md) · [More reproducible cases](showcase/README.md).
