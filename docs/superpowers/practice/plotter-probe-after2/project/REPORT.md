# Plotter after-probe 2 (E1): report

*The probe agent was refused writing this file, so it returned the report as text; the controller saved it here (2026-10-11), verbatim.*

Project: `docs/superpowers/practice/plotter-probe-after2/project/` (main part `parts/plotter.py`; its helper modules
`lib/axis.py` and `lib/controller.py`).

## 1. What I built

A 3D-printed 2-axis pen plotter for A4 paper, 490 x 570 x 216mm over its base, 4.9kg (aicad's `mass(plotter)`).

**Kinematics (and why).** A fixed gantry carries the pen along X; a moving paper bed carries the sheet along Y.
Both axes are the same belt axis: a NEMA 17 and a 20T pulley at one end, a 20T idler on a locked tensioner at the
other, an open GT2 6mm belt clamped in a printed carriage that runs on two 8mm rods and four LM8UU.
- Moving bed (chosen) against a moving gantry: the Y motor and belt stand still, one belt pulls the bed down its
  middle (no skew, which a one-sided gantry drive has unless it gets a second motor or a cross-shaft), and the X
  carriage carries only a pen and an SG90 (0.26kg). The price is the footprint (the bed's travel plus the bed).
- 8mm rods with LM8UU (chosen) against MGN12 rails: aicad has checks for exactly the rod axis (bearing pockets, the
  one-fixed-one-floating rule, `mech.sag`, the belt frame). MGN12 would be stiffer and dearer; not modelled.
- Belts (chosen) against lead screws: both axes are horizontal and long; CoreXY is not modelled by aicad (flat
  belts in one plane only) and two plain axes need two belts.
- The kinematics options were not modelled side by side, so `aicad compare` was not used to rank them (see stuck point 10).

**Sizes, measured on the model (not typed):**

| brief | built | measured with |
|---|---|---|
| drawing area at least 200 x 280mm | pen reaches 210 x 290mm of an A4 sheet (X +-105mm, Y +-145mm of bed travel; the 300 x 220mm bed leaves the pen 3.5mm short of the sheet's long edges) | `bbox(plotter.x_pen)`, `bbox(plotter.y_bed)` at `-o x_travel=+-105mm -o y_travel=+-145mm`: pen x +-105, y 0; bed x +-110, y -5..295 / -295..5 |
| pen 8 to 12mm | sleeve bore 12.2mm, two M3 grub screws on one side press the pen to the far wall (an 8mm pen sits 2.1mm off the bore's axis, see stuck point 8) | the bore is `hole.bore(12.2mm, fit="slide")`; the check below |
| lifts 3 to 5mm with an SG90 | 4.82mm for 30deg of horn | `turns(x_horn)`: "x_sleeve travels 4.82mm"; `lifts(x_servo)`: 2.76mN·m needed of 88.5mN·m usable, x32 |
| belts tensionable | an M3x20 pull screw on each idler's slider, 24mm of range against 8.16mm (X) and 8.58mm (Y) needed | `belt_ok(x_belt): tensioner`, `belt_ok(y_belt): tensioner` |
| controller board 60 x 55mm under a printed cover | a 60 x 55 x 1.6mm board on four standoffs in a tub, a cover with a locating lip on four M3 flat screws, a USB-C opening cut by a `Plug`, lead slots in the opposite wall | `bbox(plotter.ctl_pcb.board)` = 60 x 55 x 1.6; `gap(socket, outside)` and the lid/case/board `no_interference` checks |
| desk, rubber feet | six 3M SJ5003 bumpons under the 8mm plywood base | `plotter.feet[0..5]` |
| every screw reachable once assembled | every screw group has a `reach()` check, all from above (see below) | the `reach(...)` lines in `aicad build --checks` |
| 220 x 220 x 250 bed, split large pieces | no printed piece needs splitting: the largest are the bed's deck (200 x 80 x 8mm), the pen axis' idler mount (58 x 90 x 128mm) and its end blocks (58 x 70 x 112mm); the 490 x 570mm base is a bought board (a printed base would be 12 or more `fdm.split` tiles, not tried) | `aicad export --each` wrote 19 STLs, no `exceeds-build-volume` |

**Pieces.** Printed (19 files, PETG; ASA for the pen axis' motor plate and posts and the bed axis' motor bridge, which sit
beside a motor): per axis two rod end blocks (one presses the front rod, the rest slide), a motor bridge, an idler
mount, the idler's slider, a carriage; the pen axis' bridge is a plate on two posts (the tower is 114mm tall);
a pen sleeve; the bed's deck; the controller's case and cover. Bought: the base (8mm plywood 490 x 570), the paper
bed (4mm hardboard 300 x 220, entered as plywood: aicad has no hardboard), 6 rubber feet, 2 steppers, 2 pulleys,
2 idlers, 2 belts (1m each, cut to 822mm and 982mm), 4 rods, 8 LM8UU, an SG90 and horn, a pen, the controller, screws,
about 20 heat-set inserts, 34 tee-nuts.

**How the machine is built (what a maker does).** Every screw goes in from above: the towers have feet or toes 8mm thick
with counterbored M3 down into tee-nuts hammered into the base from below at the bench (modelled as a custom
`Insert`, "M3_TNUT", assumed 5mm barrel hole, 5.5mm barrel); the bed axis' low motor bridge and idler mount take
long screws (M3x50, M3x45) down through the bridge's plate and legs and through the mount's pedestal. The belt goes in
before the deck is screwed down over its clamps (the deck covers the clamps). The bed axis' deck screws are reached
through 12mm holes in the bed with the bed run out to +120mm; the end-block feet under the bed's edge take a ball-end
key.

**Final build (`uv run aicad build parts/plotter.py --no-skills`):** `ok — 141 checks passed, 9 info` (no warnings that are
not narrowly allowed: the allowed ones are the belt-clamp slots' and bearing pockets' short bridges (1.7mm and 0.75mm), the
bed bridge's 6.2mm counterbore floors, and the idler mounts' needs-fea (solid block L/d 0.98)).

**`uv run aicad test`:** `parts/plotter.py  ok — 141 checks passed, 9 info` then `ok — 1 part passed`.

**Build time of the final assembly:** cold (project cache `.aicad/` deleted) 40.3s; cached 0.9s. (`aicad export --each`
25s, `aicad test` 25s on a warm part cache but a cold check cache, the longest others.) No command took 2 minutes.

**Call counts (approximate):** about 140 tool calls, of which about 105 were aicad commands: build ~65 (every edit rebuilt
the whole machine), measure ~9, render ~9, catalog ~15, help/skill ~10, export 1, test 3, inspect ~5. About a third of
the calls went to one problem (the Y belt loop's `holds()`: stuck point 3).

**Bought-in parts and where each number came from:**

| part | qty | dimensions used | source |
|---|---|---|---|
| NEMA 17 stepper, 40mm body | 2 | face 42.3mm square, bolts on 31mm, pilot Ø22 x 2mm, shaft Ø5 x 24mm with a 15mm flat, M3 threads 4.5mm deep, 0.48N·m holding | aicad catalog (`aicad catalog nema`: MOONS p. 37, Trinamic QSH4218, Novanta, Omega). The 40mm body length is my choice from its list (20/34/40/48/60) |
| GT2 20T pulley, 6mm belt, 5mm bore | 2 | pitch dia 12.73mm, OD 12.22mm, face 7mm, hub Ø16 x 5.5mm, M3 grub screws | aicad catalog (`GT2_20T_6`; NopSCADlib, Misumi); typical |
| GT2 20T idler, 3mm bore | 2 | OD 12.22mm, flange Ø18, face 6.5mm, 8.5mm tall | aicad catalog (`GT2_IDLER_20T_6`; TinyTronics); typical |
| GT2 belt 6mm | 2 | 2mm pitch, 1.38mm thick, EA 16.9kN, min 9.34N and general 44.5N a span; cut lengths 822mm (X) and 982mm (Y) | aicad catalog (`GT2_6`; Gates tables 6 to 8); cut lengths are `belt_ok(...): length` |
| steel rod Ø8 | 4 | Ø8; X 334mm, Y 414mm | aicad catalog (`ROD8`, diameter only); lengths are mine |
| LM8UU linear bearing | 8 | bore 8, OD 15, length 24mm, groove pitch 17.5mm | aicad catalog (MYT p. 8) |
| SG90 micro servo | 1 | body 22.7 x 12.2mm, tabs 32.3mm, holes Ø2 on 27.1mm, shaft 5.9mm from the end, 0.177N·m stall | aicad catalog (TowerPro, MCAD servos.scad); typical |
| servo horn, single arm | 1 | arm 12mm, 4.2 wide, 1.5 thick, hub Ø7 x 4 | aicad catalog (`HORN_SINGLE`), labelled typical; my pen sleeve's collar and the 4.82mm lift depend on it |
| rubber feet 3M SJ5003 | 6 | Ø11.2 x 5.1mm | aicad catalog (3M Bumpon, DigiKey) |
| M3 screws, M3 nut, M3 grub screws, M2 screws | ~120 | M3: d 3, head Ø5.5 x 3, nut 5.5mm AF x 2.4mm; lengths from `screw_fits`: 8, 10, 14, 20, 45, 50mm (flat M3_FLAT x10 for the bed, x8 for the controller's cover) | aicad catalog (`m3`, ISO 4032, ISO 273) |
| M3 heat-set inserts | ~20 | hole Ø4.0 x 5.7mm (printed Ø4.2 x 6.7mm) | aicad catalog (`M3_HEATSET`) |
| M3 tee-nuts | 34 | 5mm barrel hole, 5.5mm barrel (hole 6.5mm deep) | assumed (not in aicad's catalog; custom `Insert`) |
| plywood base | 1 | 490 x 570 x 8mm | assumed, mine; density 0.6g/cm³ from aicad |
| paper bed | 1 | 300 x 220 x 4mm hardboard (entered as plywood) | assumed, mine |
| pen | 1 | Ø12 x 130mm, 17g (the example's) | assumed (the brief gives only 8 to 12mm) |
| controller board | 1 | 60 x 55 x 1.6mm (the brief), holes Ø3.2 at 3.5mm from each corner, a 12mm envelope of parts, a USB-C socket on one end | outline from the brief; holes, thickness, envelope and the USB-C assumed (aicad has no 60 x 55 board: `EIBOTBOARD` is 56.9mm square); `USB_C` from aicad |
| NEMA 17 motor driver, power supply, cables, limit switches | - | not modelled | not in the brief |

**Which aicad checks show the motors, belts and frame are up to the job (verdict lines from `aicad build --checks`):**

*Motors (torque, inertia):* `mech.drives` at 2000mm/s² and 200mm/s (assumed, typical of hobby plotters):
- X: `29.8mN·m needed (x2) at 300rpm, 331mN·m available: x11.1; inertia ratio 1.9 (limit 10, Oriental); belt pull 1.75N against Gates' rated 173N ...: x99`.
- Y: `36.8mN·m needed (x2) at 300rpm, 331mN·m available: x9.0; inertia ratio 3.6 ...; belt pull 2.22N ...: x78`; racking of the bed on its bushings x713.
- Its own caveat: `unchecked: mid-band resonance and belt ...` (belt dynamics).
- The pen lift: `lifts(x_servo)`: `2.76mN·m to lift 0.23N on a 12mm arm, 88.5mN·m usable (half SG90's 0.177N·m stall, unverified): x32`.

*Belts (length, tension, take-up, mesh):* `belt_ok` for each belt, all pass:
- `teeth`: 10 teeth in mesh on each loaded pulley (6 needed). `clamps`: 8 teeth each (6 needed), the lines within 0.2mm. `spans`: the belt's length changes 0mm over the stroke.
- `length`: `an open belt: cut 822mm` (X), `982mm` (Y). `tension`: the longest span 395mm (X) and 475mm (Y); 44.5N plucks at 80.5Hz and 66.9Hz (Gates' general tension), at 9.34N 36.9Hz and 30.7Hz.
- `tensioner`: `its range takes up 24mm of belt, at least 8.16mm` (X), `at least 8.58mm` (Y).
- `frame`: X `the frame (x_post_a, x_post_b, x_bridge, x_rods[0], x_rods[1], x_mount) closes 0.109mm (joints rigid) to 0.145mm (pinned) under 44.5N a span, slackening the belt 0.218mm to 0.289mm, within the tensioner's 24mm take-up`; Y `closes 0.0242mm (joints rigid) to 0.0242mm (pinned) ...`.

*Frame (stiffness, strength):*
- `holds(x_post_a, x_post_b, x_bridge, x_rods[0], ...)`: `6 parts, 2 joints, 1 cases, both bounds; the worst member at x0.502 of its allowable; x_belt's tension closes its wraps 0.109mm (joints rigid) to 0.145mm (pinned)`.
- `holds(y_bridge, y_rods[0], y_rods[1], y_mount)`: `the worst member at x0.0271 of its allowable ... closes its wraps 0.0242mm` (`y_mount` is a solid block, L/d 0.98: needs-fea, allowed with a reason).
- `sag(x_rods[...])` 0.025mm simply supported (0.00581mm with fixed ends) under 1.28N on each of 2 over 290mm; `sag(y_rods[...])` 0.0867mm simply supported (0.0205mm fixed) under 2.41N on each of 2 over 370mm, both under 0.1mm. The Y rod is the weakest: 87% of aicad's 0.1mm judgement in the pessimistic bound.
- Screws: `screw_fits` on every group (the motor screws `M3x8 engages 3.0mm in the 4.5mm tapped hole (needs 3mm: exactly that, no margin)` is the thin one); a `reach()` on every group.

*Stroke and collisions (each axis over its full travel):*
- `turns(x_carriage)`: `clear at 11 steps, x_carriage at -105mm to x_carriage at 105mm (x_belt re-solved at every step); closest plotter.x_pen and plotter.y_bed, 0.5mm`.
- `turns(y_carriage)`: `clear at 11 steps, y_carriage at -145mm to y_carriage at 145mm (y_belt re-solved ...); closest plotter.y_bed and plotter.x_pen, 0.5mm`.
- `turns(x_carriage, y_carriage)`: both axes together over the whole 210 x 290mm rectangle (224 lines for 80 pairs), clear; the closest pairs 2.86mm (X belt and motor) and the pen 0.5mm over the bed.
- `turns(x_horn)`: the pen lift swept 0 to 30deg, clear.

**What I could not check about motors, belts and frame** (the details are in section 2): `holds()` cannot pass a load through a sliding
bearing, so the bed's and the pen carriage's weight reaches the base only by hand (rod sag); the whole machine's racking, vibration
and the base's flex have no check; the bed's deflection under the pen is a hand calculation (a 4mm hardboard cantilevered 110mm,
220mm wide, 0.3N at the end, E taken as 3GPa: about 0.04mm, not an aicad check); belt dynamics and mid-band resonance are
named unchecked by `drives`; the plywood base and the tee-nuts' pull-out have no allowables; a stepper's heat and the driver's current
are not modelled.

## 2. Stuck points

Each: wanted / had to / what would have helped. I read no source under `src/`, no tests, and no other project's files; I did
read `examples/plotter_axis/parts/axis.py` and `examples/enclosure/parts/*.py` because the skills point to them.

1. **Two belt axes in one machine (nested assemblies).**
   Wanted: each axis as its own Assembly (one class, placed twice, the Y copy turned 90deg) with the whole machine's checks on top.
   Had to: build both axes into one flat assembly. A check may name only the assembly's *direct* children (`belt_ok(x_belt)`
   failed with "uses plotter.x.belt, which is not a direct child of plotter"), and `turns(self, [x, y])` needs both slides'
   parts to be direct children. I wrote a builder class (`lib/axis.py: BeltAxis`, with a `Place` that maps an axis' frame
   to the world, including the quarter turn for rods, bearings and `Slide(along=...)`) that assigns `root.<axis>_<part>`.
   Would help: checks and sweeps that accept paths into nested assemblies (`plotter.x.belt`), or an Assembly instance that can be
   `.at(..., turn=)` and still flatten for checks; a documented recipe for "the same axis twice".

2. **`holds()` cannot carry a load through a sliding bearing or a slide bore.**
   Wanted: the bed's 0.5kg on its LM8UU, rods, end blocks, base, as a frame check; likewise the pen carriage's.
   Had to: use `mech.sag` (rod bending) and nothing for the end blocks' side load (`holds(rods, end blocks, loads=Load(rod.centre, ...))` fails
   "the path is not connected: ... joins none of ..." because a floating rod in a slide bore, and a carriage on bearings, are joined
   to nothing; only the pressed front rod joins its block). The tall X end blocks (112mm posts) therefore carry the rods' ends
   unchecked.
   Would help: a bearing joint (bears across the axis, free along it) for a Rod in a slide bore and for a LinearBearing on a Rod; a `Load`
   taking a mass from the model (`mass(part)`) rather than a typed force.

3. **`holds()` reported "free to move along x/z/y" for the Y belt loop after harmless geometry changes.**
   Wanted: bolt the towers from above (reachable) with toes on the feet, and have the loop checked.
   Had to: about 25 builds. Adding toes to the low Y bridge or a foot to the low Y mount changed the beam model and each
   build named a different free direction ("y_bridge is free to move along x", "y_mount ... along z", "y_rods[0] ... along y", with 0 joints reported
   even with four spread screws in `screw_fits`). What fixed it: through-screws down the towers' own bodies (M3x50 and M3x45 into tee-nuts) for the low bed-axis towers,
   a motor plate on two posts for the tall pen-axis tower, and explicit `Support(port, "fixed")` on the towers' soles (a
   modelling assumption of mine: four spread screws hold the sole rigidly; aicad's own bounds are rigid and pinned for *joints*).
   Would help: a `holds(..., explain=True)` that lists the members it made, their slicing axes, the joints and supports it found
   (and why the four screws of a foot were not one), and counting a `screw_fits` group in the same `checks()` as a joint.

4. **No desk or floor in `reach()`.**
   Wanted: to be told that the screws under a base standing on 5mm feet are unreachable.
   Had to: design every screw to go in from above (tee-nuts under the base) because the original, aicad's own example (inserts in the towers' soles, screws up through the
   base) passed `reach` with the machine on feet. Also `reach` is evaluated at one pose of each moving part, so I chose the poses by
   hand (`at=y.to(120mm)` for the bed's screws, `y.to(145mm)` for the pen axis' feet, a ball-end key for the end blocks' feet under the bed's
   edge) and reasoned about which pose a maker would use. A screw that is only reachable with the bed in one spot is reachable; one reachable in no pose is not.
   Would help: a `Support` surface for the desk ("the base stands on a plane z=-13") so reach refuses a tool below it.

5. **`aicad test` builds every `parts/*.py`; a helper module with several classes is an error ("ambiguous-part").**
   Wanted: shared part classes under `parts/`, as the skills' `from parts.pcb import Pcb` shows.
   Had to: move the helpers to `lib/` (importable from the project root).
   Would help: skip a module with no `__main_part__` and no assembly, or accept `__main_part__ = None`.

6. **Tee-nuts and plywood have no part or allowables.**
   Wanted: a T-nut or threaded-insert stand-in for wood, and a pull-out rating for it.
   Had to: a custom `Insert("M3_TNUT", hole_d=5mm, depth=5.5mm)` (assumed sizes) in a `process none` board; holds treats the base only as a
   `Support` (no allowables for wood, per its own docs). A stock M3 length fitting the whole stack was hard to find: the bridge's M3x50 engages 6.2mm and the mount's M3x45
   5.5mm; "the stock lengths stop at M3x50" and each is inside 0.8mm of bottoming.
   Would help: a `TeeNut` in `aicad.parts` and a catalog of stock screw lengths in `help holes`.

7. **No `screw_fits` for a part's own bore.**
   Wanted: the idler's M3 axle screw, through the idler's 3mm bore, into an insert in its slider.
   Had to: model only the insert hole in the slider (checked for its wall) and name the screw; `screw_fits(... through=idler.bore_hole ...)`
   is refused ("takes a Holes made from hole.clearance, got Holes(3mm), no hole spec"). The example omits it too.
   Would help: bought parts' bores as `hole.clearance`-compatible holes.

8. **A pen of 8 to 12mm.**
   Wanted: a holder that centres any pen in the range and a check that the tip lands in one place.
   Had to: one Ø12.2 bore and two grub screws on one side: an 8mm pen is pushed against the far wall and sits 2.1mm off the
   bore's axis, so the pen tip moves with the pen. Not checkable, no part for a clamp-to-range holder, and `lifts` assumes a 17g pen.
   Would help: a pen/tool holder recipe in `building-mechanisms` (a V-block or a collet) and a check on tip position over a diameter range.

9. **Cables, homing and the electronics beyond the case.**
   Wanted: the moving pen carriage's servo lead and the stepper cables, and limit switches, routed and checked for the whole travel.
   Had to: leave them out (two slots in the controller case for leads; no cable chain, no switches, no wiring check, no power
   supply in the model). No `mech` check for a flexing cable over a stroke.
   Would help: a cable (flexible link) swept by `turns`, and a limit-switch part.

10. **Comparing kinematics options.**
    Wanted: `aicad compare` of a moving bed against a moving gantry (and rods against MGN12) with numbers for the "why".
    Had to: reason in the docstring; `compare` sweeps sizes and files, so a structural alternative means a whole second model of a
    two-axis machine, which I did not build. The `-o` override takes only lengths and angles and the options differ in structure.
    Would help: a parametric Axis in `aicad.kits.mech` (belt, rods or rail, stroke) to build two kinematic options cheaply.

11. **Machine stiffness and dynamics.**
    Wanted: the gantry's racking and natural frequency, the plywood base's flex, the bed's deflection under the pen.
    Had to: leave them. `holds()` is a frame of beams with joints as bounds, no plates beyond Roark's, no modal analysis; the
    base is a `Support`. The bed deflection is my hand calculation above. `drives` lists `mid-band resonance and belt` among the unchecked.
    Would help: a modal estimate for a belt axis (belt stiffness, moved mass) and a plate-on-supports check for a printed or board bed.

12. **Controller board.**
    Wanted: the brief's 60 x 55mm board from the catalog.
    Had to: write my own `Pcb` (60 x 55 x 1.6mm, holes 3.5mm in, a 12mm parts envelope, a USB-C socket: all assumed but the
    outline); no catalog board matches and `BoardSpec` needs the hole list. The USB-C opening needed the project's `[fits]` and `[fdm]` keys
    in `project.toml` (default fits gave `opening-too-small` and a lid screw 1.1mm off-axis: I added `[fdm]` and `[fits]` tables from
    examples/enclosure/project.toml to my project's toml).
    Would help: the printer from the brief in `project.toml` by default (a `build_volume` check only works if it is set), and the
    web-thickness rule stated in `housing-electronics` rather than found by the lint.

13. **Moving screws and the hand zone near tall parts.**
    Wanted: the hex key's hand zone to be clear of the 112mm end posts beside the toes' screws.
    Had to: move the bridge's inner toe screws 48mm out and the end blocks' foot screws 25 to 39mm along the foot, and
    the foot's wide side 29mm out (rods at 20mm); a screw within 10mm of a tall part is blocked at 56 to 76mm out.
    Would help: `reach` to report all the failing screws at once with the nearest clear position (it does say a fix, one at a time).

14. **A heavy dependence on my judgement for supports.**
    The "fixed" supports on the tower soles, the T-nut, the plywood base, the hardboard bed and the controller's electrical data are
    assumptions; the `needs-fea` allow on the solid idler mounts too. Each is named in the docstrings and this report.

## 3. Commands that failed

(aicad commands; each was fixed unless noted.)

1. `aicad build parts/plotter.py` (first nested version): `FAIL checks  Slide range: expected a length like 40*mm, got -105` (my float; wrapped in `mm`).
2. Same build: `belt_ok(belt): teeth ...  uses plotter.x.belt, which is not a direct child of plotter; checks can only name its own children (...)` x12 (stuck point 1; flattened).
3. `hole.clearance(WOOD_6, seat="countersink")`: `error unknown-hardware  hole.clearance: expected a screw like M3 or M3_FLAT, got WoodScrew(WOOD_6)` (the `wood_screws` card wants a 24mm embed, a 6mm board has none; switched to M3 bolts).
4. `Holes(..., at=[xyz(...)]).through(ears.top)` on a pattern: `error bad-point  each face of a pattern has its own (u, v), so a point in the part's axes fits one of them only`.
5. `self.leads = [Extrude(...), ...]`: `error bad-feature-args  a list of features records nothing`.
6. (scratch debugging file) `duplicate-name`, `unassigned-feature  port ... uses a datum made inline`.
7. `screw_fits(M3, 14, through=self.idler.bore_hole, ...)`: `screw_fits through= takes a Holes made from hole.clearance, got plotter.x_idler.bore_hole` (stuck point 7).
8. `holds(y_deck, y_carriage, y_rods, y_left_end, y_right_end)` and the x equivalent, with and without `Load(rod.centre, ...)`: `FAIL  the path is not connected: ... joins none of ...` (stuck point 2; dropped).
9. About 25 builds with `FAIL holds(...) under y_belt's tension the frame is a mechanism ... free to move along x/z/y` and `belt_ok(y_belt): frame ... is a mechanism under its 44.5N` (stuck point 3).
10. `aicad test`: `parts/axis.py error ambiguous-part  several parts (EndBlock, RightEnd, FixedEnd, ...)` and the same for `parts/controller.py` (stuck point 5; moved to `lib/`).
11. Design feedback (the checks working, not tool failures): `screw_fits ... bottoms out` / `engages only ...` (x14), `reach ... is blocked by y_bed / x_left_end / y_rods[0]` (x20), `insert wall 1.48mm < 1.6mm` and `insert wall 0mm` (hole breaking out of the slider), `under seat 0.8mm < 1.2mm`, `no_interference(ctl_lid, ctl_case)` (a pointed slot cut through the rim shifted the lid's seat), `opening-too-small` (missing `[fits]` in project.toml).
12. Shell, not aicad: a zsh glob (`no matches found`) once; BSD `sed -i` without a suffix once.

## 4. Renders and exports

All under `docs/superpowers/practice/plotter-probe-after2/project/out/` (durable, inside the project).

Renders (`aicad render parts/plotter.py ...`):
- `plotter-iso.png`, `plotter-front.png`, `plotter-top.png`, `plotter-right.png`, `plotter-from+x-y+z.png` (the best view: the machine from its front corner, 1000 x 750).
- `plotter-front-section-xz-m40mm.png` (a section through the pen axis, `--section xz:-40`), `plotter-right-section-yz.png` (through the bed axis, `--section yz:0`).
- `plotter.x_carriage-iso.png`, `plotter.x_carriage-from+x-y+z.png` (the pen carriage with its servo and sleeve), `plotter.x_bridge-iso.png`, `plotter.ctl_case-iso.png`.

Print files: `aicad export parts/plotter.py --format stl --each` wrote one STL per printed piece, each in its print pose
(`out/print/<part>.stl`; 42112 triangles in all). Orientation, material and size (mm, model frame):

| file | what | prints | material | size (approx.) |
|---|---|---|---|---|
| `plotter.x_left_end.stl`, `plotter.x_right_end.stl` | pen axis end blocks (left one presses the front rod) | upright on its foot (it runs toward the carriage) | PETG | 58 x 70 x 112 |
| `plotter.x_post_a.stl`, `plotter.x_post_b.stl` | pen axis motor plate's two posts (inner one's toe 112mm) | upright on its toe, the posts bend across layers (`holds`: x0.50 of the allowable) | ASA | 12 x 90 / 112 x 114 |
| `plotter.x_bridge.stl` | pen axis motor plate (the nema_motor card) | flat | ASA | 70 x 50 x 5 |
| `plotter.x_mount.stl` | pen axis idler mount and its tensioner's rails and lug | upright | PETG | 58 x 90 x 128 |
| `plotter.x_slider.stl` | pen axis idler's slider (captive M3 nut, axle insert) | upright, the nut dropped in from the top | PETG | 36 x 20 x 10 |
| `plotter.x_carriage.stl` | pen carriage: four LM8UU pockets, belt clamps, servo pocket, sleeve bore | on its -x end (`print_direction +x`) | PETG | 60 x 90 x 47 |
| `plotter.x_sleeve.stl` | pen sleeve, Ø19 tube, bore 12.2, collar over the horn | on its top (`print_direction -z`) | PETG | 25 x 19 x 38 |
| `plotter.y_left_end.stl`, `plotter.y_right_end.stl` | bed axis end blocks | upright on the foot | PETG | 58 x 70 x 40 |
| `plotter.y_bridge.stl` | bed axis motor bridge | on its side (`print_direction +y`), legs bend in their layers | ASA | 50 x 70 x 47 |
| `plotter.y_mount.stl` | bed axis idler mount | upright | PETG | 58 x 50 x 56 |
| `plotter.y_slider.stl` | bed axis idler's slider | upright | PETG | 36 x 20 x 10 |
| `plotter.y_carriage.stl` | bed carriage: four LM8UU pockets, belt clamps, deck inserts | on its -x end | PETG | 60 x 60 x 47 |
| `plotter.y_deck.stl` | bed deck under the paper bed | flat | PETG | 80 x 200 x 8 |
| `plotter.ctl_case.stl` | controller case (standoffs, bosses, ears, lead slots, USB opening) | floor down, open side up | PETG | 67.5 x 97 x 26 |
| `plotter.ctl_lid.stl` | controller cover | plate down, lip up | PETG | 67.5 x 75 x 6 |

(19 files: the 15 rows above, counting the paired rows twice.) Bought, no print file: the base, the paper bed, the rods, bearings,
motors, pulleys, idlers, belts, servo, pen, controller board, feet. The shared parts of the two axes' `Geo`
(`lib/axis.py`) set their sizes; change `X_GEO` or `Y_GEO` to change a travel.

---

## Against the G2b after-probe (controller, 2026-10-11)

*Compared with `docs/superpowers/practice/plotter-probe-after/project/REPORT.md` (the G2b after-probe, on master before E1). No scoring.*

### The G2b after-probe's stuck points

| # | G2b after-probe | now | evidence |
|---|---|---|---|
| 1 | frame stiffness and load paths by hand | **gone** | `holds()` on both belt loops (worst member x0.50, wraps close 0.11–0.15mm), `belt_ok`'s frame rule within the 24mm take-up; the posts printed in ASA beside the motor after `printed-near-heat` |
| 2 | `drives` divided by zero on a nested turned axis | gone (fixed in G2b) | not raised |
| 3 | splitting a large printed piece | not needed | the agent bought the 490 x 570 base and printed nothing over the bed; `fdm.split` unused |
| 4 | `reach` without a part / any of several poses | **reduced** | the cover-off case did not recur; a desk plane is new stuck point 4 |
| 5 | every command 53–61s | **gone** | cold 40.3s, cached 0.9s |
| 6 | hole specs on parts printed on their side | remaining | not raised in the same form |
| 7 | a face split by a later feature | remaining | (bad-point on a pattern recurred, failed command 4) |
| 8 | reach is conservative near walls | remaining | stuck point 13 |
| 9 | a pen range 8–12mm | remaining | stuck point 8 |
| 10 | comparing kinematic options | remaining | stuck point 10 |
| 11 | a set screw into a bore | not raised | |
| 12 | sibling imports | **gone** | helpers in `lib/` (a new `aicad test` friction, stuck point 5; `__main_part__ = None` added before merge) |
| 13 | `Slide` positions | gone | not raised |
| 14 | missing parts (axle bolts, end stops, clips) | remaining | stuck points 6, 7, 9 |
| 15 | rod axial retention | not raised | |
| 16 | pen contact | not raised | |

### New stuck points and what was done before merge

- **Checks name only direct children (stuck 1).** Two axes had to be built flat, with a hand-written builder. Carried over: nested-assembly checks.
- **`holds()` can't pass load through a sliding fit (stuck 2).** The message now names the sliding fit before merge. A real bearing joint is carried over.
- **`holds()` said "free to move" with no explanation (stuck 3, about 25 builds).** Fixed before merge in two parts:
  - a mechanism message lists the members, joints and supports it found, and names the fix;
  - `Support(<part>)` holds a part at its screw groups and rates them, and a counterbored screw down a tall part is seen as a joint.

  Re-run on the probe's own plotter, `Support(base)` alone passes both axes.
- **No desk plane in `reach`; tee-nuts and plywood; a bought part's bore in `screw_fits`; a pen holder; cables:** carried over.

### The success criteria (E1 spec §9.4)

- **Checks the frame with `holds`, types no force by hand:** met. The belt tension and weights are generated; the only declared loads are the supports, which are assumptions it names.
- **Designs a frame that holds its belt tension:** met. It passes `holds` and `belt_ok`'s frame rule on both axes, where the G2b probe's frame folded.
- **Splits its base with `fdm.split`:** not exercised. It bought the base board, so nothing needed splitting.
- **No more calls than the G2b after-probe (about 75):** **not met.** About 140, of which about a third were stuck point 3, now fixed.
- **Fewer stuck points than 16:** met, 14.
