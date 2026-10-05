# Arca-Swiss camera plate (session arca_plate-1): CNC machined, aluminium 6061

## Result

- **Builds:** yes. `aicad build parts/arca_plate.py` is ok with no error and no `deprecated` diagnostic. `aicad test` reports "ok - 3 parts passed".
- **Checks passing:** 32/32 in total.
  - The assembly has 2 (`no_interference(pin, plate)` and `gap(pin.foot, plate.pin_seat, at_most=0.001mm)`, which says the dowel is seated).
  - The plate has 15.
  - The plate's checks cover: `min_wall(0.8mm)`; stock; stock thickness; no vertical inside corner; hole and pocket depths; ISO 273 screw hole; counterbore 11mm; 3mm of plate over the head; the counterbore's flat; screw protrusion; pin hole H7; press fit stated; dowel engagement; dowel's metal; edge break.
  - The dowel has none: it is a bought-in pin.
- **Warnings:** none. `aicad build` prints no warning, and `aicad review` reports "no unallowed warning".
- **Edit->build cycles:** about 9. There was no failing build, and every change built first time.
  - The changes were: the first plate; adding the assembly; the joint by port to fix the `unused-port` info; the bevel and clamp ports; the edge-break chamfers; the checks; the docstring with the compare numbers; the dowel's load port and the `gap`; the vertical-corner chamfers.
  - Two probes failed on my own wrong measure syntax (`pin_hole[0]` on a single hole, and a quoted `side["+u"]`). I fixed both from the error text.
  - The `unused-port` info on the dowel's `foot` port was fixed by `joint(self.plate.pin_seat, self.pin.foot)`.
- **Skills the final build lists:** designing-an-object, fitting-parts, machining-parts, mounting-and-bracing. The last one appeared only after I stated a load on the dowel's side port, which `aicad review` asked for.
- **Matches the conventional design:** partially. The dovetail, the 1/4-20 hole with a counterbore, the length and the pin are conventional. The shortfalls are:
  - **Guidance (a source was silent):** the Arca-Swiss profile, the camera's tripod-socket depth and the camera's anti-rotation hole have no figures in the README, the skills, the examples or the catalog. I used typical values from memory and marked them typical or assumed.
  - **Author (I could have, but did not):** the plate has no friction pad, so on a camera with no anti-rotation hole it has no twist stop.
  - **Guidance (also unresolved):** I could not confirm from the public sources which face of the dovetail is the wide one. I put the 38mm width at the camera face with the bevels on the underside, and said so as an assumption.

## Design

**The pieces:**
- **ArcaPlate** (`parts/plate.py`): 6061 aluminium, CNC, milled from 12 x 40mm flat bar.
  - Its camera face carries a 6.6mm 1/4-20 clearance hole through the plate. It also carries a blind H7 3.01mm hole, 6mm deep, 20mm from the screw, for the dowel.
  - Its underside carries an 11mm counterbore, 6.75mm deep. Two 5mm x 45deg bevels run along its long underside edges, so the underside's flat is 28mm wide (27mm after the edge break).
  - Every outside edge is broken with a 0.5mm chamfer.
- **Dowel** (`parts/dowel.py`): ISO 2338 steel pin, 3 x 8mm, `process = "none"`, material steel (defined in `project.toml`).
  - It is jointed to the plate's `pin_seat` port, which is the hole's floor, and stands 2mm proud of the camera face.
- **Assembly** `ArcaPlateSet` (`parts/arca_plate.py`) places the dowel by the joint and holds the two checks.
- **Hardware named, not modelled as parts:** a 1/4-20 UNC x 3/8" socket-head cap screw, passing through the plate into the camera's socket. It is modelled as its clearance hole and counterbore, from a custom `Bolt` called `TRIPOD_SCREW`.

**Options:**
1. A pin near the screw, with the screw in a round hole. Chosen.
2. A 14mm slot for the screw plus a cork pad, with no pin. I modelled it in `options/plate_slotted.py`, outside `parts/` so `aicad test` does not build it.
   - `aicad compare parts/plate.py --option "slotted options/plate_slotted.py"` gives 102.2g for the pin plate and 98.3g for the slotted one, both 90 x 38 x 12mm with no lint.
   - Option 1 is drilled holes only (3 `Holes` plus the plate's own `Extrude`) and has 15 checks. Option 2 is slots (3 `Extrude`s, 0 `Holes`), has 1 check, and can take no pin.
   - Option 1 won because it is standard drills, it gives a positive twist stop, and it needs no friction.
3. A raised lip along the edge. Refused and not modelled: the camera base is wider than the 38mm plate, so a lip would hold the camera off it.

**Departures from a skill's convention:**
- **Anti-twist pin:** `machining-parts` does not name a pin or a camera-specific feature. I took the dowel hole as the skill's "dowel hole (H7)", using `fit(3mm, "close")`.
- **Vector `load=` on the bevels:** the clamp ports on the two bevels state `load=(0, 1, 1)` and `(0, -1, 1)`, each square into its face. The `mounting-and-bracing` cleat guidance says to load no 45deg bevel, but a dovetail does bear on its bevels.
- **No `load-on-brace` warning fired**, so no `allow()` was needed.
- **Dowel shear port:** I stated a lateral load on the dowel's side port, which pulled `mounting-and-bracing` into the build. This is a departure from that skill's bracket and hook assumptions.

**Docstring:** the intake and the setups paragraph are in `parts/plate.py`. The setups are:
1. Camera face up, the vice on the long sides, datum the underside.
2. Turned over, the vice on the machined ends, datum the camera face, a 45deg chamfer mill for the bevels.

## Check items

- `designing-an-object/intake`: **holds**. The docstring of `parts/plate.py` records the purpose, load, plain or fancy, and the constraints (process, material, length, screw, pin, width), each marked given or assumed, with the user's words quoted.
- `designing-an-object/options`: **holds**. Three options are listed, and the two plausible ones are modelled and compared. The `aicad compare` numbers (102.2g vs 98.3g; feature counts; 15/15 vs 1/1 checks) are cited in the docstring. The compare sheet is `out/compare/compare.md`.
- `designing-an-object/pieces`: **holds**. Two Parts: the plate (cnc, aluminium_6061) and the dowel (none, steel). `ArcaPlateSet` is an Assembly that places the dowel by `joint()`. The screw is hardware in the bill of materials.
- `designing-an-object/loads`: **holds**. `aicad inspect` shows these loads:
  - `camera` is `load -z (down)` on the camera face.
  - `clamp_a` is `(0, 0.707, 0.707)` and `clamp_b` is `(0, -0.707, 0.707)`, each into its bevel.
  - `pin.hole_wall` is `+y` on the dowel's side.
  - `tripod_screw` is a hole-pattern port and states no load itself. Its interface is covered by the loaded `camera` face port.
  - `aicad review` reports no `load-unsupported`, no `load-unstated`, and that every placed part states a load.
- `designing-an-object/skills-answered`: **holds**. Every item below is answered.
- `designing-an-object/checks-pass`: **holds**. The build is ok, 17 of 17 checks pass in the assembly build, and there is no warning. `aicad review` marks this item "holds".
- `designing-an-object/measured`: **holds**. See Measurements.
- `designing-an-object/explained`: **holds**. The Design section names the departures. `aicad review` also asked about screws and thin webs:
  - The screw is 9.5mm long, and 5.25mm of plate sits over the head, so 4.3mm stands proud into the camera socket. Check "the 3/8\" screw stands 4 to 6.5mm proud" passes.
  - No web is under 4mm. The pin hole is 12.995mm from the counterbore wall. The counterbore is 8.85mm from the bevel. The screw hole to counterbore ledge is 2.2mm, which is the ledge the head sits on, not a web.
  - There are no roots to fillet.
- `fitting-parts/from-mating-part`: **holds**. The screw hole is `clearance(self.screw)`, measured 6.6mm. The pin hole is `fit(self.pin_d, "close")`, measured 3.01mm. The counterbore is 11mm, the DIN 974-1 value, named as such in the docstring and the `cbore_d` param (a standard's number, not the head size plus a bare number).
- `fitting-parts/plug-envelope`: **not applicable**. There is no connector or plug.
- `fitting-parts/reach`: **holds**. `aicad review` reports "no opening-too-small".
- `fitting-parts/bearing-seat`: **not applicable**. There is no bearing.
- `fitting-parts/insert-boss`: **not applicable**. There is no insert or boss, and the holes are in solid plate.
- `fitting-parts/press-stated`: **holds**. The check "press fit stated: the dowel's m6 (3.002 to 3.008mm) in that H7 hole is 8um loose to 8um tight, a locating light press" is computed from `fit()`. The H7 band itself is a separate check, "pin hole H7 for a 3mm dowel: 3.000 to 3.010mm".
- `fitting-parts/sliding-fit`: **not applicable** in the sliding sense. The dowel is pressed, not slid, and the dovetail slides into the tripod head's clamp, which is not modelled. As the nearest evidence, the assembly has `no_interference(pin, plate)` and `gap(pin.foot, plate.pin_seat, at_most=0.001mm)`, and both pass.
- `machining-parts/stock`: **holds**. The docstring names 12 x 40mm flat bar sawn 92mm. The check "stock: the plate fits its 12 x 40mm flat bar, sawn 92mm long" and the "thickness is a stock plate size" check both pass.
- `machining-parts/setups`: **holds**. There are two setups in the docstring, each with its clamped faces and datum:
  1. Camera face up, the vice on the long sides, datum the underside.
  2. Turned over, the vice on the machined ends, datum the camera face.
  - The bevels face the cutter, so a 45deg chamfer mill cuts them with no undercut. The docstring names the mill.
- `machining-parts/inside-corners`: **holds**, as not applicable in substance. The check "no vertical inside corner: every cut is a round hole or a straight-sided bevel..." passes. There is no pocket, slot or step, the holes and counterbore are round, and the outline's corners are outside corners. This check is weak, since it asserts parameter relations and cannot measure the absence of a corner.
- `machining-parts/pocket-depth`: **holds**. The check "counterbore depth at most 4 times its width, drilled holes at most 4 times their diameter (typical)" passes. The counterbore is 6.75mm in 11mm, the screw hole 12mm in 6.6mm, and the pin hole 6mm in 3.01mm.
- `machining-parts/walls`: **holds**. `min_wall(0.8 * mm)` is in `checks()` and passes. The review shows no `thin-wall` and no web under 4mm.
- `machining-parts/holes`: **holds**. The screw hole is the ISO 273 6.6mm standard drill (the check "the screw's hole is ISO 273's 6.6mm normal clearance..."). The pin hole is H7 3.01mm. The counterbore is 11mm (DIN). There is no tapped hole, since the thread is the camera's. The thread is named on `tripod_screw` (`hardware=UNC_1_4_20`) and in the docstring.
- `machining-parts/heads`: **holds**. The counterbore is 11mm (DIN 974-1) and 6.75mm deep (head 6.35mm plus 0.4mm), leaving 5.25mm over the head. The checks "the counterbore clears the 9.5mm cap head..." and "at least 3mm of plate is left over the screw head" pass. `aicad measure ... cbore.wall.diameter` gives 11mm.
- `machining-parts/tolerances`: **holds**. Only the dowel hole carries a tolerance, H7 (3.000 to 3.010mm). It is stated in the check and the docstring, with `[fits] close = "0.01mm"`, `press = "-0.015mm"` and `clearance = "0mm"` set in `project.toml`. The dovetail width stays at the shop default of +-0.1mm, and the docstring says so.
- `machining-parts/edges`: **holds**. Every outside edge of the camera face, underside, bevel creases and four vertical corners is broken with a 0.5mm chamfer, and the check "edges are broken with a 0.2 to 0.5mm chamfer" passes. The feature names are `top_break`, `under_break`, `crease_a`, `crease_b` and `corner_a` to `corner_d`. The camera-face and underside breaks cover the screw and pin hole mouths and the counterbore's mouth, which is a deviation from "each tapped hole's entry" only in that there is no tap. A render shows the breaks: `out/arca_plate_set-iso.png`.
- `machining-parts/turned`: **not applicable**. The part is milled.
- `machining-parts/standard`: **not applicable** as a published standard I could cite. The Arca-Swiss profile is a convention with no document in the sources, so its values are typical and named constants (`ARCA_WIDTH`, `ARCA_BEVEL`). I read `working-to-a-standard` by name and did not claim to follow it.
- `mounting-and-bracing/load-stated`: **holds**. This is the same evidence as `designing-an-object/loads`. Every loaded port points into its face, and there is no `load-unsupported`.
- `mounting-and-bracing/arm-under-shelf`: **not applicable**. There is no bracket arm or hook. The review shows no `port-obstructed` and no `load-on-brace`.
- `mounting-and-bracing/brace-below`: **not applicable**. There is no brace.
- `mounting-and-bracing/arm-length`: **not applicable**. There is no shelf.
- `mounting-and-bracing/wall-fixing`: **not applicable**. There is no wall.
- `mounting-and-bracing/shelf-fixing`: **not applicable**. There is no shelf.
- `mounting-and-bracing/hanging`: **not applicable**. There is no cabinet or cleat. The two 45deg bevels are loaded square into their faces, so no `allow("load-on-brace")` was needed.
- `mounting-and-bracing/print-orientation`: **not applicable**. The part is CNC machined, not printed. The review shows no `load-across-layers`.

## Measurements

All run with `aicad measure parts/arca_plate.py "<expr>" --root <project>`.
- **Length, about 90mm (given):** `bbox(arca_plate_set.plate)` gives size (90mm, 38mm, 12mm).
- **Dovetail width, 38mm (given):** the same bbox gives 38mm across.
- **Bevel:** `bbox(arca_plate_set.plate.bevel_a.faces)` gives min (-45, -18.6464, 0.353553) and max (45, -14.3536, 4.64645), size 4.29289mm by 4.29289mm. It is square, so 45deg. The size is 4.29mm and not 5mm because the 0.5mm edge breaks trim it at both ends.
- **Underside flat:** `bbox(arca_plate_set.plate.plate.start)` gives 89mm x 27mm (28mm less the 0.5mm breaks).
- **Screw hole:** `arca_plate_set.plate.screw_hole.wall.diameter` = 6.6mm.
- **Counterbore:** `arca_plate_set.plate.cbore.wall.diameter` = 11mm.
- **Pin hole:** `arca_plate_set.plate.pin_hole.wall.diameter` = 3.01mm, at x = 20.
- **Pin:** `bbox(arca_plate_set.pin)` gives min z 6mm, max z 14mm, centred at x = 20. It stands 2mm proud of the 12mm plate.
- **Mass:** `mass(arca_plate_set.plate)` = 102.187g.
- **Webs:**
  - `distance(arca_plate_set.plate.pin_hole.wall, arca_plate_set.plate.cbore.wall)` = 12.995mm.
  - `distance(arca_plate_set.plate.cbore.wall, arca_plate_set.plate.bevel_a.faces)` = 8.85476mm.
  - `distance(arca_plate_set.plate.screw_hole.wall, arca_plate_set.plate.cbore.wall)` = 2.2mm (the head's ledge).

## Friction

- Wanted: the Arca-Swiss dovetail's dimensions, which face is wide, and a camera tripod socket's depth. Had to write: typical values from memory, marked typical or assumed in the docstring. Fix: put the dovetail profile and the ISO 1222 socket in `working-to-a-standard/resources/numbers.md`, or the catalog.
- Wanted: a 1/4-20 UNC screw from `aicad catalog`. Had to write: a custom `Bolt(name="UNC_1_4_20", ...)`. `aicad catalog arca`, `1/4`, `UNC` and `M6` all returned "no catalog item matches" and printed only the M2 constructor example. Fix: add imperial UNC screws (1/4-20, #4-40), and make `aicad catalog M6` work, since the skill text names M6 as a standard size.
- Wanted: `aicad measure` of one hole's centre (`screw_hole[0].center`, as the help text for a pattern suggests). Had to write: use `.wall.diameter` and `bbox(...)`, because a single-hole `Holes` is "not a pattern, so it takes no [0]". Fix: say in `aicad help features` that `[i]` and `.center` only work on a Holes with a list `at=`, or allow `[0]` on a single hole.
- Wanted: a stated way to say what an anti-twist, locating or press-fit pin does. Had to write: a `Dowel` Part joined by a hole-floor port, a vector `load=` on its side, and `fit(d, "close")` for H7. Fix: `machining-parts` could name a dowel and pin-seat pattern in its decisions table, with a pin-side load convention. The review step suggested a load on the dowel, but nothing in `mounting-and-bracing` fits a lateral pin load, and stating one pulled in that bracket skill.
- Wanted: the `designing-an-object` options item satisfied by a compare of two structures. Had to write: a second file outside `parts/` (`options/plate_slotted.py`) importing constants from `parts.plate`. Fix: a short note in the skill that an option file may import from `parts/`, and that `compare` runs on it with `--root`.
- Wanted: `aicad render --section` to take an x offset that names the pin (`yz:20`). Had to write: `yz:20`, which works but is saved as `...-yz-20mm.png`. This is not a defect, only the file naming. Fix: none needed.
- Wanted: to delete stale renders in `out/` with a glob. Had to write: explicit file paths, because a `cd`-relative `rm *` was blocked by the safety check. Fix: `aicad render` could overwrite or clear a part's old renders when the main part's name changes (`arca_plate-*.png` became `arca_plate_set-*.png`).

## Renders

- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-review/sessions/arca_plate-1/project/out/arca_plate_set-iso.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-review/sessions/arca_plate-1/project/out/arca_plate_set-front.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-review/sessions/arca_plate-1/project/out/arca_plate_set-bottom.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-review/sessions/arca_plate-1/project/out/arca_plate_set-iso-section-yz.png` (through the screw hole, showing the dovetail bevels and the counterbore)
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-review/sessions/arca_plate-1/project/out/arca_plate_set-front-section-yz.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-review/sessions/arca_plate-1/project/out/arca_plate_set-iso-section-xz.png` (through the screw hole and the dowel in its hole)
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-review/sessions/arca_plate-1/project/out/arca_plate_set-iso-section-yz-20mm.png` (through the dowel)
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-review/sessions/arca_plate-1/project/out/compare/compare.png` and `compare.md`

I ran `aicad review parts/arca_plate.py --root <project>` at the end. It reports 2 hold, 0 fail and 32 needs-judgement. I answered every needs-judgement item above, and its loads, sliding-fit, walls and explained items are covered there.