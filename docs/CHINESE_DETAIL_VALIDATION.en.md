# Chinese mechanical and electrical drawing validation

[中文](CHINESE_DETAIL_VALIDATION.md) · [Source links and SHA256](validation/chinese-detail-sources.json) · [Per-file results](validation/chinese-detail-results.json) · [Prior Chinese validation](CHINESE_VALIDATION.en.md)

## Actual final results

18 additional public engineering PDFs (23 pages) and 13 prior Chinese controls (17 pages): 31 files / 40 pages, plus 13 established metric drawing controls. Real exact-mode vector PDF-to-DXF conversions, read independently and audited with ezdxf; OCR disabled. Baseline: previous Chinese verification commit 1dbd378.

| Metric | Baseline | Current |
|---|---:|---:|
| New drawings read back with zero audit errors/fixes | 18/18 | 18/18 |
| Prior Chinese drawings read back with zero audit errors/fixes | 13/13 | 13/13 |
| New drawings, summed per-file distinct Han characters | 1528/1528 | 1528/1528 |
| Prior Chinese drawings, summed distinct Han characters | 1604/1604 | 1604/1604 |
| Han character multiset coverage | 6338/6374 | 6338/6374 |
| Loose source phrase coverage | 1137/1161 | 1138/1161 |
| Positive linear dimension mismatches | 1/102 | 0/101 |
| Exact source text span anchors within tolerance (13 sheets) | 452/488 | 456/488 |
| Metric controls: dimension labels and effective values | 111 | 111 unchanged |

Distinct characters are summed per document, not OCR accuracy; multiset counts are clipped to source counts. Phrase matching is a normalized whitespace-free substring of concatenated read-back DXF text, not proof of order, location or meaning. Numeric mismatch tolerance is max(0.05 mm, 2.5% of the stated value). Demotion of an unsupported dimension is not its recovery. Anchor verification requires an exact normalized source Han span (at least two Han characters), nearest matching DXF anchor, max(0.5 pt, 10% of source font size); it does not prove every character, table cell or note is correct.

## Observed issues and corrections

- **Oblique technical text:** a robot frame drawing's literal “4.5均布” had become “×.均布”. Projecting its axis-aligned bounding box twice mixed adjacent numbers. Actual font advance and transform restore the phrase; five native dimensions remain unchanged. Phrase coverage on that sheet increases from 36/37 to 37/37.
- **Unsupported outline number:** in a triangular mounting tab drawing, an inferred native dimension labeled 8 measured about 8.980 mm at its definition points. The text was not reliably associated with that location. Requiring source-scale agreement retains source vector geometry instead. Seven remaining native dimensions pass the diagnostic threshold; this is not a claim that the eighth is restored.
- **Outline-only lettering warning:** 9009 candidate strokes in a real harness drawing retained as 113 blocks or as loose geometry. Independent expansion matches all 53,961 text-layer segments across the two modes at 0.001 mm tolerance; maximum endpoint difference 0.000142 mm, no audit errors. Neither mode turns outline-only Chinese into editable text.
- **Position limits:** 453→457 exact anchors, 452→456 within tolerance; 32 still fail this check (31 not exactly matched, one exceeds the limit). Color changes and genuine segmented runs must not be silently merged. One dense site plan gained three loose phrase matches; another lost three due to text grouping/order. Han character counts remain unchanged. Full table or layout recovery is not established.
- Full regression: 228 tests, 226 passed, 2 skipped, zero failures. Windows AutoCAD runtime, raster OCR, complete annotation recovery and semantic tables have not been certified. No performance improvement is claimed.

## Real source PDFs and independently read-back DXFs

![Real mounting tab, PDF and DXF](validation/images/chinese-detail-bracket.png)

![Real machining sheet, PDF and DXF](validation/images/chinese-detail-machining.png)

Source PDFs rendered directly; DXF independently opened and rendered. Linux Noto CJK display-only font substitution does not modify saved DXF styles. See [source notices](validation/CHINESE_SOURCE_NOTICES.md) for applicable terms. Sources without established image reuse rights are listed by link and statistics only; no raw source files are republished.

## Per-file results

| Source | Pages | Distinct Han before→after / source | Phrase before→after / source | Native dimensions before→after | Numeric mismatch before→after |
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
