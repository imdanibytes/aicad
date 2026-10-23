# Bill of materials of router

build 441f1e2, aicad 0.0.1. Every row's source is in its last column.

## Made parts

| id | designation | qty | process | material | stock | file | used on | note | source |
|---|---|---|---|---|---|---|---|---|---|
| P01 | base | 1 | cnc | 6061 | 585 x 556 x 12 mm, cast plate | parts/P01-base.step | base |  | model |
| P02 | y.bed | 1 | cnc | 6061 | 500.2 x 248 x 53 mm, faced from 60mm | parts/P02-y.bed.step | y.bed |  | model |
| P03 | y.mplate | 1 | cnc | 6061 | 260 x 63 x 12 mm, cast plate | parts/P03-y.mplate.step | y.mplate |  | model |
| P04 | y.plate | 1 | cnc | 6061 | 340 x 340 x 62 mm, faced from 70mm | parts/P04-y.plate.step | y.plate |  | model |
| P05 | y.spoil | 1 | cnc | mdf | 340 x 340 x 12 mm | parts/P05-y.spoil.step | y.spoil |  | model |
| P06 | x.bed | 1 | cnc | 6061 | 464.7 x 120 x 53 mm, faced from 60mm | parts/P06-x.bed.step | x.bed |  | model |
| P07 | x.mplate | 1 | cnc | 6061 | 342.5 x 160 x 15 mm, cast plate | parts/P07-x.mplate.step | x.mplate |  | model |
| P08 | x.plate | 1 | cnc | 6061 | 245 x 150 x 62 mm, faced from 70mm | parts/P08-x.plate.step | x.plate |  | model |
| P09 | x.z.bed | 1 | cnc | 6061 | 250.7 x 140 x 53 mm, faced from 60mm | parts/P09-x.z.bed.step | x.z.bed |  | model |
| P10 | x.z.mplate | 1 | cnc | 6061 | 120 x 69 x 12 mm, cast plate | parts/P10-x.z.mplate.step | x.z.mplate |  | model |
| P11 | x.z.plate | 1 | cnc | 6061 | 165 x 150 x 93 mm, a block past Gleich's cast plate (80mm), faced to 96mm | parts/P11-x.z.plate.step | x.z.plate |  | model |
| P12 | x.z.cap_a | 2 | cnc | 6061 | 84 x 36 x 31 mm, faced from 35mm | parts/P12-x.z.cap_a.step | x.z.cap_a, x.z.cap_b |  | model |
| P13 | x.riser | 1 | cnc | 6061 | 67 x 66 x 58.6 mm, faced from 70mm | parts/P13-x.riser.step | x.riser |  | model |
| P14 | x.mast | 1 | cnc | 6061 | 182.5 x 115 x 112 mm, a block past Gleich's cast plate (80mm), faced to 115mm | parts/P14-x.mast.step | x.mast |  | model |
| P15 | left | 1 | cnc | 6061 | 342.5 x 160 x 15 mm, cast plate | parts/P15-left.step | left |  | model |
| P16 | brackets_l[0] | 4 | cnc | 6061 | 50 x 45 x 40 mm, cast plate | parts/P16-brackets_l[0].step | brackets_l, brackets_r |  | model |
| P17 | tray | 1 | fdm | petg | 120 x 95 x 12 mm, printed | parts/P17-tray.stl | tray |  | model |

## Bought parts

| id | designation | qty | unit | used on | note | source |
|---|---|---|---|---|---|---|
| B01 | NEWPORT_M_SA2_FT_70 | 5 | each | feet |  | https://www.newport.com/p/M-SA2-FT-70 (Newport M-SA2-FT-70 Sorbothane foot, 70 duro, M6 thread, 25.4mm tall, Ø38.1 base, 8 to 12kg per mount) |
| B02 | MGN12H | 12 | each | y.carriages, x.carriages, x.z.carriages |  | https://damencnc.com/userdata/file/3455-3_HIWIN_MGN_and_MGW_Product_Catalog_2023.pdf (HIWIN MGN/MGW catalog (GW-11-5-EN-2207-K), tables 3.79 and 3.81) |
| B03 | BK10 | 3 | each | y.bk, x.bk, x.z.bk |  | https://tech.thk.com/en/products/pdf/en_a15_319.pdf (THK General Catalog, support units BK, BF, FK, FF, A15-332/333 (BK), 340/341 (BF), 336/337 (FK), 342/343 (FF): envelope, centre height h1, holes and counterbores; A15-324: the bearings' ratings and rigidity) |
| B04 | BF10 | 3 | each | y.bf, x.bf, x.z.bf |  | https://tech.thk.com/en/products/pdf/en_a15_319.pdf (THK General Catalog, support units BK, BF, FK, FF, A15-332/333 (BK), 340/341 (BF), 336/337 (FK), 342/343 (FF): envelope, centre height h1, holes and counterbores; A15-324: the bearings' ratings and rigidity) |
| B06 | COUPLER_SLIT_25_6_35X8 | 3 | each | y.coupler, x.coupler, x.z.coupler |  | https://mx.misumi-ec.com/en/pdf/fa/2019/2019_US_1124.pdf (Misumi slit couplings, clamping (CPLCN), 2019 US catalogue p. 1124-1125: L, hub length, rated torque, torsional stiffness, misalignment) |
| B07 | 23HS22-2804S | 3 | each | y.motor, x.motor, x.z.motor |  | https://ozrobotics.com/shop/nema-23-bipolar-1-8deg-1-26nm-and-2-8a-with-4-wires/ (StepperOnline 23HS22-2804S and 23HS30-2804S (resellers' and the maker's titles), 56mm, 1.2 or 1.26N·m, 2.8A, 2.5mH; 76.5mm, 1.9 or 2.0N·m, 2.8A, 4.36mH, 500g·cm² (a search summary of its datasheet)) |
| B08 | DC52_500W | 1 | each | x.z.spindle |  | https://grobotronics.com/twotrees-500w-high-speed-spindle-motor-kit.html (52mm 500W ER11 DC spindles (TwoTrees, VXB listings), Ø52, about 200mm with its fan, 1.4kg, 12,000rpm at 48V, 0.6N·m peak, runout 0.01 to 0.05mm) |
| B09 | ONSRUD_63_620 | 1 | each | x.z.cutter |  | https://www.penntoolco.com/74053539 (LMT Onsrud 63-620 (Penn Tool listing 74053539), 1/4in shank and cut, 3/8in cutting length, 2in overall, one flute, upcut) |
| B10 | HT_MB4A | 8 | each | x.sp_clip, x.beam_clip, drop, foot, x_drop, x_corner, x_left, x_cable_c1 |  | https://www.hellermanntyton.com/shared/assets/PDP_PS_MB_Series__co_uk.pdf (HellermannTyton MB series catalogue page, adhesive tie mounts: MB3A 19 x 19 x 3.8 G 4.1, MB4A 28 x 28 x 4.7 G 5.4, MB5A 37.7 x 37.7 x 7.1 G 8.9; synthetic rubber on PE foam) |
| B11 | CTRL_100x75 | 1 | each | board |  | FR-4 board thickness, 1.6mm |
| B12 | HT_MB3A | 1 | each | y_back |  | https://www.hellermanntyton.com/shared/assets/PDP_PS_MB_Series__co_uk.pdf (HellermannTyton MB series catalogue page, adhesive tie mounts: MB3A 19 x 19 x 3.8 G 4.1, MB4A 28 x 28 x 4.7 G 5.4, MB5A 37.7 x 37.7 x 7.1 G 8.9; synthetic rubber on PE foam) |

## Fasteners

| id | designation | qty | unit | used on | note | source |
|---|---|---|---|---|---|---|
| F01 | ISO 10642 M5x20 | 4 | each | y.spoil–y.plate x 4 |  | screw_fits |
| F02 | ISO 4762 M3x8 | 4 | each | board–tray x 4 |  | screw_fits |
| F03 | ISO 4762 M3x10 | 96 | each | y.rails[0]–y.bed x 20, y.rails[1]–y.bed x 20, x.rails[0]–x.bed x 18, x.rails[1]–x.bed x 18, x.z.rails[0]–x.z.bed x 10, x.z.rails[1]–x.z.bed x 10 |  | screw_fits |
| F04 | ISO 4762 M3x12 | 48 | each | y.plate–y.carriages[0] x 4, y.plate–y.carriages[1] x 4, y.plate–y.carriages[2] x 4, y.plate–y.carriages[3] x 4, x.plate–x.carriages[0] x 4, x.plate–x.carriages[1] x 4, x.plate–x.carriages[2] x 4, x.plate–x.carriages[3] x 4, x.z.plate–x.z.carriages[0] x 4, x.z.plate–x.z.carriages[1] x 4, x.z.plate–x.z.carriages[2] x 4, x.z.plate–x.z.carriages[3] x 4 |  | screw_fits |
| F05 | ISO 4762 M3, length to suit | 8 | each | drop–left x 1, foot–base x 1, x_drop–base x 1, x_corner–base x 1, x_left–base x 1, x_cable_c1–base x 1, x.sp_clip–x.mast x 1, x.beam_clip–x.bed x 1 | GAP: length to suit: HT_MB4A's base at its hole is unpublished (at most its 4.7mm height), so no one length is right; its length under its head is that base + 3 to 6mm: at least 1·d (aicad's screw_fits), no deeper than its thread, tapped 6mm deep | the clip's mount (length to suit: its base is unpublished) |
| F06 | ISO 4762 M4x10 | 4 | each | tray–base x 4 |  | screw_fits |
| F07 | ISO 4762 M4x16 | 14 | each | y.motor–y.mplate x 4, x.motor–x.mplate x 4, x.riser–x.plate x 2, x.z.motor–x.z.mplate x 4 |  | screw_fits |
| F08 | ISO 4762 M4x20 | 20 | each | y.nut–y.plate x 6, x.nut–x.plate x 6, x.mast–x.plate x 2, x.z.nut–x.z.plate x 6 |  | screw_fits |
| F09 | ISO 4762 M5x12 | 8 | each | brackets_r[0]–base x 2, brackets_r[1]–base x 2, brackets_l[0]–base x 2, brackets_l[1]–base x 2 |  | screw_fits |
| F10 | ISO 4762 M5x16 | 20 | each | y.bed–base x 8, brackets_r[0]–x.mplate x 2, brackets_l[0]–left x 2, brackets_r[1]–x.mplate x 2, brackets_l[1]–left x 2, x.z.bed–x.plate x 4 |  | screw_fits |
| F11 | ISO 4762 M5x20 | 16 | each | y.mplate–y.bed x 4, x.mplate–x.bed x 4, left–x.bed x 4, x.z.mplate–x.z.bed x 4 |  | screw_fits |
| F12 | ISO 4762 M5x40 | 4 | each | x.z.cap_a–x.z.plate x 2, x.z.cap_b–x.z.plate x 2 |  | screw_fits |
| F13 | ISO 4762 M6x40 | 18 | each | y.bk–y.bed x 4, y.bf–y.bed x 2, x.bk–x.bed x 4, x.bf–x.bed x 2, x.z.bk–x.z.bed x 4, x.z.bf–x.z.bed x 2 |  | screw_fits |
| F14 | M3_HEATSET heat-set insert | 4 | each | board–tray x 4 |  | the holes that take it |
| F17 | washers: 0, none in the model | 0 | each |  |  | model |

## Comes with

| id | designation | qty | comes with | note | source |
|---|---|---|---|---|---|
| B05 | SFU1204 | 3 | C02 SFU1204 ball screw 428mm, C04 SFU1204 ball screw 410mm, C06 SFU1204 ball screw 198mm |  | https://anaheimautomation.com/media/anaheim/files/manuals/forms/L011848_-_Catalog.pdf (TBI Motion ball screw catalogue, C76: SFNU/SFU (DIN 69051 form B) nuts, D/A/B/L/W/H/X, Ca, C0a, K; C86: nut and shaft masses) |
| F15 | M6 stud, part of the NEWPORT_M_SA2_FT_70 | 5 | B01 NEWPORT_M_SA2_FT_70 | its threaded stud, part of the mount | comes with B01 |
| F16 | ISO 4762 M3, length as supplied | 6 | B06 COUPLER_SLIT_25_6_35X8 | the clamp screws, supplied with the coupler | comes with B06 |

## Stock by length

| id | designation | qty | unit | stock | used on | note | source |
|---|---|---|---|---|---|---|---|
| C01 | MGN12 rail 500mm | 2 | each | 500mm uncut | y.rails |  | https://damencnc.com/userdata/file/3455-3_HIWIN_MGN_and_MGW_Product_Catalog_2023.pdf (HIWIN MGN/MGW catalog (GW-11-5-EN-2207-K), tables 3.79 and 3.81) |
| C02 | SFU1204 ball screw 428mm | 1 | each | 428mm uncut | y.screw |  | https://anaheimautomation.com/media/anaheim/files/manuals/forms/L011848_-_Catalog.pdf (TBI Motion ball screw catalogue, C76: SFNU/SFU (DIN 69051 form B) nuts, D/A/B/L/W/H/X, Ca, C0a, K; C86: nut and shaft masses) |
| C03 | MGN12 rail 450mm | 2 | each | 450mm uncut | x.rails |  | https://damencnc.com/userdata/file/3455-3_HIWIN_MGN_and_MGW_Product_Catalog_2023.pdf (HIWIN MGN/MGW catalog (GW-11-5-EN-2207-K), tables 3.79 and 3.81) |
| C04 | SFU1204 ball screw 410mm | 1 | each | 410mm uncut | x.screw |  | https://anaheimautomation.com/media/anaheim/files/manuals/forms/L011848_-_Catalog.pdf (TBI Motion ball screw catalogue, C76: SFNU/SFU (DIN 69051 form B) nuts, D/A/B/L/W/H/X, Ca, C0a, K; C86: nut and shaft masses) |
| C05 | MGN12 rail 240mm | 2 | each | 240mm uncut | x.z.rails |  | https://damencnc.com/userdata/file/3455-3_HIWIN_MGN_and_MGW_Product_Catalog_2023.pdf (HIWIN MGN/MGW catalog (GW-11-5-EN-2207-K), tables 3.79 and 3.81) |
| C06 | SFU1204 ball screw 198mm | 1 | each | 198mm uncut | x.z.screw |  | https://anaheimautomation.com/media/anaheim/files/manuals/forms/L011848_-_Catalog.pdf (TBI Motion ball screw catalogue, C76: SFNU/SFU (DIN 69051 form B) nuts, D/A/B/L/W/H/X, Ca, C0a, K; C86: nut and shaft masses) |
| C07 | IGUS_08_30_R48 drag chain 360mm | 1 | each | 360mm uncut | x.chain |  | https://static.chipdip.ru/lib/417/DOC038417326.pdf (igus E2 micro series 08, inner height 15, outer 19.3, pitch 20; inner widths 10 to 50 (outer +8.2); R 025, 028, 038, 048 with bend height H 69, 75, 95, 115 and add-on K 120, 130, 160, 195; clearance H + 15) |
| C08 | LEAD_23HS22 cable 300mm | 3 | each | cut to length | z_lead, x_lead, y_lead | given length, not cut | a stepper motor's stock lead's outside, 4mm: four UL1007 cores side by side |
| C09 | CF10_4X05C cable | 1.331 | m | cut to length | z_cable | metres: each cut plus its A-620 band | https://static.chipdip.ru/lib/505/DOC027505847.pdf (igus chainflex catalogue 2012-06 (mirror), CF9 and CF10 delivery programmes: maximum outer diameter, weight; e-chain bend radius 5 x d) |
| C10 | CF10_4G15C cable | 1.742 | m | cut to length | sp_cable | metres: each cut plus its A-620 band | https://static.chipdip.ru/lib/505/DOC027505847.pdf (igus chainflex catalogue 2012-06 (mirror), CF9 and CF10 delivery programmes: maximum outer diameter, weight; e-chain bend radius 5 x d) |
| C11 | CF9_4X05 cable | 1.572 | m | cut to length | x_cable, y_cable | metres: each cut plus its A-620 band | https://static.chipdip.ru/lib/505/DOC027505847.pdf (igus chainflex catalogue 2012-06 (mirror), CF9 and CF10 delivery programmes: maximum outer diameter, weight; e-chain bend radius 5 x d) |

## Bought, not drawn (buy)

None.
