*Saved by the controller from the agent's final message.* A fresh Sonnet run on `../BRIEF.md`, aicad pinned at `e220b97b` (master, before R2) in its own worktree, starting from `examples/router` at `d5d9dd7f`.

**Controller's check:** a cold `aicad test` in `project/` passes, 318 checks (3 info) in 59s.

**Measured** (`evals/probe_runs.py`, `../metrics.md`): 84 tool calls, 32 minutes wall, 22% of it in builds, 39 lookups (2 missed), 11 failed builds. API-equivalent cost $6.89.

**Notes:**
- Its whole-machine STEP exports (2.7MB, `exports/machine/` and `exports/print/`) were moved out of the repo, to `.superpowers/sdd/probe-exports/router-stiffness-probe-baseline/`.
- It reports seeing other sessions' file names (including R2's) in the shared scratchpad while listing it. It says it opened none.
- **Its hand-built stiffness model is an independent cross-check on R2's `tip_ok`.** It puts the as-received router at 57µm (X), 38µm (Y) and 26µm (Z) at 30N, each inside the band R2's prototype reported at planning: X 43–161, Y 44–110, Z 20–59µm.

---

# R2 baseline probe: router stiffness (aicad e220b97b, master). Run 2026-10-14/15, about 100 tool calls.

Project folder: `/Users/danibytes/workspace/aicad/.claude/worktrees/r2-baseline/docs/superpowers/practice/router-stiffness-probe-baseline/project`. The full build of `parts/router.py` after my changes passes: 318 checks, 3 info (`unused-port` on the `rail_mid` port I added for the probe), the one allowed chain-separator warning.

## 1. What I built

**Short version.** aicad has no tip-deflection check at this commit. I wrote my own model of the whole cutting loop (`scratch/fe.py`, `scratch/model.py`). Baseline: the router misses the wood tolerance on X and the aluminium one on X and Y. A 2in stub cutter, 20mm uprights and a 16mm base fix both. Aluminium to ±0.025 holds only as a relative tolerance within one setup, because the ball screws' lead accuracy, not stiffness, limits it.

### The cutting forces I design to, and their sources

- **Wood and plywood (±0.1mm):** 30N tangential, full-width slot, 1/4in cutter.
  - `cutting_force("hardwood", EndMill("C3D_201"), fz=0.04, ap=2.5 to 3mm, ae=6.35mm)` gives 26 to 31N.
  - It matches aicad's design point of 25 to 30N for 1/4in wood roughing (`aicad help cutting`).
  - aicad's slot split of 30N: 11.7N along the feed, 23.6N across, 9.0N axial.
- **Aluminium 6061 finishing (±0.025mm):** 10N, taken from aicad's "10N finishing" design point.
  - `cutting_force("aluminium_6061", EndMill("C3D_278Z"), fz=0.03, ap=5mm, ae=0.2mm)` gives a mean of only 1.95N (4.7N for the 3-flute #201).
  - I took 5x the estimate because the estimate sits outside its measured chip-thickness range (±35% or worse), and a single flute at light engagement peaks above its mean.
  - Finishing passes are limited to ae ≤ 0.2mm, ap ≤ 5mm.
- **Acceptance rule (my choice):** tip deflection ≤ half the tolerance. That is 50µm for wood and 12.5µm for aluminium. The other half goes to lead error, backlash and thermal growth.

### The model

- **Scope:** a 3D beam and spring solver, ~400 lines of numpy. It follows the loop the cut closes:
  - cutter, then spindle and Z plate, Z carriages, X plate, X carriages, the X beam, two uprights, foot brackets, the base plate, the Y bed's bolts, Y carriages, the table, and the workpiece at the tip.
- **Load:** +F on the tip and −F on the workpiece, so the result is the tip's displacement relative to the workpiece.
- **Members:**
  - The cutter is a stepped carbide beam: flutes as 0.8·D, carbide E 600GPa, from aicad's materials.
  - The X beam is a U-channel with section properties computed from the drawn section.
  - The uprights are beams: a 15 x 160 plate is 5.1e6mm⁴ in y but only 45,000mm⁴ in x.
  - The foot brackets are L-shaped beams.
  - The base is a 21 x 20 beam grillage. Refining the mesh to 41 x 39 moves the result less than 1%.
- **Springs, from aicad's own catalog data:**
  - MGN12H Z0 carriage radial rigidity 63 N/µm, lateral taken equal, spread over its 20 x 20 mounting pattern for moment stiffness.
  - SFU1204 nut 255 N/µm, in series with the screw's E·A/L (root diameter 9.7mm, length varying with position) and BK10 axial rigidity 65 N/µm.
  - Bolted joints at M5 bolt stiffness. I solve with the joints at bolt stiffness and with them rigid, as bounds.
- **Checks on the model:**
  - Hand check of the cutter alone: 0.725 µm/N, matched.
  - Portal-frame sway of the uprights: consistent.
  - aicad's own `holds()` on the beam, uprights, brackets and base moves its loaded point 6.5 to 10.5µm along x at 30N (mine for those parts: about 9 to 13µm).

### Deflection at the tip, worst over the working area

Poses swept: x_pos, y_pos in −150/0/150 and z_pos in −40/0/40 (27 poses).

| | X | Y | Z |
|---|---|---|---|
| **As received** (#201, uprights 15, base 12): compliance, µm/N | 1.78 to 1.90 | 1.10 to 1.28 | 0.79 to 0.85 |
| as received, whole 30N on one axis, µm | 57 | 38 | 26 |
| as received, 10N aluminium, µm | 19.0 | 12.8 | 8.5 |
| **R2 design**: compliance, µm/N | 0.91 to 0.96 | 0.57 to 0.78 | 0.48 to 0.55 |
| R2, whole 30N on one axis, µm | 28.8 | 23.4 | 16.5 |
| R2, 10N aluminium, µm | 9.6 | 7.8 | 5.5 |

- **Wood slot at 30N, error across the cut** (for a slot along X the error is in y, and along Y it is in x):
  - as received: 32µm along X, 47µm along Y, depth 13µm;
  - R2: 21µm along X, 24µm along Y, depth 7.9µm.
- **Bounds and sensitivity on the R2 design:**
  - joints rigid: 27.7 / 22.7 / 15.9µm at 30N;
  - spindle shaft at 20 N/µm (the DC52's stiffness is unpublished, so this is an assumption): 32 / 25 / 16.5µm at 30N, and 10.7 / 8.3 / 5.5µm for aluminium at 10N;
  - MGN15H-class 87 N/µm carriages: no change worth reporting.
- **Position dependence is weak, under ±10%.**
  - Worst for x_pos: x −150, y −150, Z up.
  - Worst for y_pos: table at y −150, Z low.
  - Worst for z_pos: x 0, table at y −150, Z low.

### What decides each axis

Energy shares of the compliance; µm at 30N for R2, mid-area.

- **As received:**
  - X: cutter 41%, uprights 20%, base 17%.
  - Y: cutter 57%, X beam's open-channel torsion 23%.
  - Z: base plate 53%, X beam 30%.
- **R2, X (27µm total):** cutter 8, uprights 5.2, base 4.6, X carriages 3.1, beam 1.8, Z carriages 1.5, brackets 1.3.
- **R2, Y:** beam torsion 8.9, cutter 8.0.
- **R2, Z:** beam 7.0, base 5.6.

The ball-screw chains (nut, screw, BK10) contribute about 1µm per axis at 30N. Tip position matters little. What decides the result is the 45mm of carbide the cutter hangs out, 15mm uprights bending their weak way, a 12mm base the whole loop closes through, and an open channel beam twisting under a force 143mm from its axis.

### Verdict per axis

- **Wood and plywood ±0.1mm at 30N:** the as-received machine passes Y and Z but misses X (57µm against the 50µm rule). The R2 design holds on all three: 29 / 23 / 16.5µm.
- **Aluminium finishing ±0.025mm at 10N:** the as-received machine misses X (19µm) and Y (12.8µm, just over). The R2 design holds on all three: 9.6 / 7.8 / 5.5µm. The margin is 1.3 to 2.3x, and 1.2x with the spindle assumption.
- **Not deflection:** the SFU1204's C7 lead error (±0.05mm per 300mm, from aicad's ball-screw data) and its 0.05mm of play (aicad's `play` field, taken out by firmware) already exceed ±0.025. A heated 6061 frame also grows about 7µm per kelvin over 300mm. So I promise ±0.025mm in aluminium only for features within one setup and about 100mm, with a skim pass, and ±0.05mm absolute over the whole 300 x 300 area. The wood tolerance stands as stated.

### Design changes made

- **Cutter:**
  - New `STUB_250_2F` and `STUB_250_1F` in `lib/router_parts.py`: 1/4in, 12.7mm flute, 50.8mm overall, 32.8mm out of the ERM11 against the #201's 45.5mm.
  - The geometry is that of a catalogue stub (Alfa Tools SCS61347, 1/4 x 1/2in LOC x 2in OAL, found by web search, not opened as a datasheet). The part number is the buyer's.
  - `Router`, `XStage` and `ZStage` default to `STUB_2F`. The cradle follows it, 12.7mm down the plate, with no overhang.
  - Use `Router(end_mill=STUB_1F)` for aluminium.
- **Uprights:** 20mm instead of 15 (`UP_T`), both. The left upright's outer face goes to −255. The X BK10 and motor move 5mm out (`X_BK_AT`), the X screw is 415mm, and the right upright's outer face is at 249.7. `Upright` gained a thickness parameter.
  - The first two builds with thicker uprights failed `turns`: the X plate hit the right upright, then the X nut hit the BF10. Both are fixed by the 5mm shift and the longer screw.
- **Base:** 16mm instead of 12 (`BASE_T`), extended to x −300 and 295. The machine weighs 54.6kg (was 49.5). `feet_ok` still passes.
- **Screws:** the left upright's M5 now 25mm, and the X motor plate's M5 25mm through a new `Stage.bed_screw_len`.
- **Machinability fixes** (R3 fillets on vertical inside corners): the base's front-tab roots, the foot brackets' L corner and the chain riser's L corner.
- **Ports added** so the stiffness and reach probes can name parts: `x.z_plate`, `z_bed`, `z_screw`, `z_nut`, `z_mplate`, `z_carriages`, `z_rails`, `z_cap_a`, `z_cap_b`, `z_coupler`, `z_bk`, `z_bf` and `z_motor_part` on `XStage`, and `rail_mid` on `Bed`.

### Frame and drives, as aicad checks them

- **Gantry `holds()`** over the X beam, both uprights, the four brackets and the base (`scratch/frame2.py`), the cut put at the beam's rail plane, 30N "short":
  - passes for x, y and z, worst member at ×0.009, ×0.005 and ×0.001 of its allowable;
  - the load point moves 6.5 to 10.5µm (x), 1.7 to 15.4µm (y), 0.6 to 0.7µm (z).
  - Every metal screw joint reports `capacity-unknown`.
  - It differs from my model because holds loads the frame against the feet, and its load is on the beam rather than at the tip.
- **`drives` on each axis at `force=30*N`:** still pass in the 318. The X BK10 moved 5mm and the check still passes.

### Machined parts

Full notes in `exports/machining.md`: stock, setups, and a 3-axis verdict for every plate. aicad has no CNC check, so this is my reading of the geometry.

- **Fine in 2 to 3 setups:** base, both uprights, motor plates, the beds' ribs, trench and rail holes, the moving plates, the clamp caps.
- **Fixed in the model:** square vertical inside corners at the base tab, the foot brackets and the riser (R3 now).
- **Stay as drawn, with the reason:**
  - **End-face taps** (4 x M5 per end) on the 500mm Y bed and the 465mm X bed: the part has to stand on its end, so it needs a tombstone, a right-angle head or a tall mill. The motor plates have to bolt there.
  - **Nut bores** in the table's and plates' bosses are horizontal, so they need a third setup standing the plate on its edge.
  - **The Ø52 spindle saddle** and cap half-bores are half cylinders, a 3D ball-nose surface on a 3-axis mill, not a 2.5D pocket.
  - **The table and X plate** are cut from 62mm plate to leave a 12mm plate and a boss, about 87% waste. A bolt-on boss would fix it; not done.
  - **The cable mast is not machinable from plate as drawn.** An 8mm wall 115 x 112 with a 12mm post at its foot is 3D: it needs a 112mm block, about 95% waste. The fix is two plates screwed together; not done.
- **Fits are nominal:** the bores are drawn at Ø52.000 and Ø24.000, and the project's `[fits]` are still the printer's defaults. Call them out on the shop drawing as 52 +0.05/0 and 24 +0.03/0. A Ø52 band in a Ø52.0 ±0.1 bore can bind.
- Tapped-hole entry chamfers and edge breaks are shop-drawing notes, not modelled.

### Build order (`exports/build_order.md`)

Every screw passes `reach` in the finished machine. The order only has to keep three parts off the screws they cover, which I proved with `reach(..., without=[...])`:

- the spoilboard covers the table's 16 carriage M3: blocked with it on, reachable with it off;
- the whole Z stack covers the X plate's 16 carriage M3: blocked with the Z bed on, reachable with the whole stack off;
- the two clamp caps cover the Z plate's 16 carriage M3: blocked with them on, reachable with them off and the spindle on.

Order:

1. Feet's M6 studs at the bench.
2. Y bed onto the base (8 M5 through the trench floor, nothing in the trench).
3. Y rails, carriages, table (16 M3 with the spoilboard off).
4. Y screw, nut (6 M4 from the BF10 side), BK10 and BF10, motor plate, motor, coupler.
5. Both uprights, then each foot bracket (M5 across, then M5 down).
6. X beam between the uprights (4 M5 per end).
7. X rails, carriages and X plate (16 M3), before the Z stack.
8. X screw, nut, supports, motor plate (the right upright), coupler, motor.
9. Z stack built on the bench with its plate's 16 M3 before the caps. Then Z bed onto the X plate (4 M5, Z plate run to an end), spindle, caps, cutter.
10. Chain riser and mast (M4), chain, tray and board.
11. Cables, clips and ties last (`reach` leaves cables out of the tool's way).
12. Spoilboard last.

## 2. Stuck points

1. **No tip-deflection or stiffness check.**
   - I wanted the tip's displacement under a stated force along X, Y and Z over the working area.
   - I wrote a ~400-line solver (`scratch/fe.py`, `scratch/model.py`) and fed it aicad's catalog values.
   - What would have helped: a check that reads the cutter's tip, the carriage rigidities, `nut_k` and the supports' rigidity, which `CarriageSpec.rigidity`, `BallScrewSpec.nut_k` and `EndSupportSpec.rigidity` already carry but nothing reads. It should close the loop through the workpiece and report per-element shares.
2. **`holds()` cannot model this machine's path.**
   - A path with the Z plate on carriages fails as a mechanism ("x.z.plate is free to turn about x").
   - The spindle is refused ("no stiffness or strength data").
   - The load can sit only on a port of a path part, not at the tip, so the lever of the cut is lost. Z read 0.6µm in holds against about 12µm in my model.
   - It reports no displacement at a chosen point, only a "moves 6.5 to 10.5µm" range.
   - A plate path hands back a long list of parts to add rather than the guideway's sliding stiffness.
   - What would have helped: carriage and screw stiffness as path elements, a spindle with a radial stiffness, and a displacement read-out at a named port.
3. **Metal screw joints are `capacity-unknown`** ("not rated until R2's joint_ok"), so joint strength under the cut is unchecked.
4. **Exports plumbing.**
   - `x.z.plate` is refused ("does not export it"), so I added about a dozen ports.
   - `Load` refuses a Datum, so I added `rail_mid` on `Bed`.
   - A sub-assembly's sub-parts need a port each before any check can name them.
5. **No machinability checks.**
   - Corner radii, undercuts, setups, stock, waste and tool reach are all read by eye.
   - `hole.bore(fit="slide")` is nominal on a cnc part under the printer's `[fits]`, and there is no tolerance model.
   - Picking a vertical edge for `Fillet` means guessing face pairs.
   - There is no check that a 3D shape (the mast) can be cut from plate.
   - Missing from `export`: a hole table or BOM (STEP and the cable cut list only), and the WireViz harness (`wireviz` is not on PATH).
6. **Carriage screws were never reach-checked.** The baseline had `screw_fits` but no `reach` for each plate's `cscrews`. The final-state reach fails for the table's with the spoilboard on.
7. **`reach(without=)` takes direct children only,** so "the Z stack off" meant listing 15 exports. There is no object for a sequence of assembly states, so each build-order state is a hand-made check.
8. **Unpublished numbers.**
   - The DC52's shaft and bearing radial stiffness, and the collet's. I ran 20 N/µm as a sensitivity: it adds about 3µm at 30N.
   - The Newport feet's stiffness. The loop is self-equilibrated, so it should not matter.
   - A stub cutter is not in the catalogue, so I wrote my own `EndMillSpec`. The 1-flute peak force against the mean is not modelled. `cutting_force`'s feed/across split at ae 0.2 is "not exact".
9. **Model limits (mine):** plates other than the base are treated rigid, and the X channel's shear-centre offset, the spoilboard's stiffness, the stepper's and coupler's torsion (about 0.3µm), thermal growth and screw lead error are not modelled. The bolted-joint bounds move the answer by 3 to 4%.

## 3. Commands that failed

- **`holds` on the gantry, first tries** (`scratch/frame1.py`, with `--only gantry`):
  - `x.z.plate` is not exported;
  - the path "is not connected" until I listed the guideway parts;
  - the spindle has "no stiffness or strength data";
  - the frame is "a mechanism" (`x.mplate`, then `x.z.plate`, free to turn about x).
  - A second script with `--only gantry` failed with `unknown-check`, which hid a real error: `Load` refuses a Datum. Fixed with the `rail_mid` port; `--only holds` is also unknown, only the `name=` prefix works.
- **`aicad build parts/router.py` after thickening the uprights:** `turns` failed twice. The X plate touched the right upright at x_pos 149.7, then the X nut touched the BF10 at x_pos −150. Fixed as above.
- **`reach(...)` on the plates' carriage screws:** failed by design for the spoilboard, the Z bed and the clamp caps, passing only with `without=` (the finding).
- **My own slips:**
  - `sed -i` with a newline inside the pattern (zsh and BSD sed).
  - A `bash` call to a tool name that does not exist.
  - My first `aicad build` redirected its output into the shared scratchpad. Its `ls` showed other sessions' file names, including router_after and r2-related ones. I did not open any of them.
- **`aicad export --format cables`** wrote the harness, but WireViz is not on PATH.

## 4. Renders and exports (all inside the project)

- **Renders:** `renders/poseA/` (y_pos=150, x_pos=−150, z_pos=−40) and `renders/poseB/` (y_pos=−150, x_pos=150, z_pos=−40), each with the views `router-from+x-y+z.png`, `router-from-x+y+z.png` and `router-top.png`, 1200 x 900. Each pose has the table at one end of Y, the carriage at an end of X and Z at its lowest.
- **STEP for every machined plate**, `exports/machine/` (made with `aicad export parts/router.py --format step --each --out exports`):
  - `router.base`, `router.left`, `router.x.mplate`, `router.x.bed`, `router.x.plate`, `router.x.z.bed`, `router.x.z.plate`, `router.x.z.mplate`
  - `router.x.z.cap_a`, `router.x.z.cap_b`, `router.x.mast`, `router.x.riser`
  - `router.y.bed`, `router.y.plate`, `router.y.mplate`, `router.y.spoil`
  - `router.brackets_l` and `router.brackets_r` (a pattern each)
  - `exports/print/router.tray.step` (printed PETG)
- **Machining and build notes:** `exports/machining.md` and `exports/build_order.md`.
- **Results:** `exports/tip_deflection_results.txt` (the full sweep for all six configurations) and `exports/cables/router.cuts.tsv` and `router.harness.yml`.
- **Stiffness model and sweeps:**
  - `scratch/fe.py`, `model.py`, `final.py`, `variants*.py`, `mesh.py` and `shares.py`;
  - `scratch/frame2.py` (aicad's holds on the gantry), `reach1.py` and `reach2.py` (build-order reach).
  - Run them with `uv run python scratch/final.py`.
- **Source changes:** `parts/router.py`, `lib/router_parts.py` and `lib/stage.py`.
