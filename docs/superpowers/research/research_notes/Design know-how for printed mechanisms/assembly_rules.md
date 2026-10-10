# Design-for-assembly rules for 3D-printed (FDM) mechanisms: nut traps, tool access, motors, guides, boards, shafts, print orientation

Research date: 2026-10-10. Scope: rules experienced designers apply without thinking, for the aicad helper/check/skill backlog. Stuck points came from the three earlier probe reports in this folder (`g2-probe-after_report.md` G2 slide, `l1-probe-after_report.md` L1 handheld case, `m6a-probe-after_report.md` M6a enclosure).

How to read the evidence labels:
- **[fetched]** I read the page or source file itself.
- **[source code]** I read the library source file directly (BOSL2, NopSCADlib), so the numbers are exact.
- **[search-summary-only]** The claim comes from a web-search result summary only. I could not open the page (HTTP 403 or no useful body), or the page body was not checked. Treat as lower confidence and verify before hard-coding.
- Numbers in "Inferences" are my own derivations from cited numbers; they are not claimed by any source.

Source reliability: much of the "numbers" material for FDM is forum and maker-blog practice, not standards. Standards-based items (ISO 4032 nut widths, DIN 912 key sizes, ISO 273 clearance holes) are called out separately. I found no Voron, RatRig, CNC Kitchen or Thomas Sanladerer page with usable numbers for these topics (searches returned nothing usable); those appear under Gaps.

Probe stuck points addressed (numbers refer to the report's list):
- G2 #11 (M4 nut pockets and the hex orientation "found by trial"), G2 #7 (driver access to buried screw heads), G2 #1 (motor flange, shaft, flat unknowns), G2 #6 (card wants a round pilot, lint wants a teardrop), G2 #14 (608 inner-ring diameter from memory), G2 #12 (no guide/slider kit).
- L1 #1 (standoffs above a part as wide as the case), L1 #2 (door/cover recipes).
- M6a #4 (D hole raises overhang lint), #5 (groove in the bed face is a short bridge), #6/#7 (boss vs board corner, lid headroom vs components).

---

## 1. Nut traps and captive nuts

### Takeaway
A hex pocket is the nut's across-flats (AF) plus roughly 0.3-0.4mm total, about 0.1-0.2mm per side; M3 is 5.8mm and M4 is 7.3mm in two independent sources. The pocket is loaded either from the top (vertical axis, then a sacrificial one-layer bridge or a slicer pause covers it) or from the side (slot), and the library helpers (BOSL2 `nut_trap_inline`/`nut_trap_side`, NopSCADlib `nut_trap`) encode exactly these two cases plus a poke-out hole and a "supported" bridge layer.

### Cited Findings

**Nut sizes (standard).**
- ISO 4032 normal hex nut across-flats / max thickness (mm), from BOSL2's table: M2 4.0 / 1.6; M2.5 5.0 / 2.0; M3 5.5 / 2.4; M4 7.0 / 3.2; M5 8.0 / 4.7; M6 10.0 / 5.2; M8 13.0 / 6.8. ISO 4035 thin nut thickness: M3 1.8, M4 2.2, M5 2.7, M6 3.2, M8 4.0. Square (DIN) nuts exist separately, and DIN "normal" nuts are thinner than ISO ones; widths match ISO except M10, M12, M14, M22 — [source code] [BOSL2 screws.scad](https://raw.githubusercontent.com/BelfrySCAD/BOSL2/master/screws.scad) (`_nut_info_metric`, lines ~2095-2135, and the header text ~line 120-131).
- NopSCADlib's nut table stores across-corners (not AF) and thickness: M2 4.9/1.6, M2.5 5.8/2.2, M3 6.4/2.4, M4 8.1/3.2, M5 9.2/4.0, M6 11.5/5.0, M8 15/6.5 — [source code] [NopSCADlib nuts.scad](https://raw.githubusercontent.com/nophead/NopSCADlib/master/vitamins/nuts.scad). (Its M2 across-corners 4.9 implies AF 4.24 and M5 AF 7.97, i.e. slightly rounded manufacturer values; it differs from ISO AF for M2.)
- NopSCADlib ships a default nut-trap depth per size: M2 1.75, M2.5 2.5, M3 3, M4 4, M5 4, M6 5, M8 6.5 — [source code] [NopSCADlib nuts.scad](https://raw.githubusercontent.com/nophead/NopSCADlib/master/vitamins/nuts.scad).

**Pocket clearance.**
- Pocket AF = nut AF + 0.1-0.3mm in total; one forum author recommends 0.15-0.2mm "on each side of the flats" (5mm AF becomes 5.3-5.4mm); another says use the largest measured nut for a loose fit and an average or low value for a friction fit, because generic nuts vary — [fetched] [EEVblog thread](https://www.eevblog.com/forum/3d-printing/i-am-nuts-a-nutty-question/msg4366915) (practitioner opinion, not a standard).
- Recess flat-to-flat M3 5.8mm, M4 7.3mm; side-loading slot width M3 5.9 (thickness 2.6), M4 7.4 (thickness 3.3) — [search-summary-only, origin page not identified; results list the same EEVblog thread, a Stanford SSI wiki diff and a GitHub repo hgroover/papergeek-designs] [search](https://www.eevblog.com/forum/3d-printing/i-am-nuts-a-nutty-question/msg4366885).
- A printed M3 captive-nut hole of 5.8mm AF gives a friction fit for nylon nuts — [search-summary-only] [papergeek-designs](https://github.com/hgroover/papergeek-designs).
- "Easy insertion while maintaining grip" = add 0.2-0.3mm to nut dimensions; tight fits reduce radii 0.1-0.2mm, loose fits increase 0.2-0.3mm — [fetched] [b3dkit bolt_fittings](https://b3dkit.readthedocs.io/en/latest/bolt_fittings/) (a CadQuery/fb-library; default values sized for M3).
- BOSL2 adds `2*$slop` to the nut width in both nut traps, and `4*$slop` to a screw hole "to account for printer overextrusion"; default `$slop` is 0 — [source code] [BOSL2 screws.scad](https://raw.githubusercontent.com/BelfrySCAD/BOSL2/master/screws.scad) (lines ~1700-1710, 1750-1780, 1833-1850).
- NopSCADlib adds nothing to the nut radius for a vertical trap and `layer_height/4` to the corner radius for a horizontal one; screw clearance radius is 2.4/2 (M2), 2.8/2 (M2.5), 3.3/2 (M3), 2.2 (M4), 5.3/2 (M5), 6.4/2 (M6), 8.4/2 (M8) — [source code] [nut.scad](https://raw.githubusercontent.com/nophead/NopSCADlib/master/vitamins/nut.scad) lines 369-390 and [screws.scad](https://raw.githubusercontent.com/nophead/NopSCADlib/master/vitamins/screws.scad).

**Trap geometry and the two loading directions.**
- `nut_trap_inline(l, spec, shape="hex"|"square", nutwidth, $slop)` is a prism along the screw axis; the nut drops in along the screw direction — [source code] BOSL2.
- `nut_trap_side(trap_width, spec, shape, thickness="thin|normal|thick|DIN", nutwidth, poke_len, poke_diam, $slop)` is a slot: the nut slides in perpendicular to the screw axis. `trap_width` is measured from the screw centre and must be larger than half the nut width; `poke_len`/`poke_diam` create a removal hole (diameter defaults to the nut thickness); the slot is a cuboid of width nutwidth and height nutthickness plus a hex at the screw centre — [source code] BOSL2.
- NopSCADlib `nut_trap(screw, nut, depth, horizontal, supported, h)`: `horizontal=true` uses a teardrop screw hole and a hex cylinder; `supported=true` (vertical case) subtracts a one-layer disc from the hole at the top of the trap, leaving one layer of material across the pocket to bridge (the screw hole is absent in that layer) — [source code] [nut.scad](https://raw.githubusercontent.com/nophead/NopSCADlib/master/vitamins/nut.scad).
- BOSL2 `screw_hole(... teardrop=true|number|"max")` adds a teardrop profile for printability of horizontal holes; numeric values are the proportional extra distance of the flat top from the screw centre, "max" is a pointed teardrop — [fetched] [BOSL2 Screws wiki](https://github.com/BelfrySCAD/BOSL2/wiki/screws.scad).
- Teardrop ratio 1.05-1.15 recommended (default 1.1 = 10 percent overhang) — [fetched] [b3dkit](https://b3dkit.readthedocs.io/en/latest/bolt_fittings/).
- Square-nut slots can bridge without support if designed correctly, and are friendlier to repeated tightening because hex recesses can jam; a ~0.21mm gap (just above a 0.2mm layer) between the nut slot and screw hole gives a one-layer bridge to push through — [fetched] [Prusa forum](https://forum.prusa3d.com/forum/english-forum-general-discussion-announcements-and-releases/using-screws-and-nuts-with-pla-and-petg) and [EEVblog](https://www.eevblog.com/forum/3d-printing/i-am-nuts-a-nutty-question/msg4366915).

**Bridging the pocket (sacrificial layer, "hole bridging").**
- Make one plain layer just before the hole and break it afterwards ("easy, doesn't demand any time during designing"); or add support extrusions of one layer and two layers tangent to the hole perimeter — [fetched] [Prusa forum, bridge with circular hole](https://forum.prusa3d.com/forum/prusa-core-one-how-do-i-print-this-printing-help/bridge-with-circular-hole).
- "Inverted counterbore" recipe: 1st layer = a slot of one layer thickness (0.2mm), 2nd = a square of two layers (0.4mm; only 0.2 of new material because it overlaps), then the circular hole sits on those two bridged surfaces — [fetched] [Pantheon design docs](https://pantheondesign.atlassian.net/wiki/spaces/docs/pages/676069672/Support+Free+Inverted+Counterbores).
- Design a one-layer "patch" over the cavity top so filament bridges from side to side, then poke through; avoid printing directly onto the metal nut because metal is a heat sink, so make the cavity taller than the nut and bridge above it — [search-summary-only] [OpenFlexure forum](https://openflexure.discourse.group/t/removeable-stage-top-with-nut-traps-v7/1102).
- Pause-and-insert: in PrusaSlicer pick the layer "just before" the cavity is covered, Insert pause print (M601), add an LCD message, design the slot tight or add a drop of super glue so it does not stick to the nozzle; a comment warns the pause can land one layer later than shown, so verify the G-code — [fetched] [Prusa Help: Insert pause or custom G-code at layer](https://help.prusa3d.com/en/article/insert-pause-or-custom-g-code-at-layer_120490).
- A mid-print nut-snap model pauses between layers 38 and 40 at 0.2mm and resumes bridging from layer 41 — [search-summary-only] [Thangs, Mid-Print Nut Snap](https://thangs.com/designer/MultiBuild/3d-model/Mid-Print%20Nut%20Snap%20-%20M3-1030696).
- Slicer settings: "Thick bridges" on gives a nozzle-diameter-thick bridge (0.4mm for a 0.2mm layer); "Bridge flow ratio" (Object settings > Advanced) is the lever for sagging or broken bridges, and 105-110 percent is quoted for thin bridges — [search-summary-only, Prusa forum posts] [Prusa forum](https://forum.prusa3d.com/forum/prusaslicer/bridge-infill-percentage/). Direction is slicer-controlled and cannot be designed.

**Pocket versus insert trade-offs.**
- Heat-set inserts: better for repeated assembly/disassembly; printed internal threads only about 3-4 cycles; self-tapping screws need longer screws and thicker walls — [fetched] [Prusa forum](https://forum.prusa3d.com/forum/english-forum-general-discussion-announcements-and-releases/using-screws-and-nuts-with-pla-and-petg). (aicad already has `hole.insert`.)

### Inferences
- Pocket table (AF + 0.3-0.4 total, my arithmetic on ISO AF plus the EEVblog 0.15-0.2 per side, consistent with the 5.8/7.3 numbers above): M2 4.3-4.4, M2.5 5.3-5.4, M3 5.8, M4 7.3, M5 8.3-8.4, M6 10.3-10.4, M8 13.3-13.4. Only M3 and M4 are corroborated by a second source.
- Pocket depth: nut thickness + about 0.3-0.5mm for a captured nut (NopSCADlib's depth equals max thickness for M5-M8 and +0.6/+0.8 for M3/M4). A top-loaded pocket also needs the wall below it to carry the clamp load, so the floor below the pocket should be at least 2-3 perimeters (about 1.2mm+; this is my number, not sourced).
- Across-corners = AF / cos(30 degrees) = 1.1547 x AF; a corner-to-corner pocket width check (M3: 6.35mm nominal, about 6.7 with clearance) is what fits inside a boss, not the AF value. A boss round a nut pocket needs min_wall around the corners, not the flats. This is the "hex orientation found by trial" in G2 #11: orient so that a corner points toward thicker material, a flat toward the nearest edge.
- Hex orientation for a horizontal-axis nut (screw axis horizontal in a vertical wall): flat on top gives a flat roof of AF width (5.5-13mm, so a bridge of 5.5-13mm and the M5+ sizes exceed the 5mm bridge guideline cited in section 7); corner up gives two roof edges only 30 degrees off horizontal, i.e. 60 degrees from vertical, which also exceeds the 45 degree overhang guideline. Neither is "free", which is why the libraries use a teardrop or a sacrificial layer. I found no source stating a flats-vs-points rule (see Gaps).
- Automatic checks a tool could do: (a) pocket AF equals nut AF + clearance for the named nut; (b) the pocket depth >= nut thickness; (c) wall left around the pocket's corners (min_wall measured at the corner circle); (d) the roof span over the pocket versus the 5mm bridge guideline, and whether a sacrificial layer or pause is declared; (e) for a side slot, the slot opening is reachable (nothing in the sweep path) and `trap_width > nutwidth/2`; (f) `screw_fits` consistency: screw tip extends at least 1 thread past the nut but does not hit the next wall.

### Gaps
- No source found for "flats up vs points up" for FDM nut pockets beyond geometry (a search for exactly that returned generic bridging advice; one result suggested corner-up with manual supports, search-summary-only, unverified).
- No Voron/RatRig/Prusa-CAD-sourced nut pocket numbers found; the Voron search returned only generic pages.
- The EEVblog "per side" wording is ambiguous (total +0.3-0.4 versus per side); verify on a test coupon.
- Whether PrusaSlicer has a dedicated "bridge hole" setting: not found. The tools in the Prusa help are the layer pause and bridge flow/thick bridges only.

---

## 2. Tool access: hex key, ball driver, screwdriver

### Takeaway
Tool access is a small set of numbers: hex key size and key arm length per screw (DIN 912/ISO 4762 family), a straight key needs roughly the key's short-arm length of straight-line clearance above the head, and a ball-end key tolerates 25 degrees off-axis. I found no authoritative source for screwdriver shank or swing envelopes, nor for how designers model tool envelopes in CAD; this remains the weakest part of the notes.

### Cited Findings
- Hex key size and arm lengths for DIN 912 socket cap screws: M3 key 2.5mm (long arm 56mm, short arm 18mm); M4 3mm (63/20); M5 4mm (70/25); M6 5mm (80/28) — [search-summary-only; the result pages included docs.rs-online PDFs and a Scribd "Hex Key Chart"] [hex key chart](https://www.scribd.com/document/338685226/Hex-Key-Chart).
- A rule of thumb quoted in the same summary: for an M8 socket cap screw at least 32mm + 8mm (head height) = 40mm clearance above the screw for easy access — [search-summary-only] [hex key chart](https://www.scribd.com/document/338685226/Hex-Key-Chart).
- Ball-end hex keys (Bondhus) can drive at up to 25 degrees off-axis — [search-summary-only; vendor listing] [Bondhus ball end L-wrench](https://aimsindustrial.com.au/products/bondhus-bd15749-1-27mm-ball-end-l-wrench-72mm). No other source fetched; ball-end ranges vary by maker.
- Cap-screw head dimensions used by NopSCADlib (head diameter / head height): M2 3.8/2; M3 5.5/3; M4 7/4; M5 8.5/5; M8 13/8 — [source code] [NopSCADlib screws.scad](https://raw.githubusercontent.com/nophead/NopSCADlib/master/vitamins/screws.scad).
- Counterbore holes in vertical walls print stringy because of the unsupported roof; chamfering the bottom edges so the nozzle only bridges short supported distances, or the staggered inverted-counterbore bridges (section 1), are the usual fixes — [search-summary-only, PrintPal] [PrintPal resource](https://printpal.io/resources/Fix%203D%20Printed%20holes) and [fetched] [Pantheon](https://pantheondesign.atlassian.net/wiki/spaces/docs/pages/676069672/Support+Free+Inverted+Counterbores).
- Real-world miss: the G2 probe buried the two lower motor-screw heads in the floor slab, nothing checked driver reach — [G2 probe report](./g2-probe-after_report.md), stuck point 7.

### Inferences
- A tool envelope can be modelled as a cylinder/cone: for a straight hex key, a cylinder along the screw axis of diameter (key AF x ~1.1 + a hand margin) and length = key short arm (18-28mm for M3-M6); for a ball-end, a 25 degree half-angle cone from the screw head. A screwdriver envelope would be a cylinder of shank diameter (a few mm, unsourced) plus handle of about 20-30mm diameter beyond the shank length (unsourced). These are suggestions, not found rules.
- Automatic check: sweep a tool cylinder/cone from the screw head along its axis out to open space and run `no_interference` against all other parts; fail if any solid intersects the keep-out. Also check that a through access hole is wide enough (hex key across-corners + 0.5mm; screw head diameter + 0.5mm for a socket or screwdriver with the head to pass through).
- Common mistakes that follow from the probe reports: heads buried in slabs (G2 #7), counterbore warnings round the top over 5mm (G2 #7), a hole on the underside whose key arm hits the print bed or a neighbouring part. Confirm with a physical key-arm check.

### Gaps
- No authoritative source found on screwdriver shank diameters, handle diameters or swing angles; also none on "tool envelope" practice in CAD (searches returned counterbore tutorials, not envelopes).
- The Engineering Toolbox hex-key pages I tried returned 404; the DIN 911 numbers above are search-summary only.
- The garagejournal clearance thread returned 403.

---

## 3. Motor mounts on printed parts (NEMA 17)

### Takeaway
A NEMA 17 has a 42.3mm face, 31mm bolt square with M3 screws, a 5mm D shaft with a 0.5mm flat, and a centred pilot that a printed plate locates on; slots (not round holes) are the standard way to get belt tension; PLA is the wrong material for a motor mount because motors run at 55-75 degrees C. The probe stuck point (G2 #1, #6) was missing shaft/flat/body data on the card, and the round-pilot-versus-teardrop conflict.

### Cited Findings
- Face 42mm x 42mm, hole spacing about 31mm (M3), shaft 5mm, body length 34-60mm — [fetched] [JLCMC NEMA 17 dimensions](https://jlcmc.com/blog/nema-17-stepper-motor-dimensions). This page does not give pilot diameter/height or screw depth.
- Pololu NEMA 17 (#2267): 42.3mm square x 38mm body, 5mm "D" shaft with a section flattened by 0.5mm — [fetched] [Pololu 2267](https://www.pololu.com/product/2267); datasheet SY42STH38-1684A.pdf holds the rest (not read).
- Another summary quotes a 42.3mm square face plate, 31mm mounting hole spacing and a 24mm long, 5mm output shaft — [search-summary-only] [Aspina NEMA 17 guide](https://eu.aspina-group.com/en/learning-zone/columns/what-is/034).
- Slotted bases give fore-aft positioning for alignment and belt-tension adjustment; avoid excess tension because it loads the bearings — [search-summary-only; a commercial steel L-bracket listing] [openelab NEMA17 bracket](https://openelab.io/products/nema17-42mm-stepper-motor-l).
- Heat: PLA gets plasticy around 65 degrees C; a rule of thumb is to keep motors under 50 degrees C; an uncooled Z motor reached 75 degrees C in summer and 55 degrees C with a fan shroud, and a designer judged ~75 degrees C "safe" for PETG; commercial NEMA 17 mounts are injection-moulded ABS — [search-summary-only; forum posts] [v1e forum: Fans on stepper motors](https://forum.v1e.com/t/fans-on-stepper-motors/36132?page=2) and [SimpleFOC community](https://community.simplefoc.com/t/as5600-nema17-stepper-motor-holder/224).
- Probe data from aicad: the NEMA pilot measured 22.3mm and the screw square 31mm; the card wants a round pilot and the lint wanted a teardrop; a stock motor needed a coupler — [G2 probe report](./g2-probe-after_report.md).

### Inferences
- The standard figures not sourced here (22mm pilot diameter, 2mm pilot height, M3 thread depth about 4.5mm so printed-plate screws longer than plate thickness + 4mm bottom out) are from general knowledge; I could not confirm them from a fetched datasheet. The aicad `nema_motor` card is the better authority since the probe confirmed 22.3mm.
- Plate thickness: the G2 probe used a 6mm plate; a plate must be thinner than the screw length minus thread engagement and also thick enough for the pilot depth — a check, `screw_fits` already exists, could apply it to the card's thread depth once that is added.
- Pilot hole round vs teardrop vs slot: the motor pilot is a locating spigot, so it must be round (to keep concentricity) and it should be printed with its axis vertical (a vertical bore needs no teardrop). If the pilot axis is horizontal, either the plate is printed flat with the bore vertical or the lint allow is justified; this resolves G2 #6 only if the print direction is chosen first. For tensioning, replace the four round screw holes with slots along the belt axis (slot length = travel needed, a few mm) but keep the pilot hole round and oversize it only by the clearance.
- Heat: use PETG or ABS (never PLA) and keep wall contact limited; a fan or air gap behind the motor helps.
- Automatic checks: material glass-transition against a motor-heat flag (PLA near a motor), pilot concentric with the screw square, screw length vs plate + thread depth, shaft length/flat vs coupler.

### Gaps
- No datasheet fetched for pilot diameter/height, shaft length per model, screw thread depth, or the flat length (the search for 17HS4401 returned nothing relevant).
- No numeric source for coupler shaft-to-shaft misalignment tolerances; no source for motor-to-wall minimum airflow gap.
- Printing the pilot with a vertical bore versus horizontal: no source, only the geometry above.

---

## 3b. Lead screws, couplers and anti-wobble

### Takeaway
Practitioners agree: constrain a lead screw at one end only, and decouple it from the carriage with either an Oldham/flexible coupler at the motor or a floating nut that can slide in XY and only pushes in Z.

### Cited Findings
- A test with a 30mm-diameter spiral-vase cylinder compared couplers: spring-style loudest and gives Z artifacts on z-hop; rigid couplers transmit the worst artifacts when the lead screw is bent; Oldham the best of the common couplers; double-disk similar but overkill — [fetched] [Duet3D forum, rigid vs flexible couplers](https://forum.duet3d.com/post/62734?page=3) (one tester's report, kraegar).
- "Leadscrews rigidly mounted in one end. Both ends is a bad idea"; the counterpoint: an anti-wobble floating coupler between nut and bed works well when the nut only pushes the bed up and is free in XY — [fetched] [same thread](https://forum.duet3d.com/post/62734?page=3).
- "Overconstraint is bad ... leave one end free"; mount the free end at the bottom on a thrust bearing so the weight is not dangled from the motor coupler; long lever arms between screw and guide twist the structure, so keep guides close to the screws — [fetched] [Duet3D, Choosing a Z axis style](https://forum.duet3d.com/post/156310?page=1).
- Floating/anti-wobble and flexible solutions exist as printed parts (e.g. a printed Oldham coupler that also saves the hotend) — [search-summary-only] [Printables Oldham coupler](https://www.printables.com/model/564649-wobble-free-z-axis-oldham-coupler-and-hot-end-save).
- A typical TR8 nut housing mounting pattern is 4 x M3 on 22 x 22mm; a T8 nut has 0.1-0.3mm backlash; spring-loaded anti-backlash nut pairs reduce it — [search-summary-only] [CGTrader TR8x2 housing](https://www.cgtrader.com/3d-print-models/hobby-diy/mechanical-parts/tr8x2-anti-backlash-lead-screw-nut-housing).

### Inferences
- Rule for the DSL: if a lead screw is both fixed at the motor (rigid coupler) and fixed by a top bearing and a rigid nut mount, flag over-constraint; recommend a flexible coupler or a nut seat with XY float (oversized screw holes or a slotted flange). A numeric float size was not found; a tool could take it as a parameter.
- Automatic check: count constraints on the screw (fixed ends, rigid nut) from the assembly joints.

### Gaps
- No numeric float/play values for floating nuts and no coupler misalignment capacities (parallel/angular) found.

---

## 4. Linear guides on printed parts

### Takeaway
Two parallel rods bind unless one guide is fixed and the other floats; printed LM8UU holders are either a zip-tie cradle or a friction-hold pocket, and sliding fits use 0.2-0.3mm gaps (conflicting sources on whether per side). I found no sourced press-fit numbers for the LM8UU pocket.

### Cited Findings
- LM8UU: 8mm bore, 15mm OD, 24mm long — [search-summary-only, product listing] [Prusa LM8UU](https://www.prusa3d.com/it/prodotto/linear-bearing-lm8uu/).
- Printable LM8UU holders: a zip-tie design needs two cable ties per piece (recommended 40 percent infill and 0.1-0.2mm layers), and a two-part friction-hold design keeps the bearing in with partially closed ends — [search-summary-only] [MyMiniFactory 50471](https://www.myminifactory.com/object/3d-print-50471), [50473](https://www.myminifactory.com/object/3d-print-50473).
- Fixed/floating: two parallel guides joined by a rigid carriage bind from misalignment or uneven load; mount one guide precisely (fixed) and the other loosely so it can "settle" — [search-summary-only; the article returned HTTP 403] [Design World](https://www.designworldonline.com/?p=554406). For printers: overconstraint is bad, leave one end free — [fetched] [Duet3D](https://forum.duet3d.com/post/156310?page=1).
- Sliding fits: a snug friction fit 0.2-0.3mm gap; free-sliding parts 0.4-0.5mm; print-in-place gap about 0.3mm; dovetails should have a 1-2 degree taper — [fetched] [Siraya Tech joints guide](https://siraya.tech/blogs/news/3d-print-joints). Conflicting phrasing: sliding dovetails/rails 0.20-0.30mm per side, friction rises sharply below 0.20mm because layer ridges interfere; clearance about 2x layer height as a starting point; always confirm with a coupon — [search-summary-only] [Siraya/QIDI/GrabCAD results](https://qidi3d.com/en-br/blogs/news/how-to-3d-print-interlocking-parts-and-assemblies). The Siraya page itself speaks of a "gap", so per-side vs total is unresolved.
- General FDM accuracy: about +/-0.5 percent with a floor of +/-0.5mm in desktop FDM per Hubs (+/-0.2 to 0.5mm achievable when calibrated); internal holes print slightly small — [search-summary-only] [Sovol tolerance guide](https://www.sovol3d.com/blogs/news/fdm-3d-printing-tolerances-clearances-how-to-design-parts-that-fit).
- Probe: the G2 slide used a 14 x 10mm rail with 0.4mm a side clearance; there is no slider/guide kit in aicad — [G2 report](./g2-probe-after_report.md), stuck point 12.

### Inferences
- A tool could take a guide recipe: bearing pocket = bearing OD + 0.1-0.2 for press fit (unsourced guess; start with a test coupon), 0.2-0.4 per side for sliding dovetail/V-slot; rails parallel in the assembly except for a slot or oversize hole on one rod mount. Automatic checks: both rods' mounts constrained in the same axis (flag); parallelism of two rods in the assembly model (0 deviation by construction, so the check is on the mount slack), and bearing pocket is not in the bed plane with the bore horizontal without a teardrop or a split.
- PTFE bushings/printed bushings: not researched successfully (see Gaps).

### Gaps
- No sourced numbers for: LM8UU press-fit pocket diameter, rod clamp design, rod parallelism tolerance (mm over rod length), PTFE or printed bushing clearances.
- The Siraya, QIDI and GrabCAD pages disagree or were inaccessible (GrabCAD 403); per-side versus total is unresolved.

---

## 5. Mounting a board or PCB over or near other parts

### Takeaway
Standard mounting practice is 3-4 holes at 5mm from edges with M2.5 (2.7mm hole) or M3 (3.2mm hole) screws; standoff height = the tallest underside component + at least 1mm; leave 1-2mm between board and wall plus connector access margin. L1's key discovery (hang the board from the roof when the carrier fills the footprint) has no external source.

### Cited Findings
- Mounting holes need a minimum 5mm keepout from copper and components (cited as IPC-2221), at least three holes, M3 is the most common up to 160 x 100mm (3.2mm hole), M2.5 for boards under 60 x 40mm (2.7mm hole); standard standoff heights 3, 5, 8, 10mm; height = tallest bottom-side component + at least 1mm; edge-to-wall 1-2mm; add 0.5mm per side around connectors — [search-summary-only, PCB vendor blogs] [AllPCB outline best practices](https://www.allpcb.com/es-ES/blog/pcb-knowledge/pcb-outline-best-practices-achieving-optimal-mechanical-fit-and-integration.html), [BestPCBs standoff sizes](https://www.bestpcbs.com/blog/tag/pcb-standoff-sizes/).
- Standoff boss with M2.5 heat-set insert is about 7mm round (taken from the aicad housing-electronics skill) and passed the insert-wall check — [M6a report](./m6a-probe-after_report.md), stuck point 11.
- Probe stuck points that have no external source: floor post/wall ledge/mid deck all fail when the carrier fills the footprint (L1 #1); corner-boss vs board-corner clearance by hand (M6a #6, 0.95mm with 6mm gaps; 5mm gaps interfered); lid headroom = jack 10 + lip 3 + 1 (M6a #7).

### Inferences
- Rules a checker could apply: (a) `screw_fits` ignoring board thickness (screw length >= board 1.6 + standoff + insert depth); (b) a board-envelope vs lid distance check including the tallest component (the probe verified by `distance(lid, jack.top)`); (c) boss-to-board-corner clearance, boss radius vs board corner radius and the cavity gap; (d) connector cutout margin 0.5mm per side (search-summary); (e) a ledge/standoff on a bed-parallel face needs a printable overhang (bridge <= 5mm, 45 degrees) — the overhang lint already flags this; hanging posts from the roof (print roof down) means the posts print upward with no overhang.
- Cable clearance: no numeric source; reserve bend radius of the cable (cable-dependent).

### Gaps
- No printed-enclosure source for cable strain relief or ribbon bend radii; no source for hanging-board design (inverted standoffs); PCB vendor numbers are summaries only.

---

## 6. Shaft axial location: spacers, collars, e-clips, bearing housings

### Takeaway
Locate a shaft by bearing inner ring against a shoulder or spacer whose diameter falls between the bearing's minimum abutment diameter and inner-ring shoulder, and constrain the outer ring against a housing lip no larger than the max housing-shoulder diameter; for 608 that is roughly 10-12mm on the shaft side and at most 20mm on the housing side (search-summary figures).

### Cited Findings
- SKF 608 (8 x 22 x 7mm): shaft abutment da min 10mm, da max 10.4mm, ra max 0.3mm; housing shoulder Da max 20mm; inner-ring shoulder d1 about 12.15mm, outer-ring shoulder D2 about 19.2mm — [search-summary-only, from retailer pages repeating SKF data] [im-tek SKF 608-2Z](https://im-tek.com/skf-608-2z), [sp-spareparts](https://www.sp-spareparts.de/en/p/608-fag). The SKF page itself (productid-608) had no data in the fetch.
- 608 bearing standard size is 8mm bore, 22mm OD, 7mm wide — [search-summary-only, Printables] [Parametric 608 axle and housing](https://www.printables.com/model/1197728-parametric-608-bearing-axle-and-housing-bore) (403 on direct fetch).
- E-clip (DIN 6799) for an 8mm shaft: listings show groove width about 0.94mm, groove diameter tolerance +0/-0.08mm, clip thickness 0.9mm; size designations vary between listings (shaft range per clip size is not consistently reported) — [search-summary-only] [Kramp E-clip 8 x 0.9](https://www.kramp.com/shop-gb/en/p/e-clip-external-8x0.9mm-din6799-steel-kramp--679907). Check the manufacturer's size table before use.
- Probe: the 608 inner-ring diameter was taken from memory and the stack by hand (G2 #14) — [G2 report](./g2-probe-after_report.md). Spacers in G2 were printed D-bore spacers on an 8mm D-cut shaft with E-clips.

### Inferences
- Bearing stack-up rule: shaft length = sum(bearing widths + spacers + clip widths) + end play (0.2-0.5mm; unsourced); housing bore = bearing OD + 0.0-0.1 for press (aicad measured 22.1mm seats on 608s in G2); the shaft shoulder/spacer OD should be 10.4 to ~12mm; a printed spacer between two bearings should touch only inner rings (OD <= 12mm) so the outer rings are not loaded.
- Automatic checks: spacer OD within [da min, d1] of the adjacent bearing; no contact between rotating and stationary parts (spacer OD vs housing bore: > 1mm radial); axial stack sums to the shaft length with a stated end-play; e-clip groove position at an end of the stack.

### Gaps
- No standards-grade source for 608 or other bearings fetched (SKF page empty); no sources for printed shaft collars or set-screw collars on printed shafts; no verified DIN 6799 groove table.

---

## 7. Print-orientation rules for these features

### Takeaway
The recurring geometric rules are: overhang up to 45 degrees, bridges up to about 5mm, holes should have a vertical axis wherever possible (rotate the part 90 degrees instead of supporting a horizontal hole), and horizontal round holes need a teardrop or a sacrificial layer; every flat roof, groove in the bed face, D flat and nut pocket is a bridge.

### Cited Findings
- Overhangs print to about 45 degrees; sagging unless a bridge is under about 5mm; pins/holes under 5mm are problematic; vertical-axis holes shrink and may need drilling for accuracy; horizontal holes are a bridging problem: rotate the part 90 degrees to avoid supports — [fetched] [Hubs/Protolabs Network FDM design article](https://www.hubs.com/knowledge-base/how-design-parts-fdm-3d-printing/). (A different Hubs article, `key-design-considerations-3d-printing`, quotes a 0.8mm minimum wall and 45 degree overhang — [fetched, summary].)
- Teardrop horizontal holes (ratio 1.05-1.15) — [fetched] [b3dkit](https://b3dkit.readthedocs.io/en/latest/bolt_fittings/); BOSL2 `teardrop` option, `"max"` for a pointed teardrop — [fetched] [BOSL2 wiki](https://github.com/BelfrySCAD/BOSL2/wiki/screws.scad).
- Staggered square-then-circle bridges for counterbores (section 1) and chamfered counterbore bottoms — [fetched] [Pantheon](https://pantheondesign.atlassian.net/wiki/spaces/docs/pages/676069672/Support+Free+Inverted+Counterbores).
- Internal holes print slightly undersized (arc compression); round holes usually need compensation — [search-summary-only] [Sovol](https://www.sovol3d.com/blogs/news/fdm-3d-printing-tolerances-clearances-how-to-design-parts-that-fit).
- Printed bearing-related parts: axle printed so layer lines are perpendicular to the bearing (parametric 608 axle design) — [search-summary-only] [Printables 608 housing](https://www.printables.com/model/1197728-parametric-608-bearing-axle-and-housing-bore).
- aicad-internal findings: a D hole in an upright wall raises `potential-overhang` and `hole.panel` always cuts the D flat up (M6a #4); a groove in the bed face is a 1.2mm bridge (M6a #5); the knob's chamfer on a face with grooves failed with no reason (M6a #10).

### Inferences
- For each feature (bearing seat with horizontal axis, nut pocket in a wall, D-bore, motor pilot), the check is: roof span under 5mm or a teardrop/pointed shape, or a declared sacrificial layer; a horizontal bearing seat of 22mm should have the seat axis vertical in print, or be printed split in half, or have a pointed/diamond roof (the 22mm roof span is well past the 5mm guide). A D hole could rotate so its flat is on the side, leaving a rounded roof, which a teardrop can fix.
- Automatic checks: bridge span (flat face spans over a void above the bed), overhang angle > 45 degrees, hole axis vs print direction, "groove in bed face" flagged as a bridge and recommended to be rotated.

### Gaps
- No source on bearing seat orientation specific to press-fit retention; no numbers on how much to size up a printed bore beyond forum anecdotes.

---

## Summary table: rules a tool could check automatically

| Rule | Typical numbers | Source quality |
|---|---|---|
| Nut pocket AF = nut AF + clearance | M3 5.8, M4 7.3; +0.3-0.4 total | Two forum/summary sources; nut AF from ISO via BOSL2 source |
| Pocket depth vs nut thickness | NopSCADlib: M3 3, M4 4, M5 4, M6 5, M8 6.5 | Source code |
| Roof of a pocket/hole above 5mm needs teardrop, pointed shape, or sacrificial layer | 5mm bridge, 45 degrees, layer 0.2 | Hubs article, Prusa forum |
| Pause-and-insert layer | layer just before the cavity is covered; verify G-code | Prusa Help |
| Tool access sweep | M3 key 2.5/18mm short arm, M4 3/20, M5 4/25, M6 5/28; ball-end 25 degrees | Search summary only |
| Motor mount material | not PLA; motors 55-75 degrees C | Forum posts, summary only |
| Lead-screw over-constraint | one end fixed only; Oldham/floating nut | Forum (Duet) |
| Two-rod guide | one fixed, one floating | Summary only |
| Sliding clearance | 0.2-0.3 snug, 0.4-0.5 free; dovetail taper 1-2 degrees | Siraya (fetched), per-side ambiguity |
| Board standoff height | tallest bottom component + 1mm; mounting hole 5mm from edge; 1-2mm wall gap | Summary only |
| Bearing shoulder (608) | shaft 10-12mm, housing lip <= 20mm | Summary only |

---

## Consolidated gaps for the report writer
- Hex-orientation (flats vs corners up) rule: no source.
- Tool envelopes (screwdriver shank/handle sizes, swing angles) and CAD practice: no source found.
- NEMA 17 pilot/thread depth/shaft data: no fetched datasheet; use the aicad card.
- Coupler tolerances, floating nut play, rod parallelism, PTFE/printed bushings, LM8UU press-fit pocket: no numbers found.
- Hanging boards, cable clearance, strain relief: no source.
- Shaft collars on printed shafts, verified DIN 6799 table, official SKF 608 table: no source.
- Voron, RatRig, CNC Kitchen, Thomas Sanladerer: no usable pages retrieved in this session (search results returned generic content; WebFetch gave 403 on several maker pages).
- The Hubs `how-design-parts-fdm-3d-printing` page returned no clearance numbers; no engineering-guide (Hubs/Protolabs/Xometry) clearance values for assemblies were obtained beyond summaries.
