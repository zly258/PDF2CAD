# 真实工程 PDF → DXF：尺寸关联与多页比例验证

[English](METRIC_VALIDATION.en.md) · [中文工程图专项](CHINESE_VALIDATION.md) · [源数据、许可与 SHA256](validation/metric-sources.json) · [独立 DXF 读回数据](validation/metric-results.json) · [色彩与密集图保真](FIDELITY_VALIDATION.md) · [跨行业测试](INDUSTRY_VALIDATION.md)

## 实测结论

新增 **10份、16页真实公制工程PDF**，覆盖中文不锈钢结构与焊接件、沼气工程、光伏储能热沉及实际制造的SCARA焊接机器人原型。所有文件的所有页均实际转换，可由独立 ezdxf 读回，结构审计0错误/0修复。按可解析正值线性/对齐尺寸的实际定义点测量乘有效DIMLFAC核查：误差大于 max(0.05mm, 标称值2.5%) 的对象 **6/133→0/130**。这一诊断不是制造公差、尺寸语义认证或全面标注覆盖率。原生尺寸总数144→137，其中7项退回普通源文字/几何；不能因其不再是DIMENSION而算作全标注成功。

- **LibreSolar BMS C1（真实1:1公开工程图）：** 原版把旁边的78绑定到60mm实际箭头跨距，把16绑定到4mm跨距；新代码仅在独立页比例、真实定义点/箭头距离一致，且原图同轴唯一近邻标签更贴合尺寸线时恢复真实60/4标签。原78和16保留为独立TEXT，未删除、修改或猜测数字。原0.5mm的两根界线因短跨距重叠归在同一端，独立DXF测值0；修正为按最近真实箭头端匹配后，读回0.5mm。12个原生尺寸均保持。
- **沼气剖面：** 源400标注对应实际跨距约204.8933mm，不能确认关联，退回源图线文字；不把400强行写成测量正确的标注。变量Hg、Ho等仍为符号标注，不解为数值。
- **真实多比例SCARA图：** 七页中有1:2/1:1、3:1/4:1、2:1/1:1等标记。实测有局部比例标签却欠缺可信几何证据；不硬套局部比例。两项原生Φ42和Φ270的有效测量4.19095与26.98016mm被拒绝，其他复合/不一致标注一并保真退回。102→96原生标注，未声称局部视图已恢复到1:1。原生数值解析不再把2Φ30或3Φ422Φ35等复合数量+直径字串拼成230或342235。
- **局部尺寸倍率机制：** 支持明确局部比例标签、近邻唯一且至少2个不同原始数值及真实箭头/界线定义点相符时设置该标注的DIMLFAC覆盖。R12/R2000/R2018均经独立读取测试。此次真实SCARA未满足正向恢复条件，正向局部倍率验证仅为机制单测，不宣称真实局部视口已自动还原。
- **多页倍率串扰：** 将两张已验证原始页（沼气剖面和BMS）不改内容合并成回归输入，保纸面模式 arch_true_scale=False；不计新增源。旧多页最后一页倍率1覆盖所有标注，第一页150mm实际读回有效测值7.4955mm、600mm为29.9856mm。候选原页20.0096倍率独立保留，实际纸面定义点不移动，相应有效测值149.98196mm、599.99986mm；第二页仍为1。第一页10项/第二页12项原生尺寸与分别转换时一致；这不是模型几何已被放大至真实毫米，纸面距离仍保持原页。实际合并输出每页倍率另行返回并提示。

## 新增逐源实测

A/B为相同exact配置、关闭CID OCR（无ONNX），全部页。独立统计为DXF顶层对象；可解析列仅为线性数字检查分母。时间为同机有限并发观测，不作普遍提速承诺。

| 真实源 | 页 | B图元 | 原生A→B | 可解析线性A→B | 不一致A→B | A/B秒 |
|---|---:|---:|---:|---:|---:|---:|
| [octagonal_base_frame](https://github.com/guansk/ArcBlue-HMT-Lite/blob/8b5ed9b6e23af8c16be793d1557407da5425781e/fabrication_drawings/octagonal_base_frame.pdf) | 1 | 163 | 1→1 | 1→1 | 0→0 | 0.10/0.23 |
| [upper_welding_jig](https://github.com/guansk/ArcBlue-HMT-Lite/blob/8b5ed9b6e23af8c16be793d1557407da5425781e/fabrication_drawings/upper_welding_jig.pdf) | 1 | 310 | 0→0 | 0→0 | 0→0 | 0.16/0.20 |
| [mirror_cell_base](https://github.com/guansk/ArcBlue-HMT-Lite/blob/8b5ed9b6e23af8c16be793d1557407da5425781e/fabrication_drawings/mirror_cell_base.pdf) | 1 | 748 | 11→11 | 11→11 | 0→0 | 0.52/0.69 |
| [base_mounting_plate_A](https://github.com/guansk/ArcBlue-HMT-Lite/blob/8b5ed9b6e23af8c16be793d1557407da5425781e/fabrication_drawings/base_mounting_plate_A.pdf) | 1 | 344 | 6→6 | 6→6 | 0→0 | 0.21/0.19 |
| [middle_cross_beam](https://github.com/guansk/ArcBlue-HMT-Lite/blob/8b5ed9b6e23af8c16be793d1557407da5425781e/fabrication_drawings/middle_cross_beam.pdf) | 1 | 117 | 1→1 | 1→1 | 0→0 | 0.06/0.07 |
| [CE002_GA_Plan_and_Section_rev02](https://github.com/creativenergie/open-source-biogas-digester/blob/b7f632de823f647555edbd22a803f46f45c7513f/CE002%20GA%20Plan%20%26%20Section%20rev02.pdf) | 1 | 3,784 | 0→0 | 0→0 | 0→0 | 5.16/5.73 |
| [CE003_GA_Plan_and_Section_rev02](https://github.com/creativenergie/open-source-biogas-digester/blob/b7f632de823f647555edbd22a803f46f45c7513f/CE003%20GA%20Plan%20%26%20Section%20rev02.pdf) | 1 | 8,950 | 0→0 | 0→0 | 0→0 | 4.52/5.06 |
| [CE003_Section_AA_rev02](https://github.com/creativenergie/open-source-biogas-digester/blob/b7f632de823f647555edbd22a803f46f45c7513f/CE003%20Section%20AA%20rev02.pdf) | 1 | 90 | 11→10 | 4→3 | 1→0 | 1.73/2.25 |
| [bms_10003_BackPlateAsm](https://github.com/LibreSolar/bms-c1/blob/7c2dcc1c4f266ce2a977c386ddaa4319f1ed1095/housing/10003_BackPlateAsm.pdf) | 1 | 260 | 12→12 | 12→12 | 3→0 | 3.96/4.19 |
| [scara_drawings](https://github.com/Clip2004/scara-robot-rrp/blob/e7176e045b1fffc254641a30381dfe1ba95398e1/mechanical/drawings/drawings.pdf) | 7 | 1,325 | 102→96 | 98→96 | 2→0 | 3.26/3.19 |

## 真实对照与既有回归

源左为实际原PDF直接渲染，中/右为真实DXF独立读回渲染。相同裁切、视窗适配，字体/线宽显示可能不同；不使用虚构工程图。见[来源许可说明](validation/METRIC_SOURCE_NOTICES.md)。

![BMS原PDF、旧DXF、新DXF的同一区域](validation/images/metric-bms-detail.png)

![ArcBlue镜座制造图实际转换](validation/images/metric-arcblue-mirror-cell.png)

既有9份DTU制造原图18页共57项原生尺寸的标签、实测值逐项相同；既有四份 Imperial 光学零件图共54项原生标注同样保持（SM30的4项包含在内）。全套221项测试，219通过、2跳过、0失败。

## 局限与复现

中文焊接夹具图原生尺寸为0，沼气两个总平剖面文件也没有原生尺寸；矢量外形/文字输出可读，不宣称所有标注恢复。真实SCARA没有可信正向局部比例恢复，仍需逐视口人工校验。原光学局部11与52.5的正确原生关联未恢复，保持上次保真退回。扫描位图、完整OCR/真实AutoCAD显示、复杂剪切图案、制造验收均未验证；旧CoreXY整份超时未在本轮重跑。OpenBeam厂商多比例PDF下载403，未绕过或计入。尺寸标签仍以原始文字保存，比例覆盖不是自动重建工程设计意图。

配置 EngineConfig(shx_text_fidelity="exact", cid_ocr_fallback=False, dxf_version="AC1032")，使用 convert_any_to_dxf 实际入口；独立 ezdxf 读回每个 DIMENSION 的 get_measurement() 与 dimlfac (实体覆盖优先于样式)。来源固定提交及SHA记录，不分发原PDF或DXF。
