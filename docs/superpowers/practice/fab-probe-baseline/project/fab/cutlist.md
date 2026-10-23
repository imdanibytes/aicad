# Cut list

## Extrusions
None. This design has no aluminium extrusions, T-nuts or corner brackets: every structural member is a machined 6061 plate (`bom.csv` M01..M16). `aicad catalog extrusion`
lists HFS5-20xx profiles, but nothing in this router uses one (the stage docstring only mentions that a copy "stands its beds on extrusions").

## Guide rails and ball screws (the other things cut to length). Written by the probe from aicad's spec objects; aicad has no cut-list output for them.
| item | qty | cut length mm | end machining | provenance |
|--|--|--|--|--|
| MGN12 rail (Y) | 2 | 500 | none beyond cutting. Hole pitch 25, 20 holes, first/last hole 12.5 from each end (MGN12.holes(500mm)) | `aicad.parts.MGN12.holes`, probe |
| MGN12 rail (X) | 2 | 450 | 18 holes, first/last 12.5 from the ends | same |
| MGN12 rail (Z) | 2 | 240 | 10 holes, first/last 7.5 from the ends (non-standard: ask for a rail cut with this hole phase; end_min is 5) | same |
| SFU1204 ball screw (Y) | 1 | 428 | BK10 end (fixed): bearing journal O10 x 39, thread M10x1 x 16, motor-side tip O8 x 15 for the coupler (6.35 to 8 bore). BF10 end (floating): O8 x 10 with a circlip groove O7.6 x 0.9 wide, 7.9 from the tip | `SFU1204.ends()` (FixedEnd/FloatingEnd, THK shapes J and K); my reading of the field names |
| SFU1204 ball screw (X) | 1 | 410 | same | same |
| SFU1204 ball screw (Z) | 1 | 198 | same | same |
The model puts the BK10 centre 35 mm past each stroke end, the motor tip 36.5 mm past the BK10 centre (`lib/stage.py`: BK_SETBACK, SCREW_TIP).

## Cables (aicad wrote this: `cables/router.cuts.tsv`, `cables/router.harness.yml`)
`aicad export parts/router.py --format cables`. Cut length is the figure to cut, already rounded up to 10 mm, plus the IPC/WHMA-A-620 band shown (a cut may come out that much long, never short).

| cable | spec | cut mm (+band) | end a | end b | clips (distance from end a) |
|--|--|--|--|--|--|
| router.sp_cable (spindle) | CF10_4G15C 4 x 1.5 mm2 | 1640 (+102) | spindle: no terminal (aicad: "its lead starts there") | FERRULE_15 on the board | x.sp_clip 267.8; x.beam_clip 907.1; drop 1098.1; foot 1427.2 |
| router.z_cable (Z motor) | CF10_4X05C 4 x 0.5 | 1280 (+51) | JST_XH at the riser's junction | FERRULE_05 on the board | x.beam_clip 538.3; drop 733.4; foot 1066.2; chain slots from 73.0 and 433.0 |
| router.x_cable (X motor) | CF9_4X05 4 x 0.5 | 1040 (+51) | JST_XH at the right upright's junction | FERRULE_05 | x_drop 196.1; x_corner 427.1; x_cable_c1 653.9; x_left 880.4 |
| router.y_cable (Y motor) | CF9_4X05 4 x 0.5 | 430 (+51) | JST_XH at the base junction | FERRULE_05 | y_back 57.3; foot 212.2 |
| router.z_lead, x_lead, y_lead | motor stock lead LEAD_23HS22 | 300 stock, not cut (172.8 / 171.2 / 123.6 mm used) | at motor | JST_XH housing (the junction) | |

To buy (aicad): CF10_4G15C 1.74 m, CF10_4X05C 1.33 m, CF9_4X05 1.57 m; FERRULE_05 x12, FERRULE_15 x4, JST_XH x6, HT_MB4A x8, HT_MB3A x1, HT_T50R x8, HT_T18R x1, 8 x M3 (length to suit: clip base + 3 to 6 mm, blind 6 mm taps).
`wireviz` is not installed here (aicad printed the command), so the harness drawing was not rendered. The YAML is aicad's.
