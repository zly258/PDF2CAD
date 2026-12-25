# PDF2CAD 命令与 Python API

[English](./CLI_AND_API.en.md) | [返回 README](../README.md)

## 命令与 CLI 参数

通过 `pip install -e .` 安装后，除 `python -m pdf2cad` 外，还可直接使用 `pdf2cad` 与 `pdf2cad-gui` 命令入口。

```bash
# 单文件转换（显式指定输出路径）
python -m pdf2cad drawing.pdf -o out.dxf

# 目录批量转换（自动附加同一批次 YYYYMMDD_HHMMSS 时间戳后缀）
python -m pdf2cad drawing_dir -o out_dir

# 指定输出 DXF 版本（默认 AC1032 AutoCAD 2018，可选 AC1015 / AC1009）
python -m pdf2cad drawing.pdf -o out.dxf --dxf-version AC1032

# 多页 PDF 只转换指定页（每页输出独立文件并加 _pN 后缀；支持 2、1,3、1,3-5）
python -m pdf2cad drawing.pdf -o out.dxf --pages 2   # 生成 out_p2.dxf，其余页不转换

# 保留 PDF 原始图层名（默认按 文字/标注/轮廓/图框 标准图层输出）
python -m pdf2cad drawing.pdf -o out.dxf --keep-layers

# 标准图层使用英文命名（或双语）
python -m pdf2cad drawing.pdf -o out.dxf --layer-naming en

```

| 参数 | 默认值 | 说明 |
|---|---|---|
| `input` | *(无)* | 输入打印版 PDF 路径或目录；不提供时启动图形界面。 |
| `-o`, `--output` | *(无)* | 输出 `.dxf` 文件路径（单文件）或输出目录（批量）。 |
| `--scale` | `None` | 手动指定比例（毫米/磅）；留空时依据尺寸标注自动 1:1 标定。 |
| `--pages` | *(全部页)* | 多页 PDF 指定要转换的页码（1 起始），如 `2`、`1,3`、`1,3-5`；每个选中页输出一个独立 DXF（文件名加 `_pN` 后缀），其余页不转换。 |
| `--dxf-version` | `AC1032` | 输出 DXF 版本：`AC1032`（默认，AutoCAD 2018 UTF-8）/ `AC1015`（R2000）/ `AC1009`（旧版 R12）。 |
| `--lwpolyline` | `True` | 显式启用 `LWPOLYLINE`（现代 DXF 默认已启用，保留用于兼容旧脚本）。 |
| `--keep-layers` | `False` | 保留 PDF 原始图层名；默认将图元归入文字/标注/轮廓/图框四个标准图层。 |
| `--layer-naming` | `zh` | 标准图层命名：`zh` 中文 / `en` 英文 / `bilingual` 双语。 |
| `--gui` | `False` | 强制启动 PySide6 图形界面。 |
| `-v`, `--version` | — | 输出版本号与版权信息。 |

### 输出命名规则

在图形界面和命令行批量模式下，同一次转换的所有输出共用同一个时间戳后缀（`<原文件名>_YYYYMMDD_HHMMSS.dxf`），默认写入各自原图所在目录（或在指定 `-o` 目录时写入该目录），避免重复转换互相覆盖。

多页 PDF 默认按页拆分为独立文件：单页 PDF 输出 `<原文件名>_YYYYMMDD_HHMMSS.dxf`；多页 PDF 输出 `<原文件名>_p<页码>_YYYYMMDD_HHMMSS.dxf`（如 `图纸名_p2_20261225_090000.dxf`），显式 `-o out.dxf` 时对应生成 `out_p1.dxf`、`out_p2.dxf`。

## Python API

```python
import pdf2cad

cfg = pdf2cad.EngineConfig()
stats = pdf2cad.convert_any_to_dxf("drawing.pdf", "out.dxf", config=cfg)
print(stats)
```

`pdf2cad` 导出的公开接口：

- `EngineConfig`：配置数据类，包含 `standard_layers`、`layer_naming`、`user_scale`、`dxf_version`、`use_lwpolyline`、`shx_text_fidelity`、`pages` 与 `output_dir`。
- `convert_any_to_dxf(input_path, output_dxf_path, config=None)`：仅接受 `.pdf` 输入（打印版矢量 PDF）；其他扩展名抛出明确错误。
- `convert_pdf_to_dxf(pdf_path, out_dxf_path, config=None)`：矢量 PDF 转换入口。页面无矢量内容（扫描版）时抛出错误。
