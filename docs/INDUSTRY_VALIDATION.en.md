# Cross-industry real PDF → DXF validation

[Updated color/layer, dimension and dense-drawing fidelity verification](FIDELITY_VALIDATION.en.md). The results below are historical and not claimed to have all been rerun.

[中文](INDUSTRY_VALIDATION.md) · [Source provenance and licences](validation/industry-sources.json) · [Per-drawing read-back results](validation/industry-results.json) · [Previous manufacturing validation](VALIDATION_REPORT.en.md)

[Kernel timings and exact equality](validation/industry-collinear-benchmark.json) · [DTU regression data](validation/industry-dtu-regression.json)

## Results

**23** genuine public engineering/open-hardware PDFs, **28 selected pages**: timber housing, industrial CNC wiring/pneumatics, scientific instrument electronics, robotics electronics, optical machining, process P&ID and steel equipment structures. DEXPI files are official reference cases, not operating plants. A is the unmodified main, B the candidate, with identical exact vector-fidelity mode, CID OCR disabled (no ONNX). 23 files independently readable as DXF; failed/incomplete: none. Readability and DXF auditing are not manufacturing or semantic-network certification.

- **Nested Form XObjects:** COSMIIC's two wireless schematic pages have 23,916 source PDF paths; A raised RecursionError. B produced combined DXF with 2,166 top-level entities including 609 editable TEXT, audit 0/0. At 150.684s, substantial latency remains.
- **False dimensions removed:** six incorrect native pin-number dimensions each in RoboParty controller and power board (6→0, 6→0), plus two blank spurious dimensions in WikiHouse selected pages (2→0). Original labels and linework remain ordinary entities.
- **Dense collinear merging:** 25,214 input segments captured during conversion of WikiHouse page15. A1/A2 5.369s/4.424s; B1/B2 0.433s/0.485s. All14,221 output segment endpoints, order and styles identical. Median4.897→0.459s, 10.67x for this kernel on that input, not a universal page speedup.
- **Regression:** previous nine DTU PDFs,18 pages, retain all57 source labels. Eight files match previous per-page measured dimensions to four decimal places; three MultiRecoater values differ by only0.0001mm from combined-output quantization. Unit suite213 tests,211 pass, two skipped, no failures.

## Per-drawing results

Entities are top-level modelspace counts. Source token hits are lenient substring matches of unique source PDF words (at least two characters) in DXF text expanded from blocks; not a text accuracy score. A/B conversion processes ran in order on the same cloud device; background regression and shared-cloud load may affect timings. The 63-page WikiHouse manual was tested only on pages4,9,15. Other selected files use all pages.

| Industry / drawing | Pages | A→B native dims | B entities | B source token hits | B audit errors/fixes | A/B seconds | B status |
|---|---:|---:|---:|---:|---:|---:|---|
| architecture / [assembly](https://github.com/wikihouseproject/microhouse/blob/5a57dbab774f3e8f6697a136f73d46e586fff447/MicroHouse_AssemblyManual_v1.1_sm.pdf) | 3 | 2→0 | 10298 | 61/62 | 0/0 | 22.15/18.79 | read-back |
| architecture / [iso](https://github.com/wikihouseproject/microhouse/blob/5a57dbab774f3e8f6697a136f73d46e586fff447/microhouse_0.5_iso.pdf) | 1 | 0→0 | 1221 | 0/0 | 0/0 | 0.66/1.05 | read-back |
| architecture / [iso_full](https://github.com/wikihouseproject/microhouse/blob/5a57dbab774f3e8f6697a136f73d46e586fff447/microhouse_0.5_isoFull.pdf) | 1 | 0→0 | 492 | 0/0 | 0/0 | 1.05/0.88 | read-back |
| instrumentation / [isolation](https://github.com/Protocentral/protocentral_easyiso_hardware/blob/4b3fa114c8cbecdc08d2eb3f471d80c56ecd3459/hardware/pc_easyiso_v1_schematic.pdf) | 1 | 0→0 | 350 | 77/77 | 0/0 | 0.48/0.42 | read-back |
| instrument electronics / [pcb_assembly](https://github.com/COSMIIC-Community/Externals-WL-Hardware/blob/7a79a92b42b716a6d66786ea321c7904dda732d3/PCB/Fabrication_Assembly_GERBER/CSMC001-S_TOP.pdf) | 1 | 0→0 | 199 | 171/171 | 0/0 | 1.86/1.72 | read-back |
| instrument electronics / [wireless](https://github.com/COSMIIC-Community/Externals-WL-Hardware/blob/7a79a92b42b716a6d66786ea321c7904dda732d3/PCB/WirelessLink_Schematic.pdf) | 2 | 0→0 | 2166 | 346/346 | 0/0 | —/150.68 | read-back |
| industrial CNC / [pneumatics](https://github.com/Open-Lab-Starter-Kit/OLSK-Large-CNC/blob/e7081c49c582b732ea6ab3c160bf557609754cfc/OLSK_Large_CNC_PneumaticsSchematic_V3.pdf) | 1 | 0→0 | 2525 | 0/0 | 0/0 | 5.57/5.54 | read-back |
| industrial CNC / [cnc_wiring_v1](https://github.com/Open-Lab-Starter-Kit/OLSK-Large-CNC/blob/e7081c49c582b732ea6ab3c160bf557609754cfc/OLSK_Large_CNC_V1/OLSK_Large_CNC_V1_Wiring_Schematic.pdf) | 1 | 0→0 | 1044 | 54/54 | 0/0 | 0.66/0.69 | read-back |
| industrial CNC / [cnc_wiring_v3](https://github.com/Open-Lab-Starter-Kit/OLSK-Large-CNC/blob/e7081c49c582b732ea6ab3c160bf557609754cfc/OLSK_Large_CNC_WiringSchematic_V3.pdf) | 1 | 0→0 | 1691 | 106/106 | 0/0 | 1.54/1.74 | read-back |
| industrial CNC / [cnc_controller](https://github.com/Open-Lab-Starter-Kit/OLSK-Large-CNC/blob/e7081c49c582b732ea6ab3c160bf557609754cfc/OLSK_Large_CNC_V1/converterPCB/Schematic_Teensy%20CNC%20v2_2023-01-18%20%282%29.pdf) | 1 | 0→0 | 878 | 190/190 | 0/0 | 2.24/1.22 | read-back |
| robotics / [controller](https://github.com/Roboparty/rpo_hardware/blob/e60f6745b27b2331dff28c01284c1fe6cee74d42/V1.0/atom01_pcb/Roboto_Usb2Can/00_Docs/SCH_Roboto_Usb2Can_V1.0_1.pdf) | 1 | 6→0 | 537 | 392/392 | 0/0 | 2.48/3.26 | read-back |
| robotics / [powerhub](https://github.com/Roboparty/rpo_hardware/blob/e60f6745b27b2331dff28c01284c1fe6cee74d42/V2.0/roboto_origin_pcb/00_Docs/SCH_RBE_PWR_HUB_V2.1_2026-04-09.pdf) | 3 | 6→0 | 1120 | 478/509 | 0/0 | 8.02/7.67 | read-back |
| P&ID reference / [C04V01-SAG.EX01](https://gitlab.com/dexpi/TrainingTestCases/-/blob/a23d61e2e089eb2ca464cd552f9ae580a2785963/dexpi%201.2/example%20pids/C04%20DEXPI%20Example%20Pump%20Plate%20Heat%20Exchanger/C04V01-SAG.EX01.pdf) | 1 | 0→0 | 232 | 101/103 | 0/0 | 0.35/0.34 | read-back |
| P&ID reference / [C05V01-SAG.EX01](https://gitlab.com/dexpi/TrainingTestCases/-/blob/a23d61e2e089eb2ca464cd552f9ae580a2785963/dexpi%201.2/example%20pids/C05%20Pump-%20Tank-%20and%20Control%20loop/C05V01-SAG.EX01.pdf) | 1 | 0→0 | 289 | 107/110 | 0/0 | 0.65/0.50 | read-back |
| P&ID reference / [UER-1234567](https://gitlab.com/dexpi/TrainingTestCases/-/blob/a23d61e2e089eb2ca464cd552f9ae580a2785963/dexpi%201.2/example%20pids/C08%20example%20Covestro%20-%20two%20connected%20PIDs/UER-1234567.pdf) | 1 | 1→1 | 2219 | 380/403 | 0/0 | 2.40/2.74 | read-back |
| P&ID reference / [UER-2345678](https://gitlab.com/dexpi/TrainingTestCases/-/blob/a23d61e2e089eb2ca464cd552f9ae580a2785963/dexpi%201.2/example%20pids/C08%20example%20Covestro%20-%20two%20connected%20PIDs/UER-2345678.pdf) | 1 | 0→0 | 598 | 153/156 | 0/0 | 0.49/0.55 | read-back |
| optical machining / [OF-PP-SM30](https://github.com/ImperialCollegeLondon/OpenFrame/blob/19c312931f4fdcbfaf3725fbef3db075a32413c6/openFrame%20part%20description%20PDFs/OF-PP-SM30.pdf) | 1 | 4→0 | 142 | 55/55 | 0/0 | 0.43/0.18 | read-back |
| optical machining / [OF-AD-MCH-M45](https://github.com/ImperialCollegeLondon/OpenFrame/blob/19c312931f4fdcbfaf3725fbef3db075a32413c6/openFrame%20part%20description%20PDFs/OF-AD-MCH-M45.pdf) | 1 | 22→22 | 310 | 67/67 | 0/0 | 0.38/0.32 | read-back |
| optical machining / [OF-AD-SM2-TL-OLYMPUS](https://github.com/ImperialCollegeLondon/OpenFrame/blob/19c312931f4fdcbfaf3725fbef3db075a32413c6/openFrame%20part%20description%20PDFs/OF-AD-SM2-TL-OLYMPUS.pdf) | 1 | 9→9 | 240 | 66/66 | 0/0 | 0.41/0.23 | read-back |
| optical machining / [OF-LL-65](https://github.com/ImperialCollegeLondon/OpenFrame/blob/19c312931f4fdcbfaf3725fbef3db075a32413c6/openFrame%20part%20description%20PDFs/OF-LL-65.pdf) | 1 | 38→38 | 2411 | 118/118 | 0/0 | 6.29/6.54 | read-back |
| steel mechanical structure / [MET-PMP-501](https://github.com/diegura386/tensile-testing-machine-astm-d638/blob/acf92e4ea1bf28c3c9a54b22e2deef88093a41d9/hardware/drawings/mechanical/MET-PMC-500%20CONJUNTO%20ESTRUCTURA%20SOPORTE/MET-PMP-501.pdf) | 1 | 18→18 | 3676 | 135/145 | 0/0 | 11.29/11.44 | read-back |
| steel mechanical structure / [MET-PMP-503](https://github.com/diegura386/tensile-testing-machine-astm-d638/blob/acf92e4ea1bf28c3c9a54b22e2deef88093a41d9/hardware/drawings/mechanical/MET-PMC-500%20CONJUNTO%20ESTRUCTURA%20SOPORTE/MET-PMP-503.pdf) | 1 | 9→9 | 1613 | 143/154 | 0/0 | 3.77/3.09 | read-back |
| steel mechanical structure / [MET-PMC-500](https://github.com/diegura386/tensile-testing-machine-astm-d638/blob/acf92e4ea1bf28c3c9a54b22e2deef88093a41d9/hardware/drawings/mechanical/MET-PMC-500%20CONJUNTO%20ESTRUCTURA%20SOPORTE/MET-PMC-500.pdf) | 1 | 0→0 | 1084 | 120/129 | 0/0 | 2.49/2.76 | read-back |

B has 97 native dimensions (1 blank labels, 95 label substring matches in corresponding PDF text), compared to 115 in A. A matching label or readable DXF does not prove the annotation represents the correct feature.

## Genuine comparisons

Left is the source PDF, right is independently read-back DXF, each fitted to the view; display line-weight scaling is applied. This is not coordinate-coverage measurement. The Covestro C08 reference files have a CONFIDENTIAL mark in their title blocks despite the public reference repository, so no comparison image of those files is redistributed. Source attribution/title blocks are retained; see [source notices](validation/INDUSTRY_SOURCE_NOTICES.md).

### WikiHouse — timber housing

![WikiHouse — timber housing](validation/images/industry-architecture_iso.png)

### OLSK — CNC wiring

![OLSK — CNC wiring](validation/images/industry-industrial_cnc_wiring_v3.png)

### OLSK — Pneumatics

![OLSK — Pneumatics](validation/images/industry-industrial_pneumatics.png)

### Protocentral — isolation schematic

![Protocentral — isolation schematic](validation/images/industry-instrument_isolation.png)

### DEXPI — process P&ID

![DEXPI — process P&ID](validation/images/industry-pid_C04V01-SAG.EX01.png)

## Limitations and remaining failures

- Colored wiring and building fills show visible color/lineweight changes. RGB and advanced PDF color-space fidelity are not claimed.
- DEXPI UER-1234567 retains a suspicious native 80 object measured78.74mm. P&ID numerals may be nominal diameters or tags, not dimensions. No P&ID network/device semantic reconstruction is claimed.
- openFrame OF-PP-SM30 had four authentic labels (15, 23, Ø45, Ø34.9) on an unlabelled 2:1 drawing. A produced twice their actual spans (29.972,45.974,90.0006,69.8077mm); B keeps the source labels and linework but does not generate invalid native dimensions (4→0). Recovering reliable local scale remains open.
- openFrame OF-AD-MCH-M45 includes 11 measured11.88mm; OF-LL-65 includes52.5 measured54.0121mm and a blank label. These are not manufacturing-grade results. Main dimensions are metric but the latter source contains an explicit imperial-thread standard, not purely metric.
- Sheet-scale inference and multi-scale drawings still require per-view checking. The entire WikiHouse manual and previous timing-out CoreXY full assemblies have not been re-run. Exact mode does not convert photo/scan content or use OCR.
- Original PDF and DXF are not redistributed. Fixed source revisions and SHA256 allow independent repetition with PyMuPDF and ezdxf. Use EngineConfig(shx_text_fidelity="exact", cid_ocr_fallback=False). Outputs require drawing review, not original CAD models.
