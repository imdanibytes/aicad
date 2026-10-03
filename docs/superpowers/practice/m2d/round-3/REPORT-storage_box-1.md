# Toy box (storage_box, attempt 1, round 3): none (furniture), plywood

## Result

- **Builds:** yes
- **Checks passing:** 20/20 (15 `no_interference` between every pair of the six boards, one hinge against the lid, and four rule checks: groove height, the box's size, the hinge leaf against the back's edge, the sides' reach into the rebates). `uv run aicad test` passes.
- **Warnings:** none.
- **Edit->build cycles:** 1 (the first build was clean; the one edit was to the docstring's bill of materials, which I had worded confusingly. No failure.)
- **Skills the final build lists:** designing-an-object, making-joints
- **Matches the conventional design:** yes. Rebated plywood corners, a floating bottom in grooves on all four walls, a flat lid on the walls' top edge, two mortised butt hinges via `wood.butt_hinge`. The stay and the screws are named only (not modelled), and the knuckles stand out 4mm past the back, so the assembly's bbox is 404mm deep (the box itself is 400).

## Design

Pieces (each a Part, plywood, `process = "none"`):
- front, back: 600 x 12 x 388mm, full outside length; each is `a` in `wood.rebate` at both ends (the step is cut in them).
- left, right: 388mm long (400 less 2 x (12 - 6)), 6mm of each end sits in a rebate in the front/back. Glued and pinned.
- bottom: 584 x 384 x 12mm, in a groove (`wood.groove`, 0.2mm clearance) in all four walls, its lower face 8mm above the walls' bottom edge, unglued.
- lid: 600 x 400 x 12mm on the walls' top edge, its back edge flush with the back's outside face.
- two `wood.ButtHinge` (steel, from the kit), set 50mm in from each end of the lid, mortised into the back's top edge and the lid's underside.

Options considered (in the part docstring): finger joints (a jig tears plywood veneer, and it is painted), glued and screwed butt corners (end grain, edge screws split plies), rebates with a floating bottom (chosen). For the lid: a flat hinged plate (chosen, as the user asked, and kids lift it); a piano hinge is the alternative for a lid wider than about 600mm, which this is not. Walls are 388mm and the lid 12mm so the box is 400mm tall with the lid on.

Departures from a skill's convention: none that I know of. The lid stay is named only (2 x friction stays on the end walls), as the skill says.

## Check items

- `designing-an-object/intake`: **holds**. The docstring's Intake list marks each line given or assumed.
- `designing-an-object/options`: **holds**. The docstring lists three options, with the chosen one and why.
- `designing-an-object/pieces`: **holds**. Wall, Bottom and Lid parts, each `material = "plywood"`, process `none` from `project.toml` (`aicad inspect` shows "process none (project default)"); `StorageBox` is an Assembly with no body; the hinges are the kit's `ButtHinge` parts.
- `designing-an-object/loads`: **holds**. The build shows `0 ports` on every part: I declared no ports, and there is no `load-unsupported` warning. The lid is a closure resting on the walls and needs no load=. The toys rest on a bottom raised in grooves, which nothing outside reaches, so no load is stated on it.
- `designing-an-object/skills-answered`: **holds**. This section.
- `designing-an-object/checks-pass`: **holds**. `uv run aicad build parts/storage_box.py --root P` gives "ok — 20 checks passed" with no warnings.
- `designing-an-object/measured`: **holds**. See Measurements.
- `designing-an-object/explained`: **holds**. Design section; no departures.
- `making-joints/corner-joint`: **holds**. Four `wood.rebate` calls (`rfl`, `rfr`, `rbl`, `rbr`) in `StorageBox.build()`; no `wood.butt`.
- `making-joints/plywood-corner`: **holds**. Every corner is a `wood.rebate` (no finger joint); the reason is in the call.
- `making-joints/bottom-groove`: **holds**. `wood.groove` on front, back, left and right (`gf`, `gb`, `gl`, `gr`), `reason=FLOATS` (unglued). Render `out/sec-bottom/storage_box-iso.png` (section xy:14) shows the bottom's edge inside the four walls.
- `making-joints/shelf-housed`: **not applicable**. There is no fixed shelf; the bottom is a box bottom in grooves, not a carcass shelf.
- `making-joints/back-rebated`: **not applicable**. It is a box, not a carcass, so there is no back panel (the back is a wall in rebates).
- `making-joints/depth-limit`: **holds**. The build has no `bad-joinery` error; the depths are the kit's (rebate 6mm of the 12mm wall, groove 4mm).
- `making-joints/sliding-lid`: **not applicable**. The lid is hinged.
- `making-joints/hinged-lid`: **holds**. `wood.butt_hinge(self.back, self.lid, ...)` (line `self.hinges = ...`). `aicad measure parts/storage_box.py "bbox(storage_box.hinges_back.cut_by[hinges_hinge_0])" --root P` = min (200, 190, 386.5) max (250, 200, 388): reaches the back's outside face y = 200, 1.5mm deep, 10mm into the 12mm edge. `bbox(storage_box.hinges_lid.cut_by[hinges_hinge_0])` = z 388 to 389.5, also open to y = 200 (lid underside). `bbox(storage_box.hinges_hinge_0)` = y 190 to 204, z 386 to 390: knuckle centre 2mm (its radius) behind the back face at y = 202 (leaf 12mm from it reaches y = 190; the knuckle's far side is y = 204) and on z = 388, the joint line. The hinge is 50mm in from each lid end (x 200 to 250 and -250 to -200). Leaf 12mm, equal to the edge (check `a butt hinge's leaf is no wider than the back's edge`). Screws go into the lid's underside face and the back's top edge, none into the lid's edge (docstring). A lid stay is named in the docstring: 2 x friction stays on the end walls (not modelled).
- `making-joints/front-rail`: **not applicable**. There is no rail.

## Measurements

- Outside 600 x 400 x 400mm, lid included: `uv run aicad measure parts/storage_box.py "bbox(storage_box)" --root P` gives size (600, 404, 400)mm. The 404 is the hinge knuckles standing out 4mm past the back. The boards alone: front `bbox` x -300..300, y -200..-188, z 0..388; back y 188..200; lid x -300..300, y -200..200, z 388..400. So the body is 600 x 400 x 400.
- 12mm plywood throughout: front, back and lid sizes 12mm thick above; bottom `bbox` z 8..20 (12mm).
- Bottom: `bbox(storage_box.bottom)` = x -292..292, y -192..192, size (584, 384, 12): 4mm into each wall's groove.
- Mass: `mass(storage_box)` = 8768g (plywood at 0.6g/cm3).

## Friction

- Wanted: a test of a size in a `check()` from the built model (e.g. the assembly's bbox). Had to write: constant comparisons on the parameters (`self.lid.length == self.length`), which are weak; the real evidence is the `aicad measure` runs. Fix: say in the skill whether a check can read a part's measured bbox.
- Wanted: to state where the free-standing box rests (walls' bottom edges, `load="up"`) as the decisions resource suggests. Had to write: no ports at all, since a Wall has no port on its bottom edge. Fix: say in the skill/example how to declare a port on a wall's bottom edge face for a box, or that a box that declares none is fine.
- Wanted: `aicad render --section` to write to distinct files. Had to write: one `--out` directory per section, since every render is named `storage_box-iso.png`. Fix: put the section in the file name.
- Wanted: the assembly's bbox to be the box's. Got: 404mm deep because of the hinge knuckles. Fix: a line in the hinge docs that the knuckles stand out 4mm past the back.

## Renders

- `docs/superpowers/practice/m2d/round-3/storage_box-1/out/storage_box-iso.png`
- `docs/superpowers/practice/m2d/round-3/storage_box-1/out/storage_box-front.png`
- `docs/superpowers/practice/m2d/round-3/storage_box-1/out/sec-hinge/storage_box-iso.png` (section yz:225, through a hinge)
- `docs/superpowers/practice/m2d/round-3/storage_box-1/out/sec-mid/storage_box-iso.png` (section yz:0)
- `docs/superpowers/practice/m2d/round-3/storage_box-1/out/sec-bottom/storage_box-iso.png` (section xy:14, through the bottom and the grooves)
- `docs/superpowers/practice/m2d/round-3/storage_box-1/out/sec-xz/storage_box-iso.png` (section xz:0)
- `docs/superpowers/practice/m2d/round-3/storage_box-1/out/sec-corner/storage_box-iso.png` (section xy:300)
