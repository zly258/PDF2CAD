# Complex drawing validation: source-backed dimensions and exact block reuse

[中文](OUTLINE_DIMENSION_VALIDATION.md) · [Per-sheet measurements and SHA-256s](validation/outline-dimension-results.json) · [Source and licence notices](validation/UNICODE_SOURCE_NOTICES.md)

## Final results

**16 actual vector engineering sheets; 11 newly tested.** Four complex Chinese construction sheets include pump-station electrical and building details (including fence/gate sections), plus 12 licensed RoboParty V2.0 CNC manufacturing drawings with real holes, tolerances, callouts and multiple views. Total 48,239 original PDF vector paths; all 16 converted DXFs were independently opened and audited.

| Verified metric | Baseline → final |
|---|---:|
| Saved DXF files read and audited without errors or fixes | 16/16 → 16/16 |
| Two problem sheets: native dimensions | 53 → 19 |
| Two problem sheets: measured numeric disagreements | 7/53 → 0/19 |
| All 16 sheets: native dimensions | 89 → 55 |
| All 16 sheets: strict numeric diagnostic | 7/72 → 0/38 |
| CNC controls: native dimensions | 27 → 27 (identical files) |
| Uncertain outline tick candidates retained as source geometry instead of fabricated dimensions | 34 |
| Unaffected control DXFs byte-for-byte identical to baseline | 14/14 |
| New spatial index vs semantic gate only: byte-for-byte identical output | 16/16 |
| One dense sheet, isolated exact-index benchmark (mean wall time) | 14.13s → 5.77s (59.2% less elapsed) |
| Full regression | 243 checks: 241 passed, 2 skipped, zero failures |

## What changed and why

- **Outline dimensions on mixed-content sheets.** The 1:100 and 1:50 standard scale votes on sheets 118 and 119 were supported, but these pages also contain a small number of native title-block texts. The old outline-only sheet gate did not apply; the bulk of the dimension lettering consisted of vector outlines. With fewer than three distinct matching original outline values and definition-point spans, or less than two-thirds consistent readable candidates, the new check does not act. Under the independently supported single standard architecture-scale vote, it retains numerically compatible, actually decoded outline ticks and releases unverified candidates' original source strokes rather than guessing their labels. It also prevents the legacy 6/9 substitution from altering verified source labels. Neither the sheet scale nor the printed numbers are manufactured to pass this test.
- The previous sheet 118 candidate read “240” but measured 276.518 mm. Sheet 119 had six disagreements, including “1640” versus 1704.446 mm and auto-filled labels such as “99.5” versus 95.779 mm. Final results are **not** a claim that 34 failed candidates were successfully recovered as dimensions. Their semantic DIMENSION representation was rejected: source drawings are retained as geometry rather than silently substituting numbers; individual source glyphs, arrows, endpoints, and association still require human review.
- **Exact block reuse performance.** Profiling the dense 20,611-path sheet found about 26.6 of 37.5 profiled seconds in 1,080,428 block equivalence calls. For SHX_TXT, the existing 0.001-mm pointwise tolerance implies a coordinate-wise maximum of the first polyline or line must agree (including reversal). The new 0.004-mm spatial candidate cells and adjacent-cell search remove impossible comparisons. Original canonical insertion order, subsequent exact comparison, tolerances and non-SHX matching are unchanged. Standalone semantic-gate and combined-index versions produced identical SHA-256s on all 16 sheets.

Interleaved ABBA test, same machine/input/configuration, elapsed conversion time only: semantic-only 13.988s, combined 5.885s, combined 5.646s, semantic-only 14.269s. All four actual saved files have the same SHA-256. This result is specific to that sheet, not a universal speed guarantee.

## Real converted output

![RoboParty RB000167 universal connector original sheet and actual independently read DXF](images/roboparty-rb000167-source-dxf.jpg)

Source: RoboParty RB000167_03 (CERN-OHL-W-2.0). The panels are rasterized separately from the original PDF and saved DXF. Only empty margins and display scaling were adjusted. Noto CJK fonts substitute for unavailable proprietary and SHX fonts in the Linux comparison, not in the DXF. There are still differences in centerline dashes, line weight and typesetting. The image is not a substitute for the engineering original.

## Limits and failures

- Structural audit success and numeric consistency of 38 strictly parseable positive linear/aligned labels are **not** full dimensional correctness or manufacturing acceptance. Four of twelve CNC sheets still have zero native DIMENSION entities; special tolerances, diameter callouts, outlined lettering and unmapped source geometry are not completely recovered as native semantics.
- The 34 demoted candidates on sheets 118/119 are deliberately not counted as correctly recovered dimensions. Mixed-scale views, ambiguous glyphs and uncertain associations remain for review. Visual rendering still exhibits some lineweight and font differences.
- Only vector PDF conversion in exact mode was tested in this round, not scanned-page OCR/vectorization. Actual Windows AutoCAD runtime and frozen installer were not tested or released.

## Independently read saved-DXF results

Positive numeric diagnostic: mismatch / strictly parseable positive linear/aligned dimensions. Effective measurements include DIMLFAC. Tolerance is max(0.05 mm, 2.5% of nominal), not a manufacturing tolerance.

| Source | PDF paths | Native dims | Numeric mismatch | Final audit errors/fixes |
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

## Reproduction

Use the pinned public source URLs listed above and source hashes in the [JSON records](validation/outline-dimension-results.json). Extract individual construction sheets (1-based page numbers), use the original RoboParty PDFs, and run `CID_OCR_FALLBACK=0 python -m pdf2cad source.pdf --shx-exact -o output.dxf`. Independently read the saved AC1032 file using ezdxf and audit it; measure linear/aligned definition points and their DIMLFAC. Baseline is b9a2f60. The full regression used PySide6 offscreen on Linux. The private procurement PDF, DXF and comparison are not redistributed because public access does not establish redistribution permission.
