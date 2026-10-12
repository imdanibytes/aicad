# Plotter after-probe 3 (A1): report

Project: `docs/superpowers/practice/plotter-probe-after3/project/` (files: `parts/plotter.py`, `lib/axis.py`, `lib/controller.py`, `project.toml`). All paths below are relative to it. Nothing outside it was changed, nothing was committed.

## 1. What I built

**An A4 pen plotter, 548 x 463 x 218mm, drawing area 290 x 205mm** (X x Y; the sheet is fed landscape, 297 along X; the brief's "at least 200 x 280" is met as 280 along X, 200 along Y). Two NEMA 17 on GT2 6mm belts with 20T pulleys, 8mm rods with LM8UU, an SG90 lifting a Ø8 to 12mm pen 4.82mm (3mm at about 20deg of the horn: my arithmetic from the model's own horn formula), printed pieces in PETG (ASA for the X gantry's motor plate and posts and the Y motor bridge: see the departure below), a 10mm base in nine tiles on sixteen rubber feet, a 60 x 55mm controller on four standoffs under a printed cover.

- **Final `aicad build parts/plotter.py`:** `ok — 192 checks passed, 2 info` (the two infos are the pen sleeve's unused grub-screw ports; every warning is allowed narrowly with its reason). Full list: `out/build-final.txt` (`--checks`).
- **`aicad test`:** `parts/plotter.py  ok — 192 checks passed, 2 info` / `ok — 1 part passed`.
- **Build time of the final assembly:** cold 68 to 88s (the last cold build, after a docstring-only edit: 88s; there is no incremental build: any edit rebuilds everything), cached 1.0s (the cache is keyed on the files' content: reverting an edit gave the cached result back). No single command ran over 2 minutes (longest: `aicad compare` of two options, 69s; `render -o ...` pose, 76s).
- **Call counts (rough):** about 130 tool calls in all; about 115 ran aicad: roughly 60 for discovery (`--help`, `help` topics, `skill`, `catalog` queries) and 55 for build, measure, compare, render, export, inspect and test (about 20 of those were cold builds while iterating). I read `examples/plotter` (plotter.py and lib/axis.py) because the building-mechanisms skill points to it; I read nothing under `src/` (an `aicad inspect` crash printed a traceback naming `src/aicad/actions.py`; I did not open it).

### How I structured it, and why

Sub-assemblies, not a flat model. `lib/axis.py` has one `BeltAxis` Assembly (rods in two end blocks, a motor bridge, an idler on a locked tensioner, a carriage on four LM8UU, the belt declared with `mech.Belt`), built once in its own frame and subclassed twice: `PenAxis` (X: the carriage carries an SG90 pen lift) and `BedAxis` (Y: the carriage carries a deck and the paper bed). `parts/plotter.py` places X as a fixed gantry and Y turned 90deg under it, over a `Base` that `fdm.split` cuts into nine tiles, plus the controller (`lib/controller.py`). Reasons: the skill says a plotter is one belt-axis class placed twice; each axis is checked once in its own frame (its drive, rods' sag, screws, tensioner, pen lift, all measured in place), exports `travel`, `belt`, `carriage` and the parts the machine checks as ports, and the machine keeps only what meets both axes (the rectangle sweep, the screws under the other axis' carriage, `holds` through the tiles, the base's seams). A flat model would have repeated about 60 parts' placements and the checks twice.

**Kinematics: a fixed gantry on X over a moving bed on Y.** Why: both motors and belts stay still; one belt in the bed's middle pulls the bed square on two rods (a gantry driven from one side racks, or needs a second motor or a cross-shaft). `mech.turns` is documented for a rectangle of two independent slides; I found no way to express (and did not try) a Slide carried by a Slide, so a moving gantry (X riding the Y carriage) was not modelled (stuck point 2). The price is the footprint (the bed's travel plus the bed). I put the **long side of the sheet along the fixed gantry** (X 290mm) so the moving bed's rods stay short (Y 205mm, 329mm rods, sag 0.037mm against 0.057mm on the 414mm X rods).

**Guides: 8mm steel rods with LM8UU, not MGN12.** Why: the bearings' shouldered press pockets, the rods' fixed-and-floating seats, `mech.sag` and the belt's frame rule are checks aicad has for them; they cost least and need no machined flat. MGN12 rails are stiffer but aicad places them without a sag or stiffness check, and I did not model that option (stuck point 4).

**Belts, not lead screws:** horizontal fast axes; a 20T pulley moves 40mm a turn (0.2mm per full step, 12.5um at 1/16: my arithmetic, not an aicad check). **Base:** a full plate was modelled too; the chosen base has lightening windows in the four tiles that carry no tower. `aicad compare`: windowed 6019.4g, solid 6800.8g, both 179/179 checks at the time (`out/compare/compare.md`, `compare.png`; the mass is solid PETG at 1.27g/cm3, a print at 20% infill is lighter).

**Layout (mm):** world x, y, z up, base top at z 0. Gantry frame at (-16, -40, 72.5) so the pen is over (0, 0) and its z 0 is the paper's level; bed axis frame at (0, -28, 0) turned 90deg. The 28mm shift is forced by the base's seams (a straight seam must pass between the gantry's feet and the bed axis' end-block feet; stuck point 1). Base 548 x 463 x 10mm cut at x -100 and 70, y -114 and 46, every lap 16mm and 6mm or more clear of a tower's foot; nine tiles, the largest 202 x 176mm with its laps (measured: `bbox(plotter.base_0_1)`), inside the 220 x 220mm bed. The 220 x 300 x 4mm paper bed sits 28mm toward +y of its carriage so the sheet is centred on the pen's reach. Measured with `-o x_travel=+-145mm`: the pen at x +-145, y 0; with `-o y_travel=+-102.5mm` the bed's edge is at y -7.5 / +7.5, so the pen reaches to 2.5mm of the sheet's edge at each end (205 of 210mm).

### Bought-in parts

| part | qty | dimensions used | where each number came from |
|---|---|---|---|
| NEMA 17 stepper, 40mm body | 2 | flange 42.3, bolts 31 square, pilot 22 x 2, shaft Ø5 x 24 (flat 4.5 x 15), M3 tapped 4.5 deep, holding 0.48N·m | aicad catalog `nema17` (Leison/Hanpose, Trinamic, Novanta, Omega, MOONS); the 40mm length is my choice of its 20/34/40/48/60 |
| GT2 20T pulley, 6mm belt | 2 | bore 5, PD 12.73, OD 12.22, face 7, flange Ø16, hub Ø16 x 5.5, M3 grub | aicad catalog `pulley` (typical: NopSCADlib, Misumi) |
| GT2 20T toothed idler, 6mm | 2 | bore 3, OD 12.22, face 6.5, flange Ø18 | aicad catalog `idler` (typical: TinyTronics, NopSCADlib) |
| GT2 belt 6mm | 2 | pitch 2, 1.38 thick, EA 16.9kN, 11g/m, T min 9.34N, general 44.5N; cut 982mm (X) and 812mm (Y), sold by 100mm | aicad catalog `belt` (Gates LP&P tables); lengths are `belt_ok`'s |
| LM8UU | 8 | bore 8, OD 15, length 24, groove pitch 17.5 | aicad catalog `lm8uu` (MYT p. 8) |
| Steel rod Ø8 | 4 | Ø8; cut 414 (X, 2) and 329mm (Y, 2) | Ø8 from aicad catalog `rod`; the lengths are the model's (stock cut to size) |
| SG90 servo | 1 | body 22.7 x 12.2 x 27, tabs 32.3, tab holes Ø2 on 27.1, spline Ø4.8, stall 0.177N·m, 9g, 150deg | aicad catalog `sg90` (TowerPro; MCAD, typical) |
| servo horn, single arm | 1 | arm 12 x 4.2 x 1.5, hub Ø7 x 4 | aicad catalog `horn` (typical) |
| pen | 1 | Ø12 x 130mm (the largest the brief allows; Ø8 to 12 fit the sleeve's Ø12.2 bore) | assumed |
| rubber feet 3M SJ5003 | 16 | Ø11.2 x 5.1 | aicad catalog `foot` (3M Bumpon) |
| M3 heat-set inserts, M3 and M3 flat-head screws, M3 nuts | many | insert hole Ø4 x 5.7 deep; M3 head Ø5.5, nut 5.5 AF x 2.4; flat head Ø6.72 | aicad catalog `M3`, `M3_FLAT`, `M3_HEATSET` |
| M2 screws (servo tabs), M3 grub screws (pen sleeve, pulleys) | 2, 2 + 4 | M2 forming pilots; pen grubs M3x12 (assumed length: an 8mm pen needs 10.6mm) | the sizes aicad's `Servo`/`Pulley` parts declare; grub length assumed |
| paper bed, hardboard | 1 | 220 x 300 x 4mm, bought and cut | assumed (entered as plywood: aicad has no hardboard) |
| controller board | 1 | 60 x 55 x 1.6, four Ø3.2 holes 3.5mm in from the corners, tallest part 14mm | 60 x 55 from the brief; the rest assumed (typical) |

All sizes except the pen, the bed, the controller's details and the grub length were taken from `aicad catalog` entries through `aicad.parts`, none from memory. Assumed drive duty: 200mm/s and 2000mm/s² (a hobby plotter's).

### Printed pieces: 26 (PETG unless stated)

9 base tiles (`base_i_j`, 10mm: tiles 0_0, 2_0, 2_2 and 1_1 lightened by a window, 0_2 carries the controller's standoffs and inserts); per axis: left and right end blocks, motor bridge (X: a plate `bridge` on two posts `post_a`, `post_b`, ASA; Y: a bridge on legs, ASA), idler mount and slider, carriage; X: pen sleeve; Y: the paper bed's deck; the controller cover. Largest piece: tile 0_1, 202 x 176 x 10mm.

### Checks I used for the motors, belts and frame (verdict lines from `out/build-final.txt`)

| question | check | verdict |
|---|---|---|
| each axis covers its travel with no collision | `mech.turns` (rectangle sweep of both; each alone; the pen lift) | `turns(x.carriage, y.carriage)`: over the rectangle: 225 lines for 80 pairs, clear at 11 steps, x.carriage -145 to 145mm, y.carriage -102.5 to 102.5mm; closest plotter.x.marker and plotter.y.bed 0.5mm. `turns(x.carriage)`: clear at 11 steps, -145 to 145mm. `turns(y.carriage)`: clear at 11 steps, -102.5 to 102.5mm (belts re-solved at every step). `turns(x.horn)`: x.sleeve travels 4.82mm, closest 0.2mm |
| motors up to the job | `mech.drives` per axis (200mm/s, 2000mm/s²) | X: 29.8mN·m needed (x2) at 300rpm, 331mN·m available: x11.1; inertia ratio 1.9 (limit 10); belt pull 1.75N against Gates' rated 173N. Y: 36.8mN·m needed, x9.0; inertia ratio 3.6; belt pull 2.22N |
| servo lift | `mech.lifts` | 2.76mN·m to lift 0.23N on a 12mm arm, 88.5mN·m usable (half the stall, unverified): x32 |
| belt length, teeth, clamps | `belt_ok` (teeth, wrap, smallest, faces, clamps, length) | X: cut 982mm (950mm path + 16 + 16mm clamped); Y: cut 812mm; 10 teeth in mesh over 180deg; 8 teeth in each clamp (six needed), within 0.2mm of its span's tangent |
| belt tension, tensionable | `belt_ok` tensioner, tension | X: take-up 24mm against at least 8.58mm (2mm tooth + 2.58mm stretch at 44.5N + 4mm slack); Y: 24mm against 8.14mm. Gates per span: minimum 9.34N, general 44.5N; X's longest span 475mm plucks 66.9Hz at 44.5N, 30.7Hz at 9.34N (at 11g/m; 85.8 / 39.3Hz at 6.7g/m: the sources disagree) |
| belt keeps its length over the stroke | `belt_ok` spans | the belt's length changes 0mm over the stroke, tension 0N (under Gates' minimum 9.34N) |
| rods stiff enough | `mech.sag` x4 | X: 0.0571mm mid-span simply supported, 0.0131mm fixed ends, 1.28N on each of 2 over 370mm: within 0.1mm. Y: 0.0372mm / 0.00888mm, 2.41N over 285mm |
| frame holds the belt loop | `belt_ok` frame rule, `holds(..., loads=belt)` | X: the loop closes 0.178mm (rigid) to 0.186mm (pinned), slackening the belt 0.37mm within the 24mm take-up; `holds` worst member x0.52 of its allowable (9 parts, 7 joints, both bounds). Y: closes 0.0908 to 0.116mm; worst member x0.114 |
| frame holds the weights | `holds(..., loads="weight")` | pen carriage on the X rods: worst x0.0828, the weight moves its loads 0.052 to 0.156mm; bed, deck and carriage on the Y rods: x0.0426, 0.025 to 0.012mm |
| bearings, screws | `drives` racking, `screw_fits`, `min_wall` | racking x648 (X) and x715 (Y) under an LM8UU's 265N; every screw group `screw_fits` (towers into their tiles' inserts, motors into their threads, the cover, the seams) |
| every screw reachable | `reach` x36 (every tower's foot screws, bridges, mounts' pull screws, pulley and sleeve grubs, servo tabs, deck and bed screws, both idler axles, the cover's, all 12 seam-screw groups) | all pass: the towers under the bed's edge with the bed run out to 102.5mm and a ball-end 2.5mm key gripped 18mm out; the seam screws with a ball-end key gripped 32mm out, the bed at 0 or run out either way |
| the brief's numbers | `check()` from the model's constants | pen reaches 200 x 280mm or more (X 290, Y 205); the 297 x 210 sheet lies on the bed, 5mm or more of bed past its ends |
| pen holder range, controller | `check()` in `PenAxis` and `Cover` | the Ø12.2 bore takes up to 12mm, an M3x12 grub reaches an 8mm pen (10.6mm); the board keeps 0.5mm from the cover's walls, 1.4mm under the roof |

### What I could and could not check

Could: the motors' torque margin and inertia ratio against a typical pull-out curve, the belt's length, tooth mesh, clamps, tensioner range, stretch and the frame's give, rod sag, the belt-loop frame as a beam model in two joint bounds (rigid, pinned), the weights' paths through sliding joints and the seams, the full stroke of both axes and their rectangle, the pen lift, and every screw's reach.

Could not (stuck points 5 to 7): the motors' current, driver and heat (`drives` says "unchecked: mid-band resonance and belt dynamics"; PETG next to a stepper is flagged by aicad itself as x0.52 allowable, hence the ASA), the real belt tension (set by a pluck at the frequencies above), pen pressing force and stick-slip, bearing and rod play and backlash, joint stiffness of printed parts (bounded, not known; a press fit and a seam have no capacity data), the gantry's first resonance, the bed's flatness and pen-to-paper gap, creep beyond "a week's clamp loss".

### Departures from the skills and the example

- `examples/plotter` (A6, a 4-tile base) is the architecture I adapted, so the axis class, towers, tensioner, pen sleeve and deck are its design, re-sized. Mine: the A4 numbers; the long side along the gantry; the 28mm shift of the bed axis and the bed's offset (found by hand from the towers' feet, stuck point 1); a nine-tile base with seams between the towers and windows in its empty tiles; the controller, board, cover, standoffs and inserts; the seam-screw reach checks; the holds on the pen carriage's weight; the pen-range and brief checks.
- The brief says PETG. The X motor plate and its two posts and the Y motor bridge are ASA because aicad's own check puts PETG at 50°C beside a stepper within 20°C of its 68°C HDT (allowable x0.52). I tried it: all four in PETG, the X belt-loop `holds` fails with "the kernel failed to measure this check (SVD did not converge)" (stuck point 3); with the X plate and the Y bridge in PETG and the posts in ASA the build passes with a `printed-near-heat` warning and the worst member at x0.93. A PETG-only printer needs a cooler motor (current limit, a fan) or a stiffer frame.
- No bed-face chamfers on any printed piece (elephant's-foot compensation in the slicer instead); the controller's connectors are not modelled (the brief names none: a pointed cable notch in the cover's +x wall); the board's four screws under the cover are driven with the cover off, which `reach` cannot model; paper hold-down, end stops and wiring are not modelled.

## 2. Stuck points

Each: wanted, had to, what would have helped. (1 to 5 cost the most.)

1. **A light, non-rectangular base, and seams placed for me.** Wanted: a plus-shaped or framed base (the gantry's strip crossing the bed axis' strip) so the base is not 548 x 463mm of plate with four empty corners, and a way to find where a seam may run. Had to: a full rectangle (`fdm.split` of a plus-shaped part, cut at x +-90 and y -100/100 on two crossing bars, builds 9 pieces and fails `no-effect: cut had no effect: the tool ... does not reach the body` on `base_0_0.seam_nuts_0`: the corner cells are empty, so a cut across the whole outline goes into air); lightening windows in the four tiles that carry no tower, kept 20mm from every lap; and I computed the seam positions by hand from each tower's foot extents: no straight seam existed between the gantry's feet (y -96 to 16) and the bed axis' end-block feet (y -162 to -104 at first), so I moved the bed axis 28mm along y (and its paper bed 28mm back). Would have helped: `fdm.split` over a non-convex outline, or a helper that lists the bands clear of given footprints; control of where a seam's screws start (two seam screws landed 0.5 to 5mm from an 8mm rod above them, solved only by a 32mm-gripped ball-end key).
2. **Nested motion (a moving gantry).** Wanted: to compare the moving-gantry option the brief names (X axis riding the Y carriage), which has a smaller footprint for a long X. Had to: choose the fixed gantry and a moving bed; the docs (`aicad help belts`, the mechanisms skill) describe `mech.turns` only for a rectangle of independent slides, and I did not find or try a Slide carried by a Slide. Would have helped: a stated way (or a refusal message) for a Slide carried by a Slide.
3. **`holds` kernel failure.** `aicad build parts/plotter.py -o x_travel=100mm` (any x_travel other than 0) fails `holds(x.post_a, x.post_b, x.bridge, ...)`: "the kernel failed to measure this check (SVD did not converge)". The same message appears at the default pose when the X motor plate and posts are PETG instead of ASA. Wanted: a verdict (a member at x1.04, or a mechanism, or a pass), got a numerical failure. Had to: keep the ASA and read the holds only at x_travel 0 (the belt loop's tension does not depend on the carriage anyway). Would have helped: the failing member named, or a conditioning message instead of an SVD error.
4. **MGN12 option and stiffness.** Wanted: the rails option modelled and compared with rods on stiffness. Had to: rods only. `aicad catalog mgn12` places a rail and a carriage, but there is no sag, stiffness or racking check for rails and no recipe for a carriage on them in the mechanisms skill's decisions. Would have helped: `mech.sag` for a rail, an MGN12 carriage recipe, a `compare` of the two guide choices.
5. **The pen: a range, a force, a stiffness.** Wanted: proof that the holder grips Ø8 to 12mm pens, and that the gantry holds the pen's pressing force. Had to: a Ø12.2 bore with two grub screws pressing the pen to the far wall, an arithmetic `check()` (the grub reaches an 8mm pen at 10.6mm), and the tip's offset (up to 2.1mm between pen sizes: a firmware zero offset) said in prose. `holds` takes a `Load` on a port but the sleeve has no tip port; a pen force is in no model (only weights and belt tension are), and the racking check in `drives` is for inertial forces. Would have helped: a pen/collet part with a size range, a tip port for `Load`.
6. **The controller board.** `aicad.parts.Board(...)` / `BoardSpec` place a board with four holes, but its holes face down: `screw_fits(M3, 8mm, through=pcb.mounting_holes, into=<standoff inserts>)` refuses "face opposite ways: ... drill one of them from its part's other face". Had to: write my own `ControllerBoard` Part (process none, fr4, the housing skill's recipe) and add `[materials.fr4]` to `project.toml`. Also the board's screws sit under a removable cover and `reach` has no "cover off" state. Would have helped: `Board` holes drilled from the top, and a reach mode with a named part removed.
7. **Motor, belt and printed-frame limits that aicad states but cannot close.** Wanted: the driver current, thermal state, belt preload by measurement, joint stiffness. Had to: report them as not checked (section 1). Would have helped: a first-resonance estimate for the gantry (mass and loop stiffness are both in the model), a motor curve with the driver's voltage and current as inputs, a mass and print-time estimate at an infill (the 6.0kg is solid PETG; a print is about half).
8. **`project.toml` has no documented keys.** The brief's file had only `process` and `material`. No help page lists `[fdm] nozzle, min_wall, max_overhang, build_volume`, `[fits] hole` or `[materials.NAME] density`; I took them from `help lints` ("[fdm] build_volume"), the housing-electronics example output and `examples/plotter/project.toml`. Would have helped: `aicad help project` listing every key, its default and the lint that reads it.
9. **`fdm.split`'s extent and its error.** Adding the controller's standoffs as `Cylinder(...).at_each(...)` to the base template made `fdm.split` infer the plate as 15mm thick, so a seam screw failed with `bad-hole: the body is 2.5mm thick at this hole but ... the seat is 3.78mm deep`, which names no cause. `extent=((x0, y0, z0), (x1, y1, z1))` fixed it (from `aicad help fdm`: "else give extent="). Would have helped: the error naming the inferred extent and `extent=`. The `fdm_split` class attribute that lets a template build only its own tile's inserts is documented only in the example.
10. **Poses via `-o` run every check.** `aicad measure parts/plotter.py -o x_travel=145mm ...` (to measure the pen at the end of its travel) and `aicad render -o ...` rebuild cold (75s) and print every failing reach check (the bed moved over the screws) and the full diagnostics. Had to: ignore the noise and read the one line I asked for. Would have helped: `--no-checks` on measure and render, and a `.bbox_center` for parts (a part has `.bbox`, not `.bbox_center`).
11. **`any_of` has no signature in `aicad help api`.** It is listed under checks; I tried `any_of(a, b, c)`, `any_of([reach(a), reach(b)])` and `any_of(..., name=...)` (three TypeErrors) before the third message said it takes positions: `reach(group, at=any_of([pos1, pos2]))`. Would have helped: one line under `aicad help api` or `help layout`.

## 3. Commands that failed

| command | result | resolution |
|---|---|---|
| `aicad help` (no topic) | argparse "the following arguments are required: topic"; no index of topics except the usage line | read the usage line |
| `aicad build scratch/split_test.py` (a plus-shaped `fdm.split`, cuts x +-90, y -90/50, then y +-100) | `no-effect: cut had no effect: the tool ... does not reach the body` on `base_0_0.seam_nuts_0` | stuck point 1 |
| `aicad build parts/plotter.py` (standoffs as `Cylinder` on the template) | `bad-hole: the body is 2.5mm thick at this hole but hole.clearance(M3_FLAT, seat='countersink', recess=2.12mm)'s seat is 3.78mm deep` on `base_0_1.seam_screws_0` | `extent=` (stuck point 9) |
| `aicad build parts/plotter.py` (`board_inserts` through `standoffs.top`) | `bad-feature-args: ... Base.board_inserts drills (u, v) offsets on several faces: give at=[xyz(...)]` | clear; used a datum at the standoffs' top |
| `aicad build parts/plotter.py` (joint of the board) | `ambiguous-joint: base_0_2.board and pcb.mounting join at turn=0deg or turn=180deg; say which` | clear; `turn=0 * deg` |
| `aicad build parts/plotter.py` (first full build) | 6 FAIL: `belt_ok(y.belt): frame` and `holds(y.bridge, ...)` "y.rods[0] is free to turn about x" (the centre tile missing from the path), `reach(x.right_end.foot_screws) at 74mm` and `reach(y.deck.screws)` blocked by the bed and the X carriage, `screw_fits(M3x8)` "face opposite ways" (the library board), `screw_fits(M3x30)` "bottoms out" | clear messages; all fixed (stuck point 6 for the board) |
| `aicad build` with a `check` call in `lib/axis.py` | `NameError: name 'check' is not defined` (my missing import) | import |
| `aicad build` with `any_of(reach(...), ...)` x3 | `TypeError: any_of() got an unexpected keyword argument 'name'`, then `takes 1 positional argument but 3 were given`, then "any_of takes positions, slide.to(70*mm) (a Moved) or a list of them together" | stuck point 11 |
| `aicad inspect parts/plotter.py plotter.base_1_1` (any PATH, also `plotter.x.carriage`, and `--json`) | Python traceback `KeyError: 'count'` in `_tree_index` (`pattern["count"] += 1`); `aicad inspect parts/plotter.py` alone works | a tiny part with a patterned `Extrude` inspected fine, so I did not find the trigger; used whole-tree inspect + grep |
| `aicad measure parts/plotter.py "plotter.x.marker.bbox_center"` | `not-measurable: bbox_center is a property of faces` | used `bbox(plotter.x.marker)` |
| `aicad measure/build -o x_travel=145mm` | `holds(x...)`: SVD did not converge (and, when the bed is moved, every reach check it covers) | stuck points 3 and 10 |
| `aicad build` with the X plate and posts in PETG | same SVD failure at the default pose | stuck point 3 |

(Two other failures were mine, not aicad's: a macOS `sed -i` without a suffix, and a zsh `echo =====`.)

## 4. Renders and exports

Everything is in `out/` (inside the project, durable). Regenerate with `uv run aicad ... --root docs/superpowers/practice/plotter-probe-after3/project`.

**Renders** (`out/renders/`): `plotter-iso.png`, `plotter-top.png`, `plotter-front.png`, `plotter-right.png` (the machine); `plotter.x-iso.png`, `plotter.x-top.png` (the gantry alone); `plotter-front-section-xz-120mm.png` (a section through the controller and its cover); `corner/plotter-iso.png`, `corner/plotter-top.png` (`-o x_travel=145mm -o y_travel=102.5mm -o lift=30deg`: the pen at a corner of its reach, lifted); `plotter.base_0_1-print-iso.png`, `plotter.cover-print-iso.png` (two pieces in their print pose). `out/compare/compare.png`, `compare.md`, `windowed-iso.png`, `solid-iso.png` (the base options). `out/build-final.txt` is the final `aicad build --checks` (all 192 checks with their verdicts and the skills' Check items); `out/inspect.txt` the part tree.

**Print files** (`out/stl/print/`, from `aicad export parts/plotter.py --format stl --each --out out/stl`: one STL per printed piece, in its print pose; 26 files, 5.2MB; no 3MF or STEP exported; bought-in parts are skipped by the export):

| file | piece | material | print pose |
|---|---|---|---|
| `plotter.base_0_0.stl`, `base_0_2`, `base_1_1`, `base_2_0`, `base_2_2` | base tiles (even index) | PETG | flat on the underside; 0_2 has the controller's standoffs up; 0_0, 1_1, 2_0, 2_2 have a window |
| `plotter.base_0_1.stl`, `base_1_0`, `base_1_2`, `base_2_1` | base tiles (odd index) | PETG | upside down (`fdm.split` puts the lap's tongue on the bed); their insert holes' floors are 4.2mm bridges (allowed) |
| `plotter.x.left_end.stl`, `x.right_end`, `y.left_end`, `y.right_end` | rod end blocks (the left blocks press the front rod) | PETG | on the foot |
| `plotter.x.bridge.stl` | X motor plate, made to the nema_motor card | ASA | flat |
| `plotter.x.post_a.stl`, `x.post_b` | the plate's two posts | ASA | upright on the toe |
| `plotter.y.bridge.stl` | Y motor bridge | ASA | on its side (layers along the legs' bending) |
| `plotter.x.mount.stl`, `y.mount` | idler mounts with the pull-screw lug | PETG | as modelled, foot down |
| `plotter.x.slider.stl`, `y.slider` | idler sliders (a captive M3 nut, dropped in from the top) | PETG | as modelled |
| `plotter.x.carriage.stl`, `y.carriage` | carriages: four LM8UU in shouldered pockets, two belt clamps; the X one the pen ear and the servo pocket | PETG | on the -x end |
| `plotter.x.sleeve.stl` | pen sleeve with two grub-screw bosses | PETG | on its top |
| `plotter.y.deck.stl` | the paper bed's deck (80 x 200 x 8) | PETG | flat |
| `plotter.cover.stl` | controller cover (84 x 80 x 23.4) | PETG | roof down (vents and counterbores on the bed) |

Bought-in and cut to size (not printed): the hardboard bed (220 x 300 x 4mm), the rods (414 x 2, 329 x 2mm), the belts (982 and 812mm).

---

## Controller's comparison (A1 Task 12)

The agent's write of this file was refused, so the controller saved its report text above verbatim. It ran at `a1` e4c76784 plus the user's two merged fixes (dd0734c7: `fdm.split` piece holes, one port name in every refusal), before the final fix round.

**Against the E1 after-probe** (`../../plotter-probe-after2/project/REPORT.md`: about 140 calls, 14 stuck points):

| | E1 after-probe | A1 after-probe 3 |
|---|---|---|
| tool calls | about 140 | about 130 (about 115 aicad: 60 discovery, 55 build/measure/render) |
| stuck points | 14 | 11 |
| structure | two axes flattened into one assembly by a hand-written builder | one `BeltAxis` class subclassed twice (`PenAxis`, `BedAxis`), placed twice, Y turned 90deg; checks cross levels through exports |
| checks | 141 | 192, `ok`; `aicad test` ok |
| load through the carriage | not connected (no sliding joint) | `holds` on both carriages' weight through 7 sliding joints (x0.083, x0.043) |
| reach | screws under a base on feet passed | 36 `reach` checks with the desk |

**Spec §9.4 criteria:**
- *Builds its axes as sub-assemblies:* **met.**
- *No hand-written world mapping:* **met for the axes, not for the base.** No check needed a mapping; the E1 probe's flat builder is gone. But the base's inserts under each tower's feet are still placed by mapping axis-frame points to the base by hand (`gantry()`, `bed_axis()`, `parts/plotter.py:98-106`), as `examples/plotter` does. A parent part can't be drilled from a sub-assembly's exported hole pattern: spec §8 kept cuts across levels as `encapsulation`. This is the top gap A1 leaves.
- *Checks its carriage's load path with `holds`:* **met.**
- *Under about 140 tool calls:* **met, narrowly** (about 130).
- *Under 14 stuck points:* **met** (11).

**The E1 probe's stuck points:**
- **Closed:** 1 (two belt axes in one machine), 2 (load through a sliding bearing), 4 (no desk in `reach`), 5 (a helper module, closed in E1).
- **Gone:** 3 ("free to move" after harmless geometry changes).
- **Still open:** pen range (now 5), comparing kinematics (now 2, as nested motion), the controller board (now 6), stiffness and dynamics (now 7).

**Bugs this probe found, fixed before merge:**
- **`aicad inspect PATH` crashed (`KeyError: 'count'`).** An A1 regression: `self.port("rods", self.rods)` gives the port the pattern's own path. Fixed in 8f7f6b35.
- **`holds` read "the kernel failed to measure this check (SVD did not converge)"** with X's carriage run out, or with the motor plate in PETG. numpy's `gesdd` fails to converge on a finite constraint matrix (62 x 694); the solver now falls back to the transpose's SVD, in c56297ed. Re-run on a copy of this project:
  - `-o x_travel=100mm`: `ok — 192 checks passed`;
  - all four motor pieces in PETG: `ok`, with `printed-near-heat` as the verdict.

**Top gaps left** (candidates for the next milestone):
1. **Holes and layout across levels.**
   - Drilling a parent's part (the base) at a sub-assembly's exported hole pattern.
   - `fdm.split` over a non-convex outline, with seams placed clear of given footprints (stuck point 1).
2. **Nested motion: a Slide carried by a Slide**, as in a moving gantry (stuck point 2). The CNC router needs it: Z rides X, which rides Y.
3. **Linear rails** (MGN) with sag, stiffness and racking checks (stuck point 4).
4. **Smaller items:**
   - a pen tip port and pen force (stuck point 5);
   - `aicad.parts.Board` holes drilled from the top (stuck point 6);
   - `aicad help` with no topic, `help project`, and `any_of`'s signature (stuck points 8 and 11);
   - `--no-checks` on `measure` and `render` (stuck point 10).
