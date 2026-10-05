# Arca-Swiss camera plate (session arca_plate-2): CNC, aluminium 6061

## Result

- **Builds:** yes. `aicad build parts/arca_plate.py` gives "ok — 13 checks passed" with no diagnostics. `aicad test` on the project passes (1 part).
- **Checks passing:** 13/13 (stock, dovetail, hole, counterbore, pin and min_wall checks on the plate, plus the pin's protrusion on the assembly).
- **Warnings:** none.
- **Edit->build cycles:** about 15. Four were real failures:
  - unassigned-feature: an inline `Datum.frame` in `.on()`. The diagnostic text gave the fix.
  - bad-feature-args: `Chamfer(edges_of=[list])`. Only one face is accepted. I used `edges_between` pairs.
  - bad-feature-args: a list of features. The help's `self.add(name, node)` idiom fixed it.
  - bad-port: `port(..., self.slot, hardware=...)`. A port cannot take a slot Extrude, so I changed the design.
  - The later cycles were docstring and check edits, plus one temporary `CUTTER=6mm` edit to break-test a check, then reverted.
- **Skills the final build lists:** designing-an-object, fitting-parts, machining-parts, reviewing-a-design.
- **Matches the conventional design:** partially.
  - It has the 38mm Arca dovetail with 45deg bevels, a 1/4-20 counterbored hole and an anti-twist dowel pin.
  - The pin only stops twist if the camera has a locating hole. I assumed one, 25mm from the socket. That is my assumption, not something the user said.
  - I had no source for the Arca-Swiss dimensions (38mm, 45deg, bevel 4mm, flank 8mm). The README, skills and catalog are silent on it, so they are marked "typical, assumed". This is a guidance gap.

## Design

- **Plate** (cnc, 6061 aluminium). 90 x 38 x 12mm, cut from 38 x 12mm flat bar.
  - The profile is a dovetail: 38mm wide at the bottom, an 8mm vertical flank, then a 4mm 45deg bevel narrowing to a 30mm seat.
  - The 6.6mm screw hole (`clearance(UNC_QUARTER)`) is counterbored from the underside, 10.5mm wide and 6.75mm deep, so the screw head sits 0.4mm below the clamp face.
  - A 2.985mm blind hole, 6mm deep, sits 25mm from the screw (`fit(3mm,"press")`).
  - Every outside edge and hole mouth has a 0.3mm chamfer.
  - Ports: `camera` (seat, load down), `clamp` (underside, load up), `tripod_screw` (hole pattern, hardware UNC_QUARTER).
- **Pin** (process none, steel). A 3 x 8mm dowel, 6mm pressed in and 2mm proud, placed by `.at()` in the `ArcaPlate` Assembly.
- **Bought in, in the docstring's bill of materials only:** the 1/4-20 x 10mm cap screw, modelled by its head and clearance, and the flat bar stock.
- **Options.**
  1. A slotted plate with a 3mm lip along one edge, modelled in `options/arca_plate_lip.py`. `aicad compare` shows 90 x 38 x 15mm, 93.9g and 1 part, against 90 x 38 x 14mm, 105.1g and 2 parts for the pin plate. Both build with no lint and pass all their checks.
  - Its numbers favour the lip. Its geometry loses: a lip at the plate edge stands under a camera base wider than the 30mm seat, so the base rests on the lip. A slot also lets the plate slide against any pin.
  2. The pin plate (chosen). It is camera-specific, with a fixed round hole in the middle (assumed) and a 25mm lever against twist.
- **Departures from convention.**
  - `machining-parts` asks for dog-bone or cutter-radius pocket corners. The plate has no pocket, only a round counterbore, so none are needed.
  - The counterbore is 10.5mm across, not a DIN 974-1 size, because that table has no 1/4in row.
  - The pin's N7 band for 3mm is from memory (typical), not from a source.

## Check items

- `designing-an-object/intake`: **holds**. The docstring lists each item as given or assumed: purpose, load, twist, length, process, dovetail, fixing and camera.
- `designing-an-object/options`: **holds**. Two options are in the docstring and the lip one is modelled. The why cites `aicad compare parts/arca_plate.py --option "lip options/arca_plate_lip.py"` (14mm vs 15mm, 105.1g vs 93.9g).
- `designing-an-object/pieces`: **holds**. Plate is cnc aluminium_6061 and Pin is process none, steel; both are placed by the `ArcaPlate` Assembly.
- `designing-an-object/loads`: **holds**. `aicad inspect` shows `camera` load -z (down) and `clamp` load +z (up). The screw is a hole-pattern port with no load. The build has no load-unsupported warning.
- `designing-an-object/skills-answered`: **holds**. Every item of every listed skill is answered here.
- `designing-an-object/checks-pass`: **holds**. `aicad build` gives ok with 13 checks passed and no warnings.
- `designing-an-object/measured`: **holds**. See Measurements.
- `designing-an-object/explained`: **holds**. Departures are in Design above.
- `fitting-parts/from-mating-part`: **holds**.
  - The screw hole is `clearance(UNC_QUARTER)`; measured `arca_plate.plate.screw_hole.wall.diameter` = 6.6mm.
  - The pin hole is `fit(pin_d,"press")`; measured `pin_hole.wall.diameter` = 2.985mm.
  - The counterbore is sized from the head (9.5mm head, 10.5mm bore).
- `fitting-parts/plug-envelope`: **not applicable**. There is no connector.
- `fitting-parts/reach`: **not applicable**. There is no plug, and the build has no opening-too-small warning.
- `fitting-parts/bearing-seat`: **not applicable**. There is no bearing.
- `fitting-parts/insert-boss`: **not applicable**. There is no insert or boss.
- `fitting-parts/press-stated`: **holds**. The check "the pin's press fit: 4 to 16um of interference on the 3mm dowel (N7, typical)" computes 3mm minus `fit(3mm,"press")`, which is 15um. It fails if the fit moves out of the band.
- `fitting-parts/sliding-fit`: **not applicable**. Nothing slides or drops in; the pin is pressed.
- `machining-parts/stock`: **holds**.
  - The docstring names a 38 x 12mm bar, 94mm long.
  - The checks "the plate fits the 38 x 12mm bar, 94mm long, with 2mm an end to face" and "the 12mm thickness is a stock bar size" cover it.
  - With `height=10mm` and `length=96mm` the stock check failed, as it should.
- `machining-parts/setups`: **holds**. The docstring gives two setups with clamped faces, datums and features.
  - **Setup 1:** vice on the flanks, underside datum. Bevels with a 45deg chamfer mill (they face up and out, so no undercut), the pin hole drilled then reamed, and the ends faced.
  - **Setup 2:** turned over in soft jaws, underside datum. Counterbore and screw hole.
- `machining-parts/inside-corners`: **holds**. There is no pocket or step, only a round counterbore. The check "inside corners: the counterbore's radius is at least 1.3 times the 5mm cutter's..." passes (5.25mm against 3.25mm). Setting `CUTTER=6mm` made the slot version of this check fail, which shows the rule can bite.
- `machining-parts/pocket-depth`: **holds**. The check "pocket depth: the counterbore is 4 times its diameter deep at most, the hole likewise" passes (6.75mm in 10.5mm, 5.25mm in 6.6mm). The pin-hole check keeps it at 1.5 to 2 times its diameter (6mm in 3mm). The pocket-depth margin, 6.75mm against 42mm, is wide, so no sensible `-o` breaks it; the margin is by design.
- `machining-parts/walls`: **holds**. `min_wall(0.8mm)` is in `checks()`. Measured wall under the counterbore: `distance(cbore.bottom, body.side[seat])` = 5.25mm. Counterbore wall to the right flank is 13.75mm and to the left bevel 11.16mm. Pin hole to plate end is 18.5mm, to the bevel 13.7mm, and 6mm of plate under its floor.
- `machining-parts/holes`: **holds**.
  - Hole sizes: 6.6mm is the ISO-273-style medium clearance for 1/4in. The 2.985mm pin hole is drilled 2.8mm and reamed, a fit-driven size.
  - Thread: it is the camera's, so nothing is tapped. The thread is named in the docstring and on the port (`hardware=UNC_QUARTER`).
- `machining-parts/heads`: **holds**. 10.5mm bore against a 9.5mm head, 0.4mm deeper than the 6.35mm head, over 5.25mm of plate. The check "the counterbore takes the 9.5mm head, 0.4mm deeper than it, over 3mm or more of plate" fails at `cbore_d=9mm`. It is not a DIN 974-1 size (no 1/4in row there).
- `machining-parts/tolerances`: **holds**. Only the dowel fit is tighter than default: `[fits] press` is -0.015mm in project.toml, stated in a check and the docstring. Nothing else is toleranced.
- `machining-parts/edges`: **holds**. 0.3mm chamfers on every outside edge, both ends and the three hole mouths. They are visible in `out/arca_plate-iso.png`.
- `machining-parts/turned`: **not applicable**. The plate is milled.
- `machining-parts/standard`: **not applicable**, with a caveat. The Arca-Swiss dovetail is a de facto standard with no document in the sources. I read `working-to-a-standard` by name, but no tables for it exist. Its sizes are marked "typical, assumed" and the check "dovetail: 38mm across at its widest and 45deg sloped" is in `checks()`.
- `reviewing-a-design/intake`: **holds**. I re-read the user's words against the docstring. They gave "mustn't twist" and "about 90mm"; the docstring gives the pin and a 90mm plate. The lip option is one the user's words leave open. The screw's sizes are marked typical ASME B18.3 because the catalog has no 1/4in size. The camera socket depth and the camera's pin hole are assumptions, flagged for the user to verify.
- `reviewing-a-design/views`: **holds**. Rendered and looked at:
  - `out/arca_plate-iso.png`: pin and seat.
  - `out/arca_plate-front.png`: side profile.
  - `out/arca_plate-front-section-xz.png`: the length section through counterbore, screw hole and pin.
  - `out/arca_plate-right-section-yz.png`: the dovetail with counterbore and hole at x=0.
  - `out/arca_plate-right-section-yz-25mm.png`: the dovetail with the pin at x=25.
  - `out/arca_plate-top.png`: the top view.
- `reviewing-a-design/sizes`: **holds**. See Measurements; walls were measured between features.
- `reviewing-a-design/evidence`: **holds**.
  - Every item above has a check, measure, render or code line.
  - Screw end to end: the head seat is a 1.95mm annulus at z=6.75 (`distance(screw_hole.wall, cbore.wall)`), with a bearing ring of 1.45mm. It passes through 5.25mm of plate and then 4.75mm of the 10mm screw reaches into the camera socket.
  - A real gap: no datasheet backs the camera socket depth or pin hole.
- `reviewing-a-design/break-checks`: **holds**. Tried with `-o arca_plate.plate.X=`:
  - `pin_depth=4mm` fails the pin-depth check.
  - `pin_x=40mm` fails the plate-round-the-pin check.
  - `pin_x=10mm` fails the lever check.
  - `height=10mm` fails the stock and pin-hole checks.
  - `cbore_d=9mm` fails the head check.
  - `width=36mm` fails the dovetail check.
  - `length=96mm` fails the stock check.
  - `cbore_d=12mm` still passes; that is correct, a bigger bore is still fine.
  - The inside-corner and pocket-depth checks have wide margins, so no sensible `-o` breaks them (the inside-corner check was broken by editing the cutter constant, see above).
- `reviewing-a-design/objections`: **holds**, with one left open.
  - Made: two setups, as above.
  - Installed: the plate slides into the clamp's V on its dovetail; a hex key reaches the screw from below, with the plate off the head. The camera pin and screw reach the camera's holes along z.
  - Used: the camera's weight goes down through the seat and the clamp holds it up through the bevels.
  - **Open:** if the camera has no pin hole, the plate can still rotate on the one screw. I did not model a cork pad.
  - Objection answered: a lip is the usual alternative for twist, but it fails for a camera wider than the plate.

## Measurements

- Length 90mm: `aicad measure parts/arca_plate.py "bbox(arca_plate.plate)"` gives size (90mm, 38mm, 12mm). `"distance(arca_plate.plate.body.start, arca_plate.plate.body.end)"` = 90mm.
- Dovetail 38mm: `"distance(arca_plate.plate.body.side[flank_l], arca_plate.plate.body.side[flank_r])"` = 38mm.
- Bevel angle 45deg: `"angle(arca_plate.plate.body.side[bevel_r], arca_plate.plate.body.side[seat])"` = 45deg.
- Assembly height with pin 14mm: `"bbox(arca_plate)"` gives size (90mm, 38mm, 14mm), so the pin stands 2mm above the 12mm seat.
- 1/4in screw hole 6.6mm: `"arca_plate.plate.screw_hole.wall.diameter"` = 6.6mm.
- Counterbore 10.5mm: `"arca_plate.plate.cbore.wall.diameter"` = 10.5mm. Depth: `"arca_plate.plate.cbore.bottom.center"` gives z=6.75mm.
- Pin hole 2.985mm: `"arca_plate.plate.pin_hole.wall.diameter"` = 2.985mm. Position: `"arca_plate.plate.pin_hole.wall.center"` = (25mm, 0mm, 8.85mm). Pin: `"bbox(arca_plate.pin)"` = 23.5 to 26.5 in x, z 6 to 14.
- Mass: plate 104.66g and pin 0.44g (`mass(arca_plate.plate)`, `mass(arca_plate.pin)`).

## Friction

- Wanted: a `port("tripod_screw", slot_feature, hardware=bolt)` on a milled slot, so a slot has a fastener port and the fitting-parts lints read it. Had to write: a round hole for a `Holes` port, dropping the slot. Fix: let `port()` take a slot/Extrude cut, or ship a `Slot` feature that `Holes` ports can read.
- Wanted: a one-call edge break on every edge of a body. Had to write: `Chamfer(edges_of=...)` takes one face only, so I used one `Chamfer(edges_between=(a, b))` per convex edge through `self.add(...)`, plus the ends and hole mouths separately (a 15-line loop). Fix: let `edges_of` accept a list of faces, or add an `edges="all"` option.
- Wanted: the Arca-Swiss dovetail's actual dimensions and the `standard` item's tables. Had to write: typical sizes (38mm, 45deg, bevel 4mm, flank 8mm) marked assumed. Fix: a camera-plate entry in `working-to-a-standard/resources/numbers.md`. The skill also says "no build lists it", so a build never prompts it.
- Wanted: a catalog entry for 1/4in-20 UNC and for a dowel pin (`aicad catalog UNC/arca/dowel/pin/steel` all returned nothing). Had to write: a custom `Bolt(...)` and a hand-made `Pin` Part. Fix: add imperial (UNC) sizes and dowels to the catalog.
- Wanted: an `-o` override that reaches an Assembly child's param (`-o plate.pin_x=` gave unknown-param, a dotted path `arca_plate.plate.pin_x` is required). Had to write: the full dotted path. Fix: say so in `aicad build --help`, or accept `child.param`.
- Wanted: a counterbore narrower than its clearance slot to be an error with a clear reason. `-o cbore_w=6mm` reported `no-effect` (tool inside the slot). Fix: none needed; it was correct, but it hid the inside-corner break test.
- Wanted: a check that measures the model (e.g. pin-to-counterbore distance) inside `checks()`. Had to write: param arithmetic in `check()` (`gap`/`no_interference` are for Assembly faces and the README does not show a part-level distance check). Fix: show how to use `gap()` between a part's own features in the machining example.
- Wanted: to know whether a pressed pin overlapping its hole by 15um is fine. `no_interference(pin, plate)` would fail on the overlap. Had to write: the interference as a `check()` (fitting-parts says aicad has no press-fit check). Fix: an interference-aware `fits(pin, in_hole=...)`.

## Renders

- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-reviewer/sessions/arca_plate-2/project/out/arca_plate-iso.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-reviewer/sessions/arca_plate-2/project/out/arca_plate-front.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-reviewer/sessions/arca_plate-2/project/out/arca_plate-front-section-xz.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-reviewer/sessions/arca_plate-2/project/out/arca_plate-right-section-yz.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-reviewer/sessions/arca_plate-2/project/out/arca_plate-right-section-yz-25mm.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-reviewer/sessions/arca_plate-2/project/out/arca_plate-top.png`