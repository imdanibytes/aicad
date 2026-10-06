# NEMA 17 stepper mount on 2020 extrusion (session stepper_mount-1): fdm, PETG

## Result

- **Builds:** yes. `bin/aicad build parts/stepper_mount.py --root .` gives "ok — 26 checks passed", with no error, warning, info or `deprecated` diagnostic. `bin/aicad test .` passes ("ok — 1 part passed").
- **Checks passing:** 26/26. They are:
  - bracket: `min_wall`; the plate wider than the flange between the ribs; M3 heads on the flat top; M3 hole edge 2mm from the plate's end; plate thicker than the 2.0mm pilot boss; M3 screw length (plate plus at most 4.5mm of thread); M3 bite of 3mm or more; M5 pocket leaves 2mm under the head; M5 pocket wide enough for the head; M5 holes 20mm apart and 7mm from the end; belt deflection of 0.2mm or less under 100N (computed, 0.075mm); PETG bearing stress at the M5 holes; rib thickness and slenderness.
  - nema_motor card rules: `pilot-fit` and `bolt-square`.
  - assembly: `no_interference` for motor/bracket, rail/bracket, pulley/bracket, belt/bracket, belt/rail, motor/rail and pulley/motor; pulley base 1mm or more above the plate; shaft stands 2mm or more beyond the pulley's top; pilot boss 0.1 to 0.2mm a side from the hole wall; pulley bore 0.1 to 0.2mm a side from the shaft.
- **Warnings:** none.
- **Edit->build cycles:** 12.
  - Cycle 1: `bad-feature-args`, because `Holes.through()` refused a Datum. I found it from the error text and used offsets from the plate-top face's centre.
  - Cycle 2: `duplicate-name`, a port named like a datum feature. Renamed the ports.
  - Cycle 3: `invalid-solid`, the belt's two runs not touching. Redrew the belt as one closed band.
  - Cycle 4: a failed pulley-gap check, `load-on-brace` on the motor flange (load +z) and `unused-port` on the rail. The pulley-gap `gap()` measured to the pilot hole's rim, not the plate top. Gave the motor flange and rail side in-plane loads (±x) and made the gap an at-least check.
  - Cycle 5: clean at 23 checks.
  - Cycle 6: rewrote the sloppy checks and wrote the option file.
  - Cycle 7: the option exposed that `gap()` is unsigned (a shaft 1mm short of the pulley top reads as a 1mm gap). Replaced it with a numeric check and added a `pulley_lift` param.
  - Cycle 8: `unused-port` on two ports I no longer used. Removed them.
  - Cycle 9: added the pilot and bore fit gaps; `duplicate-name` ('boss' is a feature).
  - Cycle 10: "a check names its own faces or a direct child's port" refused a feature face path.
  - Cycle 11: distinct port names; 26/26.
  - Cycle 12: docstring and compare numbers only.
- **Skills the final build lists:** designing-an-object, designing-for-fdm, fitting-parts, mounting-and-bracing, working-to-a-standard, plus the card `nema_motor` NEMA 17 (3 conventions).
- **Matches the conventional design:** yes. It is a printed plate with a NEMA 17 face: 22.3mm pilot through, M3 clearance holes on the 31mm square, a rail flange with two M5 counterbored holes for slot nuts on the 2020's side slot, and the motor overhanging the rail's end with its shaft across the rail. Stiffness comes from 2.4mm edge ribs with 2mm root fillets on a 6mm plate. Departures are listed under Design. Two points are not fully conventional: there are no belt-tensioning slots (the user did not ask for them, and I assumed tension is set at the carriage), and the rail clamp is a plain flat flange with no keying tab.

## Design

Pieces (all in `parts/stepper_mount.py`; `StepperMount` is the Assembly):
- **Bracket:** fdm, PETG, the only printed piece. It bolts to the rail with 2 x M5 into slot nuts, through counterbored holes. The motor goes on with 4 x M3 x 10 from the top into the motor's threads, and the pilot boss drops into the 22.3mm through hole.
- **Rail:** a 100mm stub of 2020, `process="none"`, aluminium_6061, shown as a solid bar. The bracket's bed face lies on its side face, with its end at x=0.
- **Motor:** NEMA 17, `process="none"`, custom material `stepper` (3.9g/cm3, giving 284g). Its flange sits on the bed face, body below, boss in the hole, shaft up through the plate.
- **Pulley:** GT2 20T, `process="none"`, aluminium_6061, on the shaft 1mm above the plate.
- **Belt:** GT2 6mm, `process="none"`, custom material `rubber`. It is a band round the teeth with two 100mm runs, in a plane 9mm above the plate, between the ribs.

Frame: the bracket is modelled as it prints. The bed face (z=0) is against the rail and the motor flange. The ribs stand up from the plate, and +y is up in use. Loads: `rail_face` +x (the rail holds the bracket against the belt pull), `motor_face` -x (the motor pulls toward the rail), and the weight is under 3% of the pull and not stated. Both ports are Datum ports on the same bed face, because one face carries two interfaces.

Options (the compare is `aicad compare parts/stepper_mount.py --option "plain options/plain_plate.py"`; the option lives in `options/` so `aicad test` does not build it):
1. **Chosen:** 6mm plate with two 2.4mm x 10mm edge ribs. Section second moment 3948mm^4, pulley moves 0.075mm under 100N, bracket 35.98g, assembly 26/26 checks.
2. **Plain 10mm plate, no ribs:** second moment 4167mm^4, pulley moves 0.105mm, bracket 50.66g (41% more plastic). It also fails a check: the thick plate eats the 24mm shaft, leaving the pulley top 1mm short of the shaft's tip, not the 2mm asked (compare: 24/25 checks). It needs M3 x 14.
3. **L bracket on the rail's end face:** rejected, not modelled. The shaft would run along the rail, and only the 4.2mm centre bore would hold it.

Departures from skill conventions:
- designing-for-fdm says ribs are 0.8 to 1.2mm. Mine are 2.4mm (six lines), because they are edge flanges that carry the bending, not wall stiffeners. They are still no thicker than the plate.
- The plate is 6mm against 2.4mm ribs, so walls are not uniform. The plate must be thicker than the 2mm pilot boss and carry the screws.
- mounting-and-bracing is written for shelf brackets, hooks and cleats. This bracket has no arm, shelf, brace or wall leg, so the loads are in-plane (along the face), like a wall plate's.
- Typical (not sourced) values, marked in the code: 2020 slot and profile sizes, GT2 pulley sizes, the motor's 40mm body and 24mm shaft, PETG E=1500N/mm2, belt 50N per run. The M3 screws are assumed, and the card names M3 as typical for a 17.

## Check items

designing-an-object:
- `designing-an-object/intake`: **holds**. The docstring of `parts/stepper_mount.py` has an "Intake (given = ..., assumed = ...)" block with purpose, load, plain or fancy and constraints, each marked given or assumed.
- `designing-an-object/options`: **holds**. The docstring lists 3 options, with options 1 and 2 both modelled. The why cites `aicad compare`: mass 436.2g vs 450.9g for the whole assembly, bracket 35.98g vs 50.66g, 26/26 vs 24/25 checks, and the difference table.
- `designing-an-object/pieces`: **holds**. There are five Parts: Bracket (fdm, petg), Rail (none, aluminium_6061), Motor (none, stepper), Pulley (none, aluminium_6061) and Belt (none, rubber). `StepperMount` is the Assembly that places them with `.at()`.
- `designing-an-object/loads`: **holds**. `aicad inspect parts/stepper_mount.py stepper_mount.bracket` shows `rail_face` load +x and `motor_face` load -x. The rail side (-x) and motor flange (+x) are loaded too. The two hole-pattern ports (`rail_screws` with M5, `motor_screws` with M3) take no load, and the loads sit on face-plane Datum ports at the same interfaces. There is no `load-unsupported`, `load-unstated`, `load-on-brace` or `port-obstructed` diagnostic.
- `designing-an-object/skills-answered`: **holds**. Every item of every listed skill and card is answered below.
- `designing-an-object/checks-pass`: **holds**. Build ok, 26/26 checks, no warnings (so no `allow()` anywhere). `aicad test` passes.
- `designing-an-object/measured`: **holds**. See Measurements.
- `designing-an-object/explained`: **holds**. Departures are listed under Design and in the docstring.

designing-for-fdm:
- `designing-for-fdm/orientation`: **holds**. The docstring "Which way it prints" says the bed face (against the rail and motor flange) is down, with the ribs up. The load is in-plane, so along the layers. The part is modelled that way, with the default +z print direction.
- `designing-for-fdm/layers`: **holds**. There is no `load-across-layers` warning. The bending the pulley's pull causes puts stress along x, in the layers, and the docstring says so. The edge ribs stand on the bed face.
- `designing-for-fdm/bed-face`: **holds**. `aicad measure ... "stepper_mount.bracket.plate.side[bed].area"` = 3807mm2. `bbox(bracket)` has min z 0 and nothing below it. Render: `out/stepper_mount.bracket-bottom.png` (flat face, chamfered edge).
- `designing-for-fdm/overhangs`: **holds**. There is no `potential-overhang` warning and no `allow()`. The M5 pockets open upward, and the pilot and screw holes are plain through holes.
- `designing-for-fdm/round-tops`: **holds**. No hole is in an upright wall. All holes, including the 22.3mm pilot, have their axis along z in a flat plate, so each has a vertical wall; the lint raises nothing.
- `designing-for-fdm/bridges`: **not applicable**. There is no flat roof. The M5 pockets open upward and every other hole goes through.
- `designing-for-fdm/walls`: **holds**. `min_wall` passes, with no `thin-wall` warning. The ribs are 2.4mm, the plate 6mm, and 2mm is left under the M5 heads (check "M5 heads' pockets leave 2mm or more under the head"). The walls are not uniform; see Design.
- `designing-for-fdm/hollow`: **not applicable**. There is no hollow or pocket over a base.
- `designing-for-fdm/corners`: **holds**. The 2mm fillets (`corner` param) are in the profile where each rib meets the plate (`.fillet(self.corner)` in `section()`), visible in `out/stepper_mount-iso-section-yz-22.15mm.png`.
- `designing-for-fdm/flex`: **not applicable**. There is no snap or flexing feature.
- `designing-for-fdm/bed-chamfer`: **holds**. `Chamfer(0.5mm, edges_of=plate.side["bed"])` as `bed_edge`; `aicad measure ... "stepper_mount.bracket.bed_edge.faces"` gives 11 faces, 313mm2.
- `designing-for-fdm/standard`: **holds**. The motor face comes from the `nema_motor` card; see working-to-a-standard.

fitting-parts:
- `fitting-parts/from-mating-part`: **holds**.
  - Pilot: `MOTOR.pilot_hole()` = 22.3mm.
  - M3 holes: `clearance(MOTOR.screw)` = 3.7mm.
  - M5 holes: `clearance(M5)` = 5.8mm.
  - M5 head pockets: `fit(M5.head_d, "clearance")` = 8.8mm.
  - Pulley bore: `fit(MOTOR.shaft, "clearance")`.
  - Measured: `rail_holes.wall.diameter` = 5.8mm, `motor_holes.wall.diameter` = 3.7mm, `rail_heads.wall.diameter` = 8.8mm.
- `fitting-parts/plug-envelope`: **not applicable**. There is no connector.
- `fitting-parts/reach`: **holds**. No `opening-too-small` warning; there is no plug.
- `fitting-parts/bearing-seat`: **not applicable**. There is no bearing.
- `fitting-parts/insert-boss`: **not applicable**. There is no insert or self-tapping boss; the M3 screws thread into the metal motor.
- `fitting-parts/press-stated`: **not applicable**. There is no press fit; the pilot and bore are clearance fits.
- `fitting-parts/sliding-fit`: **holds**. The boss drops into the pilot hole and the pulley slides on the shaft.
  - Clearance: it comes from the project's `[fits] clearance` via `pilot_hole()` and `fit()`, not from a param of the part.
  - Assembly checks: `gap(motor.boss_side, bracket.pilot_wall, 0.1..0.2mm)` measured 0.15mm; `gap(motor.shaft_side, pulley.bore_wall, 0.1..0.2mm)`; `no_interference(motor, bracket)`; `no_interference(pulley, motor)`.
  - Measure: `aicad measure parts/stepper_mount.py "distance(stepper_mount.motor.boss_side, stepper_mount.bracket.pilot_wall)"` = 0.15mm.

mounting-and-bracing:
- `mounting-and-bracing/load-stated`: **holds**. `rail_face` +x and `motor_face` -x on the bracket, in its own axes, on Datum ports read by the bed-face plane. No `load-unsupported` or `load-on-brace`. The loads are along the face (90deg to its normal), as a wall plate's `wall` port is. They are not stated "up" or "down" because the force is a belt pull.
- `mounting-and-bracing/arm-under-shelf`: **not applicable**. There is no arm or shelf. The motor hangs on its flange face; nothing stands on a loaded face.
- `mounting-and-bracing/brace-below`: **not applicable**. There is no brace; the ribs stiffen the plate.
- `mounting-and-bracing/arm-length`: **not applicable**. There is no shelf bracket.
- `mounting-and-bracing/wall-fixing`: **holds**, for the part that applies. The bracket has two M5 fixings in its plate, 20mm apart, into slot nuts in the rail's T-slot (named in the BOM) rather than studs. The "top one within 15mm of the arm's top" rule is not applicable; there is no arm.
- `mounting-and-bracing/shelf-fixing`: **not applicable**. There is no shelf.
- `mounting-and-bracing/hanging`: **not applicable**. There is no cabinet or cleat.
- `mounting-and-bracing/print-orientation`: **holds**. It prints flat with the belt pull and the weight along the layers. There is no `load-across-layers` warning. It is PETG, not PLA.

working-to-a-standard:
- `working-to-a-standard/named`: **holds**. The docstring names "NEMA ICS 16, frame size 17" and the card (`nema_motor.face(17)`).
- `working-to-a-standard/constants`: **holds**. `MOTOR = nema_motor.face(17)` supplies each value with the card's source: flange, bolts, pilot, pilot_h, shaft, tapped. The non-standard values (the 2020 and GT2 sizes, motor body and shaft length) are named constants marked typical.
- `working-to-a-standard/every-dimension`: **holds**. The pilot comes from `MOTOR.pilot_hole()`, the screw square from `MOTOR.pattern()`, the screw from `MOTOR.screw`, the boss height from `MOTOR.pilot_h` and the flange from `MOTOR.flange`. No value is rounded or retyped.
- `working-to-a-standard/type`: **not applicable**. The NEMA face has no types or classes here.
- `working-to-a-standard/mating-side`: **holds**. The 0.3mm allowance is on the hole side only: the pilot hole is 22.3mm for a 22.0mm boss, 0.15mm a side as measured. The M3 holes come from `clearance(M3)` = 3.7mm. Nothing is added twice.
- `working-to-a-standard/pattern`: **holds**. Four holes are centred on the pilot; `aicad measure ... "stepper_mount.bracket.motor_holes[0].center"` = (6.65, -15.5) against the pilot at x=22.15, so ±15.5mm each way. All four centres are in Measurements. The card rule `bolt-square` passes.
- `working-to-a-standard/measured`: **holds**. Pilot diameter 22.3mm (22.0 + 0.3), M3 holes 3.7mm and screw square 31.0mm (±15.5mm each way); the flange is covered by 45.2mm between the ribs against 42.3mm.
- `working-to-a-standard/thin-feature`: **not applicable**. The standard has no thin feature here.

nema_motor card (cards: block):
- `nema_motor/pilot-depth`: **holds**. The pilot hole goes through the 6mm plate (`stepper_mount.bracket.pilot`), checked by the card rule `pilot-fit` and visible in `out/stepper_mount-iso-section-xz.png`.
- `nema_motor/flange-seat`: **holds**. The bed face is one flat plane, and nothing stands proud on it where the flange sits. The screws, ribs and pulley are on the top side. The check "plate between the ribs is wider than the motor's 42.3mm flange" holds (45.2mm); render `out/stepper_mount.bracket-bottom.png`. The pulley base clears the plate by 1mm or more (`gap`), and the shaft clears it.
- `nema_motor/screws`: **holds**. They are named M3 x 10 (BOM), from the plate side into the motor's threads. Check "M3 screws are as long as the plate plus at most the 4.5mm the motor's threads take": 6 < 10 <= 10.5. Check "M3 screws bite 3mm or more": 4mm.

## Measurements

- NEMA 17 pilot (22mm boss) with the printer's allowance: `aicad measure parts/stepper_mount.py "stepper_mount.bracket.pilot.wall.diameter" --root .` = 22.3mm.
- NEMA 17 screw square (31mm): the four `motor_holes[0..3].center` are (6.65, -15.5), (6.65, 15.5), (37.65, -15.5) and (37.65, 15.5), against the pilot centre (22.15, 0). That is ±15.5mm each way, so 31.0mm square, centred on the pilot.
- M3 hole diameter: `stepper_mount.bracket.motor_holes.wall.diameter` = 3.7mm.
- NEMA 17 flange (42.3mm) carried: `distance(stepper_mount.bracket.plate.side[rib_in_l], stepper_mount.bracket.plate.side[rib_in_r])` = 45.2mm between the ribs.
- Pilot boss to hole wall: `distance(stepper_mount.motor.boss_side, stepper_mount.bracket.pilot_wall)` = 0.15mm.
- 2020 rail: `bbox(stepper_mount.rail)` = 100 x 20 x 20mm, end at x=0.
- Rail end to motor flange: `distance(stepper_mount.rail.bar.right, stepper_mount.motor.body.left)` = 1mm.
- M5 holes on the rail's centreline, 20mm apart: `rail_holes[0].center` = (-32, 0) and `rail_holes[1].center` = (-12, 0); both are at y=0 (the T-slot's centre line). `rail_holes.wall.diameter` = 5.8mm; `rail_heads.wall.diameter` = 8.8mm.
- GT2 pulley 16 x 16 x 16mm, base at z=7: `bbox(stepper_mount.pulley)`.
- Belt plane (middle z=18.25mm, above the plate top at 6mm): `bbox(stepper_mount.belt)` = z 15.25 to 21.25mm.
- Shaft tip: `bbox(stepper_mount.motor.shaft)` = z 2 to 26mm; the pulley top is at 23mm.
- Bracket: `bbox(stepper_mount.bracket)` = 90.3 x 50 x 16mm, `mass(stepper_mount.bracket)` = 35.98g.
- Whole assembly: `mass(stepper_mount)` = 436.2g.
- The "doesn't flex" requirement: no measure exists for it. The check "under the belt's 100N (2 x 50N, assumed) the pulley moves 0.2mm or less" computes 0.075mm from the section (neutral axis 4.10mm, I = 3948mm^4, PETG E = 1500N/mm2).

## Friction

- Wanted: `Holes(...).through(datum)`, to put holes at absolute positions on a datum plane. Had to write: `.through(self.plate.side["floor"])` with offsets from that face's centre (computed from the plate's length, and I confirmed it did not shift after the earlier holes). A Datum gave `bad-feature-args: expected a face reference`. Fix: accept a Datum in `through()`, or document that `at=` is from the face centre and whether later holes shift it.
- Wanted: a signed `gap()`, or a "stands beyond" check, to say a shaft's tip is beyond the pulley's top. Had to write: a numeric `check()` from the model's constants. `gap()` is unsigned, so a pulley top 1mm past the shaft's tip read as a 1mm gap. `gap(pulley.base, plate_top)` also measured 3.3mm, the distance to the pilot hole's rim, not the 1mm to the plate. Fix: a signed or axis-oriented gap, or a measure along an axis.
- Wanted: a check naming a feature's face (`self.motor.boss.side`). Had to write: a port with a different name. The error is "a check names its own faces or a direct child's port", and ports share a namespace with features, so `boss` was refused. Fix: let a check name a direct child's feature face, or say in the README that a port may not reuse a feature's name.
- Wanted: a catalog entry or card for a 2020 profile (slot, bore, slot nuts) and a GT2 pulley and belt. Had to write: typed values from memory, marked typical. `aicad catalog 2020` and `aicad catalog GT2` both reported "no catalog item matches". Fix: catalog entries for the common 2020/2040 profile, T-slot nuts, and GT2 pulleys and belts.
- Wanted: to state a belt pull as a load, and for a skill to cover loads along a face. Had to write: `load="+x"` and `"-x"` (in-plane) on Datum ports, so one bed face carried two interfaces. mounting-and-bracing is all shelves, hooks and cleats, and lists 8 Check items, mostly not applicable. Fix: a short "in-plane load (belt, motor on a plate)" paragraph in mounting-and-bracing or fitting-parts; make the skill's listing conditional on a bracket structure.
- Wanted: a stiffness number, to show it doesn't flex under belt tension. Had to write: a hand beam calculation in `deflects()`. `Quantity` has only `.value`, and no area or second-moment units, so I worked in floats. Fix: a section-properties helper (area, centroid, I of a profile) or a simple beam-deflection check.
- Wanted: `compare` to show the part's own mass. Had to write: separate `aicad measure "mass(..bracket)"` calls. The sheet gives assembly mass, so the bracket's 36.0g vs 50.7g was hidden under 436g of motor. Fix: a per-part mass row, or a `--part` option on compare.
- Wanted: guidance on edge ribs for a plate. designing-for-fdm says ribs are 0.8 to 1.2mm and no thicker than the wall, and "ribs, not thickness", but not edge flanges that carry bending. Had to write: 2.4mm ribs, and say so as a departure. Fix: say how thick a load-carrying rib may be, or whether edge flanges are in scope.
- Wanted: to say where the shaft's length is used up. The thick-plate option failing the pulley/shaft check was the best evidence for the choice, but the brief and skills never say bought-in parts (motor body and shaft length, pulley) belong in the model for such checks. Had to write: the motor, pulley and belt as Parts with typed typical sizes. Fix: a short note in designing-an-object on modelling the carried parts to check fit.
- Wanted: to run `aicad render` with a part's name given as the target. `--part stepper_mount.bracket` worked, but the CLI help does not say it takes a dotted path, only "this part's subtree"; I found it by trying. Fix: an example in `--help`.

## Renders

- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-06-cards/sessions/stepper_mount-1/project/out/stepper_mount-iso.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-06-cards/sessions/stepper_mount-1/project/out/stepper_mount-front.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-06-cards/sessions/stepper_mount-1/project/out/stepper_mount-iso-section-xz.png` (through the pilot, the shaft and the two M5 head pockets, y=0)
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-06-cards/sessions/stepper_mount-1/project/out/stepper_mount-iso-section-xz-m15.5mm.png` (through two of the M3 screw holes)
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-06-cards/sessions/stepper_mount-1/project/out/stepper_mount-iso-section-yz-22.15mm.png` (across the plate through the pilot and shaft, showing the ribs and fillets)
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-06-cards/sessions/stepper_mount-1/project/out/stepper_mount-iso-section-yz-m12mm.png` (through an M5 hole)
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-06-cards/sessions/stepper_mount-1/project/out/stepper_mount.bracket-bottom.png` (the bed face)
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-06-cards/sessions/stepper_mount-1/project/out/stepper_mount.bracket-top.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-06-cards/sessions/stepper_mount-1/project/out/stepper_mount.bracket-along-z.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-06-cards/sessions/stepper_mount-1/project/out/compare/compare.png` (and `compare.md`)

Project files: `/Users/danibytes/workspace/aicad/evals/runs/2026-10-06-cards/sessions/stepper_mount-1/project/parts/stepper_mount.py` is the main file. The others are `project.toml` (process, material and two custom materials), `.gitignore` (the two lines) and `options/plain_plate.py` (option 2, outside `parts/`).