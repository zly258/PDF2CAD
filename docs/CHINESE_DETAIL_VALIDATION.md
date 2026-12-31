# 中文机械、电气工程图纸专项复测

[English](CHINESE_DETAIL_VALIDATION.en.md) · [原始来源和 SHA256](validation/chinese-detail-sources.json) · [逐图统计](validation/chinese-detail-results.json) · [上一轮中文验证](CHINESE_VALIDATION.md)

## 最终实测结果

新增18份真实公开工程 PDF（23页），同时复测13份已有中文图（17页），共31份/40页；另复测13份既有公制工程图。实际运行矢量 PDF→DXF，并由独立 ezdxf 读取、审计；exact 模式，不启用 OCR。基线为上一次中文专项提交 1dbd378。

| 指标 | 基线 | 当前 |
|---|---:|---:|
| 新增中文文件独立读回，零审计错误/修复 | 18/18 | 18/18 |
| 旧中文文件独立读回，零审计错误/修复 | 13/13 | 13/13 |
| 新增图逐文件不同汉字命中累计 | 1528/1528 | 1528/1528 |
| 旧中文图不同汉字命中累计 | 1604/1604 | 1604/1604 |
| 全部汉字出现次数多重集保留 | 6338/6374 | 6338/6374 |
| 中文行/短语宽松匹配 | 1137/1161 | 1138/1161 |
| 线性正数字尺寸错配（诊断限） | 1/102 | 0/101 |
| 13份图独立文本起点：精确匹配、在限内 | 452/488 | 456/488 |
| 13份既有公制对照尺寸数值、标签 | 111 | 111，全部一致 |

不同汉字按文件独立集合求和，不是OCR准确率；多重集按源与输出较小出现次数求和；短语经过 NFKC 及去空白后，以实际DXF文字连接串做子串匹配，不保证语义、顺序或排版。尺寸对照限为 max(0.05 mm, 名义值×2.5%)；不可靠的原生标注降级是保守处理，不是标注恢复。位置检查仅对单页中含两个以上汉字的源文本段，规范化精确匹配并取最近起点，限值 max(0.5pt, 源字体大小×10%)；不代表每个字符、表格单元或整个注释均正确。

## 真实错误与修复

- **倾斜中文技术说明**：机器人前胸机架图中旧输出“×.均布”，真实文字是“4.5均布”。旧逻辑将旋转字形的轴对齐包围框再次投影，混入相邻数字。改用实际字体推进量和变换矩阵后恢复原文，5个原生尺寸保持；该图中文短语由36/37至37/37。
- **拒绝不可靠的轮廓数字**：三角安装片图以真实声明比例校验推测数字。旧原生尺寸标签8、定义点有效测量约8.980mm，源数字没有与其可靠绑定；现拒绝该错误关联并保留源矢量，7个剩余原生尺寸在诊断限内。不是将其强行改为9或声称完整恢复。
- **不可编辑的轮廓文字明确提示**：真实纯轮廓线束的9009条候选文字笔画，分别压成113个块或保持散线；实际DXF展开读取后，两种模式53961条文字层线段在0.001mm限内一一匹配，最大端点差0.000142mm，均无审计错误。两个模式都只是保存外观；轮廓无法直接编辑为中文，不进行虚构识别。
- **空间位置和局限**：13份选定图的精确文本段起点命中453→457，其中在限内452→456；仍有32段未达到该项定义（31未精确匹配、1偏差超限）。源混合颜色/分段等合理拆分不应合并，不能以数量证明表格已恢复。两个密集规划图中，一张多匹配3个源短语，另一张少3个，确有文字分组或顺序变化，汉字数量保持；未宣称排版全部修复。
- 全套代码回归228项：226通过，2跳过，0失败。未做Windows AutoCAD真机验收；未验证扫描位图OCR、全部尺寸恢复或表格语义。真实性优先，不虚报性能提升。

## 真实源图和独立DXF读回（非合成）

![真实三角安装片：源PDF与DXF](validation/images/chinese-detail-bracket.png)

![真实加工图：源PDF与DXF](validation/images/chinese-detail-machining.png)

原PDF直接渲染，DXF由独立读回生成；Linux使用Noto CJK显示替代字体，未修改保存后的DXF样式。源图许可见[来源说明](validation/CHINESE_SOURCE_NOTICES.md)；未确认授权的工程图只保留链接和数据统计，不重新分发原始图纸。

## 逐图结果

| 真实来源 | 页 | 不同汉字 前→后/源 | 短语 前→后/源 | 原生尺寸 前→后 | 数字错配 前→后 |
|---|---|---|---|---|---|
| [old_cn_01 YCL.M000234_髋关节限位环_CMF说明](https://github.com/Roboparty/rp1_hardware/blob/69d03044283d72c5684c0963823eee5213069b10/01_Mechanic/02_Manufacturing/01_CNC/CMF%E8%AF%B4%E6%98%8E/YCL.M000234_%E9%AB%8B%E5%85%B3%E8%8A%82%E9%99%90%E4%BD%8D%E7%8E%AF_CMF%E8%AF%B4%E6%98%8E.pdf) | 1 | 76→76/76 | 14→14/14 | 0→0 | 0→0 |
| [old_cn_04 ARM_10_信号线](https://github.com/Roboparty/rp1_hardware/blob/69d03044283d72c5684c0963823eee5213069b10/03_Harness/Drawings/ARM_10_%E4%BF%A1%E5%8F%B7%E7%BA%BF.pdf) | 1 | 77→77/77 | 35→35/35 | 0→0 | 0→0 |
| [old_cn_06 RP1-BODY06-0线材](https://github.com/Roboparty/rp1_hardware/blob/69d03044283d72c5684c0963823eee5213069b10/03_Harness/Drawings/RP1-BODY06-0%E7%BA%BF%E6%9D%90.pdf) | 1 | 0→0/0 | 0→0/0 | 0→0 | 0→0 |
| [old_cn_08 SCH_打印机主板_0xC0FFEE_ZY_Printer](https://github.com/0xC0FFEE-ZY/3D_Printer-Hardware-and-Firmware/blob/d1a80b8ef7774b2e39472fba165f3e8fe2cdea8d/%E7%A1%AC%E4%BB%B6%E8%AE%BE%E8%AE%A1_%E5%B7%A5%E7%A8%8B%E6%96%87%E4%BB%B6%EF%BC%88%E5%8E%9F%E7%90%86%E5%9B%BE%2BPCB%EF%BC%89/SCH_%E6%89%93%E5%8D%B0%E6%9C%BA%E4%B8%BB%E6%9D%BF_0xC0FFEE_ZY_Printer.pdf) | 5 | 221→221/221 | 85→85/85 | 0→0 | 0→0 |
| [old_cn_09 BOM and assembly drawing](https://github.com/macolin007/mcdgf/blob/fce0cbe12ae6b3b5d47ac5b12c97d7ae58bf952d/BOM%20and%20assembly%20drawing.pdf) | 1 | 166→166/166 | 56→56/57 | 0→0 | 0→0 |
| [old_cn_10 TA00-03-0001-腰部支架](https://github.com/CloudEngineHub/Openloong-hardware/blob/3aeb3759661602092b74c33c271d3052e1a94280/QingLoong%20V2.5/zh/%E9%9D%92%E9%BE%99V2.5%20-%20%E4%BA%8C%E7%BB%B4%E5%9B%BE%E7%BA%B8/TA00-03-00-%E8%85%B0%E9%83%A8%E7%BB%84%E4%BB%B6-%E4%BA%8C%E7%BB%B4%E5%9B%BE%E7%BA%B8/TA00-03-0001-%E8%85%B0%E9%83%A8%E6%94%AF%E6%9E%B6.PDF) | 1 | 97→97/97 | 41→41/42 | 0→0 | 0→0 |
| [old_cn_11 TA00-03-0005-腰部支撑转轴](https://github.com/CloudEngineHub/Openloong-hardware/blob/3aeb3759661602092b74c33c271d3052e1a94280/QingLoong%20V2.5/zh/%E9%9D%92%E9%BE%99V2.5%20-%20%E4%BA%8C%E7%BB%B4%E5%9B%BE%E7%BA%B8/TA00-03-00-%E8%85%B0%E9%83%A8%E7%BB%84%E4%BB%B6-%E4%BA%8C%E7%BB%B4%E5%9B%BE%E7%BA%B8/TA00-03-0005-%E8%85%B0%E9%83%A8%E6%94%AF%E6%92%91%E8%BD%AC%E8%BD%B4.PDF) | 1 | 94→94/94 | 33→33/34 | 7→7 | 0→0 |
| [old_cn_12 TA00-04-0001 前胸机架 - 图纸1](https://github.com/CloudEngineHub/Openloong-hardware/blob/3aeb3759661602092b74c33c271d3052e1a94280/QingLoong%20V2.5/zh/%E9%9D%92%E9%BE%99V2.5%20-%20%E4%BA%8C%E7%BB%B4%E5%9B%BE%E7%BA%B8/TA00-04-00-%E8%83%B8%E8%85%94%E7%B3%BB%E7%BB%9F-%E4%BA%8C%E7%BB%B4%E5%9B%BE%E7%BA%B8/TA00-04-0001%20%E5%89%8D%E8%83%B8%E6%9C%BA%E6%9E%B6%20-%20%E5%9B%BE%E7%BA%B81.pdf) | 1 | 106→106/106 | 36→37/37 | 5→5 | 0→0 |
| [old_cn_14 TA00-12-00-0001 膝关节销轴](https://github.com/CloudEngineHub/Openloong-hardware/blob/3aeb3759661602092b74c33c271d3052e1a94280/QingLoong%20V2.5/zh/%E9%9D%92%E9%BE%99V2.5%20-%20%E4%BA%8C%E7%BB%B4%E5%9B%BE%E7%BA%B8/TA00-12-00-%E8%85%BF%E8%B6%B3%E7%B3%BB%E7%BB%9F-%E4%BA%8C%E7%BB%B4%E5%9B%BE%E7%BA%B8/TA00-12-00-0001%20%E8%86%9D%E5%85%B3%E8%8A%82%E9%94%80%E8%BD%B4.pdf) | 1 | 86→86/86 | 28→28/29 | 6→6 | 0→0 |
| [old_cn_15 TA00-12-00-0006脚踝俯仰轴](https://github.com/CloudEngineHub/Openloong-hardware/blob/3aeb3759661602092b74c33c271d3052e1a94280/QingLoong%20V2.5/zh/%E9%9D%92%E9%BE%99V2.5%20-%20%E4%BA%8C%E7%BB%B4%E5%9B%BE%E7%BA%B8/TA00-12-00-%E8%85%BF%E8%B6%B3%E7%B3%BB%E7%BB%9F-%E4%BA%8C%E7%BB%B4%E5%9B%BE%E7%BA%B8/TA00-12-00-0006%E8%84%9A%E8%B8%9D%E4%BF%AF%E4%BB%B0%E8%BD%B4.pdf) | 1 | 111→111/111 | 34→34/35 | 15→15 | 0→0 |
| [old_cn_16 clamping_block](https://github.com/guansk/ArcBlue-HMT-Lite/blob/8b5ed9b6e23af8c16be793d1557407da5425781e/fabrication_drawings/clamping_block.pdf) | 1 | 74→74/74 | 30→30/30 | 8→8 | 0→0 |
| [old_cn_22 gov_architecture](https://pnr.sz.gov.cn/attachment/1/1614/1614169/12321810.pdf) | 1 | 141→141/141 | 53→56/56 | 0→0 | 0→0 |
| [old_cn_23 gov_residential](https://www.sz.gov.cn/attachment/1/1615/1615635/12329864.pdf) | 1 | 355→355/355 | 130→127/138 | 0→0 | 0→0 |
| [new_01 TA00-03-0003-侧摆电机支架](https://github.com/CloudEngineHub/Openloong-hardware/blob/3aeb3759661602092b74c33c271d3052e1a94280/QingLoong%20V2.5/zh/%E9%9D%92%E9%BE%99V2.5%20-%20%E4%BA%8C%E7%BB%B4%E5%9B%BE%E7%BA%B8/TA00-03-00-%E8%85%B0%E9%83%A8%E7%BB%84%E4%BB%B6-%E4%BA%8C%E7%BB%B4%E5%9B%BE%E7%BA%B8/TA00-03-0003-%E4%BE%A7%E6%91%86%E7%94%B5%E6%9C%BA%E6%94%AF%E6%9E%B6.PDF) | 1 | 100→100/100 | 40→40/41 | 8→8 | 0→0 |
| [new_02 TA00-03-0004-前摆电机支架](https://github.com/CloudEngineHub/Openloong-hardware/blob/3aeb3759661602092b74c33c271d3052e1a94280/QingLoong%20V2.5/zh/%E9%9D%92%E9%BE%99V2.5%20-%20%E4%BA%8C%E7%BB%B4%E5%9B%BE%E7%BA%B8/TA00-03-00-%E8%85%B0%E9%83%A8%E7%BB%84%E4%BB%B6-%E4%BA%8C%E7%BB%B4%E5%9B%BE%E7%BA%B8/TA00-03-0004-%E5%89%8D%E6%91%86%E7%94%B5%E6%9C%BA%E6%94%AF%E6%9E%B6.PDF) | 1 | 105→105/105 | 33→33/34 | 0→0 | 0→0 |
| [new_03 TA00-03-0006-定位销](https://github.com/CloudEngineHub/Openloong-hardware/blob/3aeb3759661602092b74c33c271d3052e1a94280/QingLoong%20V2.5/zh/%E9%9D%92%E9%BE%99V2.5%20-%20%E4%BA%8C%E7%BB%B4%E5%9B%BE%E7%BA%B8/TA00-03-00-%E8%85%B0%E9%83%A8%E7%BB%84%E4%BB%B6-%E4%BA%8C%E7%BB%B4%E5%9B%BE%E7%BA%B8/TA00-03-0006-%E5%AE%9A%E4%BD%8D%E9%94%80.PDF) | 1 | 81→81/81 | 30→30/31 | 2→2 | 0→0 |
| [new_04 TA00-04-0008 主控固定件（副） - 图纸1](https://github.com/CloudEngineHub/Openloong-hardware/blob/3aeb3759661602092b74c33c271d3052e1a94280/QingLoong%20V2.5/zh/%E9%9D%92%E9%BE%99V2.5%20-%20%E4%BA%8C%E7%BB%B4%E5%9B%BE%E7%BA%B8/TA00-04-00-%E8%83%B8%E8%85%94%E7%B3%BB%E7%BB%9F-%E4%BA%8C%E7%BB%B4%E5%9B%BE%E7%BA%B8/TA00-04-0008%20%E4%B8%BB%E6%8E%A7%E5%9B%BA%E5%AE%9A%E4%BB%B6%EF%BC%88%E5%89%AF%EF%BC%89%20-%20%E5%9B%BE%E7%BA%B81.pdf) | 1 | 99→99/99 | 36→36/36 | 6→6 | 0→0 |
| [new_05 TA00-04-0009 云盒支撑板 - 图纸1](https://github.com/CloudEngineHub/Openloong-hardware/blob/3aeb3759661602092b74c33c271d3052e1a94280/QingLoong%20V2.5/zh/%E9%9D%92%E9%BE%99V2.5%20-%20%E4%BA%8C%E7%BB%B4%E5%9B%BE%E7%BA%B8/TA00-04-00-%E8%83%B8%E8%85%94%E7%B3%BB%E7%BB%9F-%E4%BA%8C%E7%BB%B4%E5%9B%BE%E7%BA%B8/TA00-04-0009%20%E4%BA%91%E7%9B%92%E6%94%AF%E6%92%91%E6%9D%BF%20-%20%E5%9B%BE%E7%BA%B81.pdf) | 1 | 99→99/99 | 29→29/29 | 10→10 | 0→0 |
| [new_06 TA00-12-00-0013十字俯仰轴](https://github.com/CloudEngineHub/Openloong-hardware/blob/3aeb3759661602092b74c33c271d3052e1a94280/QingLoong%20V2.5/zh/%E9%9D%92%E9%BE%99V2.5%20-%20%E4%BA%8C%E7%BB%B4%E5%9B%BE%E7%BA%B8/TA00-12-00-%E8%85%BF%E8%B6%B3%E7%B3%BB%E7%BB%9F-%E4%BA%8C%E7%BB%B4%E5%9B%BE%E7%BA%B8/TA00-12-00-0013%E5%8D%81%E5%AD%97%E4%BF%AF%E4%BB%B0%E8%BD%B4.pdf) | 1 | 111→111/111 | 34→34/35 | 10→10 | 0→0 |
| [new_07 TA00-12-00-0015十字侧摆轴衬套](https://github.com/CloudEngineHub/Openloong-hardware/blob/3aeb3759661602092b74c33c271d3052e1a94280/QingLoong%20V2.5/zh/%E9%9D%92%E9%BE%99V2.5%20-%20%E4%BA%8C%E7%BB%B4%E5%9B%BE%E7%BA%B8/TA00-12-00-%E8%85%BF%E8%B6%B3%E7%B3%BB%E7%BB%9F-%E4%BA%8C%E7%BB%B4%E5%9B%BE%E7%BA%B8/TA00-12-00-0015%E5%8D%81%E5%AD%97%E4%BE%A7%E6%91%86%E8%BD%B4%E8%A1%AC%E5%A5%97.pdf) | 1 | 87→87/87 | 28→28/29 | 5→5 | 0→0 |
| [new_08 Back-GPIO线材](https://github.com/Roboparty/rp1_hardware/blob/69d03044283d72c5684c0963823eee5213069b10/03_Harness/Drawings/Back-GPIO%E7%BA%BF%E6%9D%90.pdf) | 1 | 97→97/97 | 37→37/37 | 0→0 | 0→0 |
| [new_09 Body-485线材](https://github.com/Roboparty/rp1_hardware/blob/69d03044283d72c5684c0963823eee5213069b10/03_Harness/Drawings/Body-485%E7%BA%BF%E6%9D%90.pdf) | 1 | 89→89/89 | 35→35/35 | 0→0 | 0→0 |
| [new_10 主控供电线](https://github.com/Roboparty/rp1_hardware/blob/69d03044283d72c5684c0963823eee5213069b10/03_Harness/Drawings/%E4%B8%BB%E6%8E%A7%E4%BE%9B%E7%94%B5%E7%BA%BF.pdf) | 1 | 76→76/76 | 33→33/33 | 0→0 | 0→0 |
| [new_11 小电池保护板长线](https://github.com/Roboparty/rp1_hardware/blob/69d03044283d72c5684c0963823eee5213069b10/03_Harness/Drawings/%E5%B0%8F%E7%94%B5%E6%B1%A0%E4%BF%9D%E6%8A%A4%E6%9D%BF%E9%95%BF%E7%BA%BF.pdf) | 1 | 75→75/75 | 31→31/31 | 0→0 | 0→0 |
| [new_12 RP1-ARM07-0线材](https://github.com/Roboparty/rp1_hardware/blob/69d03044283d72c5684c0963823eee5213069b10/03_Harness/Drawings/RP1-ARM07-0%E7%BA%BF%E6%9D%90.pdf) | 1 | 125→125/125 | 51→51/53 | 0→0 | 0→0 |
| [new_13 06_PCB_PDF_IMU_2026-09-16](https://github.com/Roboparty/rp1_hardware/blob/69d03044283d72c5684c0963823eee5213069b10/02_PCB/10_RBE-SENS-IMU/06_PCB_PDF_IMU_2026-09-16.pdf) | 6 | 22→22/22 | 9→9/9 | 0→0 | 0→0 |
| [new_14 focuser_drawtube](https://github.com/guansk/ArcBlue-HMT-Lite/blob/8b5ed9b6e23af8c16be793d1557407da5425781e/fabrication_drawings/focuser_drawtube.pdf) | 1 | 83→83/83 | 30→30/30 | 5→5 | 0→0 |
| [new_15 middle_diagonal_tube](https://github.com/guansk/ArcBlue-HMT-Lite/blob/8b5ed9b6e23af8c16be793d1557407da5425781e/fabrication_drawings/middle_diagonal_tube.pdf) | 1 | 72→72/72 | 27→27/27 | 2→2 | 0→0 |
| [new_16 upper_frame_triangular_mount_tab](https://github.com/guansk/ArcBlue-HMT-Lite/blob/8b5ed9b6e23af8c16be793d1557407da5425781e/fabrication_drawings/upper_frame_triangular_mount_tab.pdf) | 1 | 72→72/72 | 26→26/26 | 8→7 | 1→0 |
| [new_17 carbon_vane_plate](https://github.com/guansk/ArcBlue-HMT-Lite/blob/8b5ed9b6e23af8c16be793d1557407da5425781e/fabrication_drawings/carbon_vane_plate.pdf) | 1 | 68→68/68 | 27→27/27 | 0→0 | 0→0 |
| [new_18 ptfe_pad_block](https://github.com/guansk/ArcBlue-HMT-Lite/blob/8b5ed9b6e23af8c16be793d1557407da5425781e/fabrication_drawings/ptfe_pad_block.pdf) | 1 | 67→67/67 | 26→26/26 | 5→5 | 0→0 |
