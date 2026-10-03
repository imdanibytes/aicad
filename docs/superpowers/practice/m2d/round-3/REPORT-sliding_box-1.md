# Pencil box with a sliding lid (sliding_box, attempt 1, round 3): none (hand and router-table woodwork), birch plywood

## Result

- **Builds:** yes
- **Checks passing:** 26/26 (no_interference on every pair of the 6 boards (15), 7 gap() checks on the lid's tongue and the lowered front, and 4 check()s: front wall at or below the groove bottom, finger slot at most half the lid, bottom groove 4mm or more up, groove at most half the wall); `uv run aicad test` passes (1 part)
- **Warnings:** none (the one `unused-port` info on `front.inside` was fixed by using that port in a gap() check)
- **Edit->build cycles:** 3 (1: `invalid-sketch`, slot length 8mm shorter than its width 30mm, because `Sketch.slot(length, width)` wants length > width: read from the error text, swapped; 2: an `unused-port` info on the lowered front's `inside`, fixed by a gap() from the lid's underside to it, which measures the lid's 1mm clearance over the front)
- **Skills the final build lists:** designing-an-object, making-joints, mounting-and-bracing
- **Matches the conventional design:** yes. A rebated plywood box, a bottom floating in a groove in all four walls, a lid in grooves in exactly three walls with the fourth lowered, a finger slot in the lid. Departures are in Design.

## Design

Pieces (a cutting list), all plywood (the built-in `plywood` stands for the user's birch ply):
- `side_a`, `side_b`: long walls, 150 x 70 x 9mm; carry the corners' rebates (`a` of each `wood.rebate`), the bottom's groove and the lid's groove; glued at the corners.
- `back`: end wall, 91 x 70 x 9mm; in the long walls' rebates; grooved for the bottom and the lid.
- `front`: end wall, 91 x 60 x 9mm, lowered 10mm; in the long walls' rebates; grooved for the bottom only.
- `bottom`: 4mm, 138 x 88mm; floats unglued in a groove in all four walls, 6mm up.
- `lid`: 4mm, 144 x 88mm; slides in grooves in the two long walls and the back, 0.15mm clear per face; finger slot (30 x 8mm, 2mm deep) near its front end.
Bought-in: PVA glue and pins only (listed in the docstring); a sliding lid takes no hardware.

Options considered (in the docstring): a hinged lid on butt hinges (hardware not asked for, hinge screws in plywood edges split); a lift-off lid on a rebate (not "slides out", and gets lost); a lid sliding in grooves in three walls, front lowered (chosen: the user's words, a table saw and router table, nothing to buy). Corner: rebate, since the skill says plywood takes a rebate (a finger jig tears the veneer). Slide direction: along the 150mm length, out of a short end, the way a pencil box usually opens.

Departures from a skill's convention:
- Both panels are the user's 4mm ply, not the skill's typical 6mm bottom: the user offered 4mm for "a thinner piece", and pencils weigh little. Grooves stay 3mm deep (a third of the 9mm wall), so 6mm of wall is left behind each groove.
- The lid's groove has its upper edge 4.85mm below the wall top (lip 5mm less clearance), so the lid sits recessed 5mm: a lip thinner than that would be a fragile 3mm strip of ply.
- Material is `plywood` (built in), not birch: aicad has no birch plywood entry; only the mass is affected.
- The `foot` ports (load "up", the desk) on the four walls state where the box stands; the skills call this optional for a free-standing object. This is why mounting-and-bracing is listed; all its items are not applicable.

## Check items

- `designing-an-object/intake`: **holds**. The docstring's Intake block, each line marked given or assumed.
- `designing-an-object/options`: **holds**. The docstring lists three options, the chosen one (3) and why.
- `designing-an-object/pieces`: **holds**. One Part per board (Wall x4, Bottom, Lid) under the `SlidingBox` Assembly; process `none` and material `plywood` from project.toml, and `material = "plywood"` on each part class (`parts/sliding_box.py`: `Wall`, `Bottom`, `Lid`).
- `designing-an-object/loads`: **holds**. `uv run aicad inspect` shows `load +z (up)` on each wall's `foot` (the wall bottoms, where the desk is); no load-unsupported warning in the build. The bottom is raised and floating, so it states none; the lid rests in its grooves, a closure, none.
- `designing-an-object/skills-answered`: **holds**. Every item below is answered.
- `designing-an-object/checks-pass`: **holds**. `uv run aicad build parts/sliding_box.py --root P` gives "ok - 26 checks passed" with no warning; `uv run aicad test P`: "ok - 1 part passed".
- `designing-an-object/measured`: **holds**. See Measurements.
- `designing-an-object/explained`: **holds**. Design, "Departures".
- `making-joints/corner-joint`: **holds**. Four `wood.rebate` calls (`rebate_ab`, `rebate_af`, `rebate_bb`, `rebate_bf`), no butt; render `out/section-xy30/sliding_box-iso.png` shows the four steps.
- `making-joints/plywood-corner`: **holds**. Every corner is a rebate; the kit calls' reason says plywood takes one.
- `making-joints/bottom-groove`: **holds**. `floor_a`, `floor_b`, `floor_back`, `floor_front`: `wood.groove(wall, self.bottom, clearance=0.15mm)`, reason "floats ... unglued"; render `out/section-xz0/sliding_box-iso.png` and `out/section-yz0/sliding_box-iso.png` show the bottom in grooves at both ends.
- `making-joints/shelf-housed`: **not applicable**. No shelf; the only bottom is a floating box bottom in grooves, which carries pencils, not a shelf's load.
- `making-joints/back-rebated`: **not applicable**. A box, not a carcass; there is no back panel, the back is a wall.
- `making-joints/depth-limit`: **holds**. No `bad-joinery` error in the build; check "a groove is at most half the wall (typical)" (3mm of 9mm); the rebate is the kit's t/2.
- `making-joints/sliding-lid`: **holds**. `slide_a`, `slide_b`, `slide_back`: `wood.groove` in exactly three walls; `front` has no lid groove and is 60mm tall, at or below the groove bottom 60.85mm (check "the front wall's top is at or below the lid grooves' bottom ..."; `aicad measure ... "bbox(sliding_box.front)"` max z 60mm). The tongue's clearance is measured, by gap() from each lid face to each grooved wall's inside face (0.1 to 0.25mm): `distance(sliding_box.lid.top, sliding_box.side_a.inside) = 0.15mm`, `distance(sliding_box.lid.underside, sliding_box.side_a.inside) = 0.15mm`, the same to `back.inside` (0.15mm each); so the tongue is 0.3mm thinner than its groove. Also the lid clears the lowered front: `distance(sliding_box.lid.underside, sliding_box.front.inside) = 1mm`.
- `making-joints/hinged-lid`: **not applicable**. The lid slides; no hinge.
- `making-joints/front-rail`: **not applicable**. No rail across a shelf.
- `mounting-and-bracing/load-stated`: **holds**. The ports with a load are the four `foot` ports, `load="up"` on the wall bottoms (the desk holds the box up); no load-unsupported or load-on-brace warning.
- `mounting-and-bracing/arm-under-shelf`: **not applicable**. No bracket or hook arm.
- `mounting-and-bracing/brace-below`: **not applicable**. No bracket or gusset.
- `mounting-and-bracing/arm-length`: **not applicable**. No shelf bracket.
- `mounting-and-bracing/wall-fixing`: **not applicable**. The box stands on a desk; nothing is fixed to a wall.
- `mounting-and-bracing/shelf-fixing`: **not applicable**. No shelf bracket.
- `mounting-and-bracing/hanging`: **not applicable**. Not wall-hung.
- `mounting-and-bracing/print-orientation`: **not applicable**. Not printed: process `none`, plywood.

## Measurements

- 150 x 100 x 70mm outside: `uv run aicad measure parts/sliding_box.py "bbox(sliding_box)" --root P` = min (-75, -50, 0)mm, max (75, 50, 70)mm, size (150mm, 100mm, 70mm).
- 9mm walls: `bbox(sliding_box.front)` size (9mm, 91mm, 60mm); the long walls are 150 x 9 x 70 (Wall `T`).
- 4mm lid: `bbox(sliding_box.lid)` = min (-69, -44, 61)mm, max (75, 44, 65)mm, size (144, 88, 4)mm: flush with the long walls' ends at +x, 5mm below the wall tops.
- Tongue clearance: the four distances above, 0.15mm each face.
- Mass: `mass(sliding_box)` = 223.7g (plywood at the built-in density).
- Interior for pencils: 132 x 82mm, 50.85mm clear under the lid (z 10 to 60.85mm), from the walls and panel positions; not separately measured.

## Friction

- Wanted: render a few sections to separate files. Had to write: a separate `--out DIR` for each, because each render of the same view overwrites `out/<part>-iso.png`, even with a different `--section`. Fix: put the plane and offset in the file name (`sliding_box-iso-xz0.png`).
- Wanted: a birch plywood material. Had to write: the built-in `plywood`, with birch only in the docstring. Fix: a `birch_ply` built-in or one example `[materials.birch_ply]` in `making-joints` (its Steps mention a `birch` entry for solid wood).
- Wanted: to know whether `wood.groove(...)` on a panel that overlaps by exactly the groove depth cuts a groove depth equal to the overlap (it does: the gaps measure 0.15mm at the floor too). Had to write: size the panel to the inside plus two groove depths, and then trust the measured gaps. Fix: say in the skill that the groove's depth is the panel's overlap and that the clearance is added per face.
- Wanted: `gap()` between a panel and a wall's inside face to be obviously meaningful. Had to write: the skill's example verbatim, and then check with `aicad measure` that the nearest points are the groove's lips (the distances land at the groove's edge, `(75, -41, 65)` to `(75, -41, 65.15)`). Fix: one sentence in `making-joints` saying that `gap` measures to the groove's lip in the inside face.
- Wanted: a lowered wall that carries a port used by a check without naming it for nothing. Had to write: a `lid.underside` to `front.inside` gap() to use `front.inside` (else an `unused-port` info). Fix: none needed; it turned out to be a useful check.
- Wanted: the `mounting-and-bracing` skill to stay out when a free-standing box states its feet as the loads skill suggests. Had to write: all eight of its items marked not applicable. Fix: say in `designing-an-object` that a free-standing object's feet are optional and that stating them lists `mounting-and-bracing`.

## Renders

- `docs/superpowers/practice/m2d/round-3/sliding_box-1/out/sliding_box-iso.png`
- `docs/superpowers/practice/m2d/round-3/sliding_box-1/out/sliding_box-front.png`
- `docs/superpowers/practice/m2d/round-3/sliding_box-1/out/section-xz0/sliding_box-iso.png` (lengthways through the middle: the bottom and the lid in the end walls' grooves, the lowered front)
- `docs/superpowers/practice/m2d/round-3/sliding_box-1/out/section-yz0/sliding_box-iso.png` (across: both panels in the long walls' grooves)
- `docs/superpowers/practice/m2d/round-3/sliding_box-1/out/section-xy30/sliding_box-iso.png` (the four rebated corners)
- `docs/superpowers/practice/m2d/round-3/sliding_box-1/out/section-xz-30/sliding_box-iso.png`, `docs/superpowers/practice/m2d/round-3/sliding_box-1/out/section-xz-30/sliding_box-right.png`, `docs/superpowers/practice/m2d/round-3/sliding_box-1/out/section-yz70/sliding_box-iso.png`
