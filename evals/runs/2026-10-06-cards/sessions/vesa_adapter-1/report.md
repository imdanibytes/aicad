# VESA adapter plate (session vesa_adapter-1): cnc, aluminium 6061

## Result

- **Builds:** yes. `aicad build parts/vesa_adapter.py` gives "ok — 27 checks passed", no diagnostics and nothing deprecated.
- **Checks passing:** 27/27. They are `min_wall(0.8mm)`, the 5 rules of the `follows(MIS_D(75))` card, and 21 `check()`s. Those cover stock, relief ring against cutter, hole and pocket depths, tap-drill and thread length, counterbore and 3mm under it, screw reach, holes against the card's 4.5 to 5.3mm, flat area and pad-only, clearances between the hole sets, 3kg against the card's `max_mass`, shear per screw, and edge break. `aicad test` on the project also passes ("ok — 1 part passed").
- **Warnings:** none.
- **Edit->build cycles:** 4.
  1. Initial draft: builds.
  2. Added the chamfers and about 20 checks: one FAIL, `TypeError: unsupported operand type(s) for ** or pow(): 'Quantity' and 'int'`. The check's own error message pointed straight at the cause.
  3. Rewrote that check with `2 ** 0.5` and no Quantity square: ok.
  4. Rewrote the docstring: ok.
  - One `aicad compare` run on the options in between.
- **Skills the final build lists:** designing-an-object, fitting-parts, machining-parts, mounting-and-bracing, working-to-a-standard, plus the card `vesa` (conventions for MIS-D 75).
- **Matches the conventional design:** yes. This is an 8mm 6061 plate, 115 x 115mm with 6mm corners, which is the MIS-D 100 pad.
  - **Monitor side:** a 90 x 90mm pad with 6mm corners, 2mm proud, with four 5mm holes on 75mm. They are counterbored 8mm from the arm side so the heads sink behind the arm's head.
  - **Arm side:** four M4 tap-drill holes (3.3mm) on 100mm, through the 6mm of plate.
  - **Edges:** every outside edge and hole mouth is chamfered 0.5mm.
  - Two small departures from convention are listed under Design. Both are my choices (author), not gaps in the guidance.

## Design

- **The piece:** one Part, `VesaAdapter`, cnc, aluminium_6061, declared on the class and in `project.toml`. It joins its neighbours by screws.
  - **Monitor:** four M4 x 10 socket-head screws go from the arm side through the 5mm holes into the monitor's threads (hole-pattern port `monitor_screws`, face port `monitor` with `load="down"`).
  - **Arm:** the arm's own four M4 screws go into the four tapped holes (port `arm_screws`, face port `arm` with `load="up"`).
- **Model orientation:** modelled as used: the arm face at x=0 facing -x, the pad on +x, z up. The loads are in the faces' plane, as the hook example's back plate does it.
- **Standard:** `vesa.MIS_D(75)` is MON and `vesa.MIS_D(100)` is ARM. All pattern, hole, pad, corner, screw and reach values come from the card via `MON.pattern()`, `MON.hole`, `MON.pad_outline()`, `ARM.pad_outline()` and the like; none are typed in. `self.follows(MON, pad=pad.end, holes=monitor_holes, screw_seat=counterbores.bottom)` has the build check the card's rules.
- **Options (`aicad compare parts/vesa_adapter.py --option "flat options/flat_plate.py"`):**
  1. **Chosen:** the plate with a 2mm pad. It is 252.9g and passes 27/27 checks.
  2. Flat 8mm plate, no pad, in `options/flat_plate.py` (kept outside `parts/`): 280.6g (27.7g heavier), 1/2 checks. It fails my own flat-area check, because the 115mm face bears beyond the 92mm flat area the card allows. It has fewer features to machine.
  3. A 2.6mm sheet bracket, not modelled: it needs nuts behind it, and the user asked for a machined part.
- **Stock and setups:**
  - **Stock:** 8mm 6061-T651 plate, blank 125 x 125mm (5mm clamp margin a side), with both faces the stock's own.
  - **Setup 1:** arm face up. It cuts the counterbores, the 5mm holes, the tap drills, the chamfers and the profile (two tabs left).
  - **Setup 2:** turned over. It cuts the 2mm relief round the pad with a 10mm end mill (the ring is 12.5mm wide), breaks the pad and monitor-side edges, and cuts the tabs.
- **Departures from a skill's convention:**
  - **Counterbore depth:** the counterbore is 5mm deep for a 4mm head (1mm over the head). machining-parts says about 0.4mm. The card fixes 3mm of plate under the seat (reach 7mm with an M4 x 10), and the stock is 8mm.
  - **Plate thickness:** the plate is thicker than the card's 2.6mm pad, because the arm's M4 holes are tapped into it.
  - **Load ports:** mounting-and-bracing is written for a wall bracket. The arm and the monitor play the wall, with loads "up" and "down" in the face's plane.

## Check items

- `designing-an-object/intake`: **holds**. The docstring's Intake section marks each line given or assumed: purpose, 3kg load, plain and tidy, the two patterns, aluminium 6061, M4, the 10mm end mill.
- `designing-an-object/options`: **holds**. The docstring lists three options with the choice and why. Option 2 is modelled in `options/flat_plate.py`, and the why cites `aicad compare`: 252.9g against 280.6g, 27/27 against 1/2 checks, Extrude 2 against 1, Chamfer 7 against 2.
- `designing-an-object/pieces`: **holds**. One part, `process = "cnc"` and `material = "aluminium_6061"` on the class. `aicad inspect` shows "process cnc (own) material aluminium_6061 2.7g/cm³ (own)". It is a one-piece object, so there is no Assembly.
- `designing-an-object/loads`: **holds**. `aicad inspect` shows `port arm … load +z (up)` and `port monitor … load -z (down)`. The hole-pattern ports `arm_screws` and `monitor_screws` take no load; the loaded face ports sit at the same interfaces (the arm's face and the pad's face the screws pass through). There is no load lint in the build.
- `designing-an-object/skills-answered`: **holds**. Every item of every listed skill and the card's conventions is answered in this section.
- `designing-an-object/checks-pass`: **holds**. 27/27 checks, no warnings, no `allow()` used. `aicad test` passes.
- `designing-an-object/measured`: **holds**. The sizes are in Measurements: 75 and 100mm patterns, 3kg and the 8mm total thickness. They are measured on the model and match.
- `designing-an-object/explained`: **holds**. The "Departures" paragraph above and the one in the docstring give the three departures and their reasons.
- `fitting-parts/from-mating-part`: **holds**. The 5mm monitor holes are `MON.hole` (the card's standard hole, inside 4.5 to 5.3mm; `check` "the holes clear the M4 screw"). The tap drill is `M4.d - pitch` = 3.3mm (`check` "the tap drill is the screw's diameter less its pitch"). The counterbore is 8mm (DIN 974-1 for an ISO 4762 M4 head), with `check` "the 8mm counterbore takes the M4 head". I used the card's 5mm directly rather than `clearance(M4)`, which would give 4.5mm (project `[fits] clearance = "0mm"`). Both are inside the card's band.
- `fitting-parts/plug-envelope`: **not applicable**. There is no connector or plug.
- `fitting-parts/reach`: **not applicable**. There is no Plug and no `opening-too-small` warning in the build.
- `fitting-parts/bearing-seat`: **not applicable**. There is no bearing.
- `fitting-parts/insert-boss`: **not applicable**. There is no heat-set insert and no self-tapping boss; the arm holes are tapped in aluminium.
- `fitting-parts/press-stated`: **not applicable**. There is no press fit.
- `fitting-parts/sliding-fit`: **not applicable**. Nothing slides or drops in; the plate is screwed on both sides.
- `machining-parts/stock`: **holds**. The docstring names the stock: 8mm 6061-T651 plate, blank 125 x 125mm. Checks: "stock: the 115mm outline and the clamping margin (5mm a side, typical) fit the 125mm blank"; "the thickness is a stock plate size"; "the pad stands proud of the plate by less than the stock". `measure "bbox(vesa_adapter)"` gives 8 x 115 x 115mm.
- `machining-parts/setups`: **holds**. Two setups are named in the docstring, each with the faces clamped (the 5mm margin), the datum (the arm face) and the features cut. Every hole and the relief open to the face cut from, so there is no undercut.
- `machining-parts/inside-corners`: **not applicable** in the usual sense, with a stated reason. There is no vertical inside corner: the pad and outline corners are outside corners the cutter goes round (6mm radius). The relief floor meets the pad wall as the end mill leaves it. The check "the relief ring is wide enough for the 10mm end mill" covers the one cutter-fit risk. Note: the "step" the checklist speaks of is a boss here, not a pocket.
- `machining-parts/pocket-depth`: **holds**. Checks: relief 2mm against 4 x ring width (12.5mm); counterbore 5mm against 4 x 8mm; the 5mm holes (8mm deep) against 4 x 5mm; the tapped holes (6mm) against 4 x 3.3mm.
- `machining-parts/walls`: **holds**. `min_wall(0.8 * mm)` is in `checks()` and passes. The thinnest section is the 3mm under the counterbores.
- `machining-parts/holes`: **holds**. Drill sizes are the card's 5mm, the 3.3mm tap drill and the 8mm counterbore. The thread is M4 x 0.7, named on `arm_screws` `hardware=M4` and in the docstring. Check "thread: 1.5 to 2 times the screw's diameter": 6mm of thread is 1.5 x 4mm. The entry chamfer is `tap_entry` and the exit is `tap_exit`, both 0.5mm.
- `machining-parts/heads`: **holds**. The 8mm counterbore is DIN 974-1 for ISO 4762 M4. Check: head sunk at least 0.4mm below the face (it is 1mm). Check: 3mm under the counterbore. `measure "distance(vesa_adapter.counterbores.bottom, vesa_adapter.pad.end)"` = 3mm.
- `machining-parts/tolerances`: **holds**. There are no fits; all sizes are at the shop default of about ±0.1mm. `[fits] press` and `close` are set to the machined values and unused. VESA's ±0.25mm hole position is met by the default and checked by the card's `pattern` rule.
- `machining-parts/edges`: **holds**. Chamfer 0.5mm on:
  - the arm face outline (`arm_edge`);
  - the monitor-side outline (`plate_edge`);
  - the pad's edge (`pad_edge`);
  - the counterbore mouths (`cbore_mouth`);
  - the 5mm holes' mouths at the pad (`pad_mouth`);
  - the tap entries and exits (`tap_entry`, `tap_exit`).
  The check "every outside edge is broken 0.2 to 0.5mm" passes. The section render shows the broken edges.
- `machining-parts/turned`: **not applicable**. The plate is milled.
- `machining-parts/standard`: **holds**. Every dimension the standard fixes comes from the VESA card (see working-to-a-standard below).
- `mounting-and-bracing/load-stated`: **holds**. Same evidence as `designing-an-object/loads`: "up" on the arm face, "down" on the pad face, in the part's axes, no load lint.
- `mounting-and-bracing/arm-under-shelf`: **not applicable**. There is no arm or shelf. No `port-obstructed` or `load-on-brace` warning appears (the loads are tangential, 90deg to the faces).
- `mounting-and-bracing/brace-below`: **not applicable**. There is no brace; the object is a flat plate.
- `mounting-and-bracing/arm-length`: **not applicable**. It is not a shelf bracket.
- `mounting-and-bracing/wall-fixing`: **not applicable** as written (no wall, no studs). The fixings are two sets of four M4 screws, one in each corner of each pattern; the BOM names them.
- `mounting-and-bracing/shelf-fixing`: **not applicable**. There is no shelf.
- `mounting-and-bracing/hanging`: **not applicable**. It is not a wall-hung cabinet.
- `mounting-and-bracing/print-orientation`: **not applicable**. The part is machined, not printed.
- `working-to-a-standard/named`: **holds**. The docstring names VESA FDMI MIS-D 75 and MIS-D 100 and the spec card (`aicad card vesa`).
- `working-to-a-standard/constants`: **holds**. The values are `MON.*` and `ARM.*` from the card, which carries each source (FDMI 2006, per Wikipedia 'VESA mount'). The docstring lists them. The typical-marked ones are mine, in the docstring: the 5mm clamp margin, the DIN 974-1 8mm counterbore, the M4 8.8 shear strength.
- `working-to-a-standard/every-dimension`: **holds**. Pattern, hole, pad size, pad corner radius, screw and reach all come from the card. The arm-side outline is `ARM.pad_outline()` (115mm, 6mm corners). No standard value is rounded.
- `working-to-a-standard/type`: **holds**. The standard's type is MIS-D (Part D). The 75 side is built as the bracket's pad with holes. The 100 side is the display's holes, tapped, because the arm's head is the bracket there.
- `working-to-a-standard/mating-side`: **holds**. The monitor holes are the card's 5mm clearance holes, which the standard already includes, with no extra allowance. `[fits] clearance = "0mm"` keeps `clearance()` honest for drills. The tapped holes take no allowance; they are tap drills.
- `working-to-a-standard/pattern`: **holds**. Centres measured: `monitor_holes[0].center` = (…, -37.5, -37.5), `[1]` = (…, -37.5, 37.5), `[2]` = (…, 37.5, -37.5). `tapped_holes[0]` = (…, -50, -50), `[2]` = (…, 50, -50), `[3]` = (…, 50, 50). That is 75 and 100mm squares centred on the plate. The card's `pattern` and `centred` rules pass in the build.
- `working-to-a-standard/measured`: **holds**. See Measurements: the hole diameters are 5mm, 3.3mm and 8mm; the pad is 90mm; the outline is 115mm.
- `working-to-a-standard/thin-feature`: **not applicable**. The standard makes nothing thinner than `min_wall`.
- `vesa/pad-only` (card convention): **holds**. Only the pad (`bbox(vesa_adapter.pad)` = x 6 to 8mm, 90 x 90mm) reaches the monitor's back. The plate round it stands 2mm clear. Check "beyond the pad the plate stands 1mm or more off the monitor's back" passes. The arm screws end at most 2mm past the plate's monitor face, no further than the pad's face.
- `vesa/flat-area` (card convention): **holds**. The pad (90mm) is within the 92mm flat area. The plate beyond it stands 2mm off the monitor's back. Check "the pad lies within the monitor's 92mm flat area" passes. The flat-plate option fails the matching check.
- `vesa/install-order` (card convention): **holds**. The docstring states it: pad screwed to the monitor first, on a table, M4 x 10 screws from the arm side through the counterbores. A 3mm hex key reaches each head down the 5mm counterbore. Then the arm head is screwed on with its own screws, then the monitor is hung.
- `vesa/screws` (card convention): **holds**. M4 x 10 ISO 4762 socket-head screws, one per hole, named in the BOM, or the monitor maker's own. The 10mm length is 3mm of plate plus 7mm of reach. Check "the M4 x 10 screw reaches the card's 7 to 8mm into the monitor" passes (10 - 3 = 7mm).

## Measurements

| Size | Command | Result |
|---|---|---|
| 75mm monitor pattern | `aicad measure parts/vesa_adapter.py "vesa_adapter.monitor_holes[0].center" "vesa_adapter.monitor_holes[2].center" … --root <project>` | (…, -37.5, -37.5) and (…, 37.5, -37.5), so 75mm apart |
| 100mm arm pattern | `"vesa_adapter.tapped_holes[0].center" "…[2]" "…[3]"` | (…, -50, -50), (…, 50, -50), (…, 50, 50), so 100mm apart |
| monitor holes | `"vesa_adapter.monitor_holes.wall.diameter"` | 5mm |
| tap drill | `"vesa_adapter.tapped_holes.wall.diameter"` | 3.3mm (M4 x 0.7) |
| counterbore | `"vesa_adapter.counterbores.wall.diameter"` | 8mm |
| plate overall | `"bbox(vesa_adapter)"` | 8 x 115 x 115mm |
| pad | `"bbox(vesa_adapter.pad)"` | 2 x 90 x 90mm (x 6 to 8) |
| plate round the pad | `"bbox(vesa_adapter.body)"` | 6 x 115 x 115mm |
| plate under the heads | `"distance(vesa_adapter.counterbores.bottom, vesa_adapter.pad.end)"` | 3mm |
| arm face to pad face | `"distance(vesa_adapter.pad.end, vesa_adapter.body.start)"` | 8mm |
| mass (plate) | `"mass(vesa_adapter)"` | 252.903g |

- **3kg monitor:** the plate carries it. The checks are "the 3kg monitor is within the card's limit for MIS-D 75 and for MIS-D 100" (8000g and 14000g) and "each of four M4 screws carries a quarter of 3kg, 7.4N: at least 100 times under its shear strength". Both pass.
- **"Tidy from the side":** every outside edge and hole mouth is broken 0.5mm, the corners are 6mm round, and the heads sink behind the arm head. The `front` and `back` renders show it.

## Friction

- Wanted: to use the VESA card's helpers by name, as the NEMA example does with `spec.pilot_hole()` and `spec.pattern()`. Had to write: `dir(vesa.MIS_D(75))` and a probe script to find `.pattern()`, `.pad_outline()`, `.hole`, `.screw`, `.reach_min` and so on. Fix: `aicad card vesa` should list each spec's helper attributes and methods with their types. It lists values, roles, rules and conventions only.
- Wanted: to know whether `aicad card` was in my allowed sources. Had to write: I used it because `aicad catalog M4` says "cards: vesa (aicad card vesa)" and `aicad --help` lists it. Fix: the brief's source list names `catalog`, `help`, `skill` and `--help`, but not `card`; add it.
- Wanted: a card pad and hole rule for an object that sits between two displays, since an adapter is the bracket for one pattern and the display for the other. Had to write: `follows(MON, ...)` only for the 75 side, and the 100 side from `ARM.pattern()` and `ARM.pad_outline()` with no card check. Fix: say in the card or the skill that an adapter follows the pattern whose display it fits, and how to treat the other. A hole rule that allows a tap drill would also help; `hole` demands at least 4.5mm, so tapped holes cannot be followed.
- Wanted: to say that the card's "2 to 3mm at the holes" meant the pad face to the screw heads' seat. Had to write: `screw_seat=counterbores.bottom`. I guessed that from the role text. Fix: have the `reach` rule say which two faces it measures between.
- Wanted: to compare a single flat option with `-o`. Had to write: a second standalone file in `options/`. A param override cannot remove a feature, and `-o pad_h=0mm` would fail. This is in the skill; no fix needed.
- Wanted: `Quantity` arithmetic (`**`, `.value`). Had to write: `2 ** 0.5` and `MON.max_mass.value`. `Quantity ** int` is a TypeError, and masses have no `g` unit. Fix: a unit-aware `sqrt`, or the doc says `.value` exists.
- Wanted: to zoom into a section render. Had to write: render at 4000x1800 and view it downscaled; PIL is not installed and I did not install it. Fix: `render --section` could take a `--crop` or `--zoom` window.
- Wanted: `aicad measure` to give a hole's diameter at the feature level. Had to write: `.wall.diameter` for each. The error message lists the faces to use, which was fine. When a hole is chamfered at its mouth, `[i].center` is the centre of the remaining wall (x = 6.25mm), not the hole's axis position, which is confusing.
- Wanted: a standard way to size a counterbore against the card's 2 to 3mm plate rule. Had to write: seat = 3mm, so 5mm deep, 1mm over the head. machining-parts says about 0.4mm and the card says 2 to 3mm, so the two agree only at 3mm. Fix: say so in `machining-parts` for thick plates.

## Renders

- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-06-cards/sessions/vesa_adapter-1/project/out/vesa_adapter-iso.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-06-cards/sessions/vesa_adapter-1/project/out/vesa_adapter-front.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-06-cards/sessions/vesa_adapter-1/project/out/vesa_adapter-back.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-06-cards/sessions/vesa_adapter-1/project/out/vesa_adapter-top-section-xy-37.5mm.png` (section through the counterbored monitor holes: counterbore 0 to 5mm, hole to the pad, pad 2mm proud)
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-06-cards/sessions/vesa_adapter-1/project/out/vesa_adapter-top-section-xy-50mm.png` (section through the tapped holes: 3.3mm through the 6mm of plate)
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-06-cards/sessions/vesa_adapter-1/project/out/compare/compare.png` and `/Users/danibytes/workspace/aicad/evals/runs/2026-10-06-cards/sessions/vesa_adapter-1/project/out/compare/compare.md` (the chosen option against the flat one)

The files are `parts/vesa_adapter.py`, `options/flat_plate.py` (the rejected option, outside `parts/`), `project.toml` and `.gitignore` (`out/` and `.aicad/`), all under `/Users/danibytes/workspace/aicad/evals/runs/2026-10-06-cards/sessions/vesa_adapter-1/project`.