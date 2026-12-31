# Real engineering PDF → DXF: color, layer, dimension and dense-drawing fidelity

[中文](FIDELITY_VALIDATION.md) · [Pinned new sources, licenses and SHA256](validation/fidelity-sources.json) · [Independent read-back data and timings](validation/fidelity-results.json) · [Previous cross-industry validation](INDUSTRY_VALIDATION.en.md) · [Manufacturing validation](VALIDATION_REPORT.en.md)

[Subsequent dimension association and multi-page scaling validation](METRIC_VALIDATION.en.md)

## Actual findings and verification

**13 new genuine PDFs, 19 pages**, spanning water machinery, municipal architecture, hydroponic electronics, scientific optics and CNC. In addition, ten historical problem drawings and nine DTU manufacturing PDFs (18 pages) were retested. All new inputs produced an independently readable DXF, with zero ezdxf audit errors/fixes. Mixed raster/vector documents only convert the vector portion: this is **not complete-drawing success**. A = prior repository code, B = updated candidate, same exact vector mode, CID OCR disabled, AC1032. No synthetic drawing used to inflate sample counts.

| Real defect | A → B | Scope |
|---|---|---|
| OLSK CNC wiring color loss | 0 → 12 non-black source RGB values | Independent source palette and native DXF group 420. Black remains background-adaptive ACI 7. |
| Coloured straight segment fidelity | 0/392 → **392/392** | Source non-black, nongray strokes longer than 0.15mm; both endpoints covered by a same-RGB DXF segment within 0.08mm. Does not certify curves, fills or text. |
| Illustrator layer names | 1,691/1,691 entities on 0 → 1,691/1,691 on `Layer_1` | Actual `standard_layers=False` read-back; default standard-layer remapping remains available. |
| Dense two-page research-instrument electrical drawing | 92.76 → 12.87s | One sequential run of each implementation on the same shared machine (~7.21x); 23,916 source paths and all 609 top-level TEXT entries retained. Cloud load not isolated; no general speed-up claim. |
| Same real-page SHX clustering workload | 24.21 → 2.66s | 11,735 source strokes, 138 clusters; every cluster’s source ID membership and bounding box identical, matching digest. One same-input comparison. |
| Optical OF-PP-SM30 | 0 → 4 native dimensions | Confirmed source SolidEdgeISO1Symbols O glyph is diameter Ø; four agreeing ratio samples recover ~0.1764mm/pt without guessing. |
| OF-AD-MCH-M45 / OF-LL-65 | 22→14 / 38→27 | Retain original labels and geometry; reject incompatible measurements and blank/unproven labels. **The 11 and 52.5 values have not regained correct native measurements.** |
| DEXPI sheet number ending 1234567 | 1→0 | Suspicious 80 pin/pipe label no longer a native dimension. No confidential-marked comparison image. |
| Two robot electrical schematics | 0→0 | New color parsing initially exposed pin-number false dimensions; final candidate detects explicitly named schematics with component/net evidence, avoids spurious model scale. |
| Prior DTU manufacturing | 57→57 | Identical labels and measured values on same-source DXF read-back. 217 regression tests: 215 pass, 2 skip, 0 fail. |

Device RGB/Gray/CMYK and named `CS/SC/SCN` spaces are interpreted, including ICC alternate-device components. Native 24-bit components do not imply fully color-managed ICC, transparency, patterns, gradients, fill ordering or arbitrary PDF fidelity. R12/R2000 keep legacy approximate ACI fallback without unsupported DXF codes. RGB-aware merge/dedup preserves distinct colors; dense search discards only impossible candidates and redundant queries rather than reducing geometry precision.

## 13 new full-source documents

Entities are top-level DXF model-space objects, not identical PDF path counts or manufacturing-grade measurements. Raster percentage is maximum page coverage in preflight. A/B time is an observed batch value on shared resources, not an isolated timing benchmark; both outputs audit 0/0 across all 13 sources. All source pages were selected.

| Industry / source | Pages | Source paths | B entities | Native dims A→B | Raster | A/B sec | Limitation |
|---|---:|---:|---:|---:|---:|---:|---:|---|
| Water machinery / pedal-pump assembly / [teog_pump](https://github.com/Teog-DesignTeam/Locally-made-Pedal-Driven-Pump/blob/a1470bc6370dc8790fa9ce6f08d16ddde9f423de/Pump%20%28Bicycle%20Pump%29%20Drawing%20.pdf) | 4 | 31,426 | 24,504 | 0→0 | 45.5% | 40.88/42.69 | Raster not converted |
| Municipal / arch / [yanque_arco-yanque](https://github.com/ingelibre/ingetrazo/blob/fa8f349aab49e116ed7b456d88877bf0cb1831f7/examples/arco-yanque.pdf) | 1 | 324 | 288 | 4→4 | 59.2% | 0.80/0.70 | Raster not converted |
| Municipal / pergola and bench / [yanque_banca-pergola-yanque](https://github.com/ingelibre/ingetrazo/blob/fa8f349aab49e116ed7b456d88877bf0cb1831f7/examples/banca-pergola-yanque.pdf) | 1 | 178 | 225 | 2→2 | 60.5% | 0.56/0.53 | Raster not converted |
| Municipal / solar lighting / [yanque_luminaria-solar-yanque](https://github.com/ingelibre/ingetrazo/blob/fa8f349aab49e116ed7b456d88877bf0cb1831f7/examples/luminaria-solar-yanque.pdf) | 1 | 115 | 141 | 6→6 | 69.8% | 0.37/0.40 | Raster not converted |
| Municipal / fountain / [yanque_pileta-fuente-yanque](https://github.com/ingelibre/ingetrazo/blob/fa8f349aab49e116ed7b456d88877bf0cb1831f7/examples/pileta-fuente-yanque.pdf) | 1 | 198 | 272 | 10→1 | 83.4% | 3.27/3.22 | Raster not converted |
| Research / optical plate / [optics_OF-PP-SM2](https://github.com/ImperialCollegeLondon/OpenFrame/blob/19c312931f4fdcbfaf3725fbef3db075a32413c6/openFrame%20part%20description%20PDFs/OF-PP-SM2.pdf) | 1 | 740 | 129 | 5→5 | 0.0% | 0.39/0.29 | Readable, review needed |
| Research / optical pillar adapter / [optics_OF-AD-TI-PILLAR-TI-ARM](https://github.com/ImperialCollegeLondon/OpenFrame/blob/19c312931f4fdcbfaf3725fbef3db075a32413c6/openFrame%20part%20description%20PDFs/OF-AD-TI-PILLAR-TI-ARM.pdf) | 1 | 1,830 | 260 | 13→13 | 3.8% | 1.24/1.45 | Readable, review needed |
| Research / optical clamp / [optics_OF-CL-LC](https://github.com/ImperialCollegeLondon/OpenFrame/blob/19c312931f4fdcbfaf3725fbef3db075a32413c6/openFrame%20part%20description%20PDFs/OF-CL-LC.pdf) | 1 | 1,188 | 267 | 13→13 | 3.0% | 0.65/0.96 | Readable, review needed |
| Research / optical assembly core / [optics_OF-LL-CORE](https://github.com/ImperialCollegeLondon/OpenFrame/blob/19c312931f4fdcbfaf3725fbef3db075a32413c6/openFrame%20part%20description%20PDFs/OF-LL-CORE.pdf) | 1 | 3,005 | 2,075 | 0→0 | 0.0% | 1.85/3.50 | No native source text |
| Agriculture / hydroponic controller / [hydro_schematic](https://github.com/hydromisc/hydromisc/blob/1fe067b21f9b892c0355b350842ffb62635102f6/board/fab/hydromisc-schematics-revC.pdf) | 4 | 34,320 | 4,762 | 0→0 | 0.0% | 8.31/14.73 | No native source text |
| Manufacturing / carriage plate / [shapeoko_MSK01-01](https://github.com/shapeoko/ShapeOko/blob/bcdde5dd5a7a217cc97dfb74a5968d31b922b7fa/drawings_pdf/MSK01-01.pdf) | 1 | 263 | 229 | 1→1 | 1.1% | 0.48/0.37 | Readable, review needed |
| Manufacturing / V-wheel assembly / [shapeoko_MSK01-05A](https://github.com/shapeoko/ShapeOko/blob/bcdde5dd5a7a217cc97dfb74a5968d31b922b7fa/drawings_pdf/MSK01-05A.pdf) | 1 | 101 | 86 | 0→0 | 6.4% | 0.84/0.29 | Readable, review needed |
| Manufacturing / CNC assembly / [shapeoko_SM-FA01](https://github.com/shapeoko/ShapeOko/blob/bcdde5dd5a7a217cc97dfb74a5968d31b922b7fa/drawings_pdf/SM-FA01.pdf) | 1 | 759 | 514 | 0→0 | 48.1% | 0.96/0.94 | Raster not converted |

The four municipal designs have 59–83% raster coverage, so only vector text/lines are converted. Teog pedal pump full 4 pages: 31,426 source paths, 24,504 top-level output entities, a page with 45.5% raster coverage, and zero native dimensions. Four-page hydroponics controller: 34,320 paths, no native extractable source text (exact mode retains outline strokes, no OCR). Multi-viewport sheets still lack independently calibrated physical detail-view geometry. The optical 11 and 52.5 values still require correct native association; multi-scale, text/font/lineweight and dimension semantics require review. Repeated glyph/text issues remain on the fountain drawing; 10→1 native dimensions does not establish full reconstruction. Main metric dimensions on some factory drawings coexist with inch material equivalents or thread specifications (e.g. carriage plate 0.125-inch stock, optical threads); they are not claimed to be exclusively metric. Previous CoreXY full-document timeout was not rerun. Actual AutoCAD/ZWCAD display, OCR and manufacturing approval remain unverified.

## Real comparisons

Left is the directly rendered source PDF; A/B are actual saved DXFs independently read and rendered. View fitting and identical output lineweight display settings are presentation only; not AI-generated geometry or a proof of global losslessness.

### Industrial wiring: recovered real source RGB

![OLSK actual color comparison](validation/images/fidelity-cnc-color.png)

### WikiHouse: actual color/visual improvement

![WikiHouse actual color comparison](validation/images/fidelity-wikihouse-color.png)

Many fill colors recover; Pattern and other unsupported spaces, some fill/edge visibility differences remain.

### CNC machining: actual carriage plate drawing

![ShapeOko actual drawing comparison](validation/images/fidelity-shapeoko-machining.png)

The source explicitly bears CC BY-SA 3.0 and BJD/buildlog.net credit. One native dimension; not complete annotation recovery. Other new documents are linked with statistics only, no original PDF or DXF or uncertain-license comparison images. See [source notices](validation/FIDELITY_SOURCE_NOTICES.md).

## Reproduction

Use `EngineConfig(shx_text_fidelity="exact", cid_ocr_fallback=False, dxf_version="AC1032")`, download the exact pinned original and verify SHA-256, run `convert_any_to_dxf`, independently audit the saved DXF in ezdxf and expand blocks to inspect actual colors, text and dimensions. The JSON gives per-file measurements, source RGB value presence (not pixel accuracy), targeted segment coverage, same-input clustering equivalence and limitations.
