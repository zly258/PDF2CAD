# 跨行业真实 PDF → DXF 验证

[当前颜色、图层、尺寸及密集图保真实测](FIDELITY_VALIDATION.md)。以下保留原始历史结果，并非全部使用当前代码复跑。

[English](INDUSTRY_VALIDATION.en.md) · [源数据与许可](validation/industry-sources.json) · [逐图读回结果](validation/industry-results.json) · [既有制造图验证](VALIDATION_REPORT.md)

[局部算法计时与输出一致性](validation/industry-collinear-benchmark.json) · [DTU复验数据](validation/industry-dtu-regression.json)

## 实测结论

不是合成图。取自工程/开放硬件项目的 **23 份** PDF，共 **28 个实际测试页**，包括木结构住宅、工业设备接线与气动、科研仪器电路、机器人电气、光学零件、工艺管仪以及钢结构设备。DEXPI 是明确标注的标准参考案例，不是运营工厂。A 为未修改 main，B 为本次候选，同源相同 exact 矢量保真设置，关闭 CID OCR（无 ONNX）。B 共 23 份可独立 DXF 读回；未完成/失败：无。可读、图元审计通过不等于制造级准确或电气/管仪网络语义正确。

- **嵌套 Form XObject**：COSMIIC 两页共23,916个原始PDF矢量路径的无线连接电路，基线 RecursionError，候选整份合并生成2,166顶层图元（609可编辑TEXT）、audit 0/0；150.684s，仍偏慢。
- **减少错误原生尺寸**：RoboParty 控制板及功率板各6个管脚数字误匹配尺寸（6→0、6→0），WikiHouse 建筑三页中的2个未知标签伪尺寸（2→0），源线条和文字退回普通实体，不修改原始标签。
- **密集共线合并**：从 WikiHouse 第15页实际转换捕获25,214条输入线段；原算法 A1/A2 5.369s/4.424s；候选 B1/B2 0.433s/0.485s。每条输出端点、样式和排列顺序均一致（14,221条）。中位数4.897→0.459s，局部约10.67倍；不外推整图速度。
- **既有制造数据回归**：9份 DTU 18页，57个源标签完全保持，8份实际测值与既有逐页CSV四位小数相同；MultiRecoater 三项仅0.0001mm合并布局量化差。全套213项单元测试，211通过、2跳过、0失败。

## 逐图实测

图元为模型空间顶层数量；源词命中为独立抽取源PDF中至少2字符的唯一词在DXF展开块文本中的宽松子串命中，仅用于定位丢字问题，不是文字准确率。A/B转换计时为同一云设备、同源相同设置顺序执行，其他回归/共享云负荷可能波动。63页 WikiHouse 安装手册仅第4/9/15页，其他选中源文件为全部页。

| 行业 / 图纸 | 页数 | A→B 原生尺寸 | B 图元 | B 源词命中 | B 审计错误/修复 | A/B 秒 | B 结果 |
|---|---:|---:|---:|---:|---:|---:|---|
| 建筑 / [assembly](https://github.com/wikihouseproject/microhouse/blob/5a57dbab774f3e8f6697a136f73d46e586fff447/MicroHouse_AssemblyManual_v1.1_sm.pdf) | 3 | 2→0 | 10298 | 61/62 | 0/0 | 22.15/18.79 | 可读 |
| 建筑 / [iso](https://github.com/wikihouseproject/microhouse/blob/5a57dbab774f3e8f6697a136f73d46e586fff447/microhouse_0.5_iso.pdf) | 1 | 0→0 | 1221 | 0/0 | 0/0 | 0.66/1.05 | 可读 |
| 建筑 / [iso_full](https://github.com/wikihouseproject/microhouse/blob/5a57dbab774f3e8f6697a136f73d46e586fff447/microhouse_0.5_isoFull.pdf) | 1 | 0→0 | 492 | 0/0 | 0/0 | 1.05/0.88 | 可读 |
| 工业仪器 / [isolation](https://github.com/Protocentral/protocentral_easyiso_hardware/blob/4b3fa114c8cbecdc08d2eb3f471d80c56ecd3459/hardware/pc_easyiso_v1_schematic.pdf) | 1 | 0→0 | 350 | 77/77 | 0/0 | 0.48/0.42 | 可读 |
| 科研仪器电路 / [pcb_assembly](https://github.com/COSMIIC-Community/Externals-WL-Hardware/blob/7a79a92b42b716a6d66786ea321c7904dda732d3/PCB/Fabrication_Assembly_GERBER/CSMC001-S_TOP.pdf) | 1 | 0→0 | 199 | 171/171 | 0/0 | 1.86/1.72 | 可读 |
| 科研仪器电路 / [wireless](https://github.com/COSMIIC-Community/Externals-WL-Hardware/blob/7a79a92b42b716a6d66786ea321c7904dda732d3/PCB/WirelessLink_Schematic.pdf) | 2 | 0→0 | 2166 | 346/346 | 0/0 | —/150.68 | 可读 |
| 工业自动化 / [pneumatics](https://github.com/Open-Lab-Starter-Kit/OLSK-Large-CNC/blob/e7081c49c582b732ea6ab3c160bf557609754cfc/OLSK_Large_CNC_PneumaticsSchematic_V3.pdf) | 1 | 0→0 | 2525 | 0/0 | 0/0 | 5.57/5.54 | 可读 |
| 工业自动化 / [cnc_wiring_v1](https://github.com/Open-Lab-Starter-Kit/OLSK-Large-CNC/blob/e7081c49c582b732ea6ab3c160bf557609754cfc/OLSK_Large_CNC_V1/OLSK_Large_CNC_V1_Wiring_Schematic.pdf) | 1 | 0→0 | 1044 | 54/54 | 0/0 | 0.66/0.69 | 可读 |
| 工业自动化 / [cnc_wiring_v3](https://github.com/Open-Lab-Starter-Kit/OLSK-Large-CNC/blob/e7081c49c582b732ea6ab3c160bf557609754cfc/OLSK_Large_CNC_WiringSchematic_V3.pdf) | 1 | 0→0 | 1691 | 106/106 | 0/0 | 1.54/1.74 | 可读 |
| 工业自动化 / [cnc_controller](https://github.com/Open-Lab-Starter-Kit/OLSK-Large-CNC/blob/e7081c49c582b732ea6ab3c160bf557609754cfc/OLSK_Large_CNC_V1/converterPCB/Schematic_Teensy%20CNC%20v2_2023-01-18%20%282%29.pdf) | 1 | 0→0 | 878 | 190/190 | 0/0 | 2.24/1.22 | 可读 |
| 机器人电气 / [controller](https://github.com/Roboparty/rpo_hardware/blob/e60f6745b27b2331dff28c01284c1fe6cee74d42/V1.0/atom01_pcb/Roboto_Usb2Can/00_Docs/SCH_Roboto_Usb2Can_V1.0_1.pdf) | 1 | 6→0 | 537 | 392/392 | 0/0 | 2.48/3.26 | 可读 |
| 机器人电气 / [powerhub](https://github.com/Roboparty/rpo_hardware/blob/e60f6745b27b2331dff28c01284c1fe6cee74d42/V2.0/roboto_origin_pcb/00_Docs/SCH_RBE_PWR_HUB_V2.1_2026-04-09.pdf) | 3 | 6→0 | 1120 | 478/509 | 0/0 | 8.02/7.67 | 可读 |
| 工艺管仪 / [C04V01-SAG.EX01](https://gitlab.com/dexpi/TrainingTestCases/-/blob/a23d61e2e089eb2ca464cd552f9ae580a2785963/dexpi%201.2/example%20pids/C04%20DEXPI%20Example%20Pump%20Plate%20Heat%20Exchanger/C04V01-SAG.EX01.pdf) | 1 | 0→0 | 232 | 101/103 | 0/0 | 0.35/0.34 | 可读 |
| 工艺管仪 / [C05V01-SAG.EX01](https://gitlab.com/dexpi/TrainingTestCases/-/blob/a23d61e2e089eb2ca464cd552f9ae580a2785963/dexpi%201.2/example%20pids/C05%20Pump-%20Tank-%20and%20Control%20loop/C05V01-SAG.EX01.pdf) | 1 | 0→0 | 289 | 107/110 | 0/0 | 0.65/0.50 | 可读 |
| 工艺管仪 / [UER-1234567](https://gitlab.com/dexpi/TrainingTestCases/-/blob/a23d61e2e089eb2ca464cd552f9ae580a2785963/dexpi%201.2/example%20pids/C08%20example%20Covestro%20-%20two%20connected%20PIDs/UER-1234567.pdf) | 1 | 1→1 | 2219 | 380/403 | 0/0 | 2.40/2.74 | 可读 |
| 工艺管仪 / [UER-2345678](https://gitlab.com/dexpi/TrainingTestCases/-/blob/a23d61e2e089eb2ca464cd552f9ae580a2785963/dexpi%201.2/example%20pids/C08%20example%20Covestro%20-%20two%20connected%20PIDs/UER-2345678.pdf) | 1 | 0→0 | 598 | 153/156 | 0/0 | 0.49/0.55 | 可读 |
| 科研光学 / [OF-PP-SM30](https://github.com/ImperialCollegeLondon/OpenFrame/blob/19c312931f4fdcbfaf3725fbef3db075a32413c6/openFrame%20part%20description%20PDFs/OF-PP-SM30.pdf) | 1 | 4→0 | 142 | 55/55 | 0/0 | 0.43/0.18 | 可读 |
| 科研光学 / [OF-AD-MCH-M45](https://github.com/ImperialCollegeLondon/OpenFrame/blob/19c312931f4fdcbfaf3725fbef3db075a32413c6/openFrame%20part%20description%20PDFs/OF-AD-MCH-M45.pdf) | 1 | 22→22 | 310 | 67/67 | 0/0 | 0.38/0.32 | 可读 |
| 科研光学 / [OF-AD-SM2-TL-OLYMPUS](https://github.com/ImperialCollegeLondon/OpenFrame/blob/19c312931f4fdcbfaf3725fbef3db075a32413c6/openFrame%20part%20description%20PDFs/OF-AD-SM2-TL-OLYMPUS.pdf) | 1 | 9→9 | 240 | 66/66 | 0/0 | 0.41/0.23 | 可读 |
| 科研光学 / [OF-LL-65](https://github.com/ImperialCollegeLondon/OpenFrame/blob/19c312931f4fdcbfaf3725fbef3db075a32413c6/openFrame%20part%20description%20PDFs/OF-LL-65.pdf) | 1 | 38→38 | 2411 | 118/118 | 0/0 | 6.29/6.54 | 可读 |
| 钢结构设备 / [MET-PMP-501](https://github.com/diegura386/tensile-testing-machine-astm-d638/blob/acf92e4ea1bf28c3c9a54b22e2deef88093a41d9/hardware/drawings/mechanical/MET-PMC-500%20CONJUNTO%20ESTRUCTURA%20SOPORTE/MET-PMP-501.pdf) | 1 | 18→18 | 3676 | 135/145 | 0/0 | 11.29/11.44 | 可读 |
| 钢结构设备 / [MET-PMP-503](https://github.com/diegura386/tensile-testing-machine-astm-d638/blob/acf92e4ea1bf28c3c9a54b22e2deef88093a41d9/hardware/drawings/mechanical/MET-PMC-500%20CONJUNTO%20ESTRUCTURA%20SOPORTE/MET-PMP-503.pdf) | 1 | 9→9 | 1613 | 143/154 | 0/0 | 3.77/3.09 | 可读 |
| 钢结构设备 / [MET-PMC-500](https://github.com/diegura386/tensile-testing-machine-astm-d638/blob/acf92e4ea1bf28c3c9a54b22e2deef88093a41d9/hardware/drawings/mechanical/MET-PMC-500%20CONJUNTO%20ESTRUCTURA%20SOPORTE/MET-PMC-500.pdf) | 1 | 0→0 | 1084 | 120/129 | 0/0 | 2.49/2.76 | 可读 |

候选共有 97 个原生尺寸（1 个空标签，95 个标签与源PDF文本有子串吻合），A为115。不能把这些对象全都当成真实尺寸或认为所有源标注已恢复。原文本数字相似不证明标注对象匹配正确。

## 真实对照图

左侧是原PDF，右侧是本次真实DXF独立读回后绘制。各自缩放至视窗，显示线宽调整，仅用于外观比较，不代表精确坐标覆盖率。Covestro C08 虽位于公开参考库，原图图签仍有 CONFIDENTIAL 标识，本报告仅列实测指标和来源链接，不发布其对照图。原始署名/图签保留，来源/许可见[许可说明](validation/INDUSTRY_SOURCE_NOTICES.md)。

### 木结构住宅

![木结构住宅](validation/images/industry-architecture_iso.png)

### 工业设备接线

![工业设备接线](validation/images/industry-industrial_cnc_wiring_v3.png)

### 气动系统

![气动系统](validation/images/industry-industrial_pneumatics.png)

### 仪表隔离原理图

![仪表隔离原理图](validation/images/industry-instrument_isolation.png)

### 工艺管仪参考图

![工艺管仪参考图](validation/images/industry-pid_C04V01-SAG.EX01.png)

## 当前局限与失败例

- 原图复杂彩色配线/建筑填充在 DXF 中存在颜色与线宽变化，未宣称 RGB 无损；PDF 颜色空间及真实颜色映射待增强。
- DEXPI UER-1234567 尚有数值 80 对应实际跨度78.74mm的可疑对象，P&ID数字可能是管径/位号而非尺寸。不能声称 P&ID 网络、阀门或仪表语义已恢复。
- openFrame OF-PP-SM30 的四个源标注是真实的（15、23、Ø45、Ø34.9），但源图无比例标签，原版纸面测值约为两倍（29.972、45.974、90.0006、69.8077mm）；候选保留原始文字和图线，不生成测量值错误的原生尺寸（4→0）。可信局部比例推断仍需增强。
- openFrame OF-AD-MCH-M45 的 11 实测11.88mm、OF-LL-65 的 52.5 实测54.0121mm且有空标签；不符合制造级验收。后者主尺寸为mm但确有原厂英制螺纹标记，未声称纯公制。
- 图面1:1、尺寸反推及页面纸面倍率只是重建证据；多比例视图仍需逐视口校准，63页手册未全部转换。旧的大型 CoreXY 装配超时仍未经本轮完整复跑。精确模式不转换扫描照片、不调用OCR。
- 原始 PDF、输出 DXF 未随报告发布；固定源提交、SHA256和结果见数据清单。使用 Python API EngineConfig(shx_text_fidelity="exact", cid_ocr_fallback=False)。实际DXF须人工复核，不是源CAD模型。
