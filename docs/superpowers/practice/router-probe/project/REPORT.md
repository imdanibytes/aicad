# Router probe: REPORT

Project: `/Users/danibytes/workspace/aicad/docs/superpowers/practice/router-probe/project`

Files: `parts/router.py` (the machine and its three stage subclasses), `lib/stage.py` (one ball-screw stage class, placed three times), `lib/router_parts.py` (plates, spoilboard, spindle, tray, ...), `lib/bought.py` (SFU1204, BK10/BF10, NEMA 23 as custom specs), `project.toml` (I added `[materials.mdf]`, density 0.75 g/cm3, assumed).

Build: `uv run aicad build parts/router.py --root <project> --no-skills` is `ok — 120 checks passed, 2 warnings, 13 info` (the two warnings are holds' capacity-unknown: no torque cap data for tapped M5). A cold build takes 45 to 60 s. `aicad test` is ok. Variants, both ok: `-o z_pos=-40mm` (Z at its low end, 120 checks) and `-o work_h=50mm -o z_pos=40mm` (a 50 mm block on the table, Z at the top, 117 checks).

Rough call counts: about 105 tool calls; about 90 ran aicad: about 24 discovery (help, skill, catalog, card, examples, and python introspection of public names: dataclass fields and docstrings, never `src/`), about 66 build / measure / render / export / test.

## 1. What I built

**One line.** A moving-table desktop router: a 6061 plate gantry (fixed) carries X and Z; the table moves in Y; all three axes are SFU1204 ball screws on MGN12H rails driven by NEMA 23 steppers; a 500 W 52 mm ER11 spindle; 300 x 300 x 80 mm travel; about 48 kg on six rubber feet.

**Intake.** Given (brief): 300 x 300 mm work area, 80 mm Z, bought spindle (52 mm DC or 65 mm trim router), 6 mm / 1/8 in tool, wood / plywood / MDF / plastics and light aluminium, plates from 6061 (cnc) or printed (PETG / ASA, 220 x 220 x 250 bed), spoilboard + clamping, drag chain, 100 x 75 controller, bench + rubber feet, every screw reachable. Assumed: everything marked "assumed" below.

**Choices and why**

| choice | what | why (and what I did not model) |
|---|---|---|
| spindle | 500 W 52 mm DC with ER11 (assumed: Ø52 x 150 body, nose-to-tip 52 mm, 0.87 kg modelled, real ~1.1 to 1.2 kg) | lighter than a trim router (1.5 to 2 kg) so Z and its nut stay small; an ER11 holds 6 mm and 1/8 in shanks with low runout; a 52 mm body clamps in a plain two-piece cradle. Costs: a separate speed controller, a lower speed range for aluminium than a router's. Not in aicad's catalog, modelled as a Part. |
| kinematics | moving table (Y), fixed gantry (X on the beam, Z on the X plate) | one central Y screw, no racking; the stiff part (the bridge) never moves; no cable has to move on Y (the table carries none), only Z/spindle cables ride the X carriage in one chain. Cost: footprint (table + travel: 590 x 640 mm) and a 5.3 kg (plus up to 3.4 kg of work) moving mass in Y. A moving gantry was considered, not modelled (no `aicad compare` run: I judged it in prose). |
| guides | MGN12H, two rails and four carriages per axis (rails 500 / 450 / 250 mm) | in aicad's catalog (MGN15 is not); supported rods would give far too little stiffness. MGN12 is light for aluminium: no capacity or stiffness data in aicad, not rated. |
| drives | SFU1204 ball screw + BK10 (fixed, motor end) + BF10 (floating) on every axis, 6.35 to 8 mm helical coupler | belts are too soft and backlashy for cutting aluminium; T8 lead screws too weak (aicad has Tr8x2 / Tr8x8 only). Not in the catalog: the screw, its nut and the supports are custom specs (assumed, from memory of vendor drawings). |
| motors | NEMA 23, 55 mm body, 1.26 N·m holding, 300 g·cm2 (assumed: a 23HS22-class datasheet from memory) | aicad's drives check: Y x2.6, X x2.3, Z x6.3 margin over a 2x safety factor (below). NEMA 17 not tried. |
| frame | machined 6061 plates: base 590 x 532 x 12; each stage a milled bed (floor 14 + two 28 mm ribs, a 64 x 39 mm trench for the screw); two 15 mm uprights, four angle brackets | flat rail datums, the screw in a trench between the rails, and aicad's `cnc` process models it. Extrusion (2040 / 2080) is not in the catalog. The Y bed is milled from 53 mm plate (about 17 kg of stock for a 7.7 kg part): dear; the alternative is bolted bars. |
| printed | the controller tray only (PETG, 120 x 95 x 6, M3 inserts, four M4 screws) | nothing structural is printed, so no `fdm.split` was needed (the brief's 220 mm bed is never exceeded). |
| spoilboard | 340 x 340 x 12 MDF on the table; 36 Ø6.6 holes over the table's 6 x 6 grid of M6 taps (50 mm pitch); four M5 countersunk screws in the 20 mm margin | a clamp's M6 screw goes through the spoilboard into the aluminium table. Step clamps are not modelled. |
| cables | a keep-out envelope of a 10 x 15 mm mini chain (R18 assumed), 340 x 14 x 51 mm, flat on the beam's top | not a chain: aicad has none, and a chain changes shape with the stroke. The check is that nothing moving touches the envelope. |
| controller | 100 x 75 board (the MKS DLC32 hole pattern, 82 x 62, kept; assumed) on the tray, front left of the base | screws reachable with a ball-end key. |
| stance | six 3M SJ5532 stick-on feet (Ø47.8 x 16.8) under the base | no foot in aicad has a load rating; 48 kg on stick-on bumpers is a judgement. |

**Numbers (aicad measure).** Travel X ±150, Y ±150, Z ±40. World frame: base top z = 0; spoilboard top z = 90; the beam's front face y = 134; the spindle axis x = 0, y = 0. Overall x -290 to 309, y -260 to 319 (the table overhangs to ±320 at the ends of its travel), 475 mm above the base, about 504 mm above the bench. Masses: X group 19.4 kg, Y group 15.8 kg, base 10.2, left upright 2.2, small parts about 0.8: about 48 kg. Moving: Y 5.3 kg, X about 9.7 kg (the whole Z stage rides on it), Z 3.0 kg. The Z bed's lower end is at z = 150.5, so the work can be about 60 mm thick (50 mm checked, with 10 mm to spare).

**Bought list.** 3 SFU1204 ball screws (cut 450 / 440 / 220 mm) + nuts, 3 BK10 + 3 BF10, 3 NEMA 23, 3 couplers 6.35 to 8, 6 MGN12 rails (2 x 500, 2 x 450, 2 x 250), 12 MGN12H carriages, a 500 W 52 mm ER11 spindle + a 6 mm end mill, a 100 x 75 controller, 6 stick-on feet, M3 / M4 / M5 / M6 screws and M3 heat-set inserts, a mini drag chain, step clamps.

### Checks shown

1. **Each axis covers its full travel without collisions** (aicad `mech.turns`, continuous sweeps, bisected between steps):
   - each stage alone: the lead-screw `Train` over the nut's whole stroke (X +150, Y +150, Z +80 mm of plate travel). Closest approaches: X plate to bed 2 mm, Y table to the Y motor 1.8 mm, Z plate to bed 2 mm.
   - the machine: X-Y rectangle, X-Z and Y-Z pairs, each over both full ranges. (`turns` takes only two slides, so there is no three-axis sweep: see stuck point 3.) Closest tool to spoilboard: 0.5 mm.
   - tool reaching the spoilboard: `gap(x.z.tool.tip, y.spoil.top)` passes at 0.5 mm with Z at its low end (`-o z_pos=-40mm`, the gap reads 0.5 mm). The 0.5 mm is because a sweep treats touching as collision: a real machine zeros on the spoilboard and plunges 1 to 2 mm into it.
   - tool clearing the work: `-o work_h=50mm -o z_pos=40mm` (a 300 x 300 x 50 block on the spoilboard, Z at its top): the X-Y rectangle sweep passes and `gap(tip, work.top)` is 30.5 mm (check: at least 20 mm).
2. **The tool tip reaches the whole working area**: measured at the four corners (`-o x_pos=±150mm -o y_pos=±150mm -o z_pos=-40mm`, `bbox(x.z.tool.shank)` against `bbox(y.spoil.board)`): the tip is at x = ±150 on a spoilboard spanning ±170, at spoilboard-local y = ∓150 on ±170, 0.5 mm over its top, so 20 mm margin on every side of the 300 x 300 area. (These are measures, not a `check()`: aicad has no check for "the tip's footprint covers a rectangle".)
3. **Fasteners and reach**: `screw_fits` for the rail screws (M3x8, 4.5 mm engaged), carriage-to-plate (M3x12), nut flange (M3x16), motor plate to bed (M5x16), spindle caps (M5x35), Z bed to X plate (M5x16), Y bed to base (M5x16), upright to beam (M5x20), brackets (M5x10 / M5x12), tray (M4x8), board (M3x8), spoilboard (M5 flat x20). `reach()` with hex keys: found and fixed a coupler set screw facing the rib (turned the coupler -90 deg), nut-flange screws needing a ball-end key, rail screws under the plates (access holes: 4 Ø8 in the Y table plus 4 Ø10 in the spoilboard, 12 Ø8 in the Z plate, and `any_of` carriage positions), a tray screw hit by the board (ball key).
4. **Drive sizing (aicad `mech.drives`)**: Y 110 mN·m needed (including the 2x safety factor) at 1500 rpm against 284 available (x2.6) at 1000 mm/s2 and 100 mm/s (my assumed speed and acceleration); X 123 against 284 (x2.3); Z 135 against 857 mN·m at 300 rpm (x6.3), 29 N of weight (aicad adds the weight of a vertical axis itself: my first attempt, passing `friction=` as well, doubled it to 61 N). Inertia ratios 0.0 to 0.1.
5. **Frame**: `holds(x.bed, left, x.mplate, base)` with 50 N (assumed) along y at the tool tip: passes, worst member x0.026 of its allowable, the loads move 0.004 to 0.18 mm (joints rigid to pinned); 20 N down: 0.0003 to 0.0005 mm.

### What I could and could not check about being up to the job

Cutting force assumed everywhere: **50 N at the tool tip** (assumed). Where from: specific cutting force Kc about 700 N/mm2 for 6061 (typical textbook figure, from memory, not fetched), 1 mm deep, 0.03 mm a tooth, a 6 mm two-flute slotting cut: about 13 to 15 N tangential per tooth, doubled for chip-load and dull-tool margin. Wood, MDF and plastics cut at less. Nothing in aicad gives a cutting force.

- **Motor torque, including Z lifting the spindle.** Checked with aicad's `drives` (numbers above), and the cutting force is not in it: by hand 50 N along a 4 mm lead screw is about 35 mN·m at an assumed ball-screw efficiency 0.9 (typical). aicad's model uses a lead-screw efficiency of 0.44 (friction 0.15) for the SFU1204, so its torques are about 2x pessimistic for a ball screw, and its friction is only the rail bearings' (0.16 to 0.28 N): no preload or wiper drag. The NEMA 23 pull-out curve is a NEMA 17's shape, "assumed for this motor". Supply voltage is not modelled. Not checked: a ball screw back-drives, so the spindle falls on power-off (needs a brake or a counterweight); screw whip (by hand, about 8000 rpm critical for 12 mm / 370 mm between supports, vendor formula from memory, against 1500 rpm used).
- **The drive's stiffness and backlash.** Not checked by aicad (no stiffness or backlash in any part). By hand (assumed numbers): the screw rod alone is 32 to 49 N/µm in tension (root Ø9.4, E 210 GPa, 300 to 450 mm), the nut and BK10 bearings are not in any datasheet I had (so no total), and a single SFU1204 nut typically has 0.05 to 0.15 mm of backlash (vendor listings, not verified): the real accuracy risk for aluminium, fix is a preloaded or double nut. The model has a rigid nut on a rigid boss.
- **Tool-tip deflection under the cutting force.** Not checked end to end. By hand at 50 N: the tool alone, 35 mm out of the collet, 19 µm for solid carbide (E 600 GPa, typical) and 53 µm for steel; the gantry as a portal in x (uprights 15 x 160 mm across their thickness, beam height 275 mm) 14 µm with rigid joints and 56 µm pinned (F·h3/24EI and F·h3/6EI); the beam in y 1 µm. Unknown: the spindle's own bearings, the rail carriages' radial and moment stiffness (aicad has none), the Z plate cantilever (the tip is 145 mm from the plate's centre), joints. So the tool and the uprights dominate, and the number is of the order 50 to 100 µm at 50 N, not a measured one. Thickening the uprights is the cheap fix.
- **The frame's stiffness.** Partly: `holds` rates beam + uprights + base only (check 5 above). It could not take the carriages and plates (stuck point 4), could not rate a load along the rails (the X and Y cutting force, which goes through the screw, BK10 and the motor plate: a free motion to `holds`; my x-direction case returned 0 mm, a vacuous pass, and I dropped it), and could not run the Y bed's weight through the base ("base is free to turn about x": a wide plate is one beam to it).
- **The spindle mount's grip.** Not checked. By hand (assumed): four M5 8.8 at 4 N·m (K 0.2) are about 4 kN each; friction 0.2 gives an axial slip load of about 1.6 kN against about 20 N of cutting force; the tip moment of 7.3 N·m (50 N x 145 mm) on two caps 70 mm apart is a 105 N couple. The real risks (the cradle's Ø52 groove ovalising, the spindle's non-round body, the cap's pre-tension) are not computed.

## 2. Stuck points

Ranked by cost. "Wanted / did / would help".

1. **Missing bought parts.** Wanted a ball screw (SFU1204) and its nut, BK10 / BF10 (and FK / FF) supports, a DC spindle or a trim router with its clamp diameter, MGN15, 2020 / 2040 / 2080 extrusion with T-slot and T-nuts, a drag chain, step clamps, rated rubber feet. Did: custom `LeadScrewSpec`, `FlangeNutSpec`, `PillowBlockSpec` (these worked) and plain Parts for the spindle, tool and chain envelope; every size labelled assumed. Would help: catalog entries (with sources) for those, a generic `Extrusion(profile, length)` and `TNut`, and a chain part that follows a stroke.
2. **Screw holes of custom or catalog bought parts cannot be read by `screw_fits` / `reach`.** BK10 / BF10 (a custom pillow block: `Holes(5.5mm), no hole spec`; tried 5 and 4.8 mm, still bare), the NEMA 23 flange (`Holes(5mm)`), and the SFU nut's flange (always drawn as a loose M3 Ø3.6 whatever `hole_d` says: an M4 screw cannot be checked, I modelled M3). So the BK/BF mounting screws and the 12 motor screws are unchecked. Would help: a `screw=` field on specs; NEMA 23 flange holes as `hole.clearance(M5)` so a through-flange screw (heads on the motor side) can be reached.
3. **`turns` takes exactly two slides, and contact is collision.** Wanted one sweep of X, Y and Z, and a tool that touches the spoilboard. Did: three pairs and each axis alone, and left the tip 0.5 mm over the spoilboard (so "reaches the spoilboard" is a 0.5 mm gap). Would help: an N-slide sweep, and `allow=(tool, spoilboard)` or a cutter kind that may enter a sacrificial part. (Good: a slide nested inside a carried sub-assembly, the Z stage inside the X stage, worked.)
4. **`holds` cannot model this machine's real stiffness path.** Loads along a rail are a free motion (the cutting force in X / Y is carried by the screw, the BK10 and the motor plate); bought carriages / rails have no stiffness so the path stops at the beam and uprights; a wide base plate is one 1-D beam (so the weight path through it fails); 6061 allowables are textbook and "assumed"; M5 tapped joints have no torque cap (two capacity-unknown warnings). Did: only beam + uprights + base under a tip load, and hand calculations for the rest. Would help: a rail-carriage stiffness (a catalog datasheet field) and a drive (screw + nut + support) stiffness link in `holds`; plates as 2-D (or a plate FEA).
5. **`reach` has no "payload removed" or service mode.** The carriage screws (16 M3 a plate) are under whatever the plate carries (spoilboard, Z bed, spindle cradle), and 4 rail screws on Y and 8 on Z are under the plate at every position. Did: access holes in the plates and spoilboard for the rail screws (a plate access hole must sit over the screw at the position it is checked; `any_of` on five positions let aicad prove it), and left the carriage screws unchecked (they are installed before the payload). Would help: reach with a named part removed, or an assembly-order note that a check may cite.
6. **Ball screws are modelled as lead screws.** `drives` uses μ 0.15, η 0.44 for the SFU1204 (real about 0.9), so the torque is about 2x pessimistic; no preload drag, no backlash, no axial stiffness, no critical speed, no back-driving (a vertical axis falls). Would help: a `ball=True` lead-screw kind with efficiency, preload torque, backlash and stiffness fields.
7. **No stiffness, deflection or load-rating data for rails, carriages, spindles, bearings.** So no capacity or tool-tip deflection check exists at all (the brief's items 3 to 5). Would help: a `deflection(tool_tip, loads)` that chains stiffnesses through a path.
8. **The screw's journals are not modelled** (`LeadScrewSpec` is one Ø12 cylinder), so the BK10 bore is Ø12 and `no_interference` between screw and support says nothing about the 10 / 8 mm steps.
9. **No CNC lints.** Sharp inside corners (rib to floor), no edge breaks, no dog-bones, no cutter-reach check in the trench (a 64 mm trench with a 60 mm BK10 leaves 2 mm a side); all checks in the machining skill are mine to do and I did not. A check on stock sizes against a shop's envelope (the base 590 x 532 and the Y bed 504 mm long are big) does not exist.
10. **Cold whole-machine builds take 45 to 60 s and print about 60 lines of skills checklists** unless `--no-skills`; about 30 builds in this probe. A `-o work_h=50mm -o z_pos=40mm` build returned `FAILED — 1 error, 0 checks passed` twice (the second time right after another `-o` build in a loop), and passed on the immediate re-run both times; I did not capture the message (my grep dropped it), so I cannot say if it was a timeout or a cache race.
11. **Small ones.** A `Plate.top` port on a face the cradle stands on gave a port-obstructed warning that taught me something (good). `bbox(x.tool)` of an exported part is refused (needs a face; `bbox(x.z.tool.shank)` worked). The nema_motor card is nagged (card-available) and I did not follow it (no budget). `mdf` is not a material. `export --each` writes machining plates to `out/print/` as STL "in print pose" (STEP is the machining file). An `aicad compare` of kinematics was not run. Docs do not say that `drives` adds a vertical axis' weight itself (I found out from the output).

## 3. Commands that failed

1. `aicad inspect scratch/probe1.py --root <path>` with the path written relative to the cwd: `bad-target no such file` (my mistake; paths are relative to `--root`).
2. First `build lib/stage.py`: `duplicate-name 'travel' is already a parameter` (a port and a param share a namespace).
3. `sed -i` (GNU form) on macOS: failed (shell, not aicad).
4. `screw_fits(M4, through=nut.screws, ...)`: refused (the nut's holes are drawn as loose M3).
5. `screw_fits(through=motor.screws)` and `reach(motor.screws)`: refused, "Holes(5mm), no hole spec".
6. `screw_fits` and `reach` on `bk.screws` / `bf.screws`: refused, "no hole spec", with hole_d 5.5, 4.8 and 5 mm.
7. `reach(coupler.set_a, set_b)`: blocked by the rib, then (turned the wrong way) by the floor, passed at -90 deg; `reach(nut.holes)`: blocked by the screw (ball key), by BF10 on Z (checked at moved positions instead).
8. `joint(tray.standoffs, board.mounting)`: `port-mismatch` face vs hole pattern, then `92 x 67 vs 82 x 62 mm` holes.
9. Port names that clash with features: `standoffs`, `top`, `cradle`; unknown material `mdf`; `bad-hole` (a counterbore deeper than the 4 mm tray body).
10. `mech.turns(self, [x, y, z])`: refused (two slides only). `turns` then failed: the X plate hit the left upright (80 mm half length + 150 mm), and the tool tip touched the spoilboard (contact is collision).
11. `screw_fits` iterations: M5x20 bottoming in 8, 9 and 12 mm taps; an upright's holes 0.5 mm off after the X rails' height changed to 275.5 mm.
12. `aicad measure "bbox(x.tool)"`: `frame_of must be a datum, an origin or a face` (a part export is not a face).
13. `holds(y.bed, base, loads="weight")`: `base is free to turn about x`; an x-direction tip load: a 0 mm "pass", dropped.
14. My shell loop `set -- $xy` mangled `-o x_pos=...` (`bad-override`); fixed with two plain loops.
15. `-o work_h=50mm -o z_pos=40mm` build: `FAILED — 1 error, 0 checks passed` with no message captured, twice, then ok.

## 4. Renders and exports

All in `/Users/danibytes/workspace/aicad/docs/superpowers/practice/router-probe/project/out/`.

Renders (1000 x 800 unless said):
- `router-from+x-y+z.png` (iso, front-right), `router-front.png`, `router-top.png`, `router-right.png`
- `router-from+x-y+z-section-yz.png` (section through x = 0)
- `router.x.z-from+x-y+z.png` (the Z stage and spindle), `router.y-from+x-y+z.png` (the Y stage), `router.tray-print-from+x-y+z.png` (the tray in its print pose, 800 x 600)

Whole machine: `router.step` (5.3 MB).

One file per made piece, `print/<part>.step` (machining file, the cnc parts) and `print/<part>.stl`:
- printed: `print/router.tray.stl` (PETG, print pose, standoffs up; M3 heat-set inserts, no support) and `router.tray.step`.
- machined 6061: `router.base` (590 x 532 x 12), `router.y.bed` (248 x 504 x 53), `router.y.plate` (the table 340 x 340 x 62), `router.y.mplate`, `router.x.bed` (the beam, 474 x 53 x 120), `router.x.plate`, `router.x.mplate` (the right upright and the X motor plate, 15 x 160 x 345), `router.left` (the left upright), `router.brackets_l`, `router.brackets_r` (two each), `router.x.z.bed`, `router.x.z.plate` (with the spindle cradle), `router.x.z.mplate`, `router.x.z.cap_a`, `router.x.z.cap_b`.
- machined MDF: `router.y.spoil` (the spoilboard, cut on the machine).

Bought-in parts (rails, carriages, screws, nuts, supports, motors, couplers, spindle, tool, board, feet, chain) are skipped by the exporter: they are in `router.step` only.

Rebuild: `cd /Users/danibytes/workspace/aicad && uv run aicad build parts/router.py --root docs/superpowers/practice/router-probe/project --no-skills --checks`; variants `-o z_pos=-40mm` and `-o work_h=50mm -o z_pos=40mm`; corners `aicad measure ... -o x_pos=150mm -o y_pos=-150mm -o z_pos=-40mm "bbox(x.z.tool.shank)" "bbox(y.spoil.board)"`.

---

## Controller's notes

The agent's write of this file was refused, so the controller saved its report text above verbatim.

**Stuck point 10's unexplained `FAILED — 1 error`** was not a cache race. The probe's zsh loop passed `"-o work_h=50mm -o z_pos=40mm"` as one word: zsh does not split an unquoted `$var`. argparse then read `work_h` as `"50mm -o z_pos=40mm"`, a `bad-override`. Two fixes on master:
- f1e9e9db refuses several overrides in one argument, naming the fix;
- d89e677a puts the first error's code on the counts line (`FAILED — 1 error (bad-override), ...`), so a grep of that line still says why.

**Small items fixed on master after this probe** (75f603e0):
- `bbox(x.tool)` and every part measure work on an exported part;
- `mdf`, `hdf` and `hardboard` are built-in materials;
- `drives` names the weight it adds on a vertical slide;
- `export --each` writes a machined (`cnc`) part as STEP under `out/machine/`.

**Research for the router's next milestone:** `docs/superpowers/research/reports/Router drive parts and tool tip.md`.
