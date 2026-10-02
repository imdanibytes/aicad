# Toy box (storage_box, attempt 1, round 1): none (furniture), plywood

## Result

- **Builds:** yes
- **Checks passing:** 25/25 (no_interference between every pair of boards, and each hinge against the back and the lid; the bottom's groove height; hinge set-in and leaf depth; outside size; the lid stay named; the lid on the walls' top). `uv run aicad test` passes.
- **Warnings:** none
- **Edit->build cycles:** 5 (1: `unassigned-feature`, an inline `Datum` in the hinge's pin, assigned to `self`, the message said so; 2: `abs()` of a Quantity raised a TypeError in a check, rewrote as a range comparison; 3: `.removed` is a measure path, not a Python attribute on a `Cut`, so replaced with `no_interference` and measured it with `aicad measure`; 4: hinge leaf 28mm hung over the inside of a 12mm wall, seen in a section render, narrowed to 15mm; 5: clean)
- **Skills the final build lists:** designing-an-object, making-joints
- **Matches the conventional design:** partially. The hinge is a bought-in part modelled as two stacked leaves and a pin (guidance gave no hinge part; the language is fine), and the lid stay, a convention for a children's toy box, is only named in the docstring and a `check()`: aicad has no stay part (the language, not modelled). Otherwise yes: rebated plywood corners, a bottom in grooves in all four walls, a flush lid on two mortised butt hinges.

## Design

Pieces, all `process = "none"`: `left`, `right`, `front`, `back` (12mm plywood walls, 388mm tall); `bottom` (12mm plywood, floats unglued in a 4mm groove in all four walls, 12mm up from the walls' bottom edge, 0.2mm clearance); `lid` (12mm plywood, 600 x 400, sits on the walls' top edges); two `Hinge` parts (steel, bought in, 50mm long, 1.5mm leaves, 6mm knuckle). Corners: the front and back boards (588mm) run into a 6mm rebate in each end board (400mm), `wood.rebate`, glued and pinned. The hinges sit in mortises 1.5mm deep in the back wall's top edge and the lid's underside (`Cut(self.back, by=self.hinges)`, `Cut(self.lid, by=self.hinges)`), 50mm in from each end; the knuckle stands on the back's outside face. The lid stay is bought in and not modelled.

Options: finger joints (a jig tears plywood), butt corners with screws (end grain), rebates (chosen, the plywood convention on the user's router). Lid: butt hinges (chosen, user asked for two hinges) against a piano hinge (the lid is at the 600mm limit). Departures from a skill's convention: none except the stay not being a part.

## Check items

- `designing-an-object/intake`: **holds**. The docstring of `parts/storage_box.py` lists purpose, load, size, material, tools, lid, looks, each marked given or assumed.
- `designing-an-object/options`: **holds**. The docstring lists corners (finger, butt, rebate) and hinges (butt, piano), chosen with reasons.
- `designing-an-object/pieces`: **holds**. One Part per board, a Hinge part twice, each with `process` and `material` (`Wall`, `Bottom`, `Lid`, `Hinge`); the `ToyBox` Assembly places them.
- `designing-an-object/loads`: **not applicable**. No port carries or is carried: the box stands on the floor and no part is mounted by a port; the lid's weight goes through the hinges (docstring).
- `designing-an-object/skills-answered`: **holds**. This section.
- `designing-an-object/checks-pass`: **holds**. `uv run aicad build parts/storage_box.py --root P`: `ok — 25 checks passed`, no warnings.
- `designing-an-object/measured`: **holds**. See Measurements.
- `designing-an-object/explained`: **holds**. Design section and Result's last line.
- `making-joints/corner-joint`: **holds**. Four `wood.rebate` calls (`rfl`, `rfr`, `rbl`, `rbr`) in `ToyBox.build`; no butt.
- `making-joints/plywood-corner`: **holds**. The corners are rebates in plywood.
- `making-joints/bottom-groove`: **holds**. `wood.groove` on front, back, left and right (`g_front` ... `g_right`), clearance 0.2mm, reason "floats, unglued". `aicad measure ... "bbox(toy_box.bottom)"` gives min (-292, -192, 12) max (292, 192, 24)mm.
- `making-joints/shelf-housed`: **not applicable**. No shelf.
- `making-joints/back-rebated`: **not applicable**. A box, not a carcass; the back wall is one of the four walls, joined by rebates.
- `making-joints/depth-limit`: **holds**. Rebate 6mm of 12 (half), groove 4mm of 12 (a third); the build has no `bad-joinery`.
- `making-joints/sliding-lid`: **not applicable**. The lid lifts on hinges, it does not slide.

## Measurements

- Outside 600 x 400 x 400mm, the lid included, hinge knuckles aside: `uv run aicad measure parts/storage_box.py "bbox(toy_box)" --root P` gives size (600, 406, 400)mm; the 6mm extra in y is the hinges' knuckle behind the back face. `bbox(toy_box.lid)`: (600, 400, 12)mm at z 388 to 400. The `check` "the outside is 600 x 400 x 400mm" also passes.
- 12mm plywood throughout: `bbox(toy_box.back)` size (588, 12, 388)mm; every board is a `T = 12mm` box.
- Hinge mortises: `toy_box.mortise_back.removed` = 1800mm³ and `toy_box.mortise_lid.removed` = 1800mm³, 900mm³ per hinge, each 50 x 12 x 1.5mm.

## Friction

- Wanted: to read a Cut's removed volume in a `check()`. Had to write: a measure on the command line. Fix: say in `help features` that `.removed` and the faces are measure paths only, or give `Cut` a Python-side value.
- Wanted: `abs(a - b) < tol` in a check. Had to write: `lo <= x <= hi`. Fix: `abs()` for Quantity, or a `close(a, b, tol)` helper in the README.
- Wanted: a hinge from the catalog (`aicad catalog hinge` finds nothing). Had to write: a Hinge Part from two boxes and a Cylinder. Fix: catalog hinges, a lid stay and a `Plug`-like hinge mortise tool.
- Wanted: a lid stay as hardware. Had to write: a `check("... named here, not modelled", True)`, which proves nothing. Fix: a stay part, or a check helper for named bought-in hardware.
- Wanted: a cylinder along x. Had to write: an `Extrude` of a circle on an assigned `Datum.frame(normal="+x")` (an inline Datum is refused with `unassigned-feature`). Fix: the README's Datum line could say to assign it, as the loft section does.
- Wanted: `--section z:200`. Got: `bad-render-args`, planes are `xy`, `yz`, `xz`. Fix: the render error already says so; `render --help` could list them.
- Render with `--section` overwrites `out/toy_box-front.png` unless `--out` is given. Fix: name the section in the file name.

## Renders

- `docs/superpowers/practice/m2d/round-1/storage_box-1/out/toy_box-iso.png`
- `docs/superpowers/practice/m2d/round-1/storage_box-1/out/toy_box-front.png`
- `docs/superpowers/practice/m2d/round-1/storage_box-1/out/toy_box-back.png`
- `docs/superpowers/practice/m2d/round-1/storage_box-1/out/sec-hinge/toy_box-iso.png` (section yz:-225, through a hinge)
- `docs/superpowers/practice/m2d/round-1/storage_box-1/out/sec-corner/toy_box-iso.png` and `toy_box-front.png` (section xz:0)
- `docs/superpowers/practice/m2d/round-1/storage_box-1/out/sec-xy/toy_box-top.png` (section xy:200, the four rebated corners)
- `docs/superpowers/practice/m2d/round-1/storage_box-1/out/sec-groove/toy_box-top.png` (section xy:6)
