# PDF2CAD · 10 分钟快速上手

[English](QUICKSTART.en.md) · [返回首页](../README.md) · [下载 Windows 便携版](https://github.com/zly258/PDF2CAD/releases/latest)

将打印输出的矢量 PDF 转为可编辑 DXF，尽可能保留线、圆弧、文字与原生尺寸。它不是通用扫描图转 CAD 工具。以下时间不含下载和大型图纸的转换耗时。

## 0–2 分钟：下载并准备测试图纸

1. 从 [最新发布页](https://github.com/zly258/PDF2CAD/releases/latest) 下载 Windows 便携包，完整解压并启动 `PDF2CAD.exe`，无需另装 Python。
2. 下载 [真实设备装配图案例](showcase/tensile/MET-PMC-200.zip)，解压找到原始 PDF。包内已有实际转换 DXF 和验证报告，保留作对照。
3. 如使用自己的图纸，放大 PDF 观察线条和文字。矢量线条放大后通常仍清晰；扫描位图不是当前引擎的输入范围。

<p align="center"><img src="gui_main_zh.png" width="800" alt="PDF2CAD 中文主窗口实际截图"></p>

## 2–5 分钟：添加文件、设置并转换

1. 把原始 PDF 拖到主窗口（也可点击添加文件或目录）。
2. 打开设置，确认输出位置、图层命名、DXF 格式和比例。首次尽量使用默认值，比例自动识别；已知实际比例时再手动指定。
3. 点击「开始转换」并等待完成，查看报告与输出状态。GUI 默认在原文件目录或指定目录生成带时间戳的 DXF；多页图纸按页拆分，避免覆盖旧文件。

<p align="center"><img src="gui_settings_zh.png" width="800" alt="实际转换设置窗口"></p>

## 5–8 分钟：在 CAD 中检查结果

1. 用 AutoCAD 或兼容 DXF 的软件打开新文件；与原始 PDF 同时查看。
2. 确认轮廓、孔、圆弧和视图是否完整。用 `DIST` 测量至少两个不同方向的已知尺寸，先确认比例正确，再继续编辑；有误时重新设置比例转换。
3. 检查 DIMENSION、TEXT 是否可选择编辑，核对文字、件号、技术要求、尺寸值和箭头。红色 `?` 是未识别文字的提示，不代表全部错误都已发现。
4. 对照仓库已有真实装配图转换结果：移动横梁总成 MET-PMC-200 的记录为 **10 个原生尺寸、239 个可编辑文字，DXF 结构审计无错误**。这是该次转换的实测值，不是每份图纸固定输出数量。

<p align="center"><img src="showcase/tensile/MET-PMC-200-comparison-zh.jpg" width="800" alt="真实移动横梁装配图原始 PDF 与实际转换 DXF 的对比"></p>

原图作者 Diego Víctor Saavedra Ravier，硬件许可 CERN-OHL-S-2.0；[来源、许可与验证](showcase/tensile/README.md)。审计通过不等于尺寸和符号完全正确，原生表格、部分文字与嵌入位图可能无法完整还原。

## 8–10 分钟：批量转换与交付

- 用「添加目录」添加多份 PDF，确认输出路径后批量处理。
- 需要自动化时，在已安装源码依赖的 Python 环境执行 `python -m pdf2cad drawing.pdf -o out.dxf`，或 `python -m pdf2cad drawing_dir -o out_dir`。
- 转换后保留原 PDF、DXF 和校验结果。制造或项目交付前，务必由工程人员复核尺寸、文字符号、视图比例和遗漏项。

进一步阅读：[CLI 与 Python API](CLI_AND_API.md) · [配置与打包](PACKAGING.md) · [更多测试案例](showcase/README.md)。
