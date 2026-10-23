# Fab pack probe report (baseline, aicad master 07c99c77)

The pack is in `/home/claude/aicad/docs/superpowers/practice/fab-probe-baseline/project/fab/`, with an index and provenance table in `fab/README.md`. aicad's full build of `parts/router.py` ended `ok — 332 checks passed, 63 info`, with no errors and no failed checks. It took about 25 minutes here (tip_ok 1281s, turns 132s, with the test suite running alongside).

I did not commit anything and edited nothing outside my project folder. One disclosure on the off-limits rule: `aicad help --find` printed a few hit lines that came from `examples/router/parts/router.py`. I did not open, read or copy that file or anything else under it. The machining-parts skill also names `examples/router` in its text.

## 1. What I made

**Written by aicad (copied unchanged from `out/`):**
- `step/router.<path>.step`: 18 machined parts, e.g. `router.y.bed.step`, `router.x.z.plate.step`. `router.brackets_l.step` and `router.brackets_r.step` each stand for 2 identical brackets.
- `step/router.tray.step` and `stl/router.tray.stl`, the only printed part.
  - It is in print pose, 120 x 95 x 12, with 4060 triangles. I checked the STL myself: it is watertight, 0 open edges.
  - `aicad export --each --format stl` writes only the tray, because machined parts always come out as STEP.
- `assembly/router.step`: the whole machine, 156 solids, products named by path (`router.y.rails[0]`, `router.x.z.spindle`). It is flat, with no assembly tree and no colours. FreeCAD is not installed, so I did not open it there. I read it back with OCP and grepped the product names.
- `cables/router.cuts.tsv` and `cables/router.harness.yml` from `export --format cables`. wireviz is not installed, so the harness was not rendered.

**Written by me (scripts in `fab/scripts/`):**
- `bom.csv` (69 rows), made by `make_bom.py`.
  - It covers 21 made parts with process, material and aicad's stock blank, 25 bought items, 16 fastener lines and 7 cable lines.
  - Sources are aicad's `inspect --json` tree, its `cnc-stock` diagnostics, its `screw_fits` check messages and its cuts.tsv.
  - Fastener counts are mine, cross-checked against the hole tables (e.g. 20 M5x16, 16 M5x20, 96 M3x10).
  - The design has no washers, nuts, T-nuts or extrusions. `bom.csv` row F16 records that explicitly. The only inserts are the 4 M3 heat-sets in the tray.
- `holes/*.csv` and `hole_tables.md`: 18 plates, about 400 holes.
  - I read these from aicad's STEP geometry with OCP, grouping coaxial cylinders and cones.
  - Each hole has axis, position in the part's own axes and from the blank's corner, diameter, kind, thread, depth and entry face.
  - Kinds covered: tapped (thread and depth), clearance, counterbore, countersink and bores.
  - Thread length on blind taps is derived by me (drill depth minus 0.5D, the design's `tap()` rule).
  - I spot-checked the diameters with `aicad measure` (Ø3.3, 5.5, 4.2, 5.0) and they match.
- `cutlist.md`:
  - There are no extrusions in this design.
  - The rail and screw cut lengths are mine: 500, 450 and 240 rails, 428, 410 and 198 screws, with hole phase and journal ends read from `MGN12.holes` and `SFU1204.ends()`.
  - The cable table and the buy block are aicad's.
- `build_order.md`: 29 steps. Each step is tagged `[reach]` where an aicad reach check backs it, `[probe]` where it is my ordering, or `[open]` where nothing in the model covers it.

**Numbers aicad checked:**
- **Reach:** 54 `reach` checks pass, and they give the hex key per screw: M3 2.5mm, M4 3mm, M5 4mm, M6 5mm, with ball-end keys for the nut and tray screws. The carriage screws pass in stated states (spoilboard off for Y, Z stage off for X, caps and spindle off for Z).
- **Screw engagement:** 51 `screw_fits` pass. The M3x12 carriage screws engage only 3.2mm in the carriage's 3.5mm tap. Seven short-engagement warnings are allowed in the design.
- **Feet:** `feet_ok` gives 49.5kg, with 9.34 to 10.3kg per foot against the 8 to 12kg window.
- **Drives:**
  - Torque needed vs available: Y 155 vs 169mN·m (x1.1), X 162 vs 169 (x1.0), Z 93.2 vs 894 (x9.6).
  - Critical speed is at least 9,556rpm against the 1,500rpm run speed.
  - A stalled motor pushes 1.72kN into the BK10, rated 3.1kN.
- **Working area:** `covers` passes for the 300 x 300 area with 0mm to spare.
- **Tip stiffness:** `tip_ok` straddles in the wood case (X 34.7 to 186µm against 100) and the aluminium case (18 to 97.3µm against 25). Both are allowed in the design, with reasons.
- **Cables:** cut lengths are spindle 1640 (+102), Z 1280 (+51), X 1040 (+51), Y 430 (+51), plus three 300mm stock motor leads.
- **Machining:** stock per part, rail-datum flatness (0.025 per 200mm), cnc-setups (3 or 4 on the tables, X plate and X bed), and cnc-hole-depth infos.

## 2. Stuck points

1. **No BOM export.**
   - I wanted a bill of materials from aicad. Instead I assembled it from `inspect --json`, diagnostics and check messages.
   - Fastener size, length and count exist only inside `screw_fits` message text (`M5x16`) and port pattern counts, not as a list.
   - A `--format bom` listing every part by designation, every screw by size x length x count, and made parts with stock would remove most of my hand work. Washer and nut counts would come out as zero, not as silence.
2. **No hole-table output, and no thread or depth in `inspect`.**
   - `inspect` gives hole points as `uv` in an unstated feature frame, not part coordinates.
   - It shows no depth, no diameter and no entry face.
   - The `pilot`, `set_screw_channel` and `access_holes` features show no hole spec at all.
   - I wrote an OCP reader for the STEP files.
   - The 8 M3 holes cut by `Cut(base, by=clip)` appear in no feature list. Only the STEP geometry reveals them.
3. **Machined STEPs sit in assembly axes.**
   - The Y motor plate is at x 250.2 to 262.2, and the left upright is at y 100 to 260 and x -250 to -235.
   - The stock lint names its blank dimensions in a different axis order from the STEP (the bracket is "40 x 45 x 50", but the STEP bbox is 40 x 50 x 45).
   - There is no per-part datum or origin, so I added `rel_min_corner` columns myself.
4. **STEP names are paths, not BOM designations.**
   - `router.y.rails[0]` carries no `MGN12`, no length and no material. A shop cannot match it to a catalogue part without my BOM.
   - Identical parts (brackets l/r, caps a/b, alike instances) get separate or merged files with no quantity in the name.
5. **Cut lists exist only for cables.**
   - Nothing covers rails or ball screws (cut length, hole phase, end machining).
   - The MGN12 240mm rail has no stock-length warning. The end machining numbers come from `SFU1204.ends()`, and I had to guess what its field names mean.
6. **No build-order or sequence output, and reach does not generate an order.**
   - `reach` verifies screws in the states the design declares. I cannot ask "in what order can this be assembled".
   - I argued that reachability is monotone, so bare-bed-first steps are safe. That is my reasoning, not a check.
   - Nothing checks the ball screw's insertion path through the nut, BF10 and BK10.
   - Nothing checks that carriages can slide onto the X rails: they end 4.7mm and 10mm short of the uprights, so carriages must go on before the uprights.
7. **Some fasteners and operations are outside `reach`.**
   - Not reach-checked: the 8 clip screws, the foot studs and the heat-set insert installation.
   - Not modelled at all: the BK10 lock nut (M10x1), the gas strut and its mounts, the igus chain brackets (bought, not modelled), and the spindle's cable connection (aicad says "its lead starts there").
   - The washer, nut and T-nut section of the brief returns an empty list.
8. **Parts list gaps.**
   - Quantities of HT_T50R, HT_T18R and JST_XH came from the design docstring and cuts.tsv, not from the model.
   - The board is "CTRL_100x75" (assumed), while the catalog's `mks_dlc32` is 90 x 70.
9. **Fab-process mismatch.**
   - The spoilboard is "cut on the machine itself as its first job", but its 4 countersunk screw holes are needed before that.
   - A bootstrap path (a shop-cut board, or hand drilling) is not stated.
10. **Bolt-on detail the model cannot express.**
    - Hole centring and positional tolerances: only default shop tolerance appears. Nothing flags that the hole phase for rail pitch is a fit.
    - The motor leads need turning on the motor square to exit toward a junction, and nothing outputs this as an instruction.

## 3. Commands that failed

- `aicad inspect router.base.y_taps --root R parts/router.py` failed with `bad-target: no such file`. The first positional is the target file, then paths. My mistake, but the error does not suggest the swap.
- `aicad build ... --only mech.tip_ok,tip_ok --json` failed with `unknown-check`. `mech.tip_ok` is not a prefix. The error lists valid prefixes (`tip_ok`, `turns`, `reach`, ...), which helped. A single bad prefix refuses the whole list.
- My first `aicad export ... --format cables` ran about 25 minutes (full checks, no `--no-checks` allowed for this format) and finished fine. I started a duplicate by mistake and killed it.
- `uv run aicad ...` prints the `UV_NATIVE_TLS` deprecation warning on every call. It is noise, not an aicad error.
- Harness-side, not aicad: foreground `sleep`, `pkill -f` (killed my own shell, exit 144), and `Bnd_Box.Get()` in OCP (fixed with `CornerMin/Max`).

## 4. What a builder would trip over in the design

1. **Carriage screw engagement.** The M3x12 carriage screws engage 3.2mm of a 3.5mm tap (48 screws). A 0.3mm thicker plate or a deeper counterbore bottoms the screw.
2. **X stage assembly order.** The X rails stop 4.7mm and 10mm short of the uprights, so carriages must be on the rails before the uprights go on.
3. **Y bed bolts.** They are only reachable with the table at one end of travel (8 of 8 only between two positions). Bolt the bare bed down first.
4. **Short-engagement screws (seven allowed warnings).** M5x12 brackets into 12mm base (9.2mm), M5x16 beds into 12mm plates (9.5mm), the M5x20 spoilboard into the 12mm table (8.2mm). The design says a longer screw would break out of the underside.
5. **Tray posts are 6mm.** The tray posts are 6mm in the code, though the docstring says 8mm. The M3x8 into the insert engages 6.4mm of a 6.7mm hole, so inserts must be fully seated.
6. **Foot taps run through the base.** The M6 foot taps run through the 12mm base (Ø5 holes appear on the top face). The back-right foot sits at y 253, not 250.
7. **Poor material yield.** The cable mast is 362g from a 6.8kg block (5%), the Z plate 1353g from 6.7kg (20%), and the table 3848g from 22kg (17%). Expect high shop quotes and look for a bent or built-up alternative for the mast.
8. **Very thin margin on X torque.** X needs 162mN·m of 169 available (x1.0, 4% margin).
9. **Stiffness straddles are allowed, not resolved.** X straddles in both wood and aluminium cuts, and Z's wood case is a hair over. Play alone is 56µm against the 25µm aluminium target, so the nut should be a preloaded (double-nut) SFU1204.
10. **No Z counterbalance in the model.** The 35N gas strut is bought, not modelled, with no mounting points, and without it the Z stage drops when power is cut. The BK10 lock nut and the chain brackets are not modelled either.
11. **Spindle cable and controller board are open.** The spindle's connection to its cable is undefined, and the 10.4A spindle cable ends in unrated ferrules, which is the design's own choice, not a datasheet. The board is an assumed 100 x 75 part.
12. **The Y table is 340mm wide, but the cutter just clears.** Table-over-motor clearance is 1.8mm and the cutter goes 1mm into the spoilboard: tolerances on the base-to-bed bolting matter.
