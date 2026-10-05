# Arca-Swiss camera plate (session arca_plate-2): CNC machined, aluminium 6061

## Result

- **Builds:** yes. `aicad build` is ok with no diagnostics at all, so no deprecated one. `aicad test` passes (1 part).
- **Checks passing:** 13/13 (min_wall 0.8mm; within the 40 x 15 x 95mm stock; the bottom flat is wide enough for the counterbore and a 3mm rim each side; the screw slot's end radius against the 5mm cutter; the counterbore's end radius against the 6mm cutter; pocket depths against 4 times width; the counterbore clears the head by 1mm or more; 3mm of floor under the counterbore; the screw clears its slot by 0.1mm or more; a 25mm strap margin at each end for setup 2; the slot is 1.5 times as long as wide; the screw stands 4 to 5.5mm above the top face; the anti-twist lip is 2mm or more proud and 15mm or more from the screw axis).
- **Warnings:** none.
- **Edit->build cycles:** 9. There was one failure: `Chamfer(edges_of=[start, end])` gave `bad-feature-args` ("expected a face reference"). `aicad help features` shows `edges_of=None` without saying it takes one face, so I split it into one Chamfer per face and a loop of `edges_between=` pairs. The other cycles were additions: the slot and counterbore, flank ports, the full docstring with checks, compare numbers, and the 9.5mm screw length.
- **Skills the final build lists:** designing-an-object, fitting-parts, machining-parts. I also read working-to-a-standard by name, since no build lists it.
- **Matches the conventional design:** partially. The conventional plate is a 38mm Arca-Swiss dovetail on a flat bar, with a slotted 1/4-20 screw hole and something against twisting. I modelled all of that. Two parts are my assumptions rather than anything the sources gave.
  - Author and guidance: the 38mm width, 45 degree flanks, 4mm flank height and 12mm rail are typical values from memory. aicad's sources have no Arca-Swiss table, so they are marked typical in the docstring. I did not look up a maker's drawing.
  - Guidance: the anti-twist lip is a choice among options. The task does not say which camera it is, and no source says how a one-socket plate resists twist. I picked a 3 x 3mm lip along one long edge and assumed the camera has a flat edge for it to bear on.

## Design

- **The piece:** one Part, `arca_plate`. It is CNC machined, aluminium 6061, 90 x 38 x 15mm, 101.3g.
  - It joins the camera through a 25mm screw slot, with the 1/4-20 UNC thread named on the port's `hardware=`.
  - It joins the tripod clamp through its two 45 degree flanks (ports `clamp_l` and `clamp_r`, loaded up and in).
  - The camera rests on the `camera` port, the top face, `load="down"`.
- **The shape:** a dovetail profile extruded 90mm.
  - 38mm at the widest, 4mm 45 degree flanks, a 30mm bottom flat, 12mm of rail and a 3mm lip, so 15mm overall.
  - The slot is 6.6mm wide, ISO 273's M6 clearance, set by a custom `Bolt` because the catalog has no 1/4-20.
  - It sits in an 11mm counterbore slot 6.75mm deep, cut from the underside, so the head ends 0.4mm below the bottom and the plate sits flat in the clamp.
  - Every edge is broken 0.4mm.
- **Options:**
  1. A lip ridge on 15mm flat bar. This is the one chosen.
  2. A flat 12mm plate with only a cork pad for friction. It is modelled in `options/flat_plate.py`.
  3. An anti-twist dowel in a second hole. It is not built, because it needs a matching hole in the camera.
- **Compare of 1 and 2:** `aicad compare parts/arca_plate.py --option "flat options/flat_plate.py"` gave:

  | option | size | mass | checks |
  |---|---|---|---|
  | arca_plate (lip) | 90 x 38 x 15mm | 101.283g | 13/13 |
  | flat | 90 x 38 x 12mm | 99.1182g | 12/12 |

  The lip costs 3mm of stock, 2.2g and one more chamfered edge. I chose it because it stops the twist by form, where a cork pad relies on friction alone.
- **Setups, two:**
  1. The bar lies on its stock underside, which is the datum. The vice grips its long sides. The top is milled to 12mm leaving the lip, and the ends are faced to 90mm.
  2. The plate is turned over onto the relief, with a parallel under the lip, and held by strap clamps on the underside's end strips, at least 25mm from the slots. The counterbore, the screw slot, the 38mm sides, the flanks and the edge breaks are cut from the underside.
- **Departures from a skill's convention:**
  - machining-parts holds a plate in the vice. The flank cuts need the jaws free, so setup 2 uses strap clamps.
  - working-to-a-standard asks for table values. Arca-Swiss has no entry, so the sizes are marked typical.
  - The lip goes beyond the standard dovetail.
- **Bought-in:** one 1/4-20 UNC socket head cap screw, 9.5mm long, standing 4.25mm above the top face. It is in the docstring's bill of materials and not modelled as a part.

## Check items

- `designing-an-object/intake`: **holds**. The docstring's Intake block marks each line given or assumed: purpose, load, plain, cnc/6061, 90mm, 1/4-20, the dovetail, the camera's edge, how the screw is held.
- `designing-an-object/options`: **holds**. The docstring lists three options and the choice. Options 1 and 2 are both modelled, and `aicad compare` gave the numbers above.
- `designing-an-object/pieces`: **holds**. There is one physical piece, so one Part. Its process and material (cnc, aluminium_6061) come from project.toml. The screw is bought in and named in the bill of materials.
- `designing-an-object/loads`: **holds**. `aicad inspect parts/arca_plate.py` shows `camera` as load -z (down), `clamp_r` as load (0, -0.707, 0.707) and `clamp_l` as load (0, 0.707, 0.707). The hole-pattern port `socket` states none, as required, and the camera port sits at the same interface. There is no load-unsupported or load-unstated warning.
- `designing-an-object/skills-answered`: **holds**. This section answers every item of all three skills.
- `designing-an-object/checks-pass`: **holds**. The build is ok, 13 of 13 checks pass and there are no warnings. `aicad review` reports `holds checks-pass`.
- `designing-an-object/measured`: **holds**. See Measurements: length 90mm and width 38mm.
- `designing-an-object/explained`: **holds**. The docstring's departures paragraph and this report name the departures. `aicad review` flags "every measured web under 2mm", and there is none: the thinnest web is 2.631mm, the lip at its end chamfer, which is more than 2mm. Screw length: 9.5mm stands 4.25mm above the top face, within an assumed 5.5mm-deep socket, and the check "the screw stands 4 to 5.5mm above the top face" passes.
- `fitting-parts/from-mating-part`: **holds**. The slot width is `clearance(self.screw)` from the custom `UNC_1_4` Bolt, which `aicad measure parts/arca_plate.py "arca_plate.slot.side[+u].diameter"` gives as 6.6mm. The counterbore is `cb_w` = 11mm, DIN 974-1's M6 value (typical) and 1.5mm over the head's 9.5mm, set by the check "the counterbore clears the screw's head by 1mm or more".
- `fitting-parts/plug-envelope`: **not applicable**. There is no connector or Plug.
- `fitting-parts/reach`: **holds**. No opening-too-small warning, and `aicad review` reports `holds reach`.
- `fitting-parts/bearing-seat`: **not applicable**. There is no bearing.
- `fitting-parts/insert-boss`: **not applicable**. There is no heat-set insert and no self-tapping boss. The plate has a clearance slot, and the thread is in the camera.
- `fitting-parts/press-stated`: **not applicable**. There is no press fit; the screw is loose in its slot.
- `fitting-parts/sliding-fit`: **not applicable** as written, since no modelled part slides or drops in. The only sliding thing is the bought-in screw in its slot, whose clearance is a param. The slot is `clearance()` of the screw, 6.6mm against 6.35mm, which is 0.25mm of spare, and the check "the screw passes its slot with 0.1mm or more to spare" holds. `aicad review` asks for a gap() and a no_interference check, which need a second part, and the screw is not modelled. aicad's catalog has no 1/4-20, so the screw cannot be placed as a Part without adding a custom one.
- `machining-parts/stock`: **holds**. The docstring names the stock: 40 x 15mm 6061 flat bar, cut 95mm long. The check "within the 40 x 15 (12 flat) x 95mm stock" covers width, thickness and length.
- `machining-parts/setups`: **holds**. The docstring names two setups, each with its clamped faces, its datum and its cuts. The flanks are cut from the open underside with a 45 degree chamfer mill, so there is no undercut.
- `machining-parts/inside-corners`: **holds**. The checks "screw slot ends: 1.3 times the 5mm cutter's radius, and a third of the floor's depth" (3.3mm, floor 5.25mm) and "counterbore ends ... 6mm cutter" (5.5mm, 6.75mm deep) pass. The lip's root is a floor corner. The lip runs off both ends, so it has no vertical inside corner.
- `machining-parts/pocket-depth`: **holds**. The check "counterbore no deeper than 4 times its width, slot no deeper than 4 times its" passes. `aicad measure parts/arca_plate.py "distance(arca_plate.cbore.end, arca_plate.body.side[top])"` gives a 5.25mm floor, against a 6.6mm slot width.
- `machining-parts/walls`: **holds**. `min_wall(0.8*mm)` passes. `aicad review` reports a thinnest web of 2.631mm, the lip at its end chamfer, and I measured nothing thinner.
- `machining-parts/holes`: **holds**. The slot is 6.6mm and the counterbore 11mm, both standard sizes. There is no tapped hole, because the thread is the camera's. It is named on `self.port("socket", ..., hardware=UNC_1_4)` and in the docstring.
- `machining-parts/heads`: **holds**. The counterbore is DIN 974-1's 11mm, 6.75mm deep (the head is 6.35mm plus 0.4mm), which leaves 5.25mm of floor. The check "3mm or more of plate under the counterbore" passes.
- `machining-parts/tolerances`: **holds**. Only the dovetail's 38mm width and 45 degree flanks, the locating faces against the clamp, carry a tolerance tighter than default: held to 0 to -0.1mm. This is stated in the docstring, not in a check(). Everything else is at the shop's default, and no fit is used. `[fits]` is set to the machined values (clearance 0, press -0.015, close 0.01).
- `machining-parts/edges`: **holds**. The 0.4mm chamfers are on both end faces' perimeters, every long profile edge except the lip's root (an inside corner), the counterbore mouth, the counterbore floor edge and the slot's top mouth. The section render `out/arca_plate-right-section-yz.png` shows them.
- `machining-parts/turned`: **not applicable**. The part is milled and not round.
- `machining-parts/standard`: **holds** with a caveat. The 38mm width, 45 degree flanks and 4mm flank are marked typical in the docstring. They are named constants (`ARCA_WIDTH`, `ARCA_FLANK`) with their source stated, and aicad's tables have no Arca-Swiss entry.

## Measurements

- Length 90mm: `aicad measure parts/arca_plate.py "bbox(arca_plate)"` gives size (90mm, 38mm, 15mm), min (-45, -19, 0), max (45, 19, 15).
- Dovetail width 38mm: `aicad measure parts/arca_plate.py "distance(arca_plate.body.side[side_l], arca_plate.body.side[side_r])"` gives 38mm.
- Flank angle 45 degrees: `aicad measure parts/arca_plate.py "angle(arca_plate.body.side[flank_r], arca_plate.body.side[bottom])"` gives 45deg.
- Rail thickness 12mm: `aicad measure parts/arca_plate.py "distance(arca_plate.body.side[bottom], arca_plate.body.side[top])"` gives 12mm.
- Screw slot 6.6mm wide, 25mm long: `aicad measure parts/arca_plate.py "bbox(arca_plate.slot)"` gives size (25, 6.6, 4.45) after the top chamfer.
- Counterbore 11mm: `aicad measure parts/arca_plate.py "arca_plate.cbore.side[+u].diameter"` gives 11mm.
- Mass: `aicad measure parts/arca_plate.py "mass(arca_plate)"` gives 101.283g.

## Friction

- Wanted: to chamfer several edges, or the ends of an extrude, in one Chamfer. Had to write: one Chamfer per face, and a loop of `edges_between` pairs, after a `bad-feature-args` error. Fix: `aicad help features` should say `edges_of` and `edges_between` take one face or pair and show the loop idiom.
- Wanted: an Arca-Swiss dovetail, a 1/4-20 UNC screw and a camera in the catalog. Had to write: a custom `Bolt` with `clearances=` and typical dovetail sizes from memory. Fix: add 1/4-20 to the catalog and name Arca-Swiss in `working-to-a-standard/resources/numbers.md`, or at least say the lack of a table is expected.
- Wanted: to state a load on a sloped flank in the clamp. Had to write: a tuple `load=(0, -1, 1)`, which `aicad inspect` shows normalised as (0, -0.707, 0.707). `aicad help lints` documents load-on-brace for a sloped face but gives no tuple example. Fix: show a vector-load example in designing-an-object's resources/decisions.md.
- Wanted: to answer `fitting-parts/sliding-fit` for a bought-in screw in a slot. Had to write: a not-applicable note, since `aicad review` wants a gap() and no_interference between two parts. Fix: say the item is not applicable when the sliding thing is not a modelled part, or give a way to model a bought-in screw cheaply.
- Wanted: a lint or check for the machining rules (corner radii, pocket depth, edge breaks), as the skill itself notes. Had to write: a check() for each, computed from params, which can drift from the geometry. Fix: the planned CNC lints.
- Wanted: to check that the flank is 45 degrees in a `check()`. Had to write: `aicad measure angle(...)` in this report, because a check on params alone is trivially true. Fix: let `check()` read measured geometry, for example `angle(a, b)` as `gap()` does.
- Wanted: guidance on the anti-twist feature for a one-screw plate. Had to write: an assumption that the camera has a flat edge for a lip to bear on. Fix: the machining-parts skill or the intake resource could cover plate-on-body anti-rotation (lip, pin, pad), since the task's "mustn't twist" is the point of the object.

## Renders

- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-review/sessions/arca_plate-2/project/out/arca_plate-iso.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-review/sessions/arca_plate-2/project/out/arca_plate-front.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-review/sessions/arca_plate-2/project/out/arca_plate-bottom.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-review/sessions/arca_plate-2/project/out/arca_plate-iso-section-xz.png` (through the slot's length)
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-review/sessions/arca_plate-2/project/out/arca_plate-right-section-yz.png` (through the dovetail, counterbore, slot and lip)
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-review/sessions/arca_plate-2/project/out/compare/compare.png` (option 1 against option 2)