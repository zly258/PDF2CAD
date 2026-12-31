# Complex Chinese engineering drawing validation

[中文](COMPLEX_CHINESE_VALIDATION.md) · [Source links and SHA256](validation/complex-chinese-sources.json) · [Full measured results](validation/complex-chinese-results.json) · [Earlier Chinese validation](CHINESE_DETAIL_VALIDATION.en.md)

> Follow-up: [embedded font and CNC drawing validation](FONT_RECOVERY_VALIDATION.en.md) independently recovered the missing-ToUnicode source glyph mapping on additional sheets. This report retains its original measurements.

## Scope

30 publicly accessible engineering sheets and manufacturer reference pages, containing 422,350 PyMuPDF source drawing paths, all real: a complete 14-sheet steelwork package (notes, grids, beam/column connections and details); seven pump-station construction sheets; two Grundfos sectional equipment drawings and parts lists; five Danfoss steering/valve/butterfly reference pages; one waterworks layout; one steel enclosure detail. Manufacturer illustrations are distinguished from construction sheets. The 91,885-path maximum is a dense **steelwork technical notes and table sheet**, not an assembly view. The largest graphical steelwork sheet has 28,650 paths.

Each was actually converted to AC1032 DXF (exact vector mode, CID OCR disabled) and independently read and audited with ezdxf. Outline lettering is geometry, not editable Chinese. Small embedded raster stamps/images are not recovered. Several public process drawings were raster-only and excluded from the vector result denominator, not counted as successes.

## Measured results

| Metric | Baseline | Updated |
|---|---:|---:|
| DXF read-back, zero audit errors/fixes | 30/30 | 30/30 |
| Top-level entities | 158,932 | 159,157 |
| Native dimension entities | 203 | 88 |
| Positive numeric measurement mismatches | 16/34 | 0/7 |
| Standalone editable text runs | 1113 | 1113 |
| Candidate outline strokes | 163,579 | 163,625 |
| 13 established metric controls | 111 | 111 identical labels and effective values |
| Ordered non-handle BLOCKS / ENTITIES tag equality | — | 25/30 |

Diagnostic tolerance is max(0.05 mm, 2.5% of nominal value); falling back to source geometry is not dimension recovery. Native objects containing exact outline text may still lack validated measurement semantics. Tag equality checks ordered SHA256 of BLOCKS/ENTITIES excluding handle/ownership codes; it is not a complete PDF visual or semantic audit.

## Corrections and observed results

- **Performance:** endpoint grid for same-layer polyline closure, with original exact predicate and tie order. Block candidates indexed only by mandatory structural invariants, retaining original match tolerances and precedence. For the actual 91,885-path technical notes sheet with 29,222 top-level DXF entities, conversion changed from 260.504 s to 37.958 s (observed calls under different concurrent workloads, not an isolated benchmark, about 6.9x). Ordered BLOCKS/ENTITIES tag hashes match the baseline; independent audit reports zero errors/fixes. The first combined run exited 139 after DXF writing; separate read-back succeeded. A new isolated conversion call and separate read-back also succeeded.
- **False dimensions and scale:** unlabelled candidates on steelwork sheets 5/6/7 fall from 56→10, 37→7 and 13→1; conflicting numeric candidates on sheet 14 revert to source vectors. Pump-station sheet 106 has 25 repeated equal-span outline candidates carrying conflicting digits such as 1, 2 and 7; rejection eliminates this false scale vote (1.4226→paper 0.3528 mm/pt, low confidence, true engineering scale not established). Seven consistent architecture dimensions on sheet 105 are retained.
- **Damaged source fonts:** pump-station sheets 102/103 yield corrupted SimSun Unicode mappings with characters from several scripts and control codes; 34 distinct Han-like values are not valid recovered Chinese. The other readable source character sets retain 555/555 distinct per-document values, not proof of order, table semantics or OCR accuracy. Damaged mappings, raster-only drawings, lineweight fidelity and local view scale remain limitations.
- Full suite: 231 tests, 229 passed, 2 skipped, zero failures. The 111 existing metric control dimensions remain unchanged. No Windows AutoCAD runtime certification.

## Real sources

[Steelwork grid and nodes, page 3](https://sunshineplatform.oss-cn-hangzhou.aliyuncs.com/engineer/33209announcement666741d418364815a6d6aaccee5b5a4c.pdf#page=3) · [Grundfos pump section and parts list, page 33](https://api.grundfos.com/literature/Grundfosliterature-6859315.pdf#page=33) · [Pump station electrical plan, page 105](https://www.szzyjy.com.cn/uploadfile/0a554c3b-46ec-4cd0-b404-abba18de1fbb/%E5%A4%A7%E5%90%8C%E8%B7%AF%E4%B8%8B%E7%A9%BF%E9%9B%A8%E6%B0%B4%E7%AE%A1%E6%8F%90%E5%8D%87%E6%94%B9%E9%80%A0%E9%A1%B9%E7%9B%AE%E6%8B%9B%E6%A0%87%E5%9B%BE%E7%BA%B8.pdf#page=105).

Public access is not permission to redistribute. Source links, file/page hashes and actual measurements are published; original PDFs, DXFs and comparison screenshots from unconfirmed licences are not redistributed in the public repository.

## Per-sheet results

| Source | Paths | DXF entities before→after | Native dims before→after | Numeric mismatch before→after | Unchanged section tags |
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
| [pumpstation_106](https://www.szzyjy.com.cn/uploadfile/0a554c3b-46ec-4cd0-b404-abba18de1fbb/%E5%A4%A7%E5%90%8C%E8%B7%AF%E4%B8%8B%E7%A9%BF%E9%9B%A8%E6%B0%B4%E7%AE%A1%E6%8F%90%E5%8D%87%E6%94%B9%E9%80%A0%E9%A1%B9%E7%9B%AE%E6%8B%9B%E6%A0%87%E5%9B%BE%E7%BA%B8.pdf#page=106) | 11,292 | 5,184→5,444 | 25→0 | 14→0 | No (semantic changes) |
| [steel_001](https://sunshineplatform.oss-cn-hangzhou.aliyuncs.com/engineer/33209announcement666741d418364815a6d6aaccee5b5a4c.pdf#page=1) | 11,059 | 4,594→4,594 | 0→0 | 0→0 | Yes |
| [steel_002](https://sunshineplatform.oss-cn-hangzhou.aliyuncs.com/engineer/33209announcement666741d418364815a6d6aaccee5b5a4c.pdf#page=2) | 91,885 | 29,222→29,222 | 0→0 | 0→0 | Yes |
| [steel_003](https://sunshineplatform.oss-cn-hangzhou.aliyuncs.com/engineer/33209announcement666741d418364815a6d6aaccee5b5a4c.pdf#page=3) | 28,650 | 10,024→10,024 | 0→0 | 0→0 | Yes |
| [steel_004](https://sunshineplatform.oss-cn-hangzhou.aliyuncs.com/engineer/33209announcement666741d418364815a6d6aaccee5b5a4c.pdf#page=4) | 16,154 | 6,787→6,787 | 0→0 | 0→0 | Yes |
| [steel_005](https://sunshineplatform.oss-cn-hangzhou.aliyuncs.com/engineer/33209announcement666741d418364815a6d6aaccee5b5a4c.pdf#page=5) | 22,931 | 7,725→7,683 | 56→10 | 0→0 | No (semantic changes) |
| [steel_006](https://sunshineplatform.oss-cn-hangzhou.aliyuncs.com/engineer/33209announcement666741d418364815a6d6aaccee5b5a4c.pdf#page=6) | 14,312 | 4,490→4,464 | 37→7 | 0→0 | No (semantic changes) |
| [steel_007](https://sunshineplatform.oss-cn-hangzhou.aliyuncs.com/engineer/33209announcement666741d418364815a6d6aaccee5b5a4c.pdf#page=7) | 18,802 | 7,921→7,950 | 13→1 | 0→0 | No (semantic changes) |
| [steel_008](https://sunshineplatform.oss-cn-hangzhou.aliyuncs.com/engineer/33209announcement666741d418364815a6d6aaccee5b5a4c.pdf#page=8) | 11,320 | 4,589→4,589 | 0→0 | 0→0 | Yes |
| [steel_009](https://sunshineplatform.oss-cn-hangzhou.aliyuncs.com/engineer/33209announcement666741d418364815a6d6aaccee5b5a4c.pdf#page=9) | 15,624 | 6,198→6,198 | 0→0 | 0→0 | Yes |
| [steel_010](https://sunshineplatform.oss-cn-hangzhou.aliyuncs.com/engineer/33209announcement666741d418364815a6d6aaccee5b5a4c.pdf#page=10) | 13,904 | 5,111→5,111 | 0→0 | 0→0 | Yes |
| [steel_011](https://sunshineplatform.oss-cn-hangzhou.aliyuncs.com/engineer/33209announcement666741d418364815a6d6aaccee5b5a4c.pdf#page=11) | 13,860 | 5,099→5,099 | 0→0 | 0→0 | Yes |
| [steel_012](https://sunshineplatform.oss-cn-hangzhou.aliyuncs.com/engineer/33209announcement666741d418364815a6d6aaccee5b5a4c.pdf#page=12) | 13,518 | 4,020→4,020 | 0→0 | 0→0 | Yes |
| [steel_013](https://sunshineplatform.oss-cn-hangzhou.aliyuncs.com/engineer/33209announcement666741d418364815a6d6aaccee5b5a4c.pdf#page=13) | 14,362 | 4,397→4,397 | 0→0 | 0→0 | Yes |
| [steel_014](https://sunshineplatform.oss-cn-hangzhou.aliyuncs.com/engineer/33209announcement666741d418364815a6d6aaccee5b5a4c.pdf#page=14) | 21,213 | 4,287→4,291 | 65→63 | 2→0 | No (semantic changes) |
| [valve_002](https://assets.danfoss.com/documents/latest/34345/AN179786439722zh-000501.pdf#page=2) | 503 | 6,352→6,352 | 0→0 | 0→0 | Yes |
| [water_102](https://static.cninfo.com.cn/finalpage/2019-05-09/1206243124.PDF#page=102) | 20,864 | 8,975→8,975 | 0→0 | 0→0 | Yes |
