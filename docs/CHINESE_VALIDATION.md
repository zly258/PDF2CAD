# 中文真实工程 PDF → DXF 专项验证

[English](CHINESE_VALIDATION.en.md) · [逐源链接、字体及SHA256](validation/chinese-sources.json) · [独立DXF读回统计](validation/chinese-results.json) · [尺寸关联验证](METRIC_VALIDATION.md)

## 实测摘要

23份新的真实公开工程文件、27页（非重复源哈希）：机械制造、表面工艺、线束、电路、BOM/装配、钢结构及公开建筑总平面图。22份含可抽取中文字符，1份线束仅轮廓文字，不能将其文字当作已识别。所有文件实际转换，独立ezdxf读取与结构审计均0错误/0修复。用exact、关闭CID OCR，不调用ONNX、未宣称扫描图或位图恢复。

| 检验指标 | 原版 | 当前 |
|---|---:|---:|
| 可独立读回DXF | 23/23 | 23/23 |
| 逐文件不同汉字命中累计 | 2317/2467 | **2467/2467** |
| 汉字字符多重集出现次数保留 | 5099/5395 | 5365/5395 |
| 源中文行/短语宽松匹配 | 829/873 | 856/873 |
| 原生尺寸对象 | 258 | 74 |
| 可解析线性正数尺寸测值偏差超诊断限 | 96/205 | 0/74 |

不同汉字为每个文件独立集合求和，不是字符准确率。字符多重集按源和输出较小次数相加，源重复印刷可能不应重复显示。短语是PyMuPDF源文本中含至少两个汉字的行，经NFKC及去空白后在实际DXF展开块、TEXT/MTEXT/原生标注文本的连接串中做宽松子串匹配；不能证明顺序、空间位置与语义。尺寸差按定义点有效测量与可解析正数标签，阈值max(0.05mm,标称值×2.5%)；拒绝不可靠标注后分母缩小，不是全尺寸恢复或制造验收。

## 真实问题和修复

1. **同名不同字体资源：** 两份RoboParty外观工艺图使用多个独立Type3/Type0字体资源，共用显示BaseFont名称而合法CID不同，旧版误判同一字体CMap塌缩、多个中文组被错误降级。源可搜索文本实际正确；按真实资源身份区分后，分别由7/76→76/76个不同汉字、8/127→127/127及8/126→126/126字符出现次数。仍保留同一实际字体的损坏映射检测，非禁用乱码校验。两图含约36%位图，不转位图。
2. **线束标题栏重复印刷：** 两份图在同字体/CID同颜色同角度近距离0.24pt重复印刷“日期”，导致旧组装成“日日期期”误判乱码。仅去除字高相近、重叠的相同汉字；不同位置的合法重复保持。恢复两个图中日期标签，源二次印刷次数不作为输出必须重复两次。
3. **中英混排技术说明：** 5页打印机主板图的一行“……双X双Y双Z……”属真实原文，旧判断先删除英文间隔误判中文连字。保留间隔后，213/221→221/221不同汉字，780/805→805/805字符出现次数；确实相邻乱码仍触发原判定。
4. **密集中文规划总图假尺寸：** 根据实际标题和规划词汇、密集线条的联合证据，只在明确的总平面图中要求原始数字、单一声明比例、真实定义点和尺寸界线。米后缀仅用于测量证据折算mm，原文不改。两张公开总图分别85,729与40,982源路径，旧30与153个原生对象中有25和70个可解析尺寸测值错配；当前均保留源矢量文字、不再生成原生尺寸。标题栏比例仍按源证据处理，不宣称还原全部真实工程尺寸。另真实螺纹转接环的推测7777与实际10.97mm跨距极端不一致，退回源图线，余4原生尺寸均符合诊断限。拒绝不是恢复。

## 实际对照（不是合成图）

![真实CMF中文说明恢复](validation/images/chinese-cmf-text.png)

![真实中文压块加工图转换](validation/images/chinese-machining-drawing.png)

原PDF直接渲染与实际保存DXF独立读回。Linux预览用已安装Noto CJK替代显示字体，未修改DXF实际保存字体/样式。字体、线宽与字距可能有显示差异。图源及授权见[许可说明](validation/CHINESE_SOURCE_NOTICES.md)。政府图及其他授权未确认图仅列原链接和统计，不公开截图/原文件。

## 逐文件测试结果

| 真实公开文件 | 页数 | 不同汉字命中A→B/源 | 中文短语A→B/源 | 原生尺寸A→B | 数字错配A→B | B顶层图元 |
|---|---:|---:|---:|---:|---:|---:|
| [机器人限位环工艺说明](https://github.com/Roboparty/rp1_hardware/blob/69d03044283d72c5684c0963823eee5213069b10/01_Mechanic/02_Manufacturing/01_CNC/CMF%E8%AF%B4%E6%98%8E/YCL.M000234_%E9%AB%8B%E5%85%B3%E8%8A%82%E9%99%90%E4%BD%8D%E7%8E%AF_CMF%E8%AF%B4%E6%98%8E.pdf) | 1 | 7→76/76 | 2→14/14 | 0→0 | 0→0 | 59 |
| [机器人小臂工艺说明](https://github.com/Roboparty/rp1_hardware/blob/69d03044283d72c5684c0963823eee5213069b10/01_Mechanic/02_Manufacturing/01_CNC/CMF%E8%AF%B4%E6%98%8E/YCL.M000312_%E5%B0%8F%E8%87%82%E4%B8%8B%E6%9C%AC%E4%BD%93_CMF%E8%AF%B4%E6%98%8E.pdf) | 1 | 7→76/76 | 2→14/14 | 0→0 | 0→0 | 59 |
| [PCBA加工要求](https://github.com/Roboparty/rp1_hardware/blob/69d03044283d72c5684c0963823eee5213069b10/02_PCB/12_RBE_PWR_BACKHUB/05_PCBA%E5%8A%A0%E5%B7%A5%E8%A6%81%E6%B1%82_BACKHUB.pdf) | 1 | 115→115/115 | 39→39/39 | 0→0 | 0→0 | 55 |
| [ARM信号线线束图](https://github.com/Roboparty/rp1_hardware/blob/69d03044283d72c5684c0963823eee5213069b10/03_Harness/Drawings/ARM_10_%E4%BF%A1%E5%8F%B7%E7%BA%BF.pdf) | 1 | 75→77/77 | 34→35/35 | 0→0 | 0→0 | 154 |
| [LED线束图](https://github.com/Roboparty/rp1_hardware/blob/69d03044283d72c5684c0963823eee5213069b10/03_Harness/Drawings/LED%E7%81%AF%E6%9D%BF%E7%BA%BF.pdf) | 1 | 85→87/87 | 33→34/34 | 0→0 | 0→0 | 102 |
| [机器人线束（轮廓文字）](https://github.com/Roboparty/rp1_hardware/blob/69d03044283d72c5684c0963823eee5213069b10/03_Harness/Drawings/RP1-BODY06-0%E7%BA%BF%E6%9D%90.pdf) | 1 | 0→0/0 | 0→0/0 | 0→0 | 0→0 | 2,139 |
| [打印机电机驱动原理图](https://github.com/0xC0FFEE-ZY/3D_Printer-Hardware-and-Firmware/blob/d1a80b8ef7774b2e39472fba165f3e8fe2cdea8d/%E7%A1%AC%E4%BB%B6%E8%AE%BE%E8%AE%A1_%E5%B7%A5%E7%A8%8B%E6%96%87%E4%BB%B6%EF%BC%88%E5%8E%9F%E7%90%86%E5%9B%BE%2BPCB%EF%BC%89/SCH_%E5%8F%8C%E8%B7%AFTMC2209%E7%94%B5%E6%9C%BA%E9%A9%B1%E5%8A%A8_0xC0FFEE_ZY_Printer.pdf) | 1 | 114→114/114 | 24→24/24 | 0→0 | 0→0 | 994 |
| [打印机主板电路图](https://github.com/0xC0FFEE-ZY/3D_Printer-Hardware-and-Firmware/blob/d1a80b8ef7774b2e39472fba165f3e8fe2cdea8d/%E7%A1%AC%E4%BB%B6%E8%AE%BE%E8%AE%A1_%E5%B7%A5%E7%A8%8B%E6%96%87%E4%BB%B6%EF%BC%88%E5%8E%9F%E7%90%86%E5%9B%BE%2BPCB%EF%BC%89/SCH_%E6%89%93%E5%8D%B0%E6%9C%BA%E4%B8%BB%E6%9D%BF_0xC0FFEE_ZY_Printer.pdf) | 5 | 213→221/221 | 84→85/85 | 0→0 | 0→0 | 4,387 |
| [平衡车BOM与装配图](https://github.com/macolin007/mcdgf/blob/fce0cbe12ae6b3b5d47ac5b12c97d7ae58bf952d/BOM%20and%20assembly%20drawing.pdf) | 1 | 166→166/166 | 56→56/57 | 0→0 | 0→0 | 1,893 |
| [腰部支架机械图](https://github.com/CloudEngineHub/Openloong-hardware/blob/3aeb3759661602092b74c33c271d3052e1a94280/QingLoong%20V2.5/zh/%E9%9D%92%E9%BE%99V2.5%20-%20%E4%BA%8C%E7%BB%B4%E5%9B%BE%E7%BA%B8/TA00-03-00-%E8%85%B0%E9%83%A8%E7%BB%84%E4%BB%B6-%E4%BA%8C%E7%BB%B4%E5%9B%BE%E7%BA%B8/TA00-03-0001-%E8%85%B0%E9%83%A8%E6%94%AF%E6%9E%B6.PDF) | 1 | 97→97/97 | 41→41/42 | 0→0 | 0→0 | 2,409 |
| [腰部支撑转轴](https://github.com/CloudEngineHub/Openloong-hardware/blob/3aeb3759661602092b74c33c271d3052e1a94280/QingLoong%20V2.5/zh/%E9%9D%92%E9%BE%99V2.5%20-%20%E4%BA%8C%E7%BB%B4%E5%9B%BE%E7%BA%B8/TA00-03-00-%E8%85%B0%E9%83%A8%E7%BB%84%E4%BB%B6-%E4%BA%8C%E7%BB%B4%E5%9B%BE%E7%BA%B8/TA00-03-0005-%E8%85%B0%E9%83%A8%E6%94%AF%E6%92%91%E8%BD%AC%E8%BD%B4.PDF) | 1 | 94→94/94 | 33→33/34 | 7→7 | 0→0 | 281 |
| [胸腔机架](https://github.com/CloudEngineHub/Openloong-hardware/blob/3aeb3759661602092b74c33c271d3052e1a94280/QingLoong%20V2.5/zh/%E9%9D%92%E9%BE%99V2.5%20-%20%E4%BA%8C%E7%BB%B4%E5%9B%BE%E7%BA%B8/TA00-04-00-%E8%83%B8%E8%85%94%E7%B3%BB%E7%BB%9F-%E4%BA%8C%E7%BB%B4%E5%9B%BE%E7%BA%B8/TA00-04-0001%20%E5%89%8D%E8%83%B8%E6%9C%BA%E6%9E%B6%20-%20%E5%9B%BE%E7%BA%B81.pdf) | 1 | 106→106/106 | 36→36/37 | 5→5 | 0→0 | 2,634 |
| [散热板](https://github.com/CloudEngineHub/Openloong-hardware/blob/3aeb3759661602092b74c33c271d3052e1a94280/QingLoong%20V2.5/zh/%E9%9D%92%E9%BE%99V2.5%20-%20%E4%BA%8C%E7%BB%B4%E5%9B%BE%E7%BA%B8/TA00-04-00-%E8%83%B8%E8%85%94%E7%B3%BB%E7%BB%9F-%E4%BA%8C%E7%BB%B4%E5%9B%BE%E7%BA%B8/TA00-04-0005%20WIFI%E6%95%A3%E7%83%AD%E6%9D%BF%20-%20%E5%9B%BE%E7%BA%B81.pdf) | 1 | 85→85/85 | 29→29/29 | 5→5 | 0→0 | 365 |
| [膝关节销轴](https://github.com/CloudEngineHub/Openloong-hardware/blob/3aeb3759661602092b74c33c271d3052e1a94280/QingLoong%20V2.5/zh/%E9%9D%92%E9%BE%99V2.5%20-%20%E4%BA%8C%E7%BB%B4%E5%9B%BE%E7%BA%B8/TA00-12-00-%E8%85%BF%E8%B6%B3%E7%B3%BB%E7%BB%9F-%E4%BA%8C%E7%BB%B4%E5%9B%BE%E7%BA%B8/TA00-12-00-0001%20%E8%86%9D%E5%85%B3%E8%8A%82%E9%94%80%E8%BD%B4.pdf) | 1 | 86→86/86 | 28→28/29 | 6→6 | 0→0 | 216 |
| [脚踝俯仰轴](https://github.com/CloudEngineHub/Openloong-hardware/blob/3aeb3759661602092b74c33c271d3052e1a94280/QingLoong%20V2.5/zh/%E9%9D%92%E9%BE%99V2.5%20-%20%E4%BA%8C%E7%BB%B4%E5%9B%BE%E7%BA%B8/TA00-12-00-%E8%85%BF%E8%B6%B3%E7%B3%BB%E7%BB%9F-%E4%BA%8C%E7%BB%B4%E5%9B%BE%E7%BA%B8/TA00-12-00-0006%E8%84%9A%E8%B8%9D%E4%BF%AF%E4%BB%B0%E8%BD%B4.pdf) | 1 | 111→111/111 | 34→34/35 | 15→15 | 0→0 | 297 |
| [压块加工图](https://github.com/guansk/ArcBlue-HMT-Lite/blob/8b5ed9b6e23af8c16be793d1557407da5425781e/fabrication_drawings/clamping_block.pdf) | 1 | 74→74/74 | 30→30/30 | 8→8 | 0→0 | 268 |
| [转接板](https://github.com/guansk/ArcBlue-HMT-Lite/blob/8b5ed9b6e23af8c16be793d1557407da5425781e/fabrication_drawings/equatorial_mount_adapter_plate.pdf) | 1 | 73→73/73 | 27→27/27 | 11→11 | 0→0 | 290 |
| [方管](https://github.com/guansk/ArcBlue-HMT-Lite/blob/8b5ed9b6e23af8c16be793d1557407da5425781e/fabrication_drawings/lower_square_tube_straight.pdf) | 1 | 72→72/72 | 27→27/27 | 1→1 | 0→0 | 117 |
| [螺纹转接环](https://github.com/guansk/ArcBlue-HMT-Lite/blob/8b5ed9b6e23af8c16be793d1557407da5425781e/fabrication_drawings/m78_to_m56_adapter_ring.pdf) | 1 | 82→82/82 | 29→29/29 | 5→4 | 1→0 | 259 |
| [钢管安装片](https://github.com/guansk/ArcBlue-HMT-Lite/blob/8b5ed9b6e23af8c16be793d1557407da5425781e/fabrication_drawings/steel_tube_mount_tab.pdf) | 1 | 72→72/72 | 28→28/28 | 7→7 | 0→0 | 169 |
| [上部方框](https://github.com/guansk/ArcBlue-HMT-Lite/blob/8b5ed9b6e23af8c16be793d1557407da5425781e/fabrication_drawings/upper_square_frame.pdf) | 1 | 87→87/87 | 30→30/30 | 5→5 | 0→0 | 185 |
| [公开建筑总平面图](https://pnr.sz.gov.cn/attachment/1/1614/1614169/12321810.pdf) | 1 | 141→141/141 | 53→53/56 | 30→0 | 25→0 | 26,618 |
| [公开屋顶总平面图](https://www.sz.gov.cn/attachment/1/1615/1615635/12329864.pdf) | 1 | 355→355/355 | 130→130/138 | 153→0 | 70→0 | 26,558 |

## 回归与局限

- 既有9份DTU（57尺寸）与4份光学工程图（54尺寸）全部真实重新生成DXF，原生标签和有效测值在四位小数精度逐项一致；227项自动测试，225通过、2跳过。
- 工艺说明、线束、加工图三个代表源另以AC1015和AC1009（GBK/SHX）分别转换6次，全部独立读回，源不同汉字、短语匹配与对应AC1032一致，0结构错/修复。不能等同真实Windows AutoCAD旧版本显示验证。
- 中文短语仍有17行宽松匹配未通过，字体样式/文字空间位置、复杂表格格子语义、多比例局部尺寸、位图和SHX纯轮廓文字的可编辑语义不是完整成功。机械图存在复杂螺纹、孔标注以及无原生尺寸的图，均不得宣称完整恢复。部分误判对象退回原线文字。
- 本轮仅exact关闭OCR；不把图框或工程备注勉强当尺寸。当前数据不代表单独针对SHX纯笔画完成OCR。
- 公开源依许可引用，不随仓库分发原PDF/DXF。复现：按源SHA下载并使用 `EngineConfig(shx_text_fidelity="exact", cid_ocr_fallback=False, dxf_version="AC1032")` 的 `convert_any_to_dxf`，用ezdxf独立读取及源PDF文字统计。详细数据见JSON。
