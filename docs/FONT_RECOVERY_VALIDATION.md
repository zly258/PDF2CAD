# 中文工程图：源字体反查、文字转义和标注保真验证

> 最新复测：第118、119页余下问题已在[复杂图纸尺寸与性能验证](OUTLINE_DIMENSION_VALIDATION.md)中保守回退为源矢量；此处保留当时实测。
[English](FONT_RECOVERY_VALIDATION.en.md) · [逐页实际数据](validation/font-recovery-results.json) · [源 CID 独立核对](validation/source-cmap-evidence.json) · [来源与许可](validation/UNICODE_SOURCE_NOTICES.md) · [前次复杂工程图报告](COMPLEX_CHINESE_VALIDATION.md)

## 实测范围与结论

本轮使用实际公开工程资料，未把自造回归样例计入实测案例：大同路下穿雨水管提升改造项目的 14 张施工图（电气系统、接地/管路、配电布置、建筑详图），以及 RoboParty V2.0 的 7 张真实 CNC 机械制造图（手臂、大腿、小腿、肩膀、髋夹板、胸腔夹板、输出法兰连杆）。其中 102/103 页为前次失败复测，**19 张为本轮新增，21 张合计 118,979 条 PyMuPDF 原始矢量路径**。RoboParty 是真实机械零件制造图，不作为整机装配图计数。所有页面均实际转换为 AC1032，再由 ezdxf 独立打开和审计，不含图像假装 CAD 的样例。

| 指标 | 旧代码→当前 |
|---|---:|
| 实际读取/审计无错误且无需修复 | 21/21 → 21/21 |
| 9 张缺少 ToUnicode 的电气图，独立核对的源 CID 字形实例 | 1,282 个无法解码 → 1,282 个有唯一源字体映射 |
| 同 9 张原始文字提取层，源汉字实例数量 | 0 → 883（逐页多重集合均与源 cmap 一致） |
| 同 9 张保存后的独立可编辑 TEXT | 113 → 274 |
| 同 9 张保存后 TEXT 中的汉字实例 | 0 → 828 |
| 同 9 张损坏 CID 轮廓降级组 | 170 → 0 |
| 同 9 张保存后 TEXT 中的字面斜杠 | 0 → 35 |
| 21 张原生尺寸 | 95 → 91 |
| 严格可解析正数尺寸超差 | 11/83 → 7/79 |
| 7 张 CNC 对照：原生尺寸 | 29 → 29，标签及有效测量值逐项一致 |
| 7 张 CNC 对照：严格可解析尺寸 | 22/22 无超差（前后相同） |
| 完整回归 | 238 项，236 通过、2 跳过、0 失败 |

## 三项修复

1. **不依赖 OCR 的真实中文恢复。** 此次独立读取 pypdf 字体字典确认，前次认为映射损坏的 102/103 页实际是 Type0/Identity-H 字体缺少 ToUnicode；内嵌 TrueType 字形及 Unicode cmap 仍可用。程序从实际 CID→GID→Unicode 唯一关系反查，不替换正常的显式 ToUnicode，不猜未知/歧义字形。9 张图独立扫描全部字面字符串的 1,282 个原始 CID 实例，反查全部有唯一 BestCmap 值，实际修复后汉字多重集合与独立提取的源汉字 883 个逐页一致。这不是所有 PDF 字形的通用恢复保证，原始提取与保存后的分组/独立文字数需分开统计。

2. **恢复真实设备型号与量纲。** PDF 字面串允许未知转义前缀的反斜杠忽略而保留随后字节，旧解析器会错误吞掉后续字符。新的字面串词法处理保留斜杠、百分号、嵌套括号和多行字面串，不把文字内容误当路径指令。102 页四处真实 `YJV22-8.7/15kV-3*95` 已在保存后的 DXF TEXT 恢复；旧为 `YJV22-8.715kV-3*95`。103 页 `MCCB-1000/4340` 恢复。102 页独立可编辑文字 95→158，损坏 CID 降级 65→0，原始 PDF 保持不修改。

3. **纯轮廓标注与推断 DIMLFAC 一致性。** 109 页的纸面几何保留、推断 DIMLFAC 23.6328；原 8 个原生尺寸中 4 个文字与真实定义点测量不符（例如“060”对应有效测量约 1121 mm）。对纯轮廓、单比例、纸面几何+推断倍率的中等置信场景拒绝不一致的有效正数线性尺寸，保留原始字形/箭头/图线，避免错误自动重建；109 页最终 4 个原生尺寸均在诊断容差内。没有修改真实标注文字，也没有通过篡改局部倍率来凑一致。

## 原始图纸与实际 DXF 对照

![RoboParty 小腿 RB000169 原始 PDF 与独立读回 DXF](images/roboparty-rb000169-source-dxf.jpg)

原始机械制造图为 RoboParty 自有开源硬件（CERN-OHL-W-2.0），左为真实 PDF，右为实际保存 DXF 的独立渲染。Linux 对照图使用 Noto CJK 预览替代无法获得的商业/SHX字体，未修改最终 DXF 文件。来源和许可见[来源声明](validation/UNICODE_SOURCE_NOTICES.md)。

## 仍存在的问题

- **并非全部尺寸恢复正确。** 118/119 页仍有 7 个严格可解析尺寸超差（1 与 6），本次改动未扩大这些已有问题；不把通过 DXF 结构审计当作工程语义正确。其他不可解析的尺寸、公差、符号和关联仍需逐项复核。诊断阈值为 max(0.05 mm, 名义数值的 2.5%)，不是制造验收精度。
- 102 页整体独立渲染仍可见个别源轮廓字与圆形误识，部分图签和文字位置偏差；嵌入的二维码等位图未恢复。纯轮廓文字仍是矢量，不是可编辑文字，故 883 个源提取汉字不等于保存后全部可编辑。
- 无嵌入字形、歧义/别名字形、字体严重损坏、明确但错误的 ToUnicode 仍需保真回退或人工校对。含内联图像的文本流不进行本轮字面串瘦身处理。未验证 Windows AutoCAD 真机、也未发布安装包。

## 逐页结果

审计为错误数/修复数；数值超差为超差项/严格可解析正数尺寸项。测量值含各 DIMLFAC；不可解析文本（包括复杂公差）不纳入该诊断。

| 来源 | 原图路径 | 可编辑 TEXT | CID 降级组 | 原生尺寸 | 数值超差 | 审计 |
|---|---:|---:|---:|---:|---:|---|
| [station102](https://www.szzyjy.com.cn/uploadfile/0a554c3b-46ec-4cd0-b404-abba18de1fbb/%E5%A4%A7%E5%90%8C%E8%B7%AF%E4%B8%8B%E7%A9%BF%E9%9B%A8%E6%B0%B4%E7%AE%A1%E6%8F%90%E5%8D%87%E6%94%B9%E9%80%A0%E9%A1%B9%E7%9B%AE%E6%8B%9B%E6%A0%87%E5%9B%BE%E7%BA%B8.pdf#page=102) | 6,284 | 95→158 | 65→0 | 0→0 | 0/0→0/0 | 0/0 |
| [station103](https://www.szzyjy.com.cn/uploadfile/0a554c3b-46ec-4cd0-b404-abba18de1fbb/%E5%A4%A7%E5%90%8C%E8%B7%AF%E4%B8%8B%E7%A9%BF%E9%9B%A8%E6%B0%B4%E7%AE%A1%E6%8F%90%E5%8D%87%E6%94%B9%E9%80%A0%E9%A1%B9%E7%9B%AE%E6%8B%9B%E6%A0%87%E5%9B%BE%E7%BA%B8.pdf#page=103) | 7,216 | 2→4 | 2→0 | 0→0 | 0/0→0/0 | 0/0 |
| [station107](https://www.szzyjy.com.cn/uploadfile/0a554c3b-46ec-4cd0-b404-abba18de1fbb/%E5%A4%A7%E5%90%8C%E8%B7%AF%E4%B8%8B%E7%A9%BF%E9%9B%A8%E6%B0%B4%E7%AE%A1%E6%8F%90%E5%8D%87%E6%94%B9%E9%80%A0%E9%A1%B9%E7%9B%AE%E6%8B%9B%E6%A0%87%E5%9B%BE%E7%BA%B8.pdf#page=107) | 7,277 | 0→0 | 0→0 | 0→0 | 0/0→0/0 | 0/0 |
| [station108](https://www.szzyjy.com.cn/uploadfile/0a554c3b-46ec-4cd0-b404-abba18de1fbb/%E5%A4%A7%E5%90%8C%E8%B7%AF%E4%B8%8B%E7%A9%BF%E9%9B%A8%E6%B0%B4%E7%AE%A1%E6%8F%90%E5%8D%87%E6%94%B9%E9%80%A0%E9%A1%B9%E7%9B%AE%E6%8B%9B%E6%A0%87%E5%9B%BE%E7%BA%B8.pdf#page=108) | 6,281 | 0→7 | 7→0 | 0→0 | 0/0→0/0 | 0/0 |
| [station109](https://www.szzyjy.com.cn/uploadfile/0a554c3b-46ec-4cd0-b404-abba18de1fbb/%E5%A4%A7%E5%90%8C%E8%B7%AF%E4%B8%8B%E7%A9%BF%E9%9B%A8%E6%B0%B4%E7%AE%A1%E6%8F%90%E5%8D%87%E6%94%B9%E9%80%A0%E9%A1%B9%E7%9B%AE%E6%8B%9B%E6%A0%87%E5%9B%BE%E7%BA%B8.pdf#page=109) | 9,347 | 0→0 | 0→0 | 8→4 | 4/8→0/4 | 0/0 |
| [station110](https://www.szzyjy.com.cn/uploadfile/0a554c3b-46ec-4cd0-b404-abba18de1fbb/%E5%A4%A7%E5%90%8C%E8%B7%AF%E4%B8%8B%E7%A9%BF%E9%9B%A8%E6%B0%B4%E7%AE%A1%E6%8F%90%E5%8D%87%E6%94%B9%E9%80%A0%E9%A1%B9%E7%9B%AE%E6%8B%9B%E6%A0%87%E5%9B%BE%E7%BA%B8.pdf#page=110) | 10,372 | 0→11 | 11→0 | 0→0 | 0/0→0/0 | 0/0 |
| [station111](https://www.szzyjy.com.cn/uploadfile/0a554c3b-46ec-4cd0-b404-abba18de1fbb/%E5%A4%A7%E5%90%8C%E8%B7%AF%E4%B8%8B%E7%A9%BF%E9%9B%A8%E6%B0%B4%E7%AE%A1%E6%8F%90%E5%8D%87%E6%94%B9%E9%80%A0%E9%A1%B9%E7%9B%AE%E6%8B%9B%E6%A0%87%E5%9B%BE%E7%BA%B8.pdf#page=111) | 6,867 | 4→8 | 4→0 | 5→5 | 0/0→0/0 | 0/0 |
| [station112](https://www.szzyjy.com.cn/uploadfile/0a554c3b-46ec-4cd0-b404-abba18de1fbb/%E5%A4%A7%E5%90%8C%E8%B7%AF%E4%B8%8B%E7%A9%BF%E9%9B%A8%E6%B0%B4%E7%AE%A1%E6%8F%90%E5%8D%87%E6%94%B9%E9%80%A0%E9%A1%B9%E7%9B%AE%E6%8B%9B%E6%A0%87%E5%9B%BE%E7%BA%B8.pdf#page=112) | 5,653 | 12→46 | 38→0 | 0→0 | 0/0→0/0 | 0/0 |
| [station113](https://www.szzyjy.com.cn/uploadfile/0a554c3b-46ec-4cd0-b404-abba18de1fbb/%E5%A4%A7%E5%90%8C%E8%B7%AF%E4%B8%8B%E7%A9%BF%E9%9B%A8%E6%B0%B4%E7%AE%A1%E6%8F%90%E5%8D%87%E6%94%B9%E9%80%A0%E9%A1%B9%E7%9B%AE%E6%8B%9B%E6%A0%87%E5%9B%BE%E7%BA%B8.pdf#page=113) | 5,984 | 0→0 | 0→0 | 0→0 | 0/0→0/0 | 0/0 |
| [station114](https://www.szzyjy.com.cn/uploadfile/0a554c3b-46ec-4cd0-b404-abba18de1fbb/%E5%A4%A7%E5%90%8C%E8%B7%AF%E4%B8%8B%E7%A9%BF%E9%9B%A8%E6%B0%B4%E7%AE%A1%E6%8F%90%E5%8D%87%E6%94%B9%E9%80%A0%E9%A1%B9%E7%9B%AE%E6%8B%9B%E6%A0%87%E5%9B%BE%E7%BA%B8.pdf#page=114) | 8,217 | 0→5 | 8→0 | 0→0 | 0/0→0/0 | 0/0 |
| [station115](https://www.szzyjy.com.cn/uploadfile/0a554c3b-46ec-4cd0-b404-abba18de1fbb/%E5%A4%A7%E5%90%8C%E8%B7%AF%E4%B8%8B%E7%A9%BF%E9%9B%A8%E6%B0%B4%E7%AE%A1%E6%8F%90%E5%8D%87%E6%94%B9%E9%80%A0%E9%A1%B9%E7%9B%AE%E6%8B%9B%E6%A0%87%E5%9B%BE%E7%BA%B8.pdf#page=115) | 8,452 | 0→28 | 28→0 | 0→0 | 0/0→0/0 | 0/0 |
| [station116](https://www.szzyjy.com.cn/uploadfile/0a554c3b-46ec-4cd0-b404-abba18de1fbb/%E5%A4%A7%E5%90%8C%E8%B7%AF%E4%B8%8B%E7%A9%BF%E9%9B%A8%E6%B0%B4%E7%AE%A1%E6%8F%90%E5%8D%87%E6%94%B9%E9%80%A0%E9%A1%B9%E7%9B%AE%E6%8B%9B%E6%A0%87%E5%9B%BE%E7%BA%B8.pdf#page=116) | 5,096 | 0→7 | 7→0 | 0→0 | 0/0→0/0 | 0/0 |
| [station118](https://www.szzyjy.com.cn/uploadfile/0a554c3b-46ec-4cd0-b404-abba18de1fbb/%E5%A4%A7%E5%90%8C%E8%B7%AF%E4%B8%8B%E7%A9%BF%E9%9B%A8%E6%B0%B4%E7%AE%A1%E6%8F%90%E5%8D%87%E6%94%B9%E9%80%A0%E9%A1%B9%E7%9B%AE%E6%8B%9B%E6%A0%87%E5%9B%BE%E7%BA%B8.pdf#page=118) | 9,412 | 20→20 | 0→0 | 12→12 | 1/12→1/12 | 0/0 |
| [station119](https://www.szzyjy.com.cn/uploadfile/0a554c3b-46ec-4cd0-b404-abba18de1fbb/%E5%A4%A7%E5%90%8C%E8%B7%AF%E4%B8%8B%E7%A9%BF%E9%9B%A8%E6%B0%B4%E7%AE%A1%E6%8F%90%E5%8D%87%E6%94%B9%E9%80%A0%E9%A1%B9%E7%9B%AE%E6%8B%9B%E6%A0%87%E5%9B%BE%E7%BA%B8.pdf#page=119) | 20,611 | 20→20 | 0→0 | 41→41 | 6/41→6/41 | 0/0 |
| [robotRB000153](https://github.com/Roboparty/rpo_hardware/blob/e60f6745b27b2331dff28c01284c1fe6cee74d42/V2.0/roboto_origin_mechanic/02_Manufacturing/CNC_Machining/A2_cnc_atom01/RB000153_02_%E6%89%8B%E8%87%822.pdf) | 59 | 80→80 | 0→0 | 1→1 | 0/0→0/0 | 0/0 |
| [robotRB000158](https://github.com/Roboparty/rpo_hardware/blob/e60f6745b27b2331dff28c01284c1fe6cee74d42/V2.0/roboto_origin_mechanic/02_Manufacturing/CNC_Machining/A2_cnc_atom01/RB000158_02_%E5%A4%A7%E8%85%BF%E5%86%85%E4%BE%A7.PDF) | 446 | 92→92 | 0→0 | 4→4 | 0/3→0/3 | 0/0 |
| [robotRB000160](https://github.com/Roboparty/rpo_hardware/blob/e60f6745b27b2331dff28c01284c1fe6cee74d42/V2.0/roboto_origin_mechanic/02_Manufacturing/CNC_Machining/A2_cnc_atom01/RB000160_02_%E8%82%A9%E8%86%80.pdf) | 222 | 73→73 | 0→0 | 7→7 | 0/6→0/6 | 0/0 |
| [robotRB000166](https://github.com/Roboparty/rpo_hardware/blob/e60f6745b27b2331dff28c01284c1fe6cee74d42/V2.0/roboto_origin_mechanic/02_Manufacturing/CNC_Machining/A2_cnc_atom01/RB000166_02_%E8%BE%93%E5%87%BA%E6%B3%95%E5%85%B0%E8%BF%9E%E6%9D%86.PDF) | 102 | 71→71 | 0→0 | 2→2 | 0/1→0/1 | 0/0 |
| [robotRB000169](https://github.com/Roboparty/rpo_hardware/blob/e60f6745b27b2331dff28c01284c1fe6cee74d42/V2.0/roboto_origin_mechanic/02_Manufacturing/CNC_Machining/A2_cnc_atom01/RB000169_02_%E5%B0%8F%E8%85%BF.pdf) | 454 | 115→115 | 0→0 | 8→8 | 0/6→0/6 | 0/0 |
| [robotRB000171](https://github.com/Roboparty/rpo_hardware/blob/e60f6745b27b2331dff28c01284c1fe6cee74d42/V2.0/roboto_origin_mechanic/02_Manufacturing/CNC_Machining/A2_cnc_atom01/RB000171_01_%E8%83%B8%E8%85%94%E5%89%8D%E5%90%8E%E5%A4%B9%E6%9D%BF.pdf) | 267 | 76→76 | 0→0 | 1→1 | 0/0→0/0 | 0/0 |
| [robotRB000177](https://github.com/Roboparty/rpo_hardware/blob/e60f6745b27b2331dff28c01284c1fe6cee74d42/V2.0/roboto_origin_mechanic/02_Manufacturing/CNC_Machining/A2_cnc_atom01/RB000177_02_%E9%AB%8B%E5%A4%B9%E6%9D%BF.pdf) | 360 | 79→79 | 0→0 | 6→6 | 0/6→0/6 | 0/0 |

## 复现

从逐页数据的固定来源下载原 PDF，泵站按原页码单独提取；机器人 PDF 为原文件。用 `EngineConfig(shx_text_fidelity="exact", cid_ocr_fallback=False)` 调用 `convert_any_to_dxf`，分别保存旧版和新版本并用 ezdxf 的 `readfile` / `audit` 核查。测试使用真实文件 SHA256；旧代码基线为 `a45523c`。本轮不同并发条件的观察耗时在 JSON 中记录，仅供复现，不声称带来速度提升。原始施工 PDF/DXF 或其截图版权未确认，不在公共仓库再分发。
