# 真实工程图转换测试报告

[English](VALIDATION_REPORT.en.md) · [测试源与许可](validation/SOURCE_NOTICES.md) · [逐尺寸读回数据](validation/dtu-dimensions.csv)

## 结果摘要

采用公开真实制造 PDF（不是程序生成的简单测试图），由 PDF2CAD 实际转换，再独立使用 ezdxf 读取输出。对照基线为未修改的仓库 main；两组使用同一源文件、同一设备、相同 exact 矢量保真设置（关闭 CID OCR 兜底，无 ONNX）。本报告不把“可打开 DXF”“审计零错误”“标注测量接近原值”当成制造级验收。

DTU OpenAM 公布的 **9 份制造图、18 页**全部生成可读 DXF，原版产生17个空文字原生尺寸；优化后产生 **57 个带真实源数值的原生尺寸、0 个空值**。57 个名义数值均在相应源 PDF 页面文本中核实，独立逐页再转换的结果数量一致。保留源图数字、分隔符和可识别公差文字；不根据实际绘制跨距修改源标注。

| 原始工程图 | 页数 | 基线原生尺寸（均空标签） | 候选原生尺寸（有源数字） |
|---|---:|---:|---:|
| 管接法兰 50mmTubeAdapterFlange |2|3|2|
| 鼓风出口 BlowerOutlet |2|3|8|
| 成形缸 BuildCylinder_v2 |1|3|9|
| 分配轴 DispenserShaft_v6 |1|0|2|
| 进气盒 InletBox |1|1|6|
| 主平台 MainPlatform_Loop2 |3|1|0|
| 铺粉组件 MultiRecoater |6|5|24|
| 阀连接件 PowderValveFitting_x2 |1|1|5|
| Z轴底板 Z-axis_BottomPlate |1|0|1|
| **总计** |**18**|**17**|**57**|

9 份合并输出、18 页独立拆分输出均通过 ezdxf 审计（0 错误、0 修复）。主平台含 1:5 和 1:10 不同比例视图，未将不可靠空标签重建为原生标注；保留原始图线和文字供人工复核。

## 实际图纸对照

以下每张图左侧是原始 PDF，中间是原版实际 DXF，右侧是候选实际 DXF；下排截取同一源页面矩形。图中相似的图形为源图保真结果，不是伪造转换。原生尺寸对象的差异可用[实际 DXF 读回表](validation/dtu-dimensions.csv)核实。

### 成形缸：尺寸、配合、公差与剖面

![DTU 成形缸原PDF、基线DXF和候选DXF](validation/images/build-cylinder.png)

实例：原始文字 `264,0 j7 -0,026`，DXF 实际测量 264.1210 mm。原图上偏差 +0,026 仍保留为独立文字，但未声称完整重建为原生尺寸公差属性；源直径符号也可能独立保留，而非原生直径对象。

### 进气盒：孔阵列、整体尺寸

![DTU 进气盒源PDF与实际DXF](validation/images/inlet-box.png)

源值 200,00 对应实际测量 200.0000 mm；120 对应 119.7729 mm。后者为这批最大的绝对偏差 **0.2271 mm（0.18925%）**，因此仍需复核，原文字 120 不改。

### 分配轴：配合尺寸

![DTU 分配轴源PDF与实际DXF](validation/images/dispenser-shaft.png)

两个原始 `8,0 g8 -0,027` 分别实际测量 8.0003 mm。保留原始标注，不扩展猜测其他公差。

### 最大相对误差局部

![原14,0，读回13.9382，源标注保持](validation/images/max-relative-error.png)

源值 14,0，实际读回 13.9382 mm，差 0.0618 mm，最大相对偏差 **0.44143%**。本次新增匹配要求可信单公制比例、原始源文本、方向、位置、唯一性和连接两箭头端点的原始线段，并限制数值相差（0.5% 或 0.03mm）。这是**匹配筛选规则，并非制造公差**。

[CSV](validation/dtu-dimensions.csv) 列出全部57个实际原生尺寸对象的文件、页号、DXF句柄、源标签字符串、名义值、实际读回值、绝对/相对误差、两个定义点坐标和原始PDF页名义数值核验结果。含上下偏差/直径符号时，可能仍保留分离的源文字/图形。

## 对已有设备图的回归

仍使用最终代码与基线的相同 exact 配置重跑：

| 图纸 | 基线原生尺寸 | 最终候选原生尺寸 |
|---|---:|---:|
| MET-PMC-200 移动横梁总成 |11|4|
| MET-PMP-303 夹具枢轴 |14|11|
| MET-PMP-301 夹具主体 |5|1|
| MET-PMP-305 夹具零件 |6|5|
| MET-PMP-502 多比例结构件 |5|1|
| MET-PMC-400 位图主体 |仅标题 INSERT，错误返回成功|明确拒绝|

五份矢量图的实际最终 DXF 回读审计零错误、零修复。去除空值、猜测等号/字母及跨比例错误尺寸，原始线条和文字保留，不追求原生标注数量。角度、公差、表格、半径尚不保证全部恢复为原生对象。

## 性能与边界

同机同源9份 DTU 合并转换，串行 A-B-B-A（基线 A、候选 B）测 converter 耗时，AMD EPYC 云端9可见 CPU，BLAS/OMP 各1线程；不含后续独立审计。

| 顺序 | A1 | B1 | B2 | A2 |
|---|---:|---:|---:|---:|
| 转换总用时 |16.244 s|13.271 s|11.182 s|10.823 s|

基线两轮中位数 13.534s，候选 12.226s；共享云负荷有波动，不能外推固定加速比，重点是本次恢复真实标注且未观察到明显转换时长劣化。候选两轮9份 DXF 的 SHA-256 **逐字节一致**。

独立此前 OCR 线程实验仅改变 ONNX 调度（同候选语义代码），2份工程图两轮中位 58.238s→23.696s（约2.46倍），每份输出哈希完全一致。本次最终版本未安装 ONNX，未复跑完整 balanced/OCR，不将该结果宣称为最终9图或全部输入通用速度。

### 大文件和失败

- CoreXY 两份真实整机装配/BOM（6页与7页）分别在55s上限超时，整份不算成功；两份各选第4页可转换（0.253s、0.389s，审计0/0，20/18个 TEXT，无原生 DIMENSION），只作几何参考。另1页纯位图总览0.009s正确拒绝。
- 此前纯轮廓文字固定横梁 MET-PMC-100 仍可能误识别，无制造级验收；全整机 MET-PME-01 此前160s超时。此前四页脚踏水泵虽能生成图线但无原生尺寸，仅参考。这些历史困难源未在最终默认 OCR 下重跑。
- 真实机械 PDF 的彩色轴测、照片、标志等若是位图，未转为DXF；对照图中的此类缺失均明确排除。字体宽度/字高、线宽和局部公差排版仍可能有差异。
- NIST 公制 FTC-10/11 官方下载返回403，未计测试。详见[源及许可](validation/SOURCE_NOTICES.md)。

## 复现与单元测试

209 项单元测试：207 通过、2 跳过、0 失败；无 ONNX 本地环境、PySide6 GUI测试依赖齐备。真实图纸源文件及每个 SHA256 见 [sources.json](validation/sources.json)，双轮读回及复现指标见 [test-results.json](validation/test-results.json)。

使用 Python API，设置与上表相同：
```python
from pdf2cad.core.config import EngineConfig
from pdf2cad.core.converter import convert_any_to_dxf

cfg = EngineConfig(shx_text_fidelity="exact", cid_ocr_fallback=False)
convert_any_to_dxf("source.pdf", "output.dxf", cfg)
```

使用前仍须审图。转换工具不是原CAD工程模型，也不构成尺寸公差或制造质量认证。

原始制造图来源：[DTU OpenAM / OpenLPBF v2](https://github.com/DTUOpenAM/OpenLPBF_v2)，CERN-OHL-P-2.0；原始署名及图签保留，详见[源及许可](validation/SOURCE_NOTICES.md)。

## 跨行业补充验证

[跨行业真实工程图验证](INDUSTRY_VALIDATION.md)（本报告制造图数据保留；新代码已独立回归57个真实尺寸）。
