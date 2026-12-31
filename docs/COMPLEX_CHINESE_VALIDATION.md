# 复杂中文工程图转换验证

[English](COMPLEX_CHINESE_VALIDATION.en.md) · [来源及原PDF/提取页SHA256](validation/complex-chinese-sources.json) · [完整实测数据](validation/complex-chinese-results.json) · [基础中文专项](CHINESE_DETAIL_VALIDATION.md)

> 后续复测：[源字体反查与 CNC 工程图验证](FONT_RECOVERY_VALIDATION.md) 已在新增资料中恢复该批缺失 ToUnicode 的真实字形映射；本页保留当时测量结果。

## 真实测试范围

30张实际公开工程图纸及设备资料，累计 422,350 条 PyMuPDF 源绘图路径，非合成样例：完整14页钢结构施工图（含总体说明、轴网、钢梁柱节点和详图）；7页排水泵站施工图；格兰富泵剖面及零部件清单2页；丹佛斯液压转向器、阀门、蝶阀资料5页；水厂布置1页；钢结构围挡详图1页。厂家资料与完整CAD施工图分列。最大91,885路径页是**密集钢结构技术说明与表格**，不是机械装配视图。钢结构施工图实际图形页最高28,650路径。

所有图均实际转换为 AC1032 DXF，以 exact 模式、关闭CID OCR，独立 ezdxf 读回和结构审计。仅矢量处理：大量原始中文为轮廓，无法直接编辑；少量位图印章/图像并未被恢复。数份公开环评报告中的工艺图实为整页扫描，未加入矢量结果分母，不算成功。

## 实测结果

| 指标 | 基线 | 当前 |
|---|---:|---:|
| 独立DXF读回，0审计错误/修复 | 30/30 | 30/30 |
| 顶层图元累计 | 158,932 | 159,157 |
| 原生尺寸对象 | 203 | 88 |
| 可解析正数字尺寸错配 | 16/34 | 0/7 |
| 单独可编辑文字段 | 1113 | 1113 |
| 候选轮廓文字笔画 | 163,579 | 163,625 |
| 原有13份公制控制图（标签及有效测值） | 111 | 111 全部一致 |
| 块及图元有序DXF标签一致（忽略句柄/归属） | — | 25/30 |

尺寸诊断限为 max(0.05mm, 名义值×2.5%)，退回原始矢量不等于恢复尺寸。空文本但有精确轮廓的标注对象仍可能不可语义确认，不能以原生对象数量宣称工程验收。标签比较为 BLOCKS/ENTITIES 两部分有序标签SHA256，忽略对象句柄及归属码，不代表全部PDF视觉语义。

## 优化与实际问题

- **重复闭合线扫描、块去重性能**：闭合折线按同图层两端点空间网格候选过滤，保留原精确距离判定和首匹配顺序。块匹配按原算法已经要求一致的结构签名分桶，原容差与匹配优先级不变。91,885路径、29,222个DXF顶层图元的真实技术说明页，原转换260.504秒，新37.958秒（不同并发环境下实际运行耗时，非隔离基准；约6.9倍观察值），两个DXF的BLOCKS/ENTITIES标签SHA256完全相同，独立回读0/0。第一次优化后组合运行在文件写完后读回进程异常退出139，独立读回成功；重新单独转换、独立读回再次成功，未隐瞒异常。
- **虚假测量及错误全页比例**：钢结构5、6、7页无原始文字且无可信比例的无标签候选尺寸，分别从56→10、37→7、13→1；14页两个数值与定义点不符的候选拒绝后回退为原矢量。泵站106页25个重复近等跨距轮廓，却出现1、2、7等冲突数字，误将符号编号用于比例推断；拒绝后25→0，错误1.4226mm/pt改为纸面0.3528mm/pt（低置信度，实际工程比例仍需确认）。泵站105页7个一致的建筑尺寸保留，非全面禁用原生标注。
- **源PDF自身损坏**：泵站102、103页的SimSun映射导致独立PDF提取原文混杂多种Unicode区与控制字符；所谓34个不同汉字未恢复为正确中文。不能将这种损坏源文本当真值。其余可读源中文字集合累计555/555保留，不是字符顺序/表格语义或OCR准确率。仍需解决损坏字体的真实映射，以及扫描图、精细线宽和局部详图比例。
- 全套回归231项：229通过、2跳过、0失败；真实原有控制图111项一致。未进行Windows AutoCAD真机验证。

## 图纸效果

[完整钢结构轴网及节点图原PDF（第3页）](https://sunshineplatform.oss-cn-hangzhou.aliyuncs.com/engineer/33209announcement666741d418364815a6d6aaccee5b5a4c.pdf#page=3) · [格兰富泵剖面及明细表（第33页）](https://api.grundfos.com/literature/Grundfosliterature-6859315.pdf#page=33) · [泵站电气平面（第105页）](https://www.szzyjy.com.cn/uploadfile/0a554c3b-46ec-4cd0-b404-abba18de1fbb/%E5%A4%A7%E5%90%8C%E8%B7%AF%E4%B8%8B%E7%A9%BF%E9%9B%A8%E6%B0%B4%E7%AE%A1%E6%8F%90%E5%8D%87%E6%94%B9%E9%80%A0%E9%A1%B9%E7%9B%AE%E6%8B%9B%E6%A0%87%E5%9B%BE%E7%BA%B8.pdf#page=105)

原图公开可访问不等于许可再分发；本报告提供真实链接、源哈希与实际测试结果，不将未经确认版权的原PDF、DXF或对照截图提交到公开仓库。

## 逐图测试

| 原始图纸/页码 | 矢量路径 | DXF图元 前→后 | 原生尺寸 前→后 | 数值错配 前→后 | 图元/块标签一致 |
|---|---|---|---|---|---|
| [butterfly_004](https://assets.danfoss.com/documents/latest/414681/AI165686469433zh-000801.pdf#page=4) | 550 | 1,321→1,321 | 0→0 | 0→0 | Yes |
| [butterfly_005](https://assets.danfoss.com/documents/latest/414681/AI165686469433zh-000801.pdf#page=5) | 1,884 | 2,813→2,813 | 0→0 | 0→0 | Yes |
| [enclosure_008](https://upload-center.oss-cn-shenzhen.aliyuncs.com/choicelink-offlineSys%2FZmBQg-VtCe.pdf?filename=%E4%B8%9C%E6%BA%90%E5%8E%BF%E5%8D%AB%E7%94%9F%E8%81%8C%E4%B8%9A%E6%8A%80%E6%9C%AF%E5%AD%A6%E6%A0%A1%28%E5%8C%97%E6%A0%A1%E5%8C%BA%29%E4%B8%B4%E6%97%B6%E5%9B%B4%E6%8C%A1%E6%96%BD%E5%B7%A5%E5%9B%BE.pdf#page=8) | 11,897 | 4,497→4,497 | 0→0 | 0→0 | Yes |
| [hydraulic_008](https://assets.danfoss.com/documents/latest/54175/BC152986483577zh-CN0201.pdf#page=8) | 1,154 | 584→584 | 0→0 | 0→0 | Yes |
| [hydraulic_010](https://assets.danfoss.com/documents/latest/54175/BC152986483577zh-CN0201.pdf#page=10) | 751 | 356→356 | 0→0 | 0→0 | Yes |
| [pump_033](https://api.grundfos.com/literature/Grundfosliterature-6859315.pdf#page=33) | 4,455 | 2,640→2,640 | 0→0 | 0→0 | Yes |
| [pump_035](https://api.grundfos.com/literature/Grundfosliterature-6859315.pdf#page=35) | 5,145 | 3,543→3,543 | 0→0 | 0→0 | Yes |
| [pumpstation_100](https://www.szzyjy.com.cn/uploadfile/0a554c3b-46ec-4cd0-b404-abba18de1fbb/%E5%A4%A7%E5%90%8C%E8%B7%AF%E4%B8%8B%E7%A9%BF%E9%9B%A8%E6%B0%B4%E7%AE%A1%E6%8F%90%E5%8D%87%E6%94%B9%E9%80%A0%E9%A1%B9%E7%9B%AE%E6%8B%9B%E6%A0%87%E5%9B%BE%E7%BA%B8.pdf#page=100) | 12,942 | 2,242→2,242 | 0→0 | 0→0 | Yes |
| [pumpstation_101](https://www.szzyjy.com.cn/uploadfile/0a554c3b-46ec-4cd0-b404-abba18de1fbb/%E5%A4%A7%E5%90%8C%E8%B7%AF%E4%B8%8B%E7%A9%BF%E9%9B%A8%E6%B0%B4%E7%AE%A1%E6%8F%90%E5%8D%87%E6%94%B9%E9%80%A0%E9%A1%B9%E7%9B%AE%E6%8B%9B%E6%A0%87%E5%9B%BE%E7%BA%B8.pdf#page=101) | 10,381 | 2,215→2,215 | 0→0 | 0→0 | Yes |
| [pumpstation_102](https://www.szzyjy.com.cn/uploadfile/0a554c3b-46ec-4cd0-b404-abba18de1fbb/%E5%A4%A7%E5%90%8C%E8%B7%AF%E4%B8%8B%E7%A9%BF%E9%9B%A8%E6%B0%B4%E7%AE%A1%E6%8F%90%E5%8D%87%E6%94%B9%E9%80%A0%E9%A1%B9%E7%9B%AE%E6%8B%9B%E6%A0%87%E5%9B%BE%E7%BA%B8.pdf#page=102) | 6,284 | 3,112→3,112 | 0→0 | 0→0 | Yes |
| [pumpstation_103](https://www.szzyjy.com.cn/uploadfile/0a554c3b-46ec-4cd0-b404-abba18de1fbb/%E5%A4%A7%E5%90%8C%E8%B7%AF%E4%B8%8B%E7%A9%BF%E9%9B%A8%E6%B0%B4%E7%AE%A1%E6%8F%90%E5%8D%87%E6%94%B9%E9%80%A0%E9%A1%B9%E7%9B%AE%E6%8B%9B%E6%A0%87%E5%9B%BE%E7%BA%B8.pdf#page=103) | 7,216 | 3,883→3,883 | 0→0 | 0→0 | Yes |
| [pumpstation_104](https://www.szzyjy.com.cn/uploadfile/0a554c3b-46ec-4cd0-b404-abba18de1fbb/%E5%A4%A7%E5%90%8C%E8%B7%AF%E4%B8%8B%E7%A9%BF%E9%9B%A8%E6%B0%B4%E7%AE%A1%E6%8F%90%E5%8D%87%E6%94%B9%E9%80%A0%E9%A1%B9%E7%9B%AE%E6%8B%9B%E6%A0%87%E5%9B%BE%E7%BA%B8.pdf#page=104) | 8,892 | 2,945→2,945 | 0→0 | 0→0 | Yes |
| [pumpstation_105](https://www.szzyjy.com.cn/uploadfile/0a554c3b-46ec-4cd0-b404-abba18de1fbb/%E5%A4%A7%E5%90%8C%E8%B7%AF%E4%B8%8B%E7%A9%BF%E9%9B%A8%E6%B0%B4%E7%AE%A1%E6%8F%90%E5%8D%87%E6%94%B9%E9%80%A0%E9%A1%B9%E7%9B%AE%E6%8B%9B%E6%A0%87%E5%9B%BE%E7%BA%B8.pdf#page=105) | 10,546 | 3,806→3,806 | 7→7 | 0→0 | Yes |
| [pumpstation_106](https://www.szzyjy.com.cn/uploadfile/0a554c3b-46ec-4cd0-b404-abba18de1fbb/%E5%A4%A7%E5%90%8C%E8%B7%AF%E4%B8%8B%E7%A9%BF%E9%9B%A8%E6%B0%B4%E7%AE%A1%E6%8F%90%E5%8D%87%E6%94%B9%E9%80%A0%E9%A1%B9%E7%9B%AE%E6%8B%9B%E6%A0%87%E5%9B%BE%E7%BA%B8.pdf#page=106) | 11,292 | 5,184→5,444 | 25→0 | 14→0 | 否（标注逻辑改变） |
| [steel_001](https://sunshineplatform.oss-cn-hangzhou.aliyuncs.com/engineer/33209announcement666741d418364815a6d6aaccee5b5a4c.pdf#page=1) | 11,059 | 4,594→4,594 | 0→0 | 0→0 | Yes |
| [steel_002](https://sunshineplatform.oss-cn-hangzhou.aliyuncs.com/engineer/33209announcement666741d418364815a6d6aaccee5b5a4c.pdf#page=2) | 91,885 | 29,222→29,222 | 0→0 | 0→0 | Yes |
| [steel_003](https://sunshineplatform.oss-cn-hangzhou.aliyuncs.com/engineer/33209announcement666741d418364815a6d6aaccee5b5a4c.pdf#page=3) | 28,650 | 10,024→10,024 | 0→0 | 0→0 | Yes |
| [steel_004](https://sunshineplatform.oss-cn-hangzhou.aliyuncs.com/engineer/33209announcement666741d418364815a6d6aaccee5b5a4c.pdf#page=4) | 16,154 | 6,787→6,787 | 0→0 | 0→0 | Yes |
| [steel_005](https://sunshineplatform.oss-cn-hangzhou.aliyuncs.com/engineer/33209announcement666741d418364815a6d6aaccee5b5a4c.pdf#page=5) | 22,931 | 7,725→7,683 | 56→10 | 0→0 | 否（标注逻辑改变） |
| [steel_006](https://sunshineplatform.oss-cn-hangzhou.aliyuncs.com/engineer/33209announcement666741d418364815a6d6aaccee5b5a4c.pdf#page=6) | 14,312 | 4,490→4,464 | 37→7 | 0→0 | 否（标注逻辑改变） |
| [steel_007](https://sunshineplatform.oss-cn-hangzhou.aliyuncs.com/engineer/33209announcement666741d418364815a6d6aaccee5b5a4c.pdf#page=7) | 18,802 | 7,921→7,950 | 13→1 | 0→0 | 否（标注逻辑改变） |
| [steel_008](https://sunshineplatform.oss-cn-hangzhou.aliyuncs.com/engineer/33209announcement666741d418364815a6d6aaccee5b5a4c.pdf#page=8) | 11,320 | 4,589→4,589 | 0→0 | 0→0 | Yes |
| [steel_009](https://sunshineplatform.oss-cn-hangzhou.aliyuncs.com/engineer/33209announcement666741d418364815a6d6aaccee5b5a4c.pdf#page=9) | 15,624 | 6,198→6,198 | 0→0 | 0→0 | Yes |
| [steel_010](https://sunshineplatform.oss-cn-hangzhou.aliyuncs.com/engineer/33209announcement666741d418364815a6d6aaccee5b5a4c.pdf#page=10) | 13,904 | 5,111→5,111 | 0→0 | 0→0 | Yes |
| [steel_011](https://sunshineplatform.oss-cn-hangzhou.aliyuncs.com/engineer/33209announcement666741d418364815a6d6aaccee5b5a4c.pdf#page=11) | 13,860 | 5,099→5,099 | 0→0 | 0→0 | Yes |
| [steel_012](https://sunshineplatform.oss-cn-hangzhou.aliyuncs.com/engineer/33209announcement666741d418364815a6d6aaccee5b5a4c.pdf#page=12) | 13,518 | 4,020→4,020 | 0→0 | 0→0 | Yes |
| [steel_013](https://sunshineplatform.oss-cn-hangzhou.aliyuncs.com/engineer/33209announcement666741d418364815a6d6aaccee5b5a4c.pdf#page=13) | 14,362 | 4,397→4,397 | 0→0 | 0→0 | Yes |
| [steel_014](https://sunshineplatform.oss-cn-hangzhou.aliyuncs.com/engineer/33209announcement666741d418364815a6d6aaccee5b5a4c.pdf#page=14) | 21,213 | 4,287→4,291 | 65→63 | 2→0 | 否（标注逻辑改变） |
| [valve_002](https://assets.danfoss.com/documents/latest/34345/AN179786439722zh-000501.pdf#page=2) | 503 | 6,352→6,352 | 0→0 | 0→0 | Yes |
| [water_102](https://static.cninfo.com.cn/finalpage/2019-05-09/1206243124.PDF#page=102) | 20,864 | 8,975→8,975 | 0→0 | 0→0 | Yes |
