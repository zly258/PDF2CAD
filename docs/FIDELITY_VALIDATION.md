# 真实工程 PDF → DXF：颜色、图层、尺寸与密集图保真验证

[English](FIDELITY_VALIDATION.en.md) · [新样本来源、许可证及 SHA256](validation/fidelity-sources.json) · [实际独立读回、计时与逐尺寸数据](validation/fidelity-results.json) · [既有跨行业验证](INDUSTRY_VALIDATION.md) · [制造图验证](VALIDATION_REPORT.md)

[尺寸关联与多页倍率的后续专项验证](METRIC_VALIDATION.md)

## 真实问题及验证结论

对公开工程/开放硬件原始PDF进行同配置实测：新增 **13份、19页**，包括水利设备、市政建筑、水培控制、光学制造与CNC。另定向复验10份前期问题图纸、9份DTU制造图（18页）。所有新文件均生成可由独立ezdxf读取的DXF，审计0错误/0修复；部分图纸是位图+矢量混合，**仅转换矢量部分，不是整图成功**。A为本次改造前代码，B为当前候选，exact模式、关闭CID OCR、AC1032。没有使用合成图填充样本数量。

| 真实问题 | A → B | 验证范围 |
|---|---|---|
| OLSK CNC 配线色丢失 | 0 → 12种源非黑RGB | 独立源PDF色值与实际DXF有效组码420匹配；黑色仍用自适应ACI 7。|
| 同RGB直线保持 | 0/392 → **392/392** | 源非黑非灰色直线段长度>0.15mm、两端位于同RGB输出段且误差≤0.08mm；不代表曲线/填充/文本全面保真。 |
| Illustrator图层丢失 | 1,691/1,691图元在0 → 1,691/1,691图元在`Layer_1` | 实际`standard_layers=False`独立读回；默认标准图层模式仍按原配置分类。 |
| 密集医疗科研电路两页 | 92.76 → 12.87秒 | 同机顺序各1次实测约7.21倍，源23,916路径，609顶层TEXT仍在；共享云负荷非隔离，不能外推其他图。 |
| 同一真实页SHX聚类 | 24.21 → 2.66秒 | 11,735笔画、138簇；每簇源ID和包围盒严格相同，校验哈希一致（单次同输入对照）。 |
| 光学零件OF-PP-SM30 | 0 → 4原生尺寸 | 源2:1未明示，按证据确认SolidEdgeISO1Symbols中O为Ø，新增4个一致比例样本；恢复真实比例约0.1764mm/pt。 |
| OF-AD-MCH-M45 / OF-LL-65 | 22→14 / 38→27 | 保留原有文字/线和合法标注，将错配/没有可信原标签的原生标注退回原几何，**不是把11和52.5错误尺寸修成正确原生尺寸**。 |
| DEXPI图号尾号1234567 | 1→0 | 可疑80号管径/位号不再变成假尺寸；不公布带保密标识原图。 |
| 两份机器人电气原理图 | 0→0 | 彩色解析增强后出现的引脚误标注在候选内修复，保留纸面比例而非误推物理比例。 |
| DTU旧制造图 | 57→57 | 同源实际DXF中逐标签、测量值完全相同。217项回归：215通过、2跳过、0失败。 |

颜色支持设备RGB/Gray/CMYK与命名颜色空间`CS/SC/SCN`，包括ICC备用设备成分。采用24位源成分值，并不意味着任意ICC色彩管理、渐变、透明度、图案填充及绘制顺序无损。R12/R2000按原近似ACI降级，不写不支持的组码；本轮真实对照为AC1032。几何合并/去重保留不同RGB，兼顾旧格式。密集算法仅减少不可能满足原判据的候选与重复查询，不人为降低图形精度。

## 新增13份工程图的逐文件结果

图元=DXF模型空间顶层对象数，不等于PDF路径或制造级测量正确性；位图比例为预检页中最大覆盖率。A/B 秒为批量观测，负荷可能不同，不宣称所有场景提速。所有13份均处理全部页，A/B审计均0/0。

| 行业 / 来源 | 页 | 原始路径 | B图元 | 原生尺寸A→B | 位图覆盖 | A/B秒 | 局限 |
|---|---:|---:|---:|---:|---:|---:|---|
| 水利机械 / 脚踏泵总装 / [teog_pump](https://github.com/Teog-DesignTeam/Locally-made-Pedal-Driven-Pump/blob/a1470bc6370dc8790fa9ce6f08d16ddde9f423de/Pump%20%28Bicycle%20Pump%29%20Drawing%20.pdf) | 4 | 31,426 | 24,504 | 0→0 | 45.5% | 40.88/42.69 | 位图未转换 |
| 市政 / 拱门 / [yanque_arco-yanque](https://github.com/ingelibre/ingetrazo/blob/fa8f349aab49e116ed7b456d88877bf0cb1831f7/examples/arco-yanque.pdf) | 1 | 324 | 288 | 4→4 | 59.2% | 0.80/0.70 | 位图未转换 |
| 市政 / 廊架座椅 / [yanque_banca-pergola-yanque](https://github.com/ingelibre/ingetrazo/blob/fa8f349aab49e116ed7b456d88877bf0cb1831f7/examples/banca-pergola-yanque.pdf) | 1 | 178 | 225 | 2→2 | 60.5% | 0.56/0.53 | 位图未转换 |
| 市政 / 太阳能灯具 / [yanque_luminaria-solar-yanque](https://github.com/ingelibre/ingetrazo/blob/fa8f349aab49e116ed7b456d88877bf0cb1831f7/examples/luminaria-solar-yanque.pdf) | 1 | 115 | 141 | 6→6 | 69.8% | 0.37/0.40 | 位图未转换 |
| 市政 / 喷泉 / [yanque_pileta-fuente-yanque](https://github.com/ingelibre/ingetrazo/blob/fa8f349aab49e116ed7b456d88877bf0cb1831f7/examples/pileta-fuente-yanque.pdf) | 1 | 198 | 272 | 10→1 | 83.4% | 3.27/3.22 | 位图未转换 |
| 科研 / 光学板零件 / [optics_OF-PP-SM2](https://github.com/ImperialCollegeLondon/OpenFrame/blob/19c312931f4fdcbfaf3725fbef3db075a32413c6/openFrame%20part%20description%20PDFs/OF-PP-SM2.pdf) | 1 | 740 | 129 | 5→5 | 0.0% | 0.39/0.29 | 可读，待核 |
| 科研 / 光学连接件 / [optics_OF-AD-TI-PILLAR-TI-ARM](https://github.com/ImperialCollegeLondon/OpenFrame/blob/19c312931f4fdcbfaf3725fbef3db075a32413c6/openFrame%20part%20description%20PDFs/OF-AD-TI-PILLAR-TI-ARM.pdf) | 1 | 1,830 | 260 | 13→13 | 3.8% | 1.24/1.45 | 可读，待核 |
| 科研 / 光学夹持件 / [optics_OF-CL-LC](https://github.com/ImperialCollegeLondon/OpenFrame/blob/19c312931f4fdcbfaf3725fbef3db075a32413c6/openFrame%20part%20description%20PDFs/OF-CL-LC.pdf) | 1 | 1,188 | 267 | 13→13 | 3.0% | 0.65/0.96 | 可读，待核 |
| 科研 / 光学装配核心 / [optics_OF-LL-CORE](https://github.com/ImperialCollegeLondon/OpenFrame/blob/19c312931f4fdcbfaf3725fbef3db075a32413c6/openFrame%20part%20description%20PDFs/OF-LL-CORE.pdf) | 1 | 3,005 | 2,075 | 0→0 | 0.0% | 1.85/3.50 | 无原生文字 |
| 农业仪控 / 水培电路 / [hydro_schematic](https://github.com/hydromisc/hydromisc/blob/1fe067b21f9b892c0355b350842ffb62635102f6/board/fab/hydromisc-schematics-revC.pdf) | 4 | 34,320 | 4,762 | 0→0 | 0.0% | 8.31/14.73 | 无原生文字 |
| 制造 / 滑架板加工 / [shapeoko_MSK01-01](https://github.com/shapeoko/ShapeOko/blob/bcdde5dd5a7a217cc97dfb74a5968d31b922b7fa/drawings_pdf/MSK01-01.pdf) | 1 | 263 | 229 | 1→1 | 1.1% | 0.48/0.37 | 可读，待核 |
| 制造 / V轮装配 / [shapeoko_MSK01-05A](https://github.com/shapeoko/ShapeOko/blob/bcdde5dd5a7a217cc97dfb74a5968d31b922b7fa/drawings_pdf/MSK01-05A.pdf) | 1 | 101 | 86 | 0→0 | 6.4% | 0.84/0.29 | 可读，待核 |
| 制造 / CNC装配 / [shapeoko_SM-FA01](https://github.com/shapeoko/ShapeOko/blob/bcdde5dd5a7a217cc97dfb74a5968d31b922b7fa/drawings_pdf/SM-FA01.pdf) | 1 | 759 | 514 | 0→0 | 48.1% | 0.96/0.94 | 位图未转换 |

市政四图主要视图为59–83%位图，仅矢量文字与线输出；Teog脚踏泵原图4页31,426路径，输出24,504顶层图元但含45.5%位图页且没有原生尺寸；水培电路4页34,320路径，无可提取原生文字，精确模式保存笔画而非OCR文字。目前仍无法自动拆出局部详图视口并给予不同实际模型比例。光学局部11与52.5的正确原生关联尚未恢复；多比例、复杂文字、字体、线宽与标注语义仍需核验。新市政喷泉重复字符/文字存在问题，原10→1尺寸不代表其余真实尺寸已经正确识别。源图公制主尺寸，部分原厂标准件/材料注明英制等效（例如滑架板0.125in板厚、光学螺纹），未冒充纯公制规格。旧CoreXY全份超时未在本轮复跑。未验证实际AutoCAD/ZWCAD显示、OCR或制造验收。

## 真实对照图

源为PDF直接渲染，A/B为实际DXF独立回读渲染，视窗自适应、相同输出渲染线宽配置。不是AI生成图，也不代表精确坐标覆盖率之外的全局无损。

### 工业配线：实际源RGB恢复

![OLSK actual color comparison](validation/images/fidelity-cnc-color.png)

### WikiHouse：实际色彩及视觉改善

![WikiHouse actual color comparison](validation/images/fidelity-wikihouse-color.png)

多种填充色恢复，但原图Pattern等颜色空间尚不完整，部分填充与外沿仍有视觉差异；保留失败事实。

### CNC加工板真实图纸

![ShapeOko actual drawing comparison](validation/images/fidelity-shapeoko-machining.png)

原图有明确CC BY-SA 3.0署名和BJD/buildlog.net图签；只展示实测，原生尺寸1项，不宣称标注覆盖完整。其他新数据仅公开来源与统计，未分发原PDF、DXF或授权不明对照图。图像许可见[来源许可说明](validation/FIDELITY_SOURCE_NOTICES.md)。

## 复现

使用`EngineConfig(shx_text_fidelity="exact", cid_ocr_fallback=False, dxf_version="AC1032")`；按固定源链接和SHA256取原PDF，`convert_any_to_dxf`实际入口转换，再用独立ezdxf审计及展开块颜色、文字与原生尺寸。报告JSON提供逐文件事实、源色值计数（不是像素准确率）、线段覆盖专项、旧/新相同聚类输入校验及局限。
