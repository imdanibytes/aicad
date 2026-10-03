# Spice rack (spice_rack, attempt 1, round 2): none (furniture), pine with a 12mm plywood back

## Result

- **Builds:** yes
- **Checks passing:** 85/85 (no_interference between every pair of boards, strips and jars; gap() for the end jars to the sides, every jar's headroom, every jar to its rail; three check() rules); `uv run aicad test` passes
- **Warnings:** none (no unused-port info either, after the cycles below)
- **Edit->build cycles:** 5. (1) first build clean, 65 checks, but 20 unused-port infos from jar and shelf ports; (2) loop the gap() checks over every jar and drop a trivially true check; (3) an `allow("unused-port", on=self.bottom.underside)` in the assembly was refused as `bad-allow` (an allow must be in the owning part), found from the error text; (4) replaced it with an `UpperShelf` subclass that alone has the underside port; (5) docstring wording only.
- **Skills the final build lists:** designing-an-object, making-joints, mounting-and-bracing
- **Matches the conventional design:** yes. A pine carcass (two sides; top and bottom in rebates; middle shelf in dados; 12mm plywood back in rebates), a front rail on each shelf flush with the sides' front edge in a rebate, hung on a French cleat with anchors named for plasterboard.

## Design

Pieces (all `process = "none"`; the project default is pine, the back overrides to plywood, the jars to glass):
- `left`, `right` sides (pine, 12 x 75 x 256): carry everything; joined by rebate/dado/rebate cuts.
- `bottom`, `top` boards (pine, 302 x 63 x 12): each in a rebate across each side's end.
- `middle` shelf (pine, 298 x 63 x 12): in a dado in each side.
- `rail_low`, `rail_high` (pine, 302 x 12 x 15): flush with the sides' front edge, in a rebate in each side, glued down onto their shelf.
- `back` (plywood, 302 x 12 x 256): in a rebate along each side's back edge.
- `wall_strip`, `cab_strip` (pine, 200 x 12 x 40): a French cleat. The wall strip is screwed to the plasterboard through four M4 holes (rated anchors named in the docstring); the cabinet strip is glued and screwed to the back's rear face and nests on the wall strip's bevel.
- twelve `Jar`s (bought in, glass, 45 x 90): stand on the shelves behind the rails; there to measure fit and lift.

Options: (1) the carcass chosen; (2) an open frame butt-jointed and screwed to the wall through a thin back (weak corners, screws pull out of plasterboard); (3) a hanging rail across the back. Chosen 1, with a cleat, because it spreads the load over four anchors and lets the rack lift off.

Departures: the cleat's two strips are placed with `.at()`, not `joint()`, because the nested bevel is not a port (neither bevel is ported, as the skill says). The `top` board's shelf port states `load="down"` though nothing stands on it (it shares the `Shelf` class; the load is real only on bottom and middle). mounting-and-bracing's bracket items (arm length, brace, shelf fixing) are for shelf brackets, so not applicable. 12mm sides and 12mm plywood back are assumed, not given.

## Check items

- `designing-an-object/intake`: **holds**. Docstring, each line marked given or assumed.
- `designing-an-object/options`: **holds**. Docstring lists three options, chosen 1, and why.
- `designing-an-object/pieces`: **holds**. One Part per board, strip, rail, back and jar; process from the project (`none`), material per part (`aicad inspect`); the `SpiceRack` Assembly places them.
- `designing-an-object/loads`: **holds**. `aicad inspect` shows loads on bottom.top, middle.top, top.top (down), wall_strip.wall (up), cab_strip.cabinet (down). The hole pattern on the wall strip has no load; the same interface's face port is `wall_strip.wall` (up).
- `designing-an-object/skills-answered`: **holds**. This section.
- `designing-an-object/checks-pass`: **holds**. `aicad build`: ok, 85 checks passed, no warnings; `aicad test` ok.
- `designing-an-object/measured`: **holds**. See Measurements.
- `designing-an-object/explained`: **holds**. Design, departures paragraph.
- `making-joints/corner-joint`: **holds**. Every carcass corner is `wood.rebate` (top_l, top_r, bottom_l, bottom_r); no butt.
- `making-joints/plywood-corner`: **holds**. The plywood back meets the sides in `wood.rebate` (back_l, back_r); the other corners are pine.
- `making-joints/bottom-groove`: **not applicable**. No box bottom: the bottom is a fixed shelf-board in rebates, glued, carrying the jars; no unglued floating panel.
- `making-joints/shelf-housed`: **holds**. The middle shelf is in `wood.dado` in each side (mid_l, mid_r); top and bottom sit in rebates across the side ends (named, as the casework convention says).
- `making-joints/back-rebated`: **holds**. `back_l`, `back_r` are `wood.rebate(side, back)`; section `out/section-xz-45/spice_rack-iso.png`.
- `making-joints/depth-limit`: **holds**. Build has no bad-joinery error; rebates 6mm in 12mm (half), dado 4mm (a third).
- `making-joints/sliding-lid`: **not applicable**. No sliding lid.
- `making-joints/hinged-lid`: **not applicable**. No lid.
- `mounting-and-bracing/load-stated`: **holds**. Ports with `load=` listed under loads above (`aicad inspect`).
- `mounting-and-bracing/arm-under-shelf`: **not applicable** as a bracket; for the shelves, the loaded port is each shelf's flat top and nothing stands on it as a lint (no port-obstructed, no load-on-brace in the build); the rails are stood on the shelf edge, not over the port (see friction).
- `mounting-and-bracing/brace-below`: **not applicable**. No bracket; hung on a cleat.
- `mounting-and-bracing/arm-length`: **not applicable**. No bracket arm.
- `mounting-and-bracing/wall-fixing`: **holds**. Four screw holes in the wall strip (`Holes` pattern at +-70mm, 8mm and 22mm up; the top is 6mm below the wall face's top, check "the cleat's wall strip top screw is within 15mm..."), into plasterboard anchors named in the docstring (stud positions unknown).
- `mounting-and-bracing/shelf-fixing`: **not applicable**. No shelf on a bracket; the rack's shelves are in dados/rebates.
- `mounting-and-bracing/hanging`: **holds**. Cleat: `WallStrip` profile low at the wall, high at the front, bevel rise = its thickness (12 over 12, line 5 of its path, section `out/section-yz0/spice_rack-right.png` shows it nested); wall face `load="up"`, cabinet strip's flat face `load="down"`, no port on either bevel. `no_interference(wall_strip, cab_strip)` passes.
- `mounting-and-bracing/print-orientation`: **not applicable**. Wood, not printed.

## Measurements

The user gave: 12 jars, 45 x 90mm, two shelves of six, a rail along the front.
- Outside: `aicad measure parts/spice_rack.py "bbox(spice_rack)" --root P` = 314 x 87 x 256mm (87 includes the 12mm cleat depth).
- Jar: `bbox(spice_rack.jar_0_0)` = 45 x 45 x 90mm.
- Six jars across: `distance(spice_rack.left.inside, spice_rack.right.inside)` = 290mm (48.3mm per jar; end jar to side `distance(spice_rack.jar_0_0.wall, spice_rack.left.inside)` = 1.67mm).
- Headroom: `distance(spice_rack.jar_0_0.crown, spice_rack.middle.underside)` = 20mm, at least the rail's 15mm (jar lifts over the rail); `bbox(spice_rack.rail_low)` = 302 x 12 x 15mm.
- Jar to rail: `distance(spice_rack.jar_0_0.wall, spice_rack.rail_low.inside)` = 1.5mm.
- Wall strip: `bbox(spice_rack.wall_strip)` = 200 x 12 x 40mm.

## Friction

- Wanted: to say a face carries a load and also place a rail on it without a lint. Had to write: nothing, no lint fired for the rail on the shelf; I could not tell whether `port-obstructed` counts a rail standing at the front edge as covering the port (it did not fire). Fix: say in mounting-and-bracing whether a rail on a loaded shelf top is expected to fire.
- Wanted: an `allow()` for an unused port from the assembly. Had to write: a subclass without the port (the allow must be in the owning part, found only from the error). Fix: the lints help or the allow's line in designing-an-object could say an allow goes in the owning part's build().
- Wanted: a cleat helper or a single call to place the cabinet strip on the wall strip's bevel. Had to write: z arithmetic (`strip_z + h - CLEAT`) and a hand-rotated profile. Fix: a worked cabinet-strip profile in mounting-and-bracing resources (the wall strip's is given, the turned-over one is not).
- Wanted: to port the nested bevel contact and measure it. Had to write: only `no_interference` and a section render. Fix: none needed; the skill says do not port the bevel, but nothing measures that the two bevels coincide.
- Wanted: `aicad render --section` to keep its file names apart. Had to write: one `--out` directory per section, since each section overwrites `spice_rack-iso.png`. Fix: put the plane in the file name.
- Wanted: the rack's bare jars as a pattern. Had to write: a loop of `setattr` jars (the part-pattern API for `.at_each` is not documented for plain positions in the sources I may read).

## Renders

- `docs/superpowers/practice/m2d/round-2/spice_rack-1/out/spice_rack-iso.png`
- `docs/superpowers/practice/m2d/round-2/spice_rack-1/out/spice_rack-front.png`
- `docs/superpowers/practice/m2d/round-2/spice_rack-1/out/spice_rack-back.png`
- `docs/superpowers/practice/m2d/round-2/spice_rack-1/out/spice_rack-top.png`
- `docs/superpowers/practice/m2d/round-2/spice_rack-1/out/section-yz0/spice_rack-right.png` (through the cleat, rails and back)
- `docs/superpowers/practice/m2d/round-2/spice_rack-1/out/section-yz-jar/spice_rack-right.png`
- `docs/superpowers/practice/m2d/round-2/spice_rack-1/out/section-xz-45/spice_rack-iso.png` (through the back's rebates and the dados)
- `docs/superpowers/practice/m2d/round-2/spice_rack-1/out/section-xz-front/spice_rack-iso.png` (through the front rails' rebates)
