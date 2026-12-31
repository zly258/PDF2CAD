# Engineering drawing validation: embedded Unicode, literal escapes and reliable dimensions

> Latest re-test: the remaining sheet 118/119 discrepancies are handled conservatively in [complex drawing dimension and performance validation](OUTLINE_DIMENSION_VALIDATION.en.md); this document preserves the earlier measured results.
[中文](FONT_RECOVERY_VALIDATION.md) · [Measured per-sheet data](validation/font-recovery-results.json) · [Independent source CID audit](validation/source-cmap-evidence.json) · [Source and licence notices](validation/UNICODE_SOURCE_NOTICES.md) · [Previous complex-drawing report](COMPLEX_CHINESE_VALIDATION.en.md)

## Real-data scope and results

This evaluation uses actual publicly available engineering drawings, not synthetic regression fixtures: 14 construction sheets from a Chinese rainwater pump-station improvement project (electrical systems, conduit/grounding, equipment arrangement and architectural details) and seven RoboParty V2.0 CNC manufacturing drawings (arm, thigh, lower leg, shoulder, hip clamp, chest plates and output-flange link). Pages 102/103 reproduce previous text failures; **19 sheets are new; 21 sheets contain 118,979 PyMuPDF source vector paths in total.** RoboParty examples are genuine part-manufacturing drawings, not complete assemblies. Every sheet was actually converted to AC1032 and independently read and audited with ezdxf.

| Metric | Baseline → updated |
|---|---:|
| DXF read-back with zero audit errors/fixes | 21/21 → 21/21 |
| Original CID glyph occurrences on nine pages without ToUnicode | 1,282 unresolved → 1,282 uniquely source-mapped |
| Han occurrences in raw extraction on the same nine pages | 0 → 883 (per-page multiset agrees with embedded cmap) |
| Saved standalone editable TEXT on those nine pages | 113 → 274 |
| Han occurrences in saved TEXT on those nine pages | 0 → 828 |
| Corrupted CID outline-fallback groups on those nine pages | 170 → 0 |
| Literal slashes in saved TEXT on those nine pages | 0 → 35 |
| Native dimensions across all 21 sheets | 95 → 91 |
| Positive, strictly parseable nominal measurement mismatches | 11/83 → 7/79 |
| Seven CNC controls: native dimensions | 29 → 29, identical labels and effective measurements |
| Seven CNC controls: strictly parseable values | 22/22 within diagnostic tolerance, unchanged |
| Full regression | 238 tests, 236 passed, 2 skipped, zero failures |

## Corrections

1. **Source-backed Chinese character recovery without OCR.** Independent pypdf inspection confirms the earlier pump-station pages 102/103 have Type0/Identity-H fonts without ToUnicode, not necessarily damaged glyph outlines. The actual embedded TrueType Unicode cmap remains available. Invert only a unique CID→GID→Unicode relationship; preserve valid explicitly declared ToUnicode and do not guess unknown or conflicting glyphs. Independent decoding of the drawing operators on nine pages identifies 1,282 original CID occurrences; all had a unique embedded BestCmap value. The recovered raw Han character multiset of 883 occurrences matches independently extracted source glyph codes per sheet. This is not universal PDF text recovery; raw extraction and editable saved runs are separate measures.
2. **Literal specification punctuation.** PDF literal strings ignore unknown escape backslashes but retain the escaped byte; the previous parser dropped both. The revised literal scanner preserves slashes, percent symbols, balanced/nested parentheses and multi-line strings rather than treating their content as drawing operators. Four occurrences of the actual cable label `YJV22-8.7/15kV-3*95` now appear in saved DXF TEXT on page 102, versus `YJV22-8.715kV-3*95` before. Page 103 restores `MCCB-1000/4340`. Page 102 editable runs increased 95→158; corrupted-CID outline fallback decreased 65→0. Original PDF bytes are unchanged.
3. **Outline dimension consistency after inferred DIMLFAC.** On page 109 paper geometry was retained with inferred DIMLFAC 23.6328, but four of eight native dimensions disagreed with their actual definition-point measurement (e.g. “060” versus about 1121 mm effective measurement). For outline-only, single-scale, medium-confidence paper geometry with inferred DIMLFAC, reject inconsistent positive linear dimensions and preserve the original glyphs/arrows/paths. Page 109 retains four native dimensions within diagnostic tolerance. Neither the source labels nor individual scale factors are rewritten to fabricate a match.

## Actual source versus saved DXF

![RoboParty RB000169 manufacturing drawing: original PDF and independent saved-DXF rendering](images/roboparty-rb000169-source-dxf.jpg)

RoboParty-owned source is licensed under CERN-OHL-W-2.0; the left panel is the actual PDF and the right the independently read saved DXF. Linux rendering uses Noto CJK solely for preview instead of unavailable proprietary/SHX fonts; actual DXF files are unchanged. See [source notices](validation/UNICODE_SOURCE_NOTICES.md).

## Remaining limitations

- **Not all dimensions are correct.** Pages 118/119 still contain seven pre-existing positive parseable mismatches (one and six respectively); they were not increased or suppressed to inflate results. Audit pass measures file structure, not engineering semantic fidelity. Unparseable tolerances, symbols and associations still require review. Diagnostic tolerance is max(0.05 mm, 2.5% of nominal), not manufacturing acceptance.
- The actual overall page 102 comparison still shows some false circles around outline lettering and title/lettering offsets; embedded QR/stamp images are not converted. Outline strokes remain geometry, not editable text; the 883 raw Han occurrences are not all proved editable after grouping.
- Unknown/ambiguous glyphs, seriously corrupted embedded fonts and explicitly incorrect ToUnicode still require preservation fallback or human review. Text streams containing inline images remain outside this literal-pruning normalization. Windows AutoCAD runtime and frozen installer were not tested; no installer released.

## Per-sheet results

Audit = errors/fixes; numeric mismatch = mismatches/strictly parseable positive nominal dimensions. Effective measures include DIMLFAC; unparseable labels such as complex tolerance text are excluded from the numerical diagnostic.

| Source | PDF paths | Editable TEXT | CID fallback groups | Native dims | Numeric mismatches | Audit |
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

## Reproduction

Download the pinned original sources from the measured-data links and extract individual pump-station page PDFs; RoboParty files are the original individual PDFs. Convert with `EngineConfig(shx_text_fidelity="exact", cid_ocr_fallback=False)` and `convert_any_to_dxf`, save baseline and candidate, then independently use ezdxf `readfile` and `audit`. File SHA256s and per-dimension values are recorded. Baseline commit `a45523c`. Measured runtimes in JSON were observed under varying concurrent workloads and are not claimed as a speed improvement. Original construction PDFs/DXFs and screenshots of unconfirmed redistribution rights are not redistributed in this public repository.
