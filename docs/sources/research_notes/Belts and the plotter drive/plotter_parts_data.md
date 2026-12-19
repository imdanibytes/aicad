# Bought-in parts for a small printed pen plotter: sourced dimensions and ratings

Labels used on every value: **[standard]** = set by a standard or by the profile geometry; **[maker]** = the maker's own datasheet, drawing or catalogue; **[library]** = a curated CAD library (NopSCADlib, MCAD), measured from real parts; **[typical]** = what vendors commonly list, or a value agreed across several resellers; **[derived]** = computed here from sourced numbers (the working is shown).

Source-date caveat: the MOONS (2013) and Trinamic QSH4218 (2008) sheets are older than the 2020 cut-off asked for. They are the only maker sheets I could get with full electrical tables and a 24 V curve. StepperOnline's site served a bot challenge, and gates.com and essentracomponents.com returned 403.

## GT2 pulleys (16T and 20T, 5 and 8 mm bore, 6 and 9 mm belt)

### Takeaway
Geometry fixed by the profile: pitch diameter = N x 2 mm / pi, so **10.19 mm for 16T and 12.73 mm for 20T**. Tooth tip OD = PD - 2 x 0.254 mm, so **9.68 mm and 12.22 mm**. Hobby pulleys are a hub, then a flange, the toothed band and a second flange. The hub carries **two M3 set screws** (M4 on some 9 mm-belt and larger-bore pulleys). Overall length is 14-16 mm for 6 mm belts and 18-21 mm for 9 mm belts. Flange OD is 13-14 mm for 16T and 16-18 mm for 20T.

### Cited Findings

**Misumi GPA 2GT catalogue page (A-shape, flanged, aluminium) [maker]** — [Misumi 2GT High Torque Timing Pulleys, catalogue p.1340](https://mx.misumi-ec.com/en/pdf/fa/2019/2019_MX_1340.pdf)

| Teeth | P.D. | O.D. | Flange dia F | Hub dia E |
|---|---|---|---|---|
| 16 | 10.19 | 9.68 | 14 | 7 |
| 20 | 12.73 | 12.22 | 17 | 9 |

| Belt width | Part family | A (toothed width) | W (over flanges) | L (overall) | Hub length (L - W, derived) |
|---|---|---|---|---|---|
| 6 mm | GPA__GT2060 | 7.0 | 10.3 | 18.0 | 7.7 |
| 9 mm | GPA__GT2090 | 10.0 | 13.3 | 21.0 | 7.7 |

- The flange is t1.0. The drawing dimensions 1.65 mm from each side of A to the outside of each flange, so W = A + 3.3 — [Misumi p.1340](https://mx.misumi-ec.com/en/pdf/fa/2019/2019_MX_1340.pdf)
- The standard tooth profile drawing gives groove depth (0.75) and pitch-line offset (0.254) as reference dimensions [standard/maker] — [Misumi p.1340](https://mx.misumi-ec.com/en/pdf/fa/2019/2019_MX_1340.pdf)
- Set screws: a 5 mm bore takes M3 (accessory M3x3); bores 6-22 take M4 (M4x3). On A-shape pulleys the two set screws sit about 90 deg apart in the hub [maker] — [Misumi p.1340](https://mx.misumi-ec.com/en/pdf/fa/2019/2019_MX_1340.pdf)
- **Caveat:** Misumi lists 16T only with an H (plain round, untapped) bore of 3 or 4 mm, and 20T with an H bore of 4/4.5/5/6 mm. Neither has a "P" (round + tap) option, so Misumi's own 16T/20T come **without set screws** [maker] — [Misumi p.1340](https://mx.misumi-ec.com/en/pdf/fa/2019/2019_MX_1340.pdf)

**NopSCADlib `pulleys.scad` [library]** — [NopSCADlib pulleys.scad](https://raw.githubusercontent.com/nophead/NopSCADlib/master/vitamins/pulleys.scad). Field meanings come from [pulley.scad](https://raw.githubusercontent.com/nophead/NopSCADlib/master/vitamins/pulley.scad). Total height = hub length + 2 x flange thickness + toothed width (that file's `pulley_height`). The order along the axis is hub, flange, teeth, flange, and the grub screws are in the hub.

| Entry | Teeth | Tooth OD | Belt | Toothed width | Hub dia x len | Bore | Flange dia x t | Grub screws (z from hub end) | Total height |
|---|---|---|---|---|---|---|---|---|---|
| GT2x16_pulley | 16 | 9.75 | 6 mm | 7.0 | 13 x 5 | 5 | 13 x 1.0 | 2 x M3 (3.0) | 14.0 |
| GT2x20ob_pulley (OpenBuilds) | 20 | 12.22 | 6 mm | 7.5 | 16 x 5.5 | 5 | 16 x 1.0 | 2 x M3 (3.25) | 15.0 |
| GT2x20um_pulley (Ultimaker) | 20 | 12.22 | 6 mm | 7.5 | 18 x 6.5 | 5 | 18 x 1.0 | 2 x M3 (3.75) | 16.0 |
| GT2x16_pulley_9 | 16 | 9.65 | 9 mm | 9.5 | 14 x 6.5 | 5 | 14 x 1.0 | 2 x M3 (3.5) | 18.0 |
| GT2x20_pulley_9 (Powge) | 20 | 12.22 | 9 mm | 11 | 16 x 7 | 5 | 16 x 1.0 | 2 x M4 (3.25) | 20.0 |

- NopSCADlib's belt pitch-line offset is 0.254 mm. Its 16T OD (9.75) is 0.07 mm larger than Misumi's 9.68, and its 20T OD of 12.22 matches Misumi exactly — [NopSCADlib belts.scad](https://raw.githubusercontent.com/nophead/NopSCADlib/master/vitamins/belts.scad)

**Hobby vendors [typical]**
- Adafruit #1251 (20T, 5 mm bore, 6 mm belt): 16 mm long, 16 mm flange OD, two M3 set screws — [Adafruit 1251](https://www.adafruit.com/product/1251) (search-result text)
- OpenBuilds GT2-2M 20T: 5 mm bore, two M3 x 5 set screws, for 6 mm belt (up to 7 mm). Search-result text gives "OD 15mm, height 14mm". This **disagrees** with NopSCADlib's OpenBuilds entry (16 mm flange, 15 mm tall). The OpenBuilds part-store URL now redirects to openbuilds.com, so I could not check it — [openbuildspartstore.com (search snippet)](https://openbuildspartstore.com/gt2-2m-timing-pulley-20-tooth/)

### Inferences
- Overall length across sources: 20T/6 mm is 14-16 mm hobby (Misumi 18). 16T/6 mm is 14 mm. 20T/9 mm is 20-21 mm. 16T/9 mm is 18 mm. Flange OD: 16T 13-14, 20T 16-18. Hub OD: 16T 13-14 hobby (Misumi 7), 20T 16-18 hobby (Misumi 9). Hobby hubs are as big as the flange so they can carry the set screws; Misumi's slim hub is for its untapped bore.
- A practical default model is NopSCADlib's set (2 x M3 grub at 90 deg in a hub on the motor side), with Misumi's PD/OD as the exact profile values.
- **8 mm bore:** neither source lists 16T or 20T with an 8 mm bore. The Misumi bore ranges stop at 6 mm for 20T, and 8 mm starts at 24-28T. With a 12.22 mm OD and 8 mm bore, the wall under the tooth roots is about 1.4 mm ((12.22 - 2 x 0.75 - 8) / 2), which is probably why 8 mm bores are not offered.

### Gaps
- No Gates or Gates-licensed vendor drawing (Trianglelab etc.) with a full dimension set was reachable, and gates.com returned 403.
- I found no sourced 16T/20T pulleys with an 8 mm bore.

## GT2 idlers (toothed 16T/20T and smooth, 3 and 5 mm bore, 6 and 9 mm belts)

### Takeaway
Hobby 6 mm-belt idlers are **8.5 mm tall with 18 mm flanges (20T) or 13-14 mm flanges (16T)**. 9 mm-belt idlers are 12 mm tall. All of them have internal bearings and a 3, 4 or 5 mm bore.

### Cited Findings

From [NopSCADlib pulleys.scad](https://raw.githubusercontent.com/nophead/NopSCADlib/master/vitamins/pulleys.scad) [library]. Total = width + 2 x 1.0 mm flange, with no hub.

| Entry | Teeth | OD | Belt | Width | Bore | Flange dia | Total height |
|---|---|---|---|---|---|---|---|
| GT2x20_toothed_idler | 20 | 12.22 | 6 | 6.5 | 4 | 18 | 8.5 |
| GT2x20_plain_idler | smooth | 12.0 | 6 | 6.5 | 4 | 18 | 8.5 |
| GT2x16_toothed_idler | 16 | 9.75 | 6 | 6.5 | 3 | 14 | 8.5 |
| GT2x16_plain_idler | smooth | 9.63 | 6 | 6.5 | 3 | 13 | 8.5 |
| GT2x16x7_plain_idler | smooth | 9.63 | 6 | 7.0 | 3 | 13 | 9.0 |
| GT2x16_toothed_idler_9 (Robotdigg) | 16 | 9.75 | 9 | 10 | 3 | 14 | 12.0 |
| GT2x20_toothed_idler_9 | 20 | 12.22 | 9 | 10 | 5 | 18 | 12.0 |

- TinyTronics GT2-20 idler (20T, 3 mm bore): flange OD 18 mm, height 8.5 mm, 6 mm belt, internal ball bearing [typical] — [TinyTronics](https://www.tinytronics.nl/en/mechanics-and-actuators/parts/pulleys/gt2-20-pulley-20-teeth-3mm-axis-with-ball-bearing-1)
- Misumi sells flanged toothed 2GT idlers (centre-bearing type, hard anodised) on p.1424. I could not extract their dimension table cleanly — [Misumi p.1424](https://mx.misumi-ec.com/en/pdf/fa/2019/2019_MX_1424.pdf)

### Inferences
- NopSCADlib gives 20T idlers a 4 mm bore, but common stock has 3 mm (TinyTronics) and 5 mm bores (NopSCADlib's own 9 mm 20T). Model the bore as a parameter (3/4/5) on the same 18 x 8.5 mm body.
- A smooth idler's OD equals the tooth OD of the matching toothed size (about 12 mm for 20T, about 9.6 mm for 16T), so the belt's back runs at about the same radius.

### Gaps
- I found no sourced 16T idler with a 5 mm bore, and no maker drawing of a 9 mm-belt smooth idler.

## GT2 belts: section, cord, closed-loop lengths, mass

### Takeaway
GT2 2 mm pitch: **tooth height 0.75-0.76 mm, total thickness 1.38-1.52 mm** (sources differ, so use 1.38 for hobby and 1.52 for Gates), and pitch-line offset 0.254 mm. Gates belts use **fiberglass cord, a neoprene body and nylon tooth facing**. Hobby belts also come as PU with steel cord. A 6 mm Gates belt weighs **about 11 g/m**. Closed loops are sold in 2 mm steps (teeth = length / 2).

### Cited Findings
- NopSCADlib GT2x6/GT2x9: pitch 2.0, width 6/9, **thickness 1.38**, **tooth height 0.75**, pitch line 0.254 from tooth base [library] — [NopSCADlib belts.scad](https://raw.githubusercontent.com/nophead/NopSCADlib/master/vitamins/belts.scad)
- Gates 2MGT (PowerGrip GT3, same 2 mm GT profile family): belt height 1.52 mm [maker, via distributor listings] — [Rubix 208-2MGT3-6 listing](https://uk.rubix.com/en/powergrip-gt3-belt/p-G1129008904) (search snippet; the same snippet's "tooth height 1.14 mm" looks wrong to me and I have not used it)
- Tooth height 0.76 mm and belt height 1.52 mm for GT2 [typical] — search-result summary from Australian bearing retailers ([miniaturebearings.com.au collection](https://au.miniaturebearings.com.au/collections/belts-timing-2-000mm-pitch-gt-6mm-wide-standard?page=5)). The page itself was not fetched.
- Misumi's tooth groove depth reference is 0.75, with a 0.254 pitch-line offset [maker] — [Misumi p.1340](https://mx.misumi-ec.com/en/pdf/fa/2019/2019_MX_1340.pdf)
- Gates PowerGrip GT2 2MR: "fiberglass tensile cord", neoprene body, nylon tooth facing [maker, via distributor] — [Gekko 2MR listing](http://www.gekko-inc.com/store/354-powergrip-gt2-belts-2mr-and-3mr); [Filastruder Gates GT2](https://www.filastruder.com/products/gates-gt2-belts)
- PU belts with steel cord are also sold for GT2 [typical] — search summary, sources not fetched ([studica](https://www.studica.com/studica-robotics-brand/gt2-timing-belt-2mm-pitch-6mm-width-240mm-closed-2-pack))
- **Gates 2MR closed-loop range:** 2MR-100, -112, -124 … up to 2MR-1164, each in widths -04, -06 and -09. Gekko lists 323 2MR/3MR SKUs [maker part numbers via distributor] — [Gekko](http://www.gekko-inc.com/store/354-powergrip-gt2-belts-2mr-and-3mr). Also 2MR-280-06 (280 mm, 140 teeth) — [MROSupply](https://www.mrosupply.com/products/2231386/as-markdown/)
- **Hobby closed-loop stock** [typical]: 110, 158, 200, 280 mm (TinyTronics) — [TinyTronics timing belts](https://www.tinytronics.nl/en/mechanics-and-actuators/parts/timing-belts). Another vendor lists 110, 160, 200, 280, 300, 400, 610, 760, 852 and 1220 mm — [vxb](https://vxb.com/products/gt2-closed-loop-timing-belt-2gt-6mm-synchronous-dr) (search summary). A 1220 mm 6 mm loop is fiberglass-cored neoprene — [Probots](https://probots.co.in/1220mm-gt2-rubber-timing-belt-closed-loop-6mm-width-for-3d-printer-cnc.html)
- Open (cut-to-length) Gates GT2 is sold by the 100 mm in 6 and 9 mm widths — [Filastruder](https://www.filastruder.com/products/gates-gt2-belts)
- **Mass per metre [derived from maker shipping weights]:** Gates 240-2MGT-06 weighs 0.0058 lb = 2.63 g, giving **11.0 g/m** — [ISC 240-2MGT-06](https://www.isccompanies.com/shop/belts/timing-belts/gt-pitch/gates-240-2mgt-06-powergrip-gt3-9400-1120). 456-2MGT-06 weighs 0.011 lb = 4.99 g, giving **10.9 g/m** — [ISC 456-2MGT-06](https://www.isccompanies.com/?p=17446). 1164-2MGT-06 weighs 0.0282 lb = 12.8 g, giving **11.0 g/m** — [ISC 1164-2MGT-06](https://www.isccompanies.com/?p=17459). (2MR-280-06 is listed at 0.010 lb, about 16 g/m, but that is a rounded figure — [MROSupply](https://www.mrosupply.com/products/2231386/as-markdown/).)

### Inferences
- About 11 g/m for 6 mm suggests about 16-17 g/m for 9 mm, scaling by width (not sourced).
- A closed loop's pitch length is always even (teeth x 2 mm). A library can check `length % 2 == 0` and report teeth = L/2.
- 2MGT (GT3) and 2MR (GT2) share the 2 mm GT pitch and run on the same pulleys. Gates sells both, and GT3 is the current Gates line.

### Gaps
- There is no Gates first-party belt-section table (gates.com 403). The 1.38 vs 1.52 mm total thickness discrepancy is unresolved; hobby clones measure thinner.
- I found no sourced minimum pulley size for steel-cord belts, and no sourced 9 mm mass.

## Hobby servos: TowerPro SG90 and MG90S

### Takeaway
SG90 [maker]: 22.7 x 12.2 mm body, 32.3 mm across the tabs, 27 mm to the top of the case, 30.3 mm to the top of the shaft, tab underside 17 mm above the base, 9 g, 1.8 kgf·cm at 4.8 V, 0.1 s/60 deg. MG90S [maker]: 22.8 x 12.4 mm body, 32.1 mm tabs, 28.4 mm case, 32.5 mm shaft top, 18.5 mm tab, 13.4 g, 1.8 kgf·cm at 4.8 V and 2.2 kgf·cm at 6.6 V. Output spline: **21T, 4.8 mm**. The shaft axis is about 5.9 mm from one body end. Tab holes are about 2 mm, about 27 mm apart, with a slot out to the tab edge.

### Cited Findings
TowerPro product-page "configure table" dimensions [maker]. The meanings come from TowerPro's key drawing: A = base to top of output shaft, B = body length, C = base to top of case, D = body width, E = overall length across the mounting tabs, F = base to the underside of the tabs. — [TowerPro SG90](https://www.towerpro.com.tw/product/sg90-7/), [TowerPro MG90S](https://www.towerpro.com.tw/product/mg90s-3/), [TowerPro dimension key image](http://torqpro.com/wp-content/uploads/2014/07/%E5%B0%8F%E9%A6%AC%E9%81%94%E5%B0%BA%E5%AF%B8%E6%A8%99%E7%A4%BA%E5%9C%96B.jpg)

| | A shaft top | B body L | C case top | D body W | E tab span | F tab underside | Mass | Stall torque | Speed |
|---|---|---|---|---|---|---|---|---|---|
| SG90 | 30.3 | 22.7 | 27 | 12.2 | 32.3 | 17 | 9 g | 1.8 kgf·cm @4.8 V | 0.1 s/60 deg @4.8 V |
| MG90S | 32.5 | 22.8 | 28.4 | 12.4 | 32.1 | 18.5 | 13.4 g | 1.8 kgf·cm @4.8 V; 2.2 kgf·cm @6.6 V | 0.10 s/60 deg @4.8 V; 0.08 @6.0 V |

- The SG90 headline text says "23x12.2x29mm", POM gears, a 4.8 V operating voltage, and 0-55 deg C. TowerPro's admin reply on the same page says its "normal servos are operating 0-150 degrees unless specify 180 or 360" [maker] — [TowerPro SG90](https://www.towerpro.com.tw/product/sg90-7/)
- MG90S: aluminium 6061-T6 gear set and shaft, 25 cm lead, JR plug [maker] — [TowerPro MG90S](https://www.towerpro.com.tw/product/mg90s-3/)
- Older SG90 datasheet (2014 PDF): "22.2 x 11.8 x 31 mm approx", tab span 32.2, about 16 from the base to the tab, 1.8 kgf·cm, 0.1 s/60 deg, "approximately 180 degrees (90 in each direction)", ships with 3 horns [maker, older] — [SG90 datasheet PDF](https://tams.informatik.uni-hamburg.de/lehre/2023ss/vorlesung/es/doc/sg90.pdf)
- MCAD `towerprosg90` model [library]: body 22.5 x 11.8 x 22.7 high. The output axis is **5.9 mm from one body end**. The gear-top boss is 11.8 dia x 4 tall (top at 26.7), with a side lobe hull out to 8.8 mm. The spline is d4.6 x 3.2 tall (top at **29.9**). Tabs are **2.5 thick, underside at 15.9**, and span 22.5 + 2 x 4.7 = **31.9**. Tab holes are **d2.0, 2.3 mm outside the body ends**, so the **hole spacing is 27.1 mm**, with a 1.3 mm slot to the tab end — [MCAD servos.scad](https://raw.githubusercontent.com/openscad/MCAD/master/servos.scad)
- Spline: Pololu describes its wheel as fitting "micro servo splines with 21 teeth and a 4.8 mm diameter, such as … the classic TowerPro SG90" [maker of the mating part] — [Pololu wheel via The Pi Hut](https://thepihut.com/collections/new-products-maker/products/pololu-wheel-for-micro-servo-splines-21t-4-8mm-40x7mm-white-2-pack)
- SG90 and MG90S both use the 21T, 4.8 mm spline [typical] — search summaries from makerworld and robotshop community pages ([robotshop forum](https://community.robotshop.com/forum/t/circular-servo-arm-for-micro-servos/95203)), not fetched. Splines can differ between production batches [typical] — [newscrewdriver](https://newscrewdriver.com/2020/12/27/notes-on-micro-servo-output-shaft/)
- Horns: TowerPro's SG90 accessory photo shows a **single arm, a double arm and a cross (short-armed plus)**, with no round disc, plus self-tapping screws [maker, photo only] — [TowerPro arm set image](https://towerpro.com.tw/wp-content/uploads/2014/08/Servo-arm-set-7.jpg)
- Handsontec's "SG90" sheet lists A 32 / B 23 / C 28.5 / D 12 / E 32 / F 19.5, 2.5 kg·cm and 14.7 g. These are MG90-class numbers, so I treat the sheet as **unreliable** — [Handsontec SG90 PDF](https://handsontec.com/dataspecs/motor_fan/SG90-Servo.pdf)
- Conversion [derived]: 1.8 kgf·cm = 0.177 N·m; 2.2 kgf·cm = 0.216 N·m.

### Inferences
- Tab underside height: 15.9 (MCAD), 16 (2014 datasheet), 17 (TowerPro SG90 table). Give the range 15.9-17 and a 2.5 mm tab. Clones vary, so mounting holes should be slotted or clearanced.
- Because the shaft is on the body centreline 5.9 mm from one end, the shaft sits 22.7 - 5.9 ≈ 16.8 mm from the other end (SG90, using the TowerPro body length).
- For a pen-lift, about 0.18 N·m at 4.8 V is far more than a pen needs. Speed (0.1 s/60 deg) sets the lift time.

### Gaps
- **Horn dimensions** (arm lengths, hole pitch, hole diameter): I found no maker drawing. The TowerPro image has no dimensions, and the search-result pages gave no numbers. This is a real gap; measure parts or use a CAD-library horn.
- MG90S tab hole spacing, and SG90 torque at 6 V: TowerPro gives SG90 data only at 4.8 V.

## NEMA 17 torque by body length

### Takeaway
Holding torque scales with stack length: **~34 mm: 0.26-0.34 N·m; ~40 mm: 0.35-0.50 N·m; ~48 mm: 0.49-0.67 N·m**. Rotor inertia is about **35-38, 54-57 and 68-82 g·cm²**, and mass about **0.21-0.22, 0.28 and 0.35-0.39 kg**. At 24 V with a ~2 A bipolar chopper drive, pull-out torque as a fraction of holding torque is **~0.70 at 300 rpm, ~0.50-0.60 at 600 rpm and ~0.27-0.34 at 1200 rpm**. Longer motors fall off faster because of their higher inductance.

### Cited Findings

**MOONS MS17HD series (2013 catalogue) [maker]** — [MOONS MS17 series PDF (LulzBot mirror)](https://devel.lulzbot.com/retail_parts/Moons_Motor_KT-MT0003/MS17-series.pdf)

| Length | Model | Rated A | Holding N·m | R ohm | L mH | Detent mN·m | Inertia g·cm² | Mass kg |
|---|---|---|---|---|---|---|---|---|
| 34.3 | MS17HD4P4100 | 1.0 | 0.33 | 4.2 | 7.5 | 12 | 38 | 0.21 |
| 34.3 | MS17HD4P4150 | 1.5 | 0.32 | 1.7 | 2.9 | 12 | 38 | 0.21 |
| 39.8 | MS17HD2P4150 | 1.5 | 0.50 | 1.98 | 4.3 | 15 | 57 | 0.28 |
| 39.8 | MS17HD2P4200 | 2.0 | 0.48 | 1.04 | 2.2 | 15 | 57 | 0.28 |
| 48.3 | MS17HD6P4150 | 1.5 | 0.62 | 2.2 | 4.9 | 25 | 82 | 0.36 |
| 48.3 | MS17HD6P4200 | 2.0 | 0.63 | 1.3 | 2.9 | 25 | 82 | 0.36 |
| 62.8 | MS17HDBP4200 | 2.0 | 0.83 | 1.49 | 3.8 | 30 | 123 | 0.6 |

**Trinamic QSH4218 (2008 sheet; all 1.0 A windings) [maker]** — [QSH4218 datasheet (mercateo mirror)](https://static.mercateo.com/90/6996b3ad28464d939bc17e037ed63c99/pdf/QSH4218_eng_tds.pdf)

| Model | Length | Holding N·m | R ohm | L mH | Detent N·cm | Inertia g·cm² | Mass kg |
|---|---|---|---|---|---|---|---|
| QSH4218-35-10-027 | 33.5 | 0.27 | 5.3 | 6.6 | 1.6 | 35 | 0.22 |
| QSH4218-41-10-035 | 38 | 0.35 | 4.5 | 7.5 | 1.6 | 54 | 0.28 |
| QSH4218-51-10-049 | 47 | 0.49 | 5.0 | 8.0 | 2.5 | 68 | 0.35 |

**StepperOnline [maker]:**
- 17HS19-2004S1 (48 mm max): 2.00 A, **1.60 ohm ±10%**, **3.00 mH ±20%**, **0.59 N·m**, **82 g·cm²**, 1.8 deg. The drawing's weight field is blank ("--"). Its note says "TMBF 6000h OR MORE @ 24V/300RPM". Drawing rev 0 is dated 8.1.2025 — [17HS19-2004S1 full datasheet (Maritex mirror)](https://static.maritex.eu/file/display/5sXxpHH1SP-JwnhJEZ0lhfX-xdYKZRi3/17HS19-2004S1_Full_Datasheet.pdf). A search summary gives 0.39 kg (not seen in the PDF).
- 17HS13-0404S1 (34 mm): 26 N·cm, 0.4 A, about 4.8 oz (136 g) [typical; listing text, not a maker PDF] — [eBay StepperOnline listing](https://www.ebay.com/p/2164327581)
- StepperOnline's own product pages and PDFs returned a bot challenge, so I could not fetch them.

**Other 40/48 mm [typical]:**
- 17HS4401 (40 mm, generic): 1.7 A, 1.5 ohm, 2.8 mH, 40 N·cm, 54 g·cm², 280 g — [datasheetcafe 17HS4401](https://www.datasheetcafe.com/17hs4401-datasheet-stepper-motor/) (search summary)
- LDO-42STH40-1684AC: 4.4 kgf·cm (0.43 N·m), 1.68 A — [Electrokit](https://electrokit.com/nema-17-stepper-motor-40mm-1.8degree/step-61oz-in) (search summary). LDO-42STH48-2004AC: 2 A, 5.9 kgf·cm (0.58 N·m) — [thinkrobotics](https://thinkrobotics.com/blogs/tutorials/ldo-motors-nema-17-datasheet-complete-technical-guide-2025) (search summary)

**Pull-out curves at 24 V [maker curve, read by eye ±0.01 N·m; derived fractions].** The MOONS "Dynamic Torque Curves" use a bipolar drive at the stated rms current, with full steps (1,000 steps/s = 300 rpm) — [MOONS MS17 PDF p.9](https://devel.lulzbot.com/retail_parts/Moons_Motor_KT-MT0003/MS17-series.pdf)

| Motor (holding) | Drive | ~0 rpm | 300 rpm | 600 rpm | 900 rpm | 1200 rpm | 1800 rpm |
|---|---|---|---|---|---|---|---|
| MS17HD4P4150, 34 mm (0.32) | 24 V, 1.5 A | 0.235 (0.73) | 0.225 (0.70) | 0.19 (0.59) | 0.145 (0.45) | 0.11 (0.34) | 0.077 (0.24) |
| MS17HD2P4200, 40 mm (0.48) | 24 V, 2 A | 0.34 (0.71) | 0.33 (0.69) | 0.27 (0.56) | 0.20 (0.42) | 0.15 (0.31) | 0.105 (0.22) |
| MS17HD6P4200, 48 mm (0.63) | 24 V, 2 A | 0.475 (0.75) | 0.43 (0.68) | 0.31 (0.49) | 0.22 (0.35) | 0.17 (0.27) | 0.115 (0.18) |

- On the same plots, 36-48 V supply holds torque much longer. For example, MS17HD6P4200 at 48 V/1.7 A still gives about 0.38 N·m at 900 rpm — [MOONS p.9](https://devel.lulzbot.com/retail_parts/Moons_Motor_KT-MT0003/MS17-series.pdf)

### Inferences
- Even at low speed, dynamic (pull-out) torque is only about 0.7-0.75 of the rated holding torque (rms vs peak current, plus the curve-measurement method). A sizing check should never use 100% of holding torque.
- For a pen plotter on GT2 20T (40 mm per rev), 300 rpm is 200 mm/s and 600 rpm is 400 mm/s. A 40 mm motor at 24 V still has about 0.27 N·m at 600 rpm, which is a large margin for a light gantry.
- The motors the tool already models can carry a "pull-out fraction" curve keyed by length class, e.g. {0: 0.72, 300: 0.69, 600: 0.55, 900: 0.41, 1200: 0.31, 1800: 0.21}, scaled by holding torque, for 24 V and about 2 A. This is labelled typical, from MOONS.

### Gaps
- I got no StepperOnline or LDO torque curves (bot challenge or 403), and no QSH4218 curve (old sheet without one). The fractions rest on one maker (MOONS, 2013), so cross-checking against a 2020+ curve would be worthwhile.
- 17HS19-2004S1 mass is not on the 2025 drawing; 0.39 kg comes from a search summary only.

## Rubber bumper feet

### Takeaway
3M Bumpon self-adhesive feet run from 6.4 x 1.9 mm up to 22.4 x 10.2 mm (hemispheres) and 20.6 x 7.6 mm (square). Typical plotter choices are SJ5003 (11.2 x 5.1 hemisphere), SJ5012 (12.7 x 3.6 cylinder) and SJ5023 (20.6 x 7.6 square). Keystone's screw-on recessed feet are 12.7-27 mm base with #4-#10 screws, and the table gives the counterbore and through-hole sizes.

### Cited Findings
**3M Bumpon (self-adhesive) [maker data via DigiKey's 3M supplier centre]** — [DigiKey 3M Bumpon](https://www.digikey.com/en/supplier-centers/3m/bumpon-protective-products-and-rollstock)

| Part | Family | Dia/width mm | Height mm |
|---|---|---|---|
| SJ5382 | clear | 6.4 | 1.9 |
| SJ5302 | clear | 7.9 | 2.2 |
| SJ5306 | clear | 9.5 | 3.8 |
| SJ5303 | clear | 11.2 | 5.1 |
| SJ5312 | clear | 12.7 | 3.6 |
| SJ5003 | hemisphere | 11.2 | 5.1 |
| SJ5027 | hemisphere | 16.0 | 7.9 |
| SJ5017 | hemisphere | 19.1 | 9.7 |
| SJ5009 | hemisphere | 22.4 | 10.2 |
| SJ5076 | cylindrical | 8.0 | 2.8 |
| SJ5012 | cylindrical | 12.7 | 3.6 |
| SJ5744 | cylindrical | 19.1 | 4.1 |
| SJ5532 | cylindrical | 47.8 | 16.8 |
| SJ5007 | square | 10.4 | 2.5 |
| SJ5008 | square | 12.7 | 3.0 |
| SJ5018 | square | 12.7 | 5.8 |
| SJ5023 | square | 20.6 | 7.6 |
| SJ5514 | square | 20.6 | 13.2 |
| SJ5705 | square | 32.4 | 6.4 |

**Keystone recessed (screw-on) bumpers [maker]**. A = base dia, B = height, C = counterbore dia, D = counterbore depth, E = through-hole dia (mm) — [Keystone catalogue p.138](https://www.keyelco.com/userAssets/file/K75p138.pdf). Material: Buna-S rubber (Figs 1-2), EPDM, or thermoplastic (Fig 3, moulded-in washer).

| Cat. | Fig | A | B | C | D | E | Screw |
|---|---|---|---|---|---|---|---|
| 720 | 1 | 12.7 | 6.4 | 6.4 | 4.7 | 3.2 | #4 |
| 721 | 1 | 15.9 | 7.9 | 6.4 | 4.7 | 3.2 | #4 |
| 722 | 1 | 18.2 | 11.1 | 6.4 | 5.5 | 3.2 | #4 |
| 723 | 2 | 23.8 | 9.5 | 9.5 | 5.5 | 4.7 | #8 |
| 724 | 3 | 17.4 | 6.4 | 8.7 | 3.2 | 3.9 | #6 |
| 725 | 3 | 22.2 | 7.9 | 10.3 | 4.7 | 4.7 | #8 |
| 726 | 3 | 27.0 | 11.1 | 11.9 | 5.9 | 5.1 | #10 |
| 727 | 3 | 14.3 | 9.5 | 5.5 | 4.7 | 2.9 | #4 |
| 728 | 3 | 19.1 | 11.1 | 6.7 | 6.4 | 3.8 | #6 |
| 729 | 3 | 23.8 | 15.9 | 9.1 | 8.3 | 4.4 | #8 |

- Keystone also makes adhesive polyurethane bumpers 780-785, 6.4-12.7 mm dia x 1.5-5.1 mm [maker] — [Keystone p.138](https://www.keyelco.com/userAssets/file/K75p138.pdf)
- Generic screw-on feet with steel washers are sold in sizes such as 20 x 16 x 10.5 mm with 4 mm holes, ranging from 19 x 15 x 11 mm to 50 x 32 x 30 mm for M3-M6 [typical, search summary] — [Essentra screw-on bumper feet](https://essentracomponents.com/en-my/p/screw-on-bumper-feet) (page returned 403 and was not verified)

### Inferences
- Metric equivalents: #4 is about M3 (Keystone's 3.2 mm through-hole fits M3). #6 (3.8-3.9 mm hole) suits M3.5 or a loose M3. #8 (4.4-4.7 mm) suits M4.

### Gaps
- I found no maker table for metric (M3/M4) screw-on feet with washers. The Essentra page was blocked.

## Controller boards: outline and mounting holes

### Takeaway
Arduino Uno: 68.58 x 53.34 mm with **4 x Ø3.2 mm holes** (CNC Shield V3 is the same 68 x 53 footprint). SKR Mini E3 V3.0: **103.75 x 70.25 mm**, 5 holes. MKS DLC32 V2.0: **90 x 70 mm**, holes on an **82 x 62 mm** rectangle. EiBotBoard: about **56.9 mm (2.24") square**, **4 x Ø3.3 mm holes on a 48.26 mm (1.9") square**.

### Cited Findings

**Arduino Uno R3 [maker]**: 4 x Ø3.20 mm (126 mil). The drawing gives the upper-left hole 15.24 mm from the left edge and 2.54 mm from the top edge. The right-hand holes are 66.04 mm from the left edge, at 17.78 and 45.72 mm from the top. 50.80 mm is the vertical from the top edge to the lower-left hole. Datasheet "Modified 08/10/2026" — [Arduino A000066 datasheet §5.4](https://docs.arduino.cc/resources/datasheets/A000066-datasheet.pdf)
- NopSCADlib ArduinoUno3 [library]: 68.58 x 53.34 x 1.6 mm board, hole d3.3. Holes from the USB/power-jack end (x) and the lower edge (y): **(13.97, 2.54), (15.24, 50.8), (66.04, 35.56), (66.04, 7.62)**. This agrees with the Arduino drawing (53.34 - 2.54 = 50.8; 53.34 - 17.78 = 35.56; 53.34 - 45.72 = 7.62) — [NopSCADlib pcbs.scad](https://raw.githubusercontent.com/nophead/NopSCADlib/master/vitamins/pcbs.scad)

**CNC Shield V3 [typical]:** "Size: 68 x 53 x 18mm" — [AZ-Delivery CNC Shield V3](https://www.az-delivery.de/en/products/az-delivery-cnc-shield-v3)

**BTT SKR Mini E3 V3.0 [maker]**: board 103.75 x 70.25 mm. Hole centres measured from the board's lower-left corner (power-terminal side, left), derived from the drawing's edge dimensions: **(23.39, 67.03), (85.55, 67.23), (5.53, 32.05), (37.34, 29.41), (101.22, 2.56)**. The drawing gives 23.39 / 3.22 from the top-left, 18.20 / 3.02 from the top-right, 5.53 and 32.05, 37.34 and 29.41, and 2.53 / 2.56 from the bottom-right. Drawing dated 2022-03-01 — [BTT SKR Mini E3 V3.0 SIZE PDF](https://raw.githubusercontent.com/bigtreetech/BIGTREETECH-SKR-mini-E3/master/hardware/BTT%20SKR%20MINI%20E3%20V3.0/Hardware/BTT%20E3%20SKR%20MINI%20V3.0_SIZE_20220301.pdf)
- NopSCADlib BTT_SKR_MINI_E3_V2_0 [library]: 100.75 x 70.25 x 1.6, corner radius 1, **hole d3**. Holes resolve to (20.3, 67.36), (82.45, 67.36), (2.535, 32.38), (34.335, 29.73), (98.215, 2.89) — [NopSCADlib pcbs.scad](https://raw.githubusercontent.com/nophead/NopSCADlib/master/vitamins/pcbs.scad)

**MKS DLC32 V2.0 [maker]**: 90.000 x 70.000 mm. Holes at the four corners, 82.000 mm apart horizontally and 62.000 mm vertically, so about 4 mm in from each edge (KiCad drawing dated 2021-10-11) — [MKS DLC32 V2.0_001 SIZE PDF](https://raw.githubusercontent.com/makerbase-mks/MKS-DLC32/main/MKS-DLC32-main/hardware/MKS%20DLC32%20V2.0_001/MKS%20DLC32%20V2.0_001%20SIZE.pdf). The board is listed as 90 x 70 x 20 mm [typical] — [makerselectronics](https://makerselectronics.com/?p=446077)

**EiBotBoard (EBB, used in AxiDraw) [maker]**: "small (2.2" x 2.2")" — [SchmalzHaus EBB](https://www.schmalzhaus.com/EBB/index.html); [SparkFun EiBotBoard](https://www.sparkfun.com/eibotboard.html)
- EBB v2.3 Eagle board [maker design file]: outline from (-0.508, -0.508) to (56.388, 56.388), giving **56.896 mm square**. Four STAND-OFF holes have **drill 3.302 mm** at (3.81, 3.81), (52.07, 3.81), (3.81, 52.07) and (52.07, 52.07), so the **pitch is 48.26 mm (1.9")**, about 4.32 mm in from each edge — [sparkfun/EiBotBoard EiBotBoard-v23.brd](https://raw.githubusercontent.com/sparkfun/EiBotBoard/master/Hardware/EiBotBoard-v23.brd)
- The current version is v2.7 (board PDF created Jan 2021). SchmalzHaus documents up to v2.7 and does not mention a v3 — [EBB v2.7 board PDF](https://www.schmalzhaus.com/EBB/EBB/EBB_v27/EiBotBoard-v27_brd.pdf)
- SparkFun notes: around the lower-right mounting hole there is a 3.3 V pour on top and ground on the bottom, so use plastic washers with metal hardware — [SparkFun EiBotBoard](https://www.sparkfun.com/eibotboard.html) (search summary)

### Inferences
- The SKR Mini E3 V3 holes are the V2.0 holes shifted about +3.0-3.1 mm in x (23.39 vs 20.3, 5.53 vs 2.535, 101.22 vs 98.215) for a board 3 mm wider (103.75 vs 100.75). The pattern relative to the Ender-3 mounting looks unchanged, but this is an inference.
- On the EBB v2.7 PDF, the measured hole-pitch-to-board ratio (about 0.852) matches v2.3's 48.26/56.9 = 0.848, so v2.7 probably keeps the 1.9" pattern. I checked this visually, not from v2.7's own CAD file.
- None of these drawings dimension the MKS and BTT mounting-hole diameters. Model them as Ø3.2 for M3 (NopSCADlib uses 3.0 for the SKR).

### Gaps
- Hole diameters for the SKR Mini E3 V3 and the MKS DLC32 are not stated in the maker drawings.
- I found no official mechanical drawing for the CNC Shield V3 (Protoneer). I could not confirm whether its holes follow the Uno pattern.
- I could not read EBB v2.7 CAD coordinates directly; the v2.7 zip was not downloaded.
