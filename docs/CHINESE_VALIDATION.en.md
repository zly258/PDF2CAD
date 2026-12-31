# Chinese engineering PDF → DXF validation

[中文](CHINESE_VALIDATION.md) · [Pinned sources, fonts and hashes](validation/chinese-sources.json) · [Independent read-back metrics](validation/chinese-results.json) · [Metric dimension validation](METRIC_VALIDATION.en.md)

## Measured results

23 new genuine publicly accessible engineering files, 27 pages: machining, manufacturing notes, harness drawings, circuitry, BOM/assembly, steel details and public site plans. 22 contain extractable Chinese characters; one harness uses outlined text only. All files produced independently readable DXF with zero audit errors/fixes. Exact mode, CID OCR disabled; no ONNX, raster or scanned-page recovery is claimed.

| Diagnostic | Previous | Updated |
|---|---:|---:|
| Independently readable DXF | 23/23 | 23/23 |
| Per-file distinct Han characters matched (summed) | 2317/2467 | **2467/2467** |
| Han character multiset overlap | 5099/5395 | 5365/5395 |
| Source Chinese lines/phrases loosely matched | 829/873 | 856/873 |
| Native dimension entities | 258 | 74 |
| Parseable positive linear dimensions beyond diagnostic limit | 96/205 | 0/74 |

Distinct Han counts sum each file independently, not character accuracy. Multiset overlap uses the smaller source/output count; repeated source overprinting need not be reproduced twice. Phrase checks are whitespace/NFKC-normalized substring matches of source PyMuPDF lines containing at least two Han characters against the concatenated independently read-back text (including blocks and dimension labels); not a positional or semantic certificate. The numeric diagnostic uses actual effective definition-point measurement and a parseable positive label, max(0.05mm, 2.5% of label). Rejected uncertain dimensions reduce the denominator; no accuracy claim for all source annotations.

## Real defects and fixes

1. **Separate font resources sharing a name:** two RoboParty manufacturing notes use independent Type3/Type0 fonts with one display BaseFont name, but distinct valid CID encodings. The former global name-based collision check wrongly misclassified multiple Chinese groups per document. Resource identity now scopes collision detection while true same-font damaged CMaps remain flagged. Both examples move 7/76→76/76 distinct Han characters; multiset coverage 8/127→127/127 and 8/126→126/126. Both contain around 36% raster coverage; images are not converted.
2. **Title-block overprinting:** two real harness drawings overprint identical date-label glyphs 0.24pt apart, creating a misleading repetition pattern. The same font/CID, color, angle, glyph extent, and near-overlap gate removes only duplicated ink; distinct occurrences stay. The original date label is restored on both documents.
3. **Mixed-language engineering identifiers:** a real five-page printer schematic line contained “双X双Y双Z”. Removing Latin separators had caused a false repeated-Han corruption alert. Keeping the separators restores 213/221→221/221 distinct Han characters and 780/805→805/805 multiset coverage; actual contiguous corruption patterns are still rejected.
4. **Dense Chinese planning drawings:** combine explicit site-plan title, planning vocabulary and dense geometry; require original numeric label, declared scale, actual definition points and extension lines before emitting native dimensions. Metre suffixes are converted only for measurement evidence, never altering source labels. Two plans with 85,729 and 40,982 source paths formerly emitted 30 and 153 native objects, including 25 and 70 inconsistent parseable numeric dimensions. Current candidate keeps source vector graphics and text, with zero native dimensions on both overview pages. No claim of complete engineering dimension recovery. A threaded adapter-ring inferred outline number 7777 contradicted the actual 10.97mm span; it is retained as source strokes, not a false native object. The four remaining native measurements pass the stated diagnostic.

## Actual comparisons

![Real CMF Chinese note recovery](validation/images/chinese-cmf-text.png)

![Real Chinese clamp engineering drawing](validation/images/chinese-machining-drawing.png)

Source PDF direct rendering beside independently read-back saved DXF. An installed Noto CJK font is substituted for Linux display only; CAD font/style in the saved file is unchanged. Font, spacing and lineweight may differ. See [source notices](validation/CHINESE_SOURCE_NOTICES.md). Public planning and other unclear-reuse sources are metrics and links only; no raw PDFs, DXFs or screenshots of those sources are redistributed.

## Per-file results

| Real source | Pages | Distinct Han A→B/source | Chinese phrases A→B/source | Native dims A→B | Numeric mismatch A→B | B top-level entities |
|---|---:|---:|---:|---:|---:|---:|
| [Robot limit ring process notes](https://github.com/Roboparty/rp1_hardware/blob/69d03044283d72c5684c0963823eee5213069b10/01_Mechanic/02_Manufacturing/01_CNC/CMF%E8%AF%B4%E6%98%8E/YCL.M000234_%E9%AB%8B%E5%85%B3%E8%8A%82%E9%99%90%E4%BD%8D%E7%8E%AF_CMF%E8%AF%B4%E6%98%8E.pdf) | 1 | 7→76/76 | 2→14/14 | 0→0 | 0→0 | 59 |
| [Robot forearm process notes](https://github.com/Roboparty/rp1_hardware/blob/69d03044283d72c5684c0963823eee5213069b10/01_Mechanic/02_Manufacturing/01_CNC/CMF%E8%AF%B4%E6%98%8E/YCL.M000312_%E5%B0%8F%E8%87%82%E4%B8%8B%E6%9C%AC%E4%BD%93_CMF%E8%AF%B4%E6%98%8E.pdf) | 1 | 7→76/76 | 2→14/14 | 0→0 | 0→0 | 59 |
| [PCBA manufacturing requirements](https://github.com/Roboparty/rp1_hardware/blob/69d03044283d72c5684c0963823eee5213069b10/02_PCB/12_RBE_PWR_BACKHUB/05_PCBA%E5%8A%A0%E5%B7%A5%E8%A6%81%E6%B1%82_BACKHUB.pdf) | 1 | 115→115/115 | 39→39/39 | 0→0 | 0→0 | 55 |
| [ARM signal harness](https://github.com/Roboparty/rp1_hardware/blob/69d03044283d72c5684c0963823eee5213069b10/03_Harness/Drawings/ARM_10_%E4%BF%A1%E5%8F%B7%E7%BA%BF.pdf) | 1 | 75→77/77 | 34→35/35 | 0→0 | 0→0 | 154 |
| [LED harness](https://github.com/Roboparty/rp1_hardware/blob/69d03044283d72c5684c0963823eee5213069b10/03_Harness/Drawings/LED%E7%81%AF%E6%9D%BF%E7%BA%BF.pdf) | 1 | 85→87/87 | 33→34/34 | 0→0 | 0→0 | 102 |
| [Harness (outlined text)](https://github.com/Roboparty/rp1_hardware/blob/69d03044283d72c5684c0963823eee5213069b10/03_Harness/Drawings/RP1-BODY06-0%E7%BA%BF%E6%9D%90.pdf) | 1 | 0→0/0 | 0→0/0 | 0→0 | 0→0 | 2,139 |
| [Printer drive schematic](https://github.com/0xC0FFEE-ZY/3D_Printer-Hardware-and-Firmware/blob/d1a80b8ef7774b2e39472fba165f3e8fe2cdea8d/%E7%A1%AC%E4%BB%B6%E8%AE%BE%E8%AE%A1_%E5%B7%A5%E7%A8%8B%E6%96%87%E4%BB%B6%EF%BC%88%E5%8E%9F%E7%90%86%E5%9B%BE%2BPCB%EF%BC%89/SCH_%E5%8F%8C%E8%B7%AFTMC2209%E7%94%B5%E6%9C%BA%E9%A9%B1%E5%8A%A8_0xC0FFEE_ZY_Printer.pdf) | 1 | 114→114/114 | 24→24/24 | 0→0 | 0→0 | 994 |
| [Printer mainboard schematic](https://github.com/0xC0FFEE-ZY/3D_Printer-Hardware-and-Firmware/blob/d1a80b8ef7774b2e39472fba165f3e8fe2cdea8d/%E7%A1%AC%E4%BB%B6%E8%AE%BE%E8%AE%A1_%E5%B7%A5%E7%A8%8B%E6%96%87%E4%BB%B6%EF%BC%88%E5%8E%9F%E7%90%86%E5%9B%BE%2BPCB%EF%BC%89/SCH_%E6%89%93%E5%8D%B0%E6%9C%BA%E4%B8%BB%E6%9D%BF_0xC0FFEE_ZY_Printer.pdf) | 5 | 213→221/221 | 84→85/85 | 0→0 | 0→0 | 4,387 |
| [Balancing cart BOM/assembly](https://github.com/macolin007/mcdgf/blob/fce0cbe12ae6b3b5d47ac5b12c97d7ae58bf952d/BOM%20and%20assembly%20drawing.pdf) | 1 | 166→166/166 | 56→56/57 | 0→0 | 0→0 | 1,893 |
| [Waist bracket](https://github.com/CloudEngineHub/Openloong-hardware/blob/3aeb3759661602092b74c33c271d3052e1a94280/QingLoong%20V2.5/zh/%E9%9D%92%E9%BE%99V2.5%20-%20%E4%BA%8C%E7%BB%B4%E5%9B%BE%E7%BA%B8/TA00-03-00-%E8%85%B0%E9%83%A8%E7%BB%84%E4%BB%B6-%E4%BA%8C%E7%BB%B4%E5%9B%BE%E7%BA%B8/TA00-03-0001-%E8%85%B0%E9%83%A8%E6%94%AF%E6%9E%B6.PDF) | 1 | 97→97/97 | 41→41/42 | 0→0 | 0→0 | 2,409 |
| [Support shaft](https://github.com/CloudEngineHub/Openloong-hardware/blob/3aeb3759661602092b74c33c271d3052e1a94280/QingLoong%20V2.5/zh/%E9%9D%92%E9%BE%99V2.5%20-%20%E4%BA%8C%E7%BB%B4%E5%9B%BE%E7%BA%B8/TA00-03-00-%E8%85%B0%E9%83%A8%E7%BB%84%E4%BB%B6-%E4%BA%8C%E7%BB%B4%E5%9B%BE%E7%BA%B8/TA00-03-0005-%E8%85%B0%E9%83%A8%E6%94%AF%E6%92%91%E8%BD%AC%E8%BD%B4.PDF) | 1 | 94→94/94 | 33→33/34 | 7→7 | 0→0 | 281 |
| [Chest frame](https://github.com/CloudEngineHub/Openloong-hardware/blob/3aeb3759661602092b74c33c271d3052e1a94280/QingLoong%20V2.5/zh/%E9%9D%92%E9%BE%99V2.5%20-%20%E4%BA%8C%E7%BB%B4%E5%9B%BE%E7%BA%B8/TA00-04-00-%E8%83%B8%E8%85%94%E7%B3%BB%E7%BB%9F-%E4%BA%8C%E7%BB%B4%E5%9B%BE%E7%BA%B8/TA00-04-0001%20%E5%89%8D%E8%83%B8%E6%9C%BA%E6%9E%B6%20-%20%E5%9B%BE%E7%BA%B81.pdf) | 1 | 106→106/106 | 36→36/37 | 5→5 | 0→0 | 2,634 |
| [Heat sink](https://github.com/CloudEngineHub/Openloong-hardware/blob/3aeb3759661602092b74c33c271d3052e1a94280/QingLoong%20V2.5/zh/%E9%9D%92%E9%BE%99V2.5%20-%20%E4%BA%8C%E7%BB%B4%E5%9B%BE%E7%BA%B8/TA00-04-00-%E8%83%B8%E8%85%94%E7%B3%BB%E7%BB%9F-%E4%BA%8C%E7%BB%B4%E5%9B%BE%E7%BA%B8/TA00-04-0005%20WIFI%E6%95%A3%E7%83%AD%E6%9D%BF%20-%20%E5%9B%BE%E7%BA%B81.pdf) | 1 | 85→85/85 | 29→29/29 | 5→5 | 0→0 | 365 |
| [Joint pin](https://github.com/CloudEngineHub/Openloong-hardware/blob/3aeb3759661602092b74c33c271d3052e1a94280/QingLoong%20V2.5/zh/%E9%9D%92%E9%BE%99V2.5%20-%20%E4%BA%8C%E7%BB%B4%E5%9B%BE%E7%BA%B8/TA00-12-00-%E8%85%BF%E8%B6%B3%E7%B3%BB%E7%BB%9F-%E4%BA%8C%E7%BB%B4%E5%9B%BE%E7%BA%B8/TA00-12-00-0001%20%E8%86%9D%E5%85%B3%E8%8A%82%E9%94%80%E8%BD%B4.pdf) | 1 | 86→86/86 | 28→28/29 | 6→6 | 0→0 | 216 |
| [Ankle shaft](https://github.com/CloudEngineHub/Openloong-hardware/blob/3aeb3759661602092b74c33c271d3052e1a94280/QingLoong%20V2.5/zh/%E9%9D%92%E9%BE%99V2.5%20-%20%E4%BA%8C%E7%BB%B4%E5%9B%BE%E7%BA%B8/TA00-12-00-%E8%85%BF%E8%B6%B3%E7%B3%BB%E7%BB%9F-%E4%BA%8C%E7%BB%B4%E5%9B%BE%E7%BA%B8/TA00-12-00-0006%E8%84%9A%E8%B8%9D%E4%BF%AF%E4%BB%B0%E8%BD%B4.pdf) | 1 | 111→111/111 | 34→34/35 | 15→15 | 0→0 | 297 |
| [Clamp machining drawing](https://github.com/guansk/ArcBlue-HMT-Lite/blob/8b5ed9b6e23af8c16be793d1557407da5425781e/fabrication_drawings/clamping_block.pdf) | 1 | 74→74/74 | 30→30/30 | 8→8 | 0→0 | 268 |
| [Adapter plate](https://github.com/guansk/ArcBlue-HMT-Lite/blob/8b5ed9b6e23af8c16be793d1557407da5425781e/fabrication_drawings/equatorial_mount_adapter_plate.pdf) | 1 | 73→73/73 | 27→27/27 | 11→11 | 0→0 | 290 |
| [Square tube](https://github.com/guansk/ArcBlue-HMT-Lite/blob/8b5ed9b6e23af8c16be793d1557407da5425781e/fabrication_drawings/lower_square_tube_straight.pdf) | 1 | 72→72/72 | 27→27/27 | 1→1 | 0→0 | 117 |
| [Threaded adapter ring](https://github.com/guansk/ArcBlue-HMT-Lite/blob/8b5ed9b6e23af8c16be793d1557407da5425781e/fabrication_drawings/m78_to_m56_adapter_ring.pdf) | 1 | 82→82/82 | 29→29/29 | 5→4 | 1→0 | 259 |
| [Steel mounting tab](https://github.com/guansk/ArcBlue-HMT-Lite/blob/8b5ed9b6e23af8c16be793d1557407da5425781e/fabrication_drawings/steel_tube_mount_tab.pdf) | 1 | 72→72/72 | 28→28/28 | 7→7 | 0→0 | 169 |
| [Upper square frame](https://github.com/guansk/ArcBlue-HMT-Lite/blob/8b5ed9b6e23af8c16be793d1557407da5425781e/fabrication_drawings/upper_square_frame.pdf) | 1 | 87→87/87 | 30→30/30 | 5→5 | 0→0 | 185 |
| [Public site plan](https://pnr.sz.gov.cn/attachment/1/1614/1614169/12321810.pdf) | 1 | 141→141/141 | 53→53/56 | 30→0 | 25→0 | 26,618 |
| [Public roof site plan](https://www.sz.gov.cn/attachment/1/1615/1615635/12329864.pdf) | 1 | 355→355/355 | 130→130/138 | 153→0 | 70→0 | 26,558 |

## Regression and limitations

- Nine DTU manufacturing sources (57 native measurements) and four Imperial optical drawings (54 measurements) were actually reconverted. All original native labels/effective measurements agree individually to four decimals. 227 automated tests: 225 passed, two skipped.
- Three representative Chinese sources (manufacturing notes, harness, machining) were also converted in AC1015 and AC1009 (GBK/SHX), six actual read-backs. Distinct Han/phrase counts agree with AC1032; zero audit errors/fixes. This is not a real Windows AutoCAD legacy-version display test.
- Seventeen source phrases still fail the loose text-match check. Font/position, table-cell semantics, detailed multi-scale dimensions, raster data and editable semantics of outlined SHX text are not fully recovered. Some manufacturing drawings contain complex holes or threads or zero native dimensions; no complete-annotation claim. Uncertain objects remain source text and linework.
- Exact mode without OCR; no inference of engineering measurements from title blocks or notes. The dataset is not proof of OCR recovery for pure vector glyph strokes.
- Reproduce with the pinned source SHA and `convert_any_to_dxf` using `EngineConfig(shx_text_fidelity="exact", cid_ocr_fallback=False, dxf_version="AC1032")`, then independently read the actual DXF with ezdxf. See result JSON. No raw source PDF/DXF in repository.
