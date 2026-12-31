# 复杂工程图转换验证：可信尺寸与精确块复用

[English](OUTLINE_DIMENSION_VALIDATION.en.md) · [逐页测量与原始文件校验值](validation/outline-dimension-results.json) · [来源与许可说明](validation/UNICODE_SOURCE_NOTICES.md)

## 最终结果

**真实矢量工程图16张，其中11张首次测试。** 四张复杂中文泵站施工图包含电气、建筑及围墙大门剖面，另有12张RoboParty V2.0真实CNC加工图，包含孔、尺寸公差、引线、多视图。合计48,239条PDF源矢量路径；所有转换后的DXF均实际独立回读并审计。

| 验证指标 | 修复前 → 最终 |
|---|---:|
| DXF独立回读且零审计错误、零修复项 | 16/16 → 16/16 |
| 两张问题图原生尺寸数 | 53 → 19 |
| 两张问题图数字与实际测量不一致 | 7/53 → 0/19 |
| 全部16张原生尺寸数 | 89 → 55 |
| 全部16张严格数值检查不一致 | 7/72 → 0/38 |
| CNC加工图原生尺寸（文件逐字节相同） | 27 → 27 |
| 不可靠轮廓斜线尺寸退回源矢量、不伪造数值 | 34 |
| 不受语义修复影响的DXF与旧版逐字节相同 | 14/14 |
| 增加性能索引前后DXF逐字节相同 | 16/16 |
| 同机密集图纸单独测量索引耗时（平均） | 14.13s → 5.77s（耗时减少59.2%） |
| 全量回归 | 243项：241通过、2跳过、0失败 |

## 改进内容

1. **混合原生文字与轮廓数字的建筑尺寸保真。** 第118、119页的1:100、1:50标准比例投票成立，但标题栏有少量原生文字，正文尺寸数字大多为轮廓，绕过旧全轮廓图门禁。新门禁要求实际定义点及源轮廓数字至少有三种不同实测值支持，且可读候选至少三分之二一致，才在单一标准建筑比例下处理不一致候选。只有正确匹配且实际识读出的轮廓数字才保留原生尺寸；证据不够的候选释放原始笔画和尺寸线，不猜测数值。同时禁止已验证值进入旧6/9数字猜测替换流程。不按每个标注反推伪造比例。
2. 第118页原“240”尺寸实际测量276.518 mm，第119页有6处偏差，例如“1640”实际1704.446 mm，以及此前回填的“99.5”实际95.779 mm。最终保留19个符合数值诊断的原生尺寸；其余34个候选**不是成功识别的尺寸**，保守降级为原始矢量，不隐瞒问题。各处原始数字轮廓、界线与位置的工程语义仍需人工核对。
3. **精确矢量块复用性能。** 密集的20,611路径图纸性能剖析中，约26.6/37.5秒耗在1,080,428次块等价比较。SHX_TXT原0.001mm逐点容差要求首个多段线或线段的坐标最大值必须接近，顶点反向也满足该条件。新增0.004mm空间候选格及邻格检索，仅提前排除不可能匹配的块，最终比较、旧容差及标准块选择先后顺序均不变。仅改语义的版本与加入索引的版本，在16张实图上输出SHA-256完全一致。

同台机器、相同输入与配置进行ABBA交错测试（仅转换耗时）：仅语义版13.988s、加入索引5.885s、加入索引5.646s、仅语义版14.269s；四个实际输出文件SHA-256完整一致。该速度收益只代表此次密集图实测，并不承诺所有图纸加速相同比例。

## 真实转换对比

![RoboParty RB000167通用连接件原始PDF与独立回读DXF](images/roboparty-rb000167-source-dxf.jpg)

原始图纸：RoboParty RB000167_03（CERN-OHL-W-2.0）。左侧实际PDF栅格渲染，右侧实际保存DXF独立回读渲染，仅裁剪空白、按视图缩放。Linux预览以Noto CJK替代缺失的专用及SHX字体，不修改实际保存的DXF。中心线虚实线节奏、线宽、字体排布仍有差异，不能以展示图片替代正式工程图纸。

## 失败与边界

- 文件结构审计及38个严格可解析正数线性/对齐尺寸一致，**不是制造级精度保证**。12张CNC加工图中仍有4张没有恢复出原生DIMENSION；复杂公差、孔径引出、轮廓文字等语义并未完整恢复。
- 两张问题图中34个退回源矢量的候选不算识别成功。多比例图、模糊字形及不确定关联仍需校对；预览中线宽及字体差别也尚存在。
- 本轮验证限定打印版矢量PDF精确保真模式，未测试扫描件OCR矢量化，也未做Windows AutoCAD真机测试及安装包发布。

## 逐页独立回读结果

数值检查只统计可严格解析的正数线性/对齐尺寸，实际测量含DIMLFAC；诊断阈值为max(0.05mm, 标称值的2.5%)，并非加工合格阈值。

| 来源 | PDF路径 | 原生尺寸 | 数值不一致 | 最终审计错误/修复 |
|---|---:|---:|---:|---:|
| [robotRB000152](https://github.com/Roboparty/rpo_hardware/blob/e60f6745b27b2331dff28c01284c1fe6cee74d42/V2.0/roboto_origin_mechanic/02_Manufacturing/CNC_Machining/A2_cnc_atom01/RB000152_02_%E6%89%8B%E8%87%821.PDF) | 86 | 1→1 | 0/0→0/0 | 0/0 |
| [robotRB000154](https://github.com/Roboparty/rpo_hardware/blob/e60f6745b27b2331dff28c01284c1fe6cee74d42/V2.0/roboto_origin_mechanic/02_Manufacturing/CNC_Machining/A2_cnc_atom01/RB000154_02_%E6%89%8B%E8%87%823.pdf) | 31 | 0→0 | 0/0→0/0 | 0/0 |
| [robotRB000155](https://github.com/Roboparty/rpo_hardware/blob/e60f6745b27b2331dff28c01284c1fe6cee74d42/V2.0/roboto_origin_mechanic/02_Manufacturing/CNC_Machining/A2_cnc_atom01/RB000155_01_%E6%89%8B%E8%87%824.pdf) | 24 | 0→0 | 0/0→0/0 | 0/0 |
| [robotRB000159](https://github.com/Roboparty/rpo_hardware/blob/e60f6745b27b2331dff28c01284c1fe6cee74d42/V2.0/roboto_origin_mechanic/02_Manufacturing/CNC_Machining/A2_cnc_atom01/RB000159_02_%E7%94%B5%E6%B1%A0%E5%BA%95%E7%9B%96.pdf) | 174 | 5→5 | 0/3→0/3 | 0/0 |
| [robotRB000161](https://github.com/Roboparty/rpo_hardware/blob/e60f6745b27b2331dff28c01284c1fe6cee74d42/V2.0/roboto_origin_mechanic/02_Manufacturing/CNC_Machining/A2_cnc_atom01/RB000161_01_20cm%E8%84%9A.pdf) | 254 | 0→0 | 0/0→0/0 | 0/0 |
| [robotRB000163](https://github.com/Roboparty/rpo_hardware/blob/e60f6745b27b2331dff28c01284c1fe6cee74d42/V2.0/roboto_origin_mechanic/02_Manufacturing/CNC_Machining/A2_cnc_atom01/RB000163_01_%E8%84%9A%E8%B8%9D%E6%A8%AA%E6%BB%9A%E8%BF%9E%E6%8E%A5%E4%BB%B6.pdf) | 42 | 3→3 | 0/0→0/0 | 0/0 |
| [robotRB000165](https://github.com/Roboparty/rpo_hardware/blob/e60f6745b27b2331dff28c01284c1fe6cee74d42/V2.0/roboto_origin_mechanic/02_Manufacturing/CNC_Machining/A2_cnc_atom01/RB000165_01_%E8%84%9A%E5%BA%95%E6%9D%BF.pdf) | 145 | 0→0 | 0/0→0/0 | 0/0 |
| [robotRB000167](https://github.com/Roboparty/rpo_hardware/blob/e60f6745b27b2331dff28c01284c1fe6cee74d42/V2.0/roboto_origin_mechanic/02_Manufacturing/CNC_Machining/A2_cnc_atom01/RB000167_03_%E9%80%9A%E7%94%A8%E8%BF%9E%E6%8E%A5%E4%BB%B6.pdf) | 267 | 5→5 | 0/4→0/4 | 0/0 |
| [robotRB000168](https://github.com/Roboparty/rpo_hardware/blob/e60f6745b27b2331dff28c01284c1fe6cee74d42/V2.0/roboto_origin_mechanic/02_Manufacturing/CNC_Machining/A2_cnc_atom01/RB000168_02_%E9%80%9A%E7%94%A8%E8%BF%9E%E6%8E%A5%E4%BB%B6%E6%89%A9%E5%AD%94%E6%B3%95%E5%85%B0.pdf) | 168 | 3→3 | 0/2→0/2 | 0/0 |
| [robotRB000169](https://github.com/Roboparty/rpo_hardware/blob/e60f6745b27b2331dff28c01284c1fe6cee74d42/V2.0/roboto_origin_mechanic/02_Manufacturing/CNC_Machining/A2_cnc_atom01/RB000169_02_%E5%B0%8F%E8%85%BF.pdf) | 454 | 8→8 | 0/6→0/6 | 0/0 |
| [robotRB000170](https://github.com/Roboparty/rpo_hardware/blob/e60f6745b27b2331dff28c01284c1fe6cee74d42/V2.0/roboto_origin_mechanic/02_Manufacturing/CNC_Machining/A2_cnc_atom01/RB000170_02_%E8%83%B8%E8%85%94%E5%A4%B9%E6%9D%BF%E5%90%8E.pdf) | 271 | 1→1 | 0/0→0/0 | 0/0 |
| [robotRB000179](https://github.com/Roboparty/rpo_hardware/blob/e60f6745b27b2331dff28c01284c1fe6cee74d42/V2.0/roboto_origin_mechanic/02_Manufacturing/CNC_Machining/A2_cnc_atom01/RB000179_01_%E6%89%8B%E8%87%825.pdf) | 86 | 1→1 | 0/0→0/0 | 0/0 |
| [station109](https://www.szzyjy.com.cn/uploadfile/0a554c3b-46ec-4cd0-b404-abba18de1fbb/%E5%A4%A7%E5%90%8C%E8%B7%AF%E4%B8%8B%E7%A9%BF%E9%9B%A8%E6%B0%B4%E7%AE%A1%E6%8F%90%E5%8D%87%E6%94%B9%E9%80%A0%E9%A1%B9%E7%9B%AE%E6%8B%9B%E6%A0%87%E5%9B%BE%E7%BA%B8.pdf#page=109) | 9,347 | 4→4 | 0/4→0/4 | 0/0 |
| [station111](https://www.szzyjy.com.cn/uploadfile/0a554c3b-46ec-4cd0-b404-abba18de1fbb/%E5%A4%A7%E5%90%8C%E8%B7%AF%E4%B8%8B%E7%A9%BF%E9%9B%A8%E6%B0%B4%E7%AE%A1%E6%8F%90%E5%8D%87%E6%94%B9%E9%80%A0%E9%A1%B9%E7%9B%AE%E6%8B%9B%E6%A0%87%E5%9B%BE%E7%BA%B8.pdf#page=111) | 6,867 | 5→5 | 0/0→0/0 | 0/0 |
| [station118](https://www.szzyjy.com.cn/uploadfile/0a554c3b-46ec-4cd0-b404-abba18de1fbb/%E5%A4%A7%E5%90%8C%E8%B7%AF%E4%B8%8B%E7%A9%BF%E9%9B%A8%E6%B0%B4%E7%AE%A1%E6%8F%90%E5%8D%87%E6%94%B9%E9%80%A0%E9%A1%B9%E7%9B%AE%E6%8B%9B%E6%A0%87%E5%9B%BE%E7%BA%B8.pdf#page=118) | 9,412 | 12→9 | 1/12→0/9 | 0/0 |
| [station119](https://www.szzyjy.com.cn/uploadfile/0a554c3b-46ec-4cd0-b404-abba18de1fbb/%E5%A4%A7%E5%90%8C%E8%B7%AF%E4%B8%8B%E7%A9%BF%E9%9B%A8%E6%B0%B4%E7%AE%A1%E6%8F%90%E5%8D%87%E6%94%B9%E9%80%A0%E9%A1%B9%E7%9B%AE%E6%8B%9B%E6%A0%87%E5%9B%BE%E7%BA%B8.pdf#page=119) | 20,611 | 41→10 | 6/41→0/10 | 0/0 |

## 复现

按源链接与[JSON记录](validation/outline-dimension-results.json)中的文件SHA-256获取原始PDF。施工图按原页码（从1开始）提取；RoboParty用原始单页文件。运行 `CID_OCR_FALLBACK=0 python -m pdf2cad source.pdf --shx-exact -o output.dxf`，用ezdxf独立回读AC1032文件并审计、检查定义点及DIMLFAC。基线提交b9a2f60；全量回归在Linux及PySide6离屏模式完成。施工图公开可访问不等于可再分发，因此不在此公共仓库公开原图、转换文件或施工图对比照片。
