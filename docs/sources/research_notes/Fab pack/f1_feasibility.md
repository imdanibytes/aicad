# F1 feasibility: measured first

**Date:** 2026-10-23, a cloud session, master + the F1 spec (`d5b8269`). This is Task 1 of `docs/superpowers/specs/2026-10-23-aicad-f1-fab-pack-design.md` §7: measure first, before the plan fixes its numbers.

**The machine.** It has 4 CPUs, and a full pytest suite ran beside every measurement, so every timing has its load average (`os.getloadavg()`, the same three figures `uptime` prints) beside it.
- **How timings are scaled.** The calibrator is the router's no-checks build, timed in every script's process. It took 19.1 to 20.6s across loads of 1.5 to 7.3: 19.3s at load 1.7, 19.9s at 4.9, 19.3s at 7.2. So a single-threaded measurement here is slowed by at most about 8% by the load. "Unloaded" figures below are the measured ones times 0.95, which is the fastest calibrator time over the mean.
- **A second, independent check of load sensitivity:** Y's greedy run took 67.5s at load 3.6 and 68.1s at load 2.0 (`logs/greedy_yx_vol_lazy.log`, `logs/greedy_y_stores.log`, the latter with `run_checks`' view, graph and unit stores set, which changed nothing).
- **How the router was built.** Every script builds it once per process with `aicad.project.build_file(router.py, checks=False)`, and every question is answered from that one `Built` tree (`common.router()`).

**Scripts:** `f1_feasibility/`. Each one runs with `uv run python "docs/superpowers/research/research_notes/Fab pack/f1_feasibility/<script>.py"`. Their raw output is in `f1_feasibility/logs/`.

## Summary

| # | Question | Answer | Script |
|---|---|---|---|
| 1a | `build_order`'s cost (§5) | **Far past the 30s budget.** Greedy disassembly with `states.verify`'s step, memoised and lazy, took 277s measured, about 263s unloaded, for the root and its three stages: Y 67.5s (53 steps), X 66.1s (63), Z 100.1s (57), root 43.5s (46). Without the lazy re-test, Y alone took 126s (120 steps). One `states.verify` of an order already found takes 76s across the four (Y 15.7, X 15.7, Z 40.4, root 4.5), which is 2.5x the cap on its own. Against the router's cold build on this machine (see 1d), the check would add more than the whole build. | `greedy.py` |
| 1b | Is greedy sufficient? | **Yes, on the router.** Every stage disassembles completely. No part that passed earlier failed when picked: 0 monotonicity breaks in 436 steps over 7 runs. The root disassembles only with `at=` set to Y's travel positions. With the tie-break by name or by volume, the order is complete either way; the tie-break changes only whether the order is plausible. By name, Y's rails go on before its bed. By volume, the root's Y and X go on before the base. | `greedy.py` |
| 1c | X's carriages before the uprights? | **Not found, and the verifier cannot find it.** The modelled MGN12H lifts straight off its rail (-y in the world, clear). And `_travel` sweeps only the part's own extent plus 5mm, so a 50mm slide along a 450mm rail passes. Swept until clear of the rail's end instead, a carriage is blocked by `x.mplate` after 257.5mm and by `left` after 162.8mm (the probe's 4.7 and 10mm), and either upright off frees it. | `carriage_probe.py` |
| 1d | What it adds to the cold build | **About +263s unloaded** as prototyped, or about +72s if it only verifies a given order: 3.4x and 0.9x the documented 78s cold build. This is single-threaded OCCT work and insensitive to the load: Y took 67.5s at load 3.6 and 68.1s at 2.0. It is about 10x what the stages' 42 existing `reach` checks cost here (26.8s and 26.7s). The cold build with checks measured here took about 16 minutes at load 6 to 7 (`cold_build.py`), which is not representative: §1.5. | `greedy.py`, `reach_calibrate.py`, `cold_build.py` |
| 2 | XCAF assembly STEP (§2.2) | **Works, and is cheaper than the flat file.** It has 47 products (43 parts, 4 assemblies) and 85 instances; the 12 carriages are one `MGN12H` product. Writing takes 1.7s (document 1.1, write 0.6), plus 0.4s to canonicalise, against 8.0 to 8.4s for the flat export. The file is 4.56MB, 0.67x the flat 6.81MB. It reads back with the tree, names, 85 of 85 instances, every placement within 7e-28mm and colours per process. **A fixed time stamp is not enough for byte reproducibility.** The NAUO ids come from a process-wide counter, and the colour block's order changes between processes. Renumbering the NAUOs and a canonical colour block (`canon.py`) make two processes write identical bytes. | `xcaf.py`, `canon.py` |
| 2b | Can congruent parts share a product? | **Yes, where `_same_body` holds** (same class, congruent in its own frame). `cap_a`/`cap_b` become one product, the four `brackets_l`/`brackets_r` one, and the eight HT_MB4A clips across the tree one. No other congruent bodies exist (screened by volume and principal moments), either across classes or under a rigid motion. | `xcaf.py` |
| 3 | Holes the features miss (§3) | **8 of 425.** The router has 20 machined parts (process `cnc`, the MDF spoilboard included), with 425 B-rep holes and 417 feature holes. Every feature hole lies on a B-rep axis at 0.000mm. The 8 unlisted holes are exactly the 8 clip `MountCut` taps (Ø2.5 x 6mm blind, M3): 5 on the base, 1 each on `x.bed`, `x.mast` and `left`. Nothing else is missed: no pocket, slot or cut leaves a hole-like cylinder. The plain `Holes(d)` features (`pilot`, `set_screw_channel`, `access_holes`, `access`) all resolve through `hole_axes`. | `holes.py` |
| 4 | Screw lengths (§1.3) | **The spec's rule disagrees with 200 of the 256 declared screws.** Its "shortest past `min_engagement`" (1·d into a tap) always derives shorter. Variant C agrees with all 256: 2·d into tapped aluminium (W2's `ENGAGE_ALU`), capped by a blind floor and, for a tap through its part, by that part's far face, else the longest length within those that still engages 1·d. The flat graph has **292** screws, of which 36 are the spoilboard's clamp grid (empty holes, `reach(empty=)`), so 256 are real. Every real screw has a declaration and a length. The probe's hand count holds: 20 M5x16, 16 M5x20, 96 M3x10. The clip screws (8), the coupler's clamp screws and the feet's M6 studs are **not graph screws** at all. | `screws.py` |

## 1. `build_order`'s cost (§5)

### 1.1 The prototype

`greedy.py` runs greedy disassembly over an assembly's direct children:
- **One step is `try_off`.** It is `kernel.states.verify`'s loop body for one part, with the parts already off given as `left` and with `fixes=False`. It takes the part's companions (`_companions`) and its own screws (`_holding`), reached by `access._reach` with `heads=_screw_heads(...)` in each position. Then it sweeps the part straight out along `_candidates`' directions (`_sweep`, `_extent + CLEAR`).
- **Why not `verify` itself.** Calling `verify(order=prefix + [c])` would re-verify the prefix for every candidate, which is O(n³).
- **The declaration** is a `Reach(targets=())`, so `_needed` is empty, with `desk=False` (the bench) and `at=` the node's positions.
- **Cables go on last**, so they are off first and left out of every sweep, as `verify` does.
- **Each round tests every remaining child.** Of those that pass, one is taken off by the tie-break, and its step is run again as it is taken, because its companions may have grown.
  - **memo:** a child that passed once stays passable (monotone removability), so it is not re-tested until it is picked.
  - **lazy:** a child that failed is re-tested only once one of the units its failure named has come off. These are the tool's blockers or the sweep's obstacles: the directional blocking graph.
- **The found order is then verified once** with the real `states.verify(without=order)`.
- **Tie-breaks:** `name`, or `volume` (the smallest off first, which is the spec's "largest volume last off").

### 1.2 Results

The figures are from `logs/greedy_*.log`. A "step" is one `try_off` call, picks included.

| node | children | not cables | rounds | steps | total | per step (max) | whole-order `verify` | load (1 min) |
|---|---|---|---|---|---|---|---|---|
| `router.y`, by name, memo only | 16 | 16 | 16 | 120 | 126.1s | 1.06s (16.5) | 17.3s, pass | 4.25 |
| `router.y`, by volume, memo and lazy | 16 | 16 | 16 | 53 | 67.5s | 1.43s (14.9) | 15.7s, pass | 3.57 |
| `router.x`, by volume, memo and lazy | 21 | 21 | 21 | 63 | 66.1s | 1.22s (15.0) | 15.7s, pass | 5.00 |
| `router.x.z`, by volume, memo and lazy | 19 | 19 | 17 | 57 | 100.1s | 1.54s (10.5) | 40.4s, pass | 2.28 |
| `router`, by volume, memo and lazy, as placed | 29 | 22 | 21, **stuck** | 44 | 17.1s | 0.58s (7.0) | n/a | 2.29 |
| `router`, by volume, memo and lazy, `at=` Y at ±150mm | 29 | 22 | 22 | 46 | 43.5s | 1.65s (24.2) | 4.5s, pass | 2.04 |

**The orders found, as build orders** (the disassembly reversed):
- **Y (by volume):** bed, rails[1], rails[0], plate, carriages[3], [2], [1], [0], spoil, mplate, motor, coupler, bk, screw, bf, nut.
  - By name, it was rails[1], rails[0], bed, plate, ...: the rails stand on nothing until the bed comes up under them. Both orders verify.
- **X (by volume):** bed, rails[1], rails[0], plate, carriages[2], [0], [3], [1], z, mplate, motor, mast, chain, coupler, bk, riser, screw, bf, nut, sp_clip, beam_clip.
  - The carriages go on before `mplate` (the right upright), but only by the tie-break (§1.4).
- **Z:** bed, bk, spindle (its plate came off with it), mplate, motor (with its coupler), rails[1], rails[0], carriages[3], [1], cap_b, carriages[2], [0], cap_a, screw, nut, bf, cutter.
- **Root (`at=` Y's travel):** y, x, base, left, tray, board, the five feet, the four brackets, the clips.
  - The base comes third: what remains is not checked as held, and "largest volume last off" leaves Y, not the base, as the foundation.

**The first step where nothing came off (the root, as placed):** in round 21 only `base` and `y` remain, and neither comes off.
- **The blocker:** y.bed's 8 M5 `mount_taps` (down into `base.y_taps`) are under Y's own table, `y.plate` ("tool-blocked: its screw router.y.bed.mount_taps hole 1 ... blocked by y.plate").
- **The fix:** `at=any_of([y.travel.to(-150mm), y.travel.to(150mm)])`, the positions the router's own `reach(self.y.bed.mount_taps, ...)` uses. With it, the root disassembles.
- **What it means for the spec:** `build_order(at=)` must be given on the router's root. The default `at=None` gets stuck.

**In every stage, the first round's removable parts** were the outer ones: `bf`, `motor`, `nut`, `spoil`, and on X also the clips, `chain`, `mast`, `riser` and `z`.
- The parts blocked first were the plate, the carriages, the rails and the bed, all by a tool. The carriage screws are under `spoil` on Y and under `z.bed` on X; the rails' screws are under the plate or the carriages.
- `mplate`, `screw`, `bk` and `coupler` were blocked by a sweep: each is wedged between the motor, the screw and the bed.

### 1.3 Where the time goes

A failing sweep is the expensive step: it tries every candidate direction, each stepping 0.5mm along touching faces with a `BRepAlgoAPI_Common` per step.
- **Y, round 1:** `mplate` 14.9s, `screw` 7.5s, `bk` 5.3s. These three failures are 27.7s of Y's 67.5s.
- **Z:** each rail's pass costs about 9.7s, swept along its carriages.
- **Picks:** the re-run of each pick doubles every passing step. Most picks passed in the same round with the same `left`, so their re-run is redundant, about 15s of Y's 67.5s.
- **Lazy re-testing** halved Y's cost, from 120 steps and 126s to 53 steps and 67.5s.
- **Memo alone** saved 32 steps on Y against a plain O(n²) run (152 steps estimated).

The best design this prototype points to (lazy, memo, no re-run of a same-round pick) would cost about 50s on Y. The four nodes would then cost about 200s, still about 7x the cap. Only a much cheaper sweep, a declared `order=` verified once (76s), or both could come near 30s.

### 1.4 Is greedy sufficient, and did a tie-break matter?

- **Sufficiency.**
  - Every stage reached the end under both tie-breaks tried (Y by name and by volume; X and Z by volume).
  - The root reached the end under `at=`.
  - No candidate that passed earlier failed when it was picked: 0 monotonicity breaks, counted by the `!!` line in `plan`.
  - Lazy re-testing never left a part stuck that a full re-test would have freed: the lazy and memo-only runs on Y both finish.
  - So greedy is sufficient here, as §5 argues.
- **The tie-break mattered for plausibility, not for finding an order.**
  - By name, Y's rails go on before its bed.
  - By volume, the bed goes first, but at the root Y and X go on before the base.
  - This is the `LIMITS` gap, "what remains not checked as held", showing up as an order a person would not follow. A tie-break that keeps the part everything stands on (its contacts' normals facing up, or the one that holds the feet) until last would fix both.
- **X's carriages before the uprights: not found** (`carriage_probe.py`, `logs/carriage_probe.log`).
  - In the root's flat view, with everything off but the base, Y, `left` and X's bed, rails, carriages and `mplate`, `x.carriages[0]` comes off along -y (world) with both uprights on. On X alone it comes off along +z (X's axes), the same direction.
  - Of the six axes, only the ones into the rail are blocked. ±x is "clear", but the sweep length is `_extent + CLEAR` = 50.4mm: the carriage slides 50mm along a 450mm rail and is still on it.
  - So two things hide the constraint:
    - **The modelled MGN12H does not trap its rail.** It lifts straight off the top. A real carriage's balls hold it in the rail's grooves, so it leaves only by sliding off an end.
    - **`_travel` stops at the part's own extent,** not where it is clear of what remains.
  - Swept until its box is past the rail's end: **+x is blocked by `x.mplate` after 257.5mm and -x by `left` after 162.8mm, with both uprights on.** With `x.mplate` off, +x is clear; with `left` off, -x is clear. These are the probe's 4.7mm and 10mm gaps.
  - So the fact is in the geometry, but `states` needs both of these before `build_order` can find it:
    - a rail's carriage that comes off only along its rail (a joint-derived constraint, or `out=`);
    - a sweep run until clear.

### 1.5 What it would add to the cold build

The router's cold build with checks, measured here once (`cold_build.py`, no cache, at load about 6 to 7 with the suite beside it): **see the bottom of this section**.

**How it was scaled.** Every greedy figure is one process's wall time at the load beside it. The calibrator says a single-threaded run here is within about 8% of unloaded, so unloaded is measured times 0.95.
- **As prototyped (lazy, memo):** (67.5 + 66.1 + 100.1 + 43.5) x 0.95 ≈ **263s**, against the 30s cap.
- **The prototype's best case,** dropping the redundant pick re-runs: about 200s.
- **Verifying a declared order once,** with no planning: (15.7 + 15.7 + 40.4 + 4.5) x 0.95 ≈ **72s**.
- The check cache would replay any of these on an unchanged rebuild; the budget is for the cold build.

**The verdict:** §5 as specified measures past the budget by about 9x. §7's split clause applies unless the plan funds a faster sweep, the carriage-rail constraint and the travel-until-clear fix first.

**The cold build with checks, measured here:**
- `cold_build.py` ran `build_file(router, checks=True)` with no cache. It finished between 01:25:33 and 01:41:53, so it took **at most about 16 minutes**, at load 5.7 to 7.3 with the suite beside it. Its summary line then crashed on a `CheckResult` with no `seconds`, so the exact figure was lost; `logs/cold.log` has the timestamps. I did not run it again, since it is the long build you asked me to avoid.
- That is 12x the documented 78s (R2's close: 78.1 and 79.0s at load about 3). The single-threaded calibrator did not slow down at all under that load, so the checked build's extra time is most likely its multi-threaded parts (OCCT and the numeric `tip_ok` solves, 127% CPU in `ps`) contending with the suite.
- So the cold build measured here is not a usable base. The comparison has to be made from the greedy figures, which are single-threaded and stable under load, against the documented 78s.

**A same-machine yardstick:**
- The three stages' 42 existing `reach` checks (`reach_calibrate.py`, `measure_reach` with `run_checks`' stores) took 26.9s and 26.7s at load 1.7 to 2.6.
- Of those, the 12 carriage-screw `reach(without=)` states took 9.8s, twice.
- The greedy figures are about 10x all of these. R2's plan put the 12 states' added cost at about 2.4s of a 75.6s cold build. If that is read as the states' whole cost, this machine is up to about 4x slower for sweep work, and the greedy cost on R2's machine would be about 65 to 250s. Either way it is past 30s.

**The plan should measure the check back to back** against master on one machine, as R2's plan did, once its sweep is the fixed one.

## 2. The XCAF assembly STEP (§2.2)

`xcaf.py` writes the router's built tree through `STEPCAFControl_Writer` into a `TDocStd_Document("MDTV-XCAF")`:
- **Products:** a product per sub-assembly (`XCAFDoc_ShapeTool.NewShape`) and per distinct part definition (`AddShape(local_body.shape)`, one per `_same_body` class).
- **Instances:** `AddComponent(parent, product, TopLoc_Location(inv(parent.placement) · child.placement))`.
- **Names:** `TDataStd_Name` gives the product its designation (the spec's `model` or `name`, or the class and path for a made part) and the instance its path.
- **Colours:** one per process (`cnc`, `fdm`, `none`), set on the product with `XCAFDoc_ColorGen`.
- **Read-back:** `STEPCAFControl_Reader` reads the file into a new document, and the script walks `GetFreeShapes`, `GetComponents_s`, `GetReferredShape_s` and `GetLocation_s`, composing the locations to the root.

| measure | XCAF | flat (`export --format step`) |
|---|---|---|
| products | 47 (43 parts, 4 assemblies: router, y, x, z) | 156, one per solid |
| instances | 85, a 3-level tree | none |
| carriages | 12 instances of one `MGN12H` product | 12 copies |
| write time | document 1.07 / 1.06s and write 0.57 / 0.55s (two passes, load 4.9); document 1.10 / 1.12s and write 0.62 / 0.64s (load 2.3); canonical colour block 0.42 / 0.43s | 8.38s (load 4.9), 8.05s (load 2.3) |
| read-back | 1.41s (load 4.9), 1.26s (load 2.3) | n/a |
| size | 4,679,831 bytes as written; 4,557,467 canonical (its lines unwrapped) | 6,806,823 bytes |

**The read-back checks:**
- one root, `Router router`;
- 85 instances read for 85 expected, none missing, no name twice;
- every instance's composed placement within **7.0e-28mm** of its `Built.placement`;
- every leaf's `local_body` moved by the read-back chain lands on `Built.body`'s box (0 mismatches);
- the carriages: 12 instances, 1 product, named `MGN12H`;
- colours on leaf products: 20 machined, 1 printed, 54 bought, and 7 with none read back: the 7 cables (see the pitfalls below).

**Byte reproducibility.**
- **The fixed `SetTimeStamp` is not enough.** Without it, the header changes run to run.
- **The NAUO ids come from a process-wide counter.** `NEXT_ASSEMBLY_USAGE_OCCURRENCE('171', ...)` on a second write in one process. Renumbering them in model order before `Write` makes the writes in one process identical.
- **The colour block's order changes between processes.** STYLED_ITEM, PRESENTATION_STYLE_ASSIGNMENT and the rest come out of a map keyed on shape pointers. Two processes differ from about line 107,000 on.
  - With `SetColorMode(False)`, two processes write identical bytes (sha 0824d616...), so everything before the colour block is in a stable order.
  - **`canon.py`'s `canonical_tail`** keeps the entities before the first style entity as written. It re-emits the colour block from its roots, sorted by a Merkle hash of their content, each root's entities depth-first. With it, two processes wrote identical files (sha b44930cbf4c1c56a twice), in 0.4s.
  - A whole-file Merkle sort (`canonical`) is not enough: identical entities, such as two equal PRESENTATION_STYLE_ASSIGNMENTs, keep a tie order that depends on the process.

**Congruent parts sharing a product.**
- Shared, by `_same_body` (same class, congruent in its own frame, so the instance location is the part's own placement):
  - 5 feet;
  - each stage's pair of rails (500, 450, 240: three products);
  - 12 carriages;
  - 3 BK10, 3 BF10, 3 nuts, 3 couplers, 3 motors;
  - `cap_a` and `cap_b`;
  - 8 HT_MB4A clips across three levels;
  - `brackets_l[0..1]` and `brackets_r[0..1]` (4).
- A screen by volume and sorted principal moments found no other congruent group, either across classes or congruent only after a turn. So on the router the `_same_body` rule is the whole answer, and the same rule serves §1.1's BOM grouping.
- A congruent pair that is not in the same frame would need a registration transform composed into its instance location, which nothing here needs.

**OCP 8.0.1 pitfalls met:**
1. `OCP.TDF.TDF_LabelSequence` does not exist; it is `OCP.OCP.collections.Sequence_TDF_Label`.
2. `XCAFDoc_ColorTool.GetColor(label, type, color)` is not bound: only the shape overloads are, plus the static `GetColor_s(colour_label, color)`. Read a product's colour through `GetColor(ShapeTool.GetShape_s(label), ...)`.
3. `Quantity_TOC_RGB` is linear, and STEP writes sRGB: 0.62 linear came back as 0.809. Use `Quantity_TOC_sRGB` both ways.
4. `Bnd_Box.Get()` cannot return (`Bnd_Box::Limits` is unregistered); use `CornerMin()` and `CornerMax()` (`common.box`).
5. The NAUO id counter and the colour block's order (above).
6. The writer's messenger prints a banner to stdout: wrap it in `kernel.export._quiet()`, as `_step` does.
7. The 7 cables' colours do not read back through `GetColor(shape)` (unresolved; probably the colour lands on sub-shapes of their compound).
8. A designation alone is not unique: the three rail lengths are all `MGN12`. §2.2's `<id> <designation>` needs the id, or the BOM's length suffix (`MGN12 rail 500mm`).
9. `ShapeTool.SetAutoNaming_s(False)` stops XCAF naming labels itself; the names are then only those set.

## 3. Holes the features miss (§3)

`holes.py` takes every machined part (`process_of == "cnc"`: 20 parts, 19 of `aluminium_6061` and the MDF spoilboard) and lists two things:
- **Feature holes:** `hole_axes(built, f)` over each `Holes` feature, with spec-made holes resolved for their sizes and plain `Holes(d)` as `kind: plain` with Ø 2r.
- **B-rep holes:** the local body's cylinder and cone faces that are concave (the point just toward the axis is not inside, `BRepClass3d_SolidClassifier`) and span at least half a turn, so a fillet or a boss is left out. They are grouped coaxially (parallel, axes within 0.01mm) **and contiguously along the axis**, which joins a bore with its seat.
- **A match:** a feature hole lies on a group's axis within 0.01mm, with its mouth within the group's extent.
- **For an unmatched group,** the script names the features whose `Built.tools` boxes contain it.

| | count |
|---|---|
| machined parts | 20 |
| B-rep holes | 425 |
| feature holes | 417 |
| B-rep holes no feature accounts for | **8** |
| largest offset between a feature hole and its B-rep axis | **0.000mm**: equal to float precision, since the B-rep cylinder is made on the frame `hole_axes` reads |

**The 8 unlisted holes are the clip `MountCut` taps,** each Ø2.5 x 6.00mm blind (an M3 tap drill), one cylinder face, inside its `MountCut`'s tool box:

| part | the tap's mouth (part frame), axis | `MountCut` |
|---|---|---|
| `router.base` | (-180.0, -256.0, -6.0), +z | `x_left_mount` |
| `router.base` | (46.2, -267.0, -6.0), +z | `x_cable_c1_mount` |
| `router.base` | (241.2, -211.0, -6.0), +z | `x_corner_mount` |
| `router.base` | (-220.0, 140.0, -6.0), +z | `foot_mount` |
| `router.base` | (241.2, 20.0, -6.0), +z | `x_drop_mount` |
| `router.x.bed` | (-100.0, 54.0, -26.5), +y | `beam_clip_mount` |
| `router.x.mast` | (-40.0, 273.0, 84.0), -y | `sp_clip_mount` |
| `router.left` | (-241.0, 205.0, 285.0), +x | `drop_mount` |

**What the features cover:**
- No cut, pocket, slot or groove leaves an unlisted hole.
  - The Z plate's `groove` and the caps' `half` are `bore` features and match.
  - The plain features `pilot` (Ø38.4), `set_screw_channel` (Ø8), the plates' `access_holes` (Ø8) and the spoilboard's `access` (Ø10) all resolve through `hole_axes` and match.
- Holes on several faces need nothing new. On `x.bed`, `end_taps` and `left_taps` sit on the same four axes at opposite ends of the beam, and each matches its own group.
  - This is also a pitfall for F1's `unlisted-hole` reader: grouping by coaxiality alone merges those two ends into one "hole" (my first pass did, and counted 4 false unlisted holes).

So §3's rule holds on the router. Once the clip's `MountCut` records its tap as a `Holes` (§1.3, W2's carry-over), every B-rep hole has a feature. The B-rep is needed only for the `unlisted-hole` check, which costs 0.3s for all 20 parts (load 2.1).

## 4. Screw lengths (§1.3)

`screws.py` takes `Graph(node).all_screws` for three nodes:
- the router's direct children: 36 screws in 12 joints;
- Y's Stage: 116 screws in 13 joints;
- the root's flat view (`units.view`), which is every screw in the machine: 292 screws in 52 joints.

**The grip** is read from the build: from the clearance hole's mouth on the head's part (`hole_axes`, matched to the screw as `states._screw_heads` matches it) to `Screw.point` along `Screw.axis`, less `bearing_depth(through.spec, screw)`. That span covers the clamped plies and any air between them.

**The declarations:** `kernel.measure._declare` on every node, 51 `ScrewFits` in 0.5s with no check run. A screw is covered when `decl.through is s.through` and its `into` is in `_group(decl.into)`.

**Three rules were tried:**

| rule | agree | disagree | no length | of the 256 declared |
|---|---|---|---|---|
| **the spec's §1.3:** the shortest stock length past the grip engaging `min_engagement` (1·d into a tap), within a blind floor | 56 | **200** | 0 | the derived length is always shorter: M5x16 for 20, M6x35 for 40, M3x8 for 10 |
| **2·d into tapped aluminium** (W2's `ENGAGE_ALU`, R2 §6's `short-engagement`), else as the spec | 232 | 24 | 12 | the bracket's `down` M5s and the spoilboard's `fix` (no stock length engages 10mm within a 10mm floor), and the Y and Z mounts (derives 20 through a 12mm plate, its tip out of the far face) |
| **C:** 2·d into tapped aluminium, capped by a blind floor and, through a tap, by the part's thickness (`through_depth_of`), else the longest stock length within those caps that engages 1·d | **256** | **0** | 0 | |

The run logs are `logs/screws.log` (the spec's rule), `logs/screws_alu2d.log` and `logs/screws_c.log`.

**The joints, with rule C's derived length, which equals the declared length:**

| joints | screws | grip | length |
|---|---|---|---|
| 6 rail joints: rails' holes into the beds' `taps_a`/`taps_b` | 96 M3 | 3.5 | 10 |
| 12 carriage joints: plates' `cscrews` into carriage taps (steel, 1·d, 3.5 floor) | 48 M3 | 8.8 | 12 |
| BK10 and BF10 into the beds | 18 M6 | 27.5 | 40 |
| ball nuts into `flange_taps` | 18 M4 | 10.0 | 20 |
| motors into `motor_taps` | 12 M4 | 5.0 | 16 |
| motor plates into `end_taps` (Y, Z) | 8 M5 | 6.8 | 20 |
| motor plate into `end_taps` (X) | 4 M5 | 9.8 | 20 |
| `left.bed_screws` | 4 M5 | 9.8 | 20 |
| the stage mounts (Y into the base, Z into X's plate) | 12 M5 | 6.5 | 16, the longest within the 12mm plate |
| bracket `across` | 8 M5 | 2.8 | 16 |
| bracket `down` | 8 M5 | 2.8 | 12, the longest within the 10mm floor |
| clamp caps | 4 M5 | 25.8 | 40 |
| tray into the base | 4 M4 | 1.8 | 10 |
| riser | 2 M4 | 6 | 16 |
| mast | 2 M4 | 12 | 20 |
| board into the tray's inserts | 4 M3 | 1.6 | 8 |
| spoilboard `fix` | 4 M5 | 11.8 | 20 |

**The probe's hand count holds:** 20 M5x16 (8 `across`, 8 Y mount, 4 Z mount), 16 M5x20 (4 `left` and 12 motor plates) and 96 M3x10.

**Screws with no length, and screws the graph gets wrong:**
- **36 graph "screws" that are not screws:** `y.spoil.clamp` into `y.plate.grid`, the clamp grid's M6 holes, which the stage's `reach(empty=self.payload_empty())` declares empty. The graph pairs them as screws. Rule C would give them M6x20, and no declaration covers them. The BOM must leave out what `empty=` names, or the pack lists 36 phantom M6x20.
- **Not in the graph at all,** so not countable from it as §1.3 says:
  - the 8 clip screws (the `MountCut` tap is not a `Holes`, §3);
  - the 3 couplers' clamp screws (holes on the coupler alone, between no two children);
  - the 5 feet's M6 studs into `base.foot_taps` (the foot's stud is no clearance hole).
- Every declared `screw_fits` matched at least one graph screw.

**Cost:** the graph took 0.3 to 0.4s for the flat view, deriving every length 0.3s and the declarations 0.5s, all at load 2 to 3. That is cheap enough for the export.

## What the numbers contradict in the spec

1. **§5 and §7, the cost.** "The plan's prototype measures it and sets the budget" against R2's 30s cap: greedy disassembly measures about 263s unloaded on the router's root and stages, and verifying a given order once measures about 72s. §7's split clause ("if `build_order` measures past the budget on the router, §5 splits off as F2") applies as specified.
2. **§5 and §8, "X's carriages must go on the rails before either upright".** `states.verify` cannot find this today, for two reasons:
   - the modelled MGN12H lifts off its rail;
   - `_travel` sweeps only the part's own extent plus 5mm, so sliding along a rail is "clear" after 50mm.

   With a sweep run until clear, both uprights block it (after 257.5mm and 162.8mm). §8's test, "the build order verifies, with X's carriages on before the uprights", needs that fix and a rail constraint first.
3. **§5, the default `at=None`.** On the router's root, greedy gets stuck with `base` and `y`: y.bed's mount screws are under `y.plate` as placed. The root's `build_order` needs `at=` Y's travel positions, as its `reach` already does.
4. **§5, "ties broken by ... largest volume last off".** This makes Y, not the base, the root's foundation, and Y's rails go on before its bed under a name tie-break. Both orders verify, because what remains is not checked as held. A support-aware tie-break (the part the rest stands on stays to the last) is needed for an order a person would follow.
5. **§5, "the router's root has about 30 children, and a stage about 15".**
   - The root has 29 children, 22 of them not cables.
   - Y has 16, X 21 (its clips, chain, mast, riser and Z included) and Z 19.
6. **§1.3, the rule.** "The shortest stock length past its grip that engages at least `min_engagement`" disagrees with 200 of the 256 declared screws, because the router follows 2·d in aluminium. Rule C agrees with all 256. The rule should be 2·d into tapped aluminium, capped by the floor and by a through tap's part, else the longest that fits.
7. **§1.3, "Counting comes from the graph's screws ... The coupler's clamp screws and the feet's M6 studs are examples".**
   - Neither the clamp screws nor the studs are graph screws.
   - The graph does count the 36 empty clamp-grid holes as screws.
8. **§2.2, "The header keeps its fixed time stamp, so the file stays byte-reproducible".** The time stamp is not enough: the NAUO ids (a process-wide counter) and the colour block's order (a pointer-keyed map) vary. These need renumbering and a canonical colour block (`canon.py`, 0.4s), or no colours.
9. **§2.2, `<id> <designation>`.** A designation alone collides (three `MGN12` rail lengths), so the id or a length suffix is needed. This confirms the spec's id rather than contradicting it.
10. **The survey's "19 cnc (18 6061 + MDF spoilboard)".** `process_of` gives 20 machined parts: 19 of 6061 and the MDF spoilboard. The probe's hand tables cover 18 plates.
