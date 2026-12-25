# PDF2CAD 配置与打包

[English](./PACKAGING.en.md) | [返回 README](../README.md)

### 内置文字识别

内置 RapidOCR（ONNX Runtime，完全离线），PP-OCRv4 模型随包分发，无需任何配置。纯数字与工程单线字形优先由内置几何拓扑解析器直接识别，无需调用 OCR 模型。如需接入其他 OCR 引擎，开发者直接修改 `pdf2cad/ocr/recognizer.py` 扩展识别链路。

### 标准图层与人工校正

默认（`standard_layers=True`）将全部图元归入四个标准图层，命名可选（`layer_naming`：`zh` / `en` / `bilingual`）：

| 图层（中文） | 图层（英文） | 颜色 | 内容 |
|---|---|---|---|
| 文字 | TEXT | 绿 | 独立文字、表格文字 |
| 标注 | DIM | 黄 | 尺寸标注、引线、形位公差 |
| 轮廓 | CONTOUR | 白 | 零件轮廓、直线、圆、圆弧、填充 |
| 图框 | FRAME | 白 | 标题栏与图幅边框 |

设 `standard_layers=False`（CLI `--keep-layers`）可保留 PDF 原始图层名。识别失败（拓扑解码含未识别字形且 OCR 无结果）的文字以**红色（ACI 1）**写入，未识别字形以 `?` 占位——在 CAD 中按颜色筛选即可定位并人工校正；转换统计 JSON 中以 `unrecognized_texts` 字段给出数量。

### 环境变量与界面配置

- `STANDARD_LAYERS`：设为 `0` 时默认关闭标准图层分组。
- `LAYER_NAMING`：标准图层命名默认值（`zh` / `en` / `bilingual`）。

- `DXF_LWPOLYLINE`：设为 `1`、`true` 或 `yes` 时默认启用 `LWPOLYLINE` 输出。
- `PDF2CAD_SMOKE_PDF`：可选，指定 `packaging/build_exe.py` 打包后进行端到端冒烟测试的示例图纸路径。
- `~/.pdf2cad/gui.json`：记录图形界面偏好，包括界面语言（`Language` 菜单，默认简体中文）。

### 打包 Windows 可执行程序

```bash
python -m venv .venv-build
.venv-build\Scripts\python -m pip install -r requirements.txt pyinstaller
.venv-build\Scripts\python packaging\build_exe.py
```

构建产物位于 `dist/PDF2CAD/PDF2CAD.exe`（单目录分发，含 PySide6 与 OCR 模型约 200–300 MB），目标机无需安装 Python 即可双击运行。`build_exe.py` 同时支持 `--check`（仅环境体检）与 `--clean-only`（仅清理构建产物）。

### 开发检查

```bash
python -m pyflakes pdf2cad app.py
python -m pdf2cad --version
```
