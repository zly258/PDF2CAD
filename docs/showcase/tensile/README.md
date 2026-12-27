# 真实设备图纸转换案例 / Real equipment drawing conversion

**来源 / Source:** Diego Víctor Saavedra Ravier, *Tensile testing machine for plastics (ASTM D638)*, 2025, UTN FR Chubut. The upstream author released the hardware and its technical drawings under CERN-OHL-S-2.0; see the [source repository and complete design files](https://github.com/diegura386/tensile-testing-machine-astm-d638/tree/acf92e4ea1bf28c3c9a54b22e2deef88093a41d9) and [license](LICENSE-CERN-OHL-S-2.0.txt). These third-party drawings, converted DXF derivatives and drawing comparison images remain under that hardware license, not the PDF2CAD software license. No endorsement is implied.

原始工程图来自上述开源设备项目，原作者及图纸标题栏保留不变；在 PDF2CAD v1.1.7 的未修改引擎上直接转换，之后通过 ezdxf 读取 DXF 并绘制预览，未手工修补或重绘。压缩包保留原始 PDF、实际 DXF、验证 JSON 和许可文件。转换日期：2026-12-27。

The source PDF files are unchanged; conversion and preview rendering are the only modifications, dated 2026-12-27. Engine source commit: `5cf09951202473d60126bda4c17768fe89ed86ca`. The original PDF drawings and complete hardware source remain available at the pinned upstream link above.

## 实测 / Results

| Source drawing | DXF DIMENSION | DXF TEXT | DXF audit errors/fixes |
|---|---:|---:|---:|
| MET-PMC-200 moving crosshead assembly / 移动横梁总成 | 10 | 239 | 0 / 0 |
| MET-PMP-303 grip pivot / 夹具枢轴 | 12 | 157 | 0 / 0 |

- [MET-PMC-200: original PDF, actual DXF, and validation](MET-PMC-200.zip) · [upstream PDF](https://github.com/diegura386/tensile-testing-machine-astm-d638/blob/acf92e4ea1bf28c3c9a54b22e2deef88093a41d9/hardware/drawings/mechanical/MET-PMC-200%20CONJUNTO%20TRAVESA%C3%91O%20MOVIL/MET-PMC-200.pdf)
- [MET-PMP-303: original PDF, actual DXF, and validation](MET-PMP-303.zip) · [upstream PDF](https://github.com/diegura386/tensile-testing-machine-astm-d638/blob/acf92e4ea1bf28c3c9a54b22e2deef88093a41d9/hardware/drawings/mechanical/MET-PMC-300%20CONJUNTO%20MORDAZA/MET-PMP-303.pdf)

[中文总成对比](MET-PMC-200-comparison-zh.jpg) · [English assembly comparison](MET-PMC-200-comparison-en.jpg)

[中文零件对比](MET-PMP-303-comparison-zh.jpg) · [English part comparison](MET-PMP-303-comparison-en.jpg)

## Limitations / 测试边界

- The DXF audit confirms readable file structure, not complete drawing recognition or manufacturing accuracy.
- Original vector linework, text, and many annotations are retained; native dimension entity counts do not imply every original dimension was correctly recognized. The comparison visibly shows some shifted/duplicated annotation labels; BOM tables were not rebuilt as native table objects.
- Embedded raster preview in MET-PMP-303 was not converted (only vector PDF geometry is supported).
- PDF2CAD 的实际 DXF 能回读，但存在部分尺寸文字位置变化、重复或未还原的标注，明细表尚未转换为原生表格对象。MET-PMP-303 的嵌入彩色位图未转换，符合当前矢量转换范围。不能据此直接用于制造，必须人工审图。

Reproduce using the original PDF extracted from the ZIP, from the PDF2CAD root:

```bash
python -c "from pdf2cad.core.converter import convert_any_to_dxf; print(convert_any_to_dxf('MET-PMC-200.pdf','MET-PMC-200.dxf'))"
```
