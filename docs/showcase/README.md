# Reproducible vector PDF conversion / 矢量 PDF 转换示例

This is an original, synthetic engineering drawing, not a customer drawing. The plate includes a central opening, eight holes, two slots, and three orthographic views.

- [Input PDF](mounting-plate.pdf)
- [Actual output DXF](mounting-plate.dxf)
- [Generator](generate_sample.py)
- Engine: unmodified PDF2CAD v1.1.7, main commit `5cf09951202473d60126bda4c17768fe89ed86ca`, default EngineConfig.
- Independent ezdxf readback: 12 LINE, 9 CIRCLE, 8 ARC, 4 LWPOLYLINE, 4 TEXT; audit found zero errors and zero fixes.
- The preview uses PyMuPDF for the source and ezdxf for the actual DXF.

Run from the repository root, with reportlab, pypdf, and ezdxf installed in addition to the engine dependencies:

```bash
python docs/showcase/generate_sample.py
python -c "from pdf2cad.core.converter import convert_any_to_dxf; print(convert_any_to_dxf('docs/showcase/mounting-plate.pdf','docs/showcase/mounting-plate.dxf'))"
```

**Scope and limitations:** the generator serializes standard PDF operators individually using pypdf, producing a controlled fixture. An initial ReportLab compact-stream version yielded editable text but omitted the geometry. The normalized input above converted successfully; compact-stream parsing needs separate regression coverage. This fixture does not test scanned drawings, OCR, native dimension recognition, arbitrary PDF encodings, or AutoCAD visual fidelity. Verify dimensions and symbols before using any converted drawing for manufacture.

中文：本案例为原创合成工程图，使用正常的逐行 PDF 算子序列作为受控测试输入，真实运行原转换引擎，并通过 ezdxf 回读；最初紧凑式 ReportLab 流只输出文字，未保留几何，因此不能把该示例视为所有 PDF 都可正确转换的证明。本案例未验证扫描图、OCR、原生尺寸识别或 AutoCAD 真机显示。
