<h1 align="center">PDF2CAD</h1>

<p align="center">将打印版（矢量）PDF 工程图纸转换为可编辑 CAD (DXF)，自动重建原生尺寸标注、符号块并支持 GBK/SHX 国标字库。仅支持打印版 PDF，不支持扫描版与图片。</p>

<p align="center">
  <a href="./README.zh-CN.md">English</a> | <b>简体中文</b>
</p>

<p align="center">
  <img src="https://img.shields.io/badge/Python-3.9%2B-3776AB?style=flat-square" alt="Python 3.9+"> <img src="https://img.shields.io/badge/Platform-Windows%2010%2F11-4B5563?style=flat-square" alt="Platform: Windows 10/11"> <img src="https://img.shields.io/badge/Version-1.1.6-F59E0B?style=flat-square" alt="Version 1.1.6"> <a href="./LICENSE"><img src="https://img.shields.io/badge/License-GPL--3.0-22C55E?style=flat-square" alt="License: GPL-3.0"></a>
</p>

PDF2CAD 可将打印或导出的矢量 PDF 转换为可编辑的标准 DXF 文件，自动还原尺寸标注、工程符号、表格与几何轮廓。不支持扫描版 PDF 与图片输入——输入必须含矢量内容。项目将 PySide6 原生桌面界面（`pdf2cad.ui`）与转换引擎（`pdf2cad.core`、`pdf2cad.ocr`）彻底解耦，既可作为独立 Python 库与命令行工具使用，也支持一键打包为 Windows 独立可执行程序。

## 界面截图

<table>
  <tr>
    <td><img src="docs/gui_main_zh.png" alt="主界面（简体中文）" width="420"></td>
    <td><img src="docs/gui_settings_zh.png" alt="转换参数设置（简体中文）" width="420"></td>
  </tr>
  <tr>
    <td align="center">主界面（简体中文）</td>
    <td align="center">转换参数设置（简体中文）</td>
  </tr>
  <tr>
    <td><img src="docs/gui_main_en.png" alt="Main window (English)" width="420"></td>
    <td><img src="docs/gui_settings_en.png" alt="Conversion settings (English)" width="420"></td>
  </tr>
  <tr>
    <td align="center">Main window (English)</td>
    <td align="center">Conversion settings (English)</td>
  </tr>
</table>

## 核心亮点

| 核心能力 | 实际价值 |
|---|---|
| 中文与工程符号防乱码 | 默认输出 AutoCAD 2018（`AC1032`）UTF-8 DXF，绑定 `txt.shx` / `gbcbig.shx` 国标双字库，GB2312 范围外字符自动转义为 `\U+XXXX`。 |
| 原生标注与工程符号重建 | 重建线性、对齐、直径、角度 `DIMENSION` 实体，以及焊缝、引出、坡度、标高、粗糙度、形位公差框 (FCF)、基准、工程表格、标题栏与 `HATCH_REGION` 剖面填充。 |
| 高精度几何拟合与块复用 | 拟合真圆、圆弧、倒圆角与相贯线，基于 SVD 点云重建中心线与圆弧，并对重复符号块归一化后以 `INSERT` 实例化复用。 |
| 内置 OCR 与 SHX 拓扑解析 | 纯数字与单线工程字形优先走内置几何拓扑引擎解析，复杂字形兜底走内置离线 RapidOCR，完全无需配置。 |
| 标准图层与人工校色 | 图元自动归入四个标准图层（文字/标注/轮廓/图框，支持中/英/双语命名）；识别不出的文字以红色 `?` 占位输出，便于人工校正。 |
| 双语桌面界面与命令行 | 提供支持拖拽与自动检查更新的 PySide6 原生风格界面（简体中文（默认）/ 英文，配置保存在 `~/.pdf2cad/gui.json`），同时提供命令行批量处理与 Python API。 |

## 核心优势：尺寸、文字、填充

PDF2CAD 的差异化能力集中在工程图纸最关键的三类图元——**尺寸标注、文字、填充**，而不是只把 PDF 拆成零散线段：

| 关键图元 | 转换结果 | 对比普通 PDF 转 DXF |
|---|---|---|
| 尺寸标注 | 重建为 CAD 原生 `DIMENSION` 实体（线性、对齐、直径、角度等），标注文字可直接编辑；按尺寸数值自动标定 1:1 毫米比例 | 普通转换只保留尺寸线、箭头、数字的散线，无法作为标注编辑 |
| 文字 | PDF 内嵌文本直接提取为可编辑 `TEXT`；SHX 单线形文字（含图签与图形区、横排与竖排）通过笔画拓扑识别 + 离线 RapidOCR 兜底还原为 `TEXT`；GBK + `txt.shx`/`gbcbig.shx` 防乱码，未识别字符以红色 `?` 标记 | 普通转换把文字拆成大量无意义折线，或丢失中文 |
| 填充 | 平行剖面线束、混凝土骨料多边形与 `SOLID` 填充按空间邻近聚类为 `HATCH_REGION_k` 块，单击任一剖面线即可整体选中、移动或删除 | 剖面线散落为成百上千条独立线段，难以选择和维护 |

> 说明：以上能力针对打印版（矢量）PDF；纯扫描件与图片不在支持范围内。复杂重叠或任意角度的 SHX 字形仍受离线 OCR 精度限制，识别失败会保留原始矢量线条，不会丢失几何信息。

## 架构设计

入口层（`pdf2cad.cli` 与 `pdf2cad.ui`）仅通过 `core.converter.convert_any_to_dxf` 调用转换引擎。`core/`、`ocr/` 与 `cli` 命令行路径不导入 `PySide6`，可在无界面环境中独立运行或替换为其他 GUI 框架。

```text
┌─────────────────┐    ┌───────────────────┐    ┌───────────────────────┐    ┌─────────────────┐
│   Entry Layer   │    │  Dispatch Engine  │    │  Conversion Pipeline  │    │   DXF Output    │
│                 │    │                   │    │    （仅打印版 PDF）    │    │                 │
│ pdf2cad.cli     │───▶│ core.converter    │───▶│ core.vector_pdf       │───▶│ core.dxf_writer │
│ pdf2cad.ui (Qt) │    │ convert_any_to_dxf│    │ (geometry, contour,   │    │ + core.encoding │
│ via convert_api │    │                   │    │  annotations, blocks) │    │ GBK + SHX fonts │
└─────────────────┘    └───────────────────┘    └───────────────────────┘    └─────────────────┘
                                                            ▲
                                                            │ SHX 拓扑解析（RapidOCR 兜底）
                                                ┌─────────────────────────┐
                                                │ ocr.recognizer          │
                                                └─────────────────────────┘
```

核心目录说明：

- `pdf2cad/core/`：转换引擎（`config.py`、`encoding.py`、`geometry.py`、`text_extract.py`、`annotations.py`、`contour.py`、`blocks.py`、`vector_pdf.py`、`dxf_writer.py`、`converter.py`）。
- `pdf2cad/ocr/`：`recognizer.py`（`UniversalTextRecognizer`，内置 RapidOCR 与 SHX 拓扑解析；如需接入其他 OCR 引擎，开发者直接修改本模块扩展识别链路）。
- `pdf2cad/ui/`：PySide6 界面层（`app.py`、`dialogs.py`、`updater.py`、`i18n.py`、`helpers.py`、`convert_api.py`）。
- `packaging/`：PyInstaller 打包脚本（`build_exe.py`）、配置（`pdf2cad.spec`）与运行期钩子（`runtime_hook.py`）。

## 快速安装

从源码安装运行依赖：

```bash
pip install -r requirements.txt
```

可选依赖：

```bash
# 可选：可编辑安装并附带开发依赖（pyinstaller、pyflakes）
pip install -e ".[dev]"
```

**环境要求：**

- Python 3.9 及以上版本。
- PySide6 桌面界面与 Windows exe 打包在 Windows 10/11 上验证（跨平台依赖 `PySide6>=6.6`）；转换引擎（`pdf2cad.core` 与 `pdf2cad.ocr`）同样跨平台。

## 快速开始

不带参数直接启动桌面图形界面：

```bash
python -m pdf2cad
```

将打印版 PDF（或整个文件夹）拖入文件列表，点击 **开始转换** 即可。生成的 DXF 文件默认保存在原图同目录下并附加统一批次时间戳后缀（`drawing_YYYYMMDD_HHMMSS.dxf`），转换进度与统计信息显示在下方日志区。

也可以直接通过命令行转换单个图纸：

```bash
python -m pdf2cad drawing.pdf -o out.dxf
```

命令执行后会写出 `out.dxf`，并在终端输出包含图元统计信息的 JSON 摘要。

## 命令与 CLI 参数

通过 `pip install -e .` 安装后，除 `python -m pdf2cad` 外，还可直接使用 `pdf2cad` 与 `pdf2cad-gui` 命令入口。

```bash
# 单文件转换（显式指定输出路径）
python -m pdf2cad drawing.pdf -o out.dxf

# 目录批量转换（自动附加同一批次 YYYYMMDD_HHMMSS 时间戳后缀）
python -m pdf2cad drawing_dir -o out_dir

# 指定输出 DXF 版本（默认 AC1032 AutoCAD 2018，可选 AC1015 / AC1009）
python -m pdf2cad drawing.pdf -o out.dxf --dxf-version AC1032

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
| `--dxf-version` | `AC1032` | 输出 DXF 版本：`AC1032`（默认，AutoCAD 2018 UTF-8）/ `AC1015`（R2000）/ `AC1009`（旧版 R12）。 |
| `--lwpolyline` | `True` | 显式启用 `LWPOLYLINE`（现代 DXF 默认已启用，保留用于兼容旧脚本）。 |
| `--keep-layers` | `False` | 保留 PDF 原始图层名；默认将图元归入文字/标注/轮廓/图框四个标准图层。 |
| `--layer-naming` | `zh` | 标准图层命名：`zh` 中文 / `en` 英文 / `bilingual` 双语。 |
| `--gui` | `False` | 强制启动 PySide6 图形界面。 |
| `-v`, `--version` | — | 输出版本号与版权信息。 |

### 输出命名规则

在图形界面和命令行批量模式下，同一次转换的所有输出共用同一个时间戳后缀（`<原文件名>_YYYYMMDD_HHMMSS.dxf`），默认写入各自原图所在目录（或在指定 `-o` 目录时写入该目录），避免重复转换互相覆盖。

## Python API

```python
import pdf2cad

cfg = pdf2cad.EngineConfig()
stats = pdf2cad.convert_any_to_dxf("drawing.pdf", "out.dxf", config=cfg)
print(stats)
```

`pdf2cad` 导出的公开接口：

- `EngineConfig`：配置数据类，包含 `standard_layers`、`layer_naming`、`user_scale`、`dxf_version`、`use_lwpolyline` 与 `output_dir`。
- `convert_any_to_dxf(input_path, output_dxf_path, config=None)`：仅接受 `.pdf` 输入（打印版矢量 PDF）；其他扩展名抛出明确错误。
- `convert_pdf_to_dxf(pdf_path, out_dxf_path, config=None)`：矢量 PDF 转换入口。页面无矢量内容（扫描版）时抛出错误。

## 配置与打包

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

## 社区与支持

- 源码仓库与问题反馈：[zly258/PDF2CAD](https://github.com/zly258/PDF2CAD)
- Gitee 镜像仓库：[zhangly258/PDF2CAD](https://gitee.com/zhangly258/PDF2CAD)（国内访问更稳定）
- 作者：[zly258](https://github.com/zly258)
- 赞助支持：[爱发电 (Afdian)](https://ifdian.net/order/create?user_id=3db8e630e6dc11f1b37452540025c377)

## 启动提示、更新与赞助

- **下载渠道**：[GitHub Releases](https://github.com/zly258/PDF2CAD/releases)（主）｜ [Gitee 镜像](https://gitee.com/zhangly1403/PDF2CAD) ｜ [百度网盘（提取码 dnwm）](https://pan.baidu.com/s/{1iJSH0z4QNAA484NPdoNZqA}?pwd=dnwm)
- **问题反馈**：[zhangly1403@qq.com](mailto:zhangly1403@qq.com)
- **赞助支持**：支付宝扫码赞助（程序内「关于」窗口展示二维码）｜ [爱发电](https://ifdian.net/order/create?user_id=3db8e630e6dc11f1b37452540025c377)
- **启动提示规则**：首次启动显示赞助提示，之后每 7 天最多一次；勾选「不再显示赞助提示」仅关闭赞助提示，更新提示仍会正常显示；可在「关于」窗口中重新开启自动提示，或点击「立即检查更新」手动检查；断网/超时静默跳过，仅请求 GitHub Release API，无遥测。

## 许可证

本项目基于 [GNU General Public License v3.0 (GPL-3.0)](./LICENSE) 开源发布。

Copyright (C) 2026 zhangly1403 <zhangly1403@gmail.com>
