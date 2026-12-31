<h1 align="center">PDF2CAD</h1>

<p align="center"><b>原 DWG 丢失？将矢量 PDF 工程图恢复为可编辑 DXF，重建尺寸标注、文字和符号块，支持批量转换；不支持扫描图。</b></p>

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

<p align="center"><a href="./docs/images/social-preview-zh.png"><img src="./docs/images/social-preview-zh.png" width="820" alt="PDF2CAD 矢量 PDF 与实际转换后的 DXF 对比"></a></p>

<p align="center"><b><a href="./docs/QUICKSTART.md">10 分钟快速上手</a></b></p>

<p align="center"><b><a href="https://github.com/zly258/PDF2CAD/releases/latest">下载 Windows 便携版</a> · <a href="./docs/showcase/">下载实际转换案例</a> · <a href="./docs/CLI_AND_API.md">命令行与 Python API</a></b></p>

当原 DWG 文件丢失、手头只有打印或导出的**矢量 PDF**时，使用 PDF2CAD 恢复可编辑 CAD 图元。支持批量转换、工程文字与几何识别，以及中英文桌面界面。

**不支持扫描版 PDF 或 JPG/PNG 图片。** 转换结果用于工程前应复核尺寸、文字和符号。

**[真实工程图转换测试报告](./docs/VALIDATION_REPORT.md)**：新增公开 DTU 制造图实测，9 份18页，57 个带源数字的原生尺寸、0 个空值；附实际 PDF/DXF 局部对照、逐尺寸测量、性能记录与失败案例。该结果不等于制造级精度保证。

**[中文工程图纸专项验证](./docs/CHINESE_VALIDATION.md)**：真实中文加工、线束、电气和建筑总图，修复字体资源串扰、重影与中英混排文字丢失；含独立DXF回读、旧格式及真实对照。

**[中文机械、电气专项复测](./docs/CHINESE_DETAIL_VALIDATION.md)**：真实中文制造、线束、电气图纸，倾斜文字、轮廓文字与原生尺寸的独立实测及局限。

**[复杂中文工程图转换验证](./docs/COMPLEX_CHINESE_VALIDATION.md)**：完整钢结构、泵站施工图及真实设备剖面；大图性能、虚假尺寸和源字体局限。

**[中文工程图源字体恢复与制造图验证](./docs/FONT_RECOVERY_VALIDATION.md)**：泵站电气图缺少 ToUnicode 的真实源字体反查、型号斜杠恢复、轮廓尺寸保真；真实开源 CNC 图逐项读回与对比。

**[复杂图纸尺寸与性能验证](./docs/OUTLINE_DIMENSION_VALIDATION.md)**：16张实图，34个不可信候选保留源矢量、两张问题图的7处数字与测量冲突消除；密集图纸精确块索引实测耗时减少59.2%，输出文件不改变。

**[尺寸关联与多页比例实测](./docs/METRIC_VALIDATION.md)**：真实光伏图原生标注错配修复、多页尺寸倍率隔离、10份16页跨行业工程图，逐项测量与保真回退。

**[颜色、图层与密集图保真实测](./docs/FIDELITY_VALIDATION.md)**：真实配线RGB恢复、Illustrator图层、密集电路图提速、尺寸独立读回；新增13份完整源图，位图与失败限制如实记录。

[跨行业工程图实测](./docs/INDUSTRY_VALIDATION.md)：真实工程/开放硬件PDF，含建筑、工业配线/气路、管仪参考、机械加工及机器人；独立DXF读回、真实对照和失败限制。
## 真实设备工程图转换：塑料拉伸试验机

选择 [Diego Víctor Saavedra Ravier 开源的 ASTM D638 塑料拉伸试验机](https://github.com/diegura386/tensile-testing-machine-astm-d638) 的设备图纸，许可为 CERN-OHL-S-2.0。以下下载示例使用原始 PDF 实际转换并由 ezdxf 独立回读；最新代码的复核见[测试报告](./docs/VALIDATION_REPORT.md)。

**移动横梁总成（MET-PMC-200）**：包含爆炸图、正交视图、剖视图、件号、文字和材料明细表。

<p align="center"><a href="./docs/showcase/tensile/MET-PMC-200-comparison-zh.jpg"><img src="./docs/showcase/tensile/MET-PMC-200-comparison-zh.jpg" width="820" alt="真实设备装配图原始 PDF 和实际 DXF 对比"></a></p>

**夹具枢轴（MET-PMP-303）**：包含尺寸、剖面、轴测图和技术要求。

<p align="center"><a href="./docs/showcase/tensile/MET-PMP-303-comparison-zh.jpg"><img src="./docs/showcase/tensile/MET-PMP-303-comparison-zh.jpg" width="820" alt="真实零件图原始 PDF 和实际 DXF 对比"></a></p>

[下载装配图 PDF、DXF 与验证数据](./docs/showcase/tensile/MET-PMC-200.zip) · [下载零件图案例](./docs/showcase/tensile/MET-PMP-303.zip) · [来源、许可、复现及测试边界](./docs/showcase/tensile/README.md)。

两份 DXF 文件回读审计均无错误，但实际对比仍存在部分标注文字偏移或未还原，明细表未重建为原生表格，零件图中的嵌入彩色位图不在转换范围。应用于制造前需人工审图。

## 标准图转换：昆士兰检查井（文字转曲）

下图为澳大利亚昆士兰州交通与主干道部（Department of Transport and Main Roads）标准图 SD1307《现浇检查井》（直径 1050–2100 mm）的实际转换对比。该图文字已转曲、没有文本层，仍由 PDF2CAD 实际转换并经 ezdxf 回读：输出 9,588 个实体、29 个原生 `DIMENSION`、53 个 `TEXT`，出图比例由投票识别，审计 0 错误。

<p align="center"><a href="./docs/showcase/queensland-sd1307-comparison-zh.svg"><img src="./docs/showcase/queensland-sd1307-comparison-zh.svg" width="820" alt="昆士兰 SD1307 检查井标准图原始 PDF 与 PDF2CAD 转换后 DXF 对比"></a></p>

原图 © The State of Queensland (Department of Transport and Main Roads)，依 [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) 许可使用，[原图来源](https://www.tmr.qld.gov.au/_/media/busind/techstdpubs/specifications-and-drawings/standard-drawings-roads/roadworks-drainage-culverts-and-geotechnical/sd1307.pdf?rev=43d9ac4c58a8496aaaff330851327dd3&sc_lang=en&extension=pdf&size=459052&hash=82F2D02D4FBEFD700B9EC5893A0F360C)。转换效果因图纸类型而异：文字转曲、混合位图、扫描图等情况结果会有差异，应用于工程前请人工复核尺寸与文字。

## 界面截图

| 主界面（简体中文） | 转换参数设置 |
|---|---|
| [<img src="./docs/images/readme-preview/gui_main_zh.png" width="340" alt="主界面">](./docs/gui_main_zh.png) | [<img src="./docs/images/readme-preview/gui_settings_zh.png" width="340" alt="设置">](./docs/gui_settings_zh.png) |

## 核心亮点

| 能力 | 价值 |
|---|---|
| 中文与工程符号防乱码 | 默认输出 AutoCAD 2018（`AC1032`）UTF-8 DXF，绑定 `txt.shx` / `gbcbig.shx` 国标双字库，GB2312 外字符转义 `\U+XXXX`。 |
| 原生标注与符号重建 | 重建线性、对齐、直径、角度 `DIMENSION`，以及焊缝、引出、坡度、标高、粗糙度、形位公差框、基准、表格与 `HATCH_REGION` 填充。 |
| 高精度几何拟合与块复用 | 拟合真圆、圆弧、倒圆角与相贯线，SVD 重建中心线与圆弧，重复符号块归一化后以 `INSERT` 复用。 |
| 内置 OCR 与 SHX 拓扑解析 | 数字与单线工程字形优先走内置拓扑引擎，复杂字形兜底离线 RapidOCR，无需额外配置。 |
| 标准图层与人工校色 | 图元自动归入文字/标注/轮廓/图框四个标准图层，支持中/英/双语命名；未识别文字以红色 `?` 占位。 |
| 双语桌面界面与命令行 | PySide6 原生界面（中/英，支持拖拽与自动检查更新）+ 命令行批量处理 + Python API。 |

## 架构设计

入口层（`pdf2cad.cli` 与 `pdf2cad.ui`）仅通过 `core.converter.convert_any_to_dxf` 调用转换引擎；`core/`、`ocr/` 与 CLI 路径不导入 `PySide6`，可在无界面环境中独立运行。

```mermaid
flowchart TB
    Input["矢量 PDF"]
    Entry["桌面 UI / 命令行"]
    Parse["矢量几何与文字"]
    Features["尺寸与块重建"]
    Writer["DXF 写入 / GBK / SHX"]
    Output["可编辑 DXF"]
    Entry --> Input
    Input --> Parse
    Parse --> Features
    Features --> Writer
    Writer --> Output
```

- `pdf2cad/core/`：转换引擎（`config.py`、`encoding.py`、`geometry.py`、`text_extract.py`、`annotations.py`、`contour.py`、`blocks.py`、`vector_pdf.py`、`dxf_writer.py`、`converter.py`）。
- `pdf2cad/ocr/`：`recognizer.py`（内置 RapidOCR 与 SHX 拓扑解析）。
- `pdf2cad/ui/`：PySide6 界面层（`app.py`、`dialogs.py`、`updater.py`、`i18n.py`、`helpers.py`、`convert_api.py`、`startup_notice.py`、`light_theme.py`）。
- `packaging/`：PyInstaller 打包脚本、spec 与运行期钩子。

## 快速安装

**方式一：Windows 便携包（推荐）**

从 [GitHub Releases](https://github.com/zly258/PDF2CAD/releases/latest) 下载 `PDF2CAD-<版本>-win64.7z`，解压后运行 `PDF2CAD.exe`，无需安装 Python。

**方式二：源码运行**

```bash
git clone https://github.com/zly258/PDF2CAD.git
cd PDF2CAD
pip install -r requirements.txt
python app.py            # 图形界面
python -m pdf2cad --help # 命令行
```

**环境要求**：Python 3.9+；Windows 10/11（打包版无需 Python）。

**下载渠道**：[GitHub Releases](https://github.com/zly258/PDF2CAD/releases/latest)（主）｜ [百度网盘（提取码 `dnwm`）](https://pan.baidu.com/s/1iJSH0z4QNAA484NPdoNZqA?pwd=dnwm) ｜ [Gitee 镜像](https://gitee.com/zhangly258/PDF2CAD)

## 快速开始

1. 启动 `PDF2CAD`，把打印版矢量 PDF 拖入文件列表（或点击「添加文件 / 添加目录」）。
2. 按需打开「设置」调整图纸比例、DXF 版本、标准图层与 SHX 保真模式。
3. 点击「开始转换」，输出与 PDF 同名的 `.dxf` 文件；识别失败的文字以红色 `?` 标记，便于人工校正。
4. 批量处理可直接使用命令行，详见 [docs/CLI_AND_API.md](./docs/CLI_AND_API.md)。

## 常用命令

| 用途 | 命令 |
|---|---|
| 单文件转换 | `python -m pdf2cad input.pdf -o out.dxf` |
| 批量转换 | `python -m pdf2cad -i input_dir -o output_dir` |
| 启动图形界面 | `python app.py` 或 `python -m pdf2cad --gui` |
| 查看版本 | `python -m pdf2cad --version` |

完整参数、Python API 与打包说明：[docs/CLI_AND_API.md](./docs/CLI_AND_API.md)、[docs/PACKAGING.md](./docs/PACKAGING.md)。

## 文档导航

| 主题 | 内容 | 链接 |
|---|---|---|
| CLI 与 Python API | 全部命令行参数、输出命名规则、Python 调用示例 | [docs/CLI_AND_API.md](./docs/CLI_AND_API.md) / [EN](./docs/CLI_AND_API.en.md) |
| 配置与打包 | 内置 OCR、标准图层、环境变量、PyInstaller 打包 | [docs/PACKAGING.md](./docs/PACKAGING.md) / [EN](./docs/PACKAGING.en.md) |
| 发布说明 | 各版本更新记录 | [release/notes.md](./release/notes.md) |

## 赞助支持

如果这个工具有用，欢迎赞助支持作者持续维护。**完全自愿，不影响任何功能。**

[查看赞助鸣谢名单](./docs/SPONSORS.md)

<p align="center">
  <img src="./docs/images/alipay_qr.png" width="150" alt="支付宝扫码赞助">
</p>
<p align="center"><b>支付宝扫码赞助</b> ｜ <a href="https://ifdian.net/order/create?user_id=3db8e630e6dc11f1b37452540025c377">爱发电赞助</a></p>

- **问题反馈**：[zhangly1403@qq.com](mailto:zhangly1403@qq.com) ｜ [GitHub Issues](https://github.com/zly258/PDF2CAD/issues)
- **启动提示规则**：首次启动显示赞助提示，之后每 7 天最多一次；勾选「不再显示赞助提示」仅关闭赞助提示，更新提示仍会正常显示；可在「关于」窗口中重新开启或手动检查更新；仅请求 GitHub Release API，无遥测。

## 许可证

本项目基于 [GNU General Public License v3.0 (GPL-3.0)](./LICENSE) 开源发布。

Copyright (C) 2026 zhangly1403 <zhangly1403@qq.com>
