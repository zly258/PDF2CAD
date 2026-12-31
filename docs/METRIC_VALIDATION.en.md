# Engineering PDF → DXF: Native dimension association and multi-page scaling

[中文](METRIC_VALIDATION.md) · [Chinese engineering drawing validation](CHINESE_VALIDATION.en.md) · [Sources, licenses and SHA256](validation/metric-sources.json) · [Independent DXF read-back](validation/metric-results.json) · [Color and dense drawing fidelity](FIDELITY_VALIDATION.en.md) · [Industry validation](INDUSTRY_VALIDATION.en.md)

## Results from real source files

**10 new public metric engineering PDFs, 16 pages** cover Chinese fabrication/welding of stainless steel components, biogas engineering, photovoltaic energy storage heat sinks, and a fabricated SCARA welding-robot prototype. All pages were converted and independently read by ezdxf, with zero structural audit errors/fixes. Among positive parseable linear/aligned labels, compare the actual definition-point measurement multiplied by the applicable DIMLFAC with the source nominal value: mismatches exceeding max(0.05 mm, 2.5% of label) fell **6/133 → 0/130**. This is a diagnostic, not manufacturing tolerance certification, semantic accuracy or annotation coverage. Native dimensions fell 144→137; seven uncertain measurements returned to original text/geometry rather than being called successful dimensions.

- **LibreSolar BMS C1 (real 1:1 drawing):** baseline bound 78 to the actual 60 mm span and 16 to the actual 4 mm span. The correction requires independent page-scale evidence, real definition points and arrow spans agreeing, plus the unique nearby source label closer to the dimension axis. Source 60 and 4 were restored to the right spans; original 78 and 16 remain standalone TEXT. The 0.5 mm short dimension had both extension lines associated with the same end, producing zero measured length. Assigning the closest actual arrow end restored 0.5 mm on independent read-back. All 12 native dimensions remain.
- **Biogas section:** the source label 400 had an actual span of approximately 204.8933 mm. Its correspondence is not proven; original text and geometry are kept rather than assigning a fake native measurement. Symbolic dimensions Hg, Ho etc. remain symbolic.
- **Real multi-scale SCARA:** seven sheets include 1:2/1:1, 3:1/4:1, 2:1/1:1 labels. Measured local geometry did not corroborate some printed scales; no scale is forced. Native Φ42 and Φ270 had effective values 4.19095 and 26.98016 mm; rejected with other compound or inconsistent annotations. Native annotations 102→96; no claim of restored 1:1 local geometry. Compound text such as 2Φ30 or 3Φ422Φ35 is no longer concatenated into 230 or 342235 for numeric scaling.
- **Local dimension-factor mechanism:** an explicit local scale, spatially unambiguous label and at least two different corroborating original measurements, actual arrows and extension-line definition points are required before a native DIMLFAC override. Independently read-back unit tests cover R12/R2000/R2018. No positive local-view scale restoration was confirmed on the real SCARA drawing; positive local-scale mechanism coverage is a unit test only.
- **Cross-page scale contamination:** we joined two verified original pages unchanged (biogas section and BMS), preserving paper geometry with arch_true_scale=False, as a regression fixture (not counted as a new source). Previously the last page's DIMLFAC 1 replaced the first page factor: effective 150 mm dimension became 7.4955 mm and 600 mm became 29.9856 mm. The new DXF retains the original first-page factor 20.0096, giving 149.98196 and 599.99986 mm while the second page remains factor 1. Ten and twelve native dimensions match separate-page output. The paper definition-point distances are unchanged: this is measurement scaling, not rescaled 1:1 model geometry. Per-page factors are returned and warnings displayed.

## Individual source tests

A/B used identical exact configuration with CID OCR disabled (no ONNX), all pages. Entities are top-level DXF objects. Parseable linear columns are the diagnostic denominators; timings are observations under limited shared-host concurrency, not a general speed claim.

| Real source | Pages | B entities | Native A→B | Parseable linear A→B | Mismatches A→B | A/B seconds |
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

## Actual source/DXF comparisons and regressions

Left: directly rendered original PDF. Middle/right: actual saved DXF read back independently. Same local crop with display fitting; fonts and weights may differ. No generated diagram. See [source notices](validation/METRIC_SOURCE_NOTICES.md).

![BMS source, prior DXF, updated DXF](validation/images/metric-bms-detail.png)

![ArcBlue manufacturing drawing conversion](validation/images/metric-arcblue-mirror-cell.png)

Nine existing DTU fabrication files (18 pages) retain all 57 original native labels and measurements exactly. Four previous Imperial optical drawings likewise retain all 54 native labels and values, including the four SM30 dimensions. Full regression: 221 tests, 219 passed, 2 skipped, 0 failed.

## Limitations and reproduction

The Chinese welding-jig drawing and two biogas general-plan/section documents produce no native dimensions, despite readable vectors and text; no claim of complete annotation recovery. Real SCARA positive local scale restoration remains unverified; manual per-view review is required. The old 11 and 52.5 optical label associations remain demoted, not rebuilt correctly. Scanned content, OCR, native AutoCAD/ZWCAD display, complex clipping/patterns and manufacturing acceptance remain unverified; old full CoreXY timeout was not rerun. OpenBeam's multi-scale factory PDF returned HTTP 403 and was not bypassed or counted. Source labels remain literal text overrides; measurement factors do not reconstruct design intent.

Use EngineConfig(shx_text_fidelity="exact", cid_ocr_fallback=False, dxf_version="AC1032") and the actual convert_any_to_dxf entry point. Independently read DXF with ezdxf and measure each DIMENSION via get_measurement() and effective dimlfac (entity override before style default). Pinned sources and SHA hashes are recorded; no source PDF or raw DXF redistributed.
