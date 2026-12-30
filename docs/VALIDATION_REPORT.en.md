# Real engineering drawing validation

[简体中文](VALIDATION_REPORT.md) · [Sources and licenses](validation/SOURCE_NOTICES.md) · [Dimension readback data](validation/dtu-dimensions.csv)

## Overview

These are original public production drawings, not synthetic conversion demos. Each input was converted by the actual engine and independently read back with ezdxf. The unmodified main branch and candidate used the same source, host, exact vector-preservation settings with CID OCR fallback disabled, and no ONNX runtime. A readable DXF, zero audit issues and plausible dimensions are **not manufacturing acceptance**.

All **nine drawings / 18 pages** from DTU OpenAM generated readable DXF. Main produced 17 native dimensions with empty labels; the optimized candidate produced **57 native dimensions with source numeric labels and zero blank labels**. All 57 nominal tokens were checked against the source PDF text on their respective pages. Separate page conversions reproduced the counts.

| Production drawing | Pages | Main DIMENSION (blank) | Candidate DIMENSION (source numeric) |
|---|---:|---:|---:|
| Tube adapter flange |2|3|2|
| Blower outlet |2|3|8|
| Build cylinder |1|3|9|
| Dispenser shaft |1|0|2|
| Inlet box |1|1|6|
| Main platform |3|1|0|
| Multi-recoater |6|5|24|
| Powder valve fitting |1|1|5|
| Z-axis bottom plate |1|0|1|
| **Total** |**18**|**17**|**57**|

All nine merged DXFs and 18 split-page DXFs passed independent ezdxf audit (zero errors/fixes). The main platform declares different scales (1:5 and 1:10); misleading empty native dimensions are not emitted, and source marks/text are retained for manual verification.

## Actual output comparisons

Every image shows the source PDF, actual baseline DXF readback, actual candidate DXF readback, and the same source-page detail region. Visual similarity is the expected drawing-preservation result; the native-object differences can be checked in the [readback CSV](validation/dtu-dimensions.csv).

### Build cylinder — fit and tolerance details

![Source and actual DXF build cylinder](validation/images/build-cylinder.png)

For example, source label `264,0 j7 -0,026` measures 264.1210 mm in the recovered geometry. The original +0,026 upper tolerance remains visible independently; this is not a claim of full native tolerance/diameter semantics.

### Inlet box — hole arrays and outer dimensions

![Source and actual DXF inlet box](validation/images/inlet-box.png)

Source 200,00 measures 200.0000 mm; source 120 measures 119.7729 mm, the largest absolute deviation **0.2271 mm (0.18925%)**. The source label 120 is not rewritten.

### Dispenser shaft — fit dimensions

![Source and actual DXF dispenser shaft](validation/images/dispenser-shaft.png)

Both source `8,0 g8 -0,027` labels measure 8.0003 mm; other tolerances are not inferred.

### Largest relative error — local detail

![Source 14,0 with readback 13.9382](validation/images/max-relative-error.png)

Source 14,0 measures 13.9382 mm: deviation 0.0618 mm, maximum relative deviation **0.44143%**. The added match requires one credible metric plot scale, original numeric text, orientation, position, uniqueness and an original line connecting both arrow tips. The 0.5% or 0.03 mm match bound is a **heuristic selection guard, not a manufacturing tolerance**.

The [CSV](validation/dtu-dimensions.csv) lists all 57 native DIMENSION handles, drawing/page, source label string, nominal and actual values, absolute/relative deviations, both definition-point coordinates, and source nominal-token checks. Upper/lower tolerances and diameter marks may remain independent text or geometry.

## Previous equipment regressions

The same final exact settings were used to rerun the original and candidate:

| Drawing | Main | Candidate |
|---|---:|---:|
| MET-PMC-200 moving crosshead |11|4|
| MET-PMP-303 grip pivot |14|11|
| MET-PMP-301 grip body |5|1|
| MET-PMP-305 grip detail |6|5|
| MET-PMP-502 multi-scale structural part |5|1|
| MET-PMC-400 raster-dominant gearbox |title-only INSERT, misleading success|explicit rejection|

All five vector outputs passed independent audit with zero errors/fixes. Rejecting empty labels, false numeric guesses, letters and conflicting scales is deliberate. Keeping source marks is preferable to raising the native-object count; angular, radial, tolerance and table semantics are not fully recovered.

## Performance and known limits

Serial same-machine A-B-B-A comparison on the nine DTU documents in exact mode; AMD EPYC cloud host with 9 visible CPUs, one BLAS/OMP thread. Times include converter only, excluding independent audit.

| Order | A1 baseline | B1 candidate | B2 candidate | A2 baseline |
|---|---:|---:|---:|---:|
| Total converter time |16.244 s|13.271 s|11.182 s|10.823 s|

Two-round medians 13.534s vs 12.226s. Shared-host load fluctuates, so no general speed factor is claimed. All nine candidate DXFs were independently byte-identical between B1 and B2 (SHA-256).

An earlier separate OCR-only scheduling test changed just ONNX thread configuration in one previous quality candidate: two-source medians 58.238s→23.696s (~2.46×), each output byte-identical. ONNX was not installed for these final runs; this is not a general speed claim or a final balanced/OCR rerun.

### Difficult or failed sources

- Real CoreXY full assembly (6 pages) and BOM (7 pages) each timed out at their independent 55 s limits, not successes. Selecting page 4 of each succeeded (0.253s / 0.389s, audit zero errors/fixes, 20/18 TEXT, no native DIMENSION); reference geometry only. A standalone raster overview was correctly rejected (0.009s).
- Earlier outline-only fixed crosshead MET-PMC-100 is not manufacturing-ready; the full machine MET-PME-01 timed out at 160 s. An earlier four-page pedal-driven pump generated geometry but no native dimensions, reference only. These earlier difficult sources were not rerun in final full OCR mode.
- Embedded raster previews, photographs and logos are not reconstructed. Lineweight, text width/height and tolerance positioning can vary; remaining text, radius, angular, tolerance and table semantics need review.
- NIST metric FTC-10/11 direct PDF download returned 403; not counted as tested.

## Reproduction

209 unit tests: 207 passed, 2 skipped, 0 failed; local environment without ONNX, with the PySide6 GUI test dependency. See [source URLs and SHA-256](validation/sources.json) and [measured results](validation/test-results.json).

```python
from pdf2cad.core.config import EngineConfig
from pdf2cad.core.converter import convert_any_to_dxf

cfg = EngineConfig(shx_text_fidelity="exact", cid_ocr_fallback=False)
convert_any_to_dxf("source.pdf", "output.dxf", cfg)
```

The actual production drawings are from [DTU OpenAM / OpenLPBF v2](https://github.com/DTUOpenAM/OpenLPBF_v2), CERN-OHL-P-2.0; original attribution/title blocks are visible. See the [source and license notices](validation/SOURCE_NOTICES.md). Always review drawings before manufacturing use.

## Additional cross-industry validation

[Cross-industry genuine engineering drawing validation](INDUSTRY_VALIDATION.en.md). Manufacturing results on this page are retained; all57 validated source labels were independently regressed.
