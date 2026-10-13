# R2: The tool tip's stiffness, and a router you can build

**Status:** draft 2026-10-13: Claude chose this milestone (the router's north star; R1 §6 named it); to be approved after W1. It rests on:

**User decisions (2026-10-13):** a tip-stiffness band that straddles its target passes with a warning, naming the deciding terms and the fix that would settle it; R2 stays one milestone, the machining lints splitting off as R2b only on the trigger in Decisions (more than about 15 tasks, or B-rep pocket width proving unreliable).
- **The research:** `docs/superpowers/research/reports/Router stiffness and machining rules.md`, its Fact-check and its notes (`research_notes/Router stiffness and machining rules/`). Two checkers read four of its sources. A number either marked unverifiable is used here only as a band, a labelled parameter or a placeholder, never as a fixed default.
- **R1:**
  - its §6, which named R2: the tip's deflection through the machine, carriage and screw stiffness in `holds`, extrusion torsion, plates, `reach` with a part removed, and CNC lints;
  - its research's stiffness numbers (an MGN12H block 63 N/µm radially, an SFU1204 drive about 15–20 N/µm, the cutter 0.6–1.1 N/µm) and its defaults table (the nut's stiffness by Hiwin's formula, not TBI's unexplained K);
  - the catalog data it added for R2 to read: `CarriageSpec.rigidity` by preload class, `nut_k`, the BK/BF supports' rigidity, each coupler's torsional stiffness (the router's Misumi 25mm slit at 380 N·m/rad), and the extrusion sections with It labelled.
- **The router probe's stuck points** 4 ("`holds` cannot model this machine's real stiffness path"), 5 (no "payload removed" mode for `reach`), 7 (no stiffness data, so no tip check) and 9 (no CNC lints), in `docs/superpowers/practice/router-probe/project/REPORT.md`.
- **`examples/router`'s own "Not checked (R2)" list:** the tip's deflection under the cut, and reach with a part removed ("the carriage screws go in before the plates carry anything").
- **Scratch runs of today's `holds` on `r1` (c59b8e9, 2026-10-12):** on the whole router under its stated 30N cut, and on one `Stage` (below).
- **Three drafts, judged:** this spec is the scope-and-sequencing draft, with the judges' picks grafted from the API and honesty drafts and their corrections applied.

## Why

**What aicad says today is wrong by a factor of thirty in one direction and vacuous in another.** A scratch run put the router's 30N design cut on `x.cutter.tip` and ran `holds(x.bed, left, x.mplate, base)`:
- **Across the gantry (Y): 0.00194mm, "0.00194mm to 0.00194mm" in both bounds.** The cutter, the spindle, the Z plate, twelve carriages and three ball screws sit between the tip and that path, and `holds` carries the load to the path through all of them rigidly. The path's two joints are spread M5 patterns, which `frame_model.Joint.held` keeps rigid in both bounds, so the bounds coincide.
- **Along the beam (X): "0mm to 0mm".** The load runs along the X rails into the ball screw. To the frame model that is a free motion, so the pass is vacuous. The probe hit the same ("a 0 mm 'pass', dropped").

The cutter alone, a ¼in #201 45.5mm out of its ERM11 nut, bends 48–82µm under 30N on R1's own rod rule (0.7–0.8·D, E 600GPa).

**Naming a path through the machine doesn't work either.** The probe and these runs tried:
- **One `Stage`** (plate, carriages, rails, bed) under 30N:
  - across the rails it passes only with `fixity-decides`: the rail's 18-screw row is read as a lap seam ("the couple across this seam … over a lever of 6.69e-06mm"), and the plate and carriages are "not a beam: needs FEA";
  - normal to the rails it is a mechanism ("plate is free to turn about y"): a carriage on its rail is a one-way planar contact, not a guide.
- **The tip's path:**
  - naming it through the nested Z needed four more exports in `XStage`, and the refusal's suggested `self.port("plate", self.z.plate)` clashes with Stage's own `plate` export;
  - the spindle is refused ("no stiffness or strength data in aicad: leave it off the path");
  - the 23-part path is a mechanism ("x.z.rails[1] is free to turn about x");
  - three load cases hit the 120s kernel timeout, and one took about 95s on top of a ~60s build.

R1's stiffness data has no reader: nothing in `kits/mech` or `kernel/sizing` reads `rigidity`, `nut_k` or a coupler's stiffness.

**The research moves the attention from parts to connections.**
- **Translational springs barely matter.** The SFU1204/BK10 drive (about 15–17 N/µm) and an MGN12H rail in translation (63 N/µm a block) cost 1–4µm at 50N.
- **Rotations through lever arms dominate.** At 50N:
  - open T-slot gantry torsion, about 230µm for one item 40×40;
  - one 2020 bracket in the tool's moment path, about 4.5mm at 250mm;
  - single-rail roll, about 185µm;
  - the cutter, 46–78µm.
- **Joints carry 60–70% of a machine tool's compliance** (Laspas, citing Ito), so a model with rigid joints is 2.5–3.3× too stiff.
- **Accuracy depends on method.** Tuned FE reaches 1–6%. An untuned lumped model is 11% off when its load case matches and about 2× too soft when it doesn't (Røsjordet & Hovland; the fact-check prefers an asymmetric −50/+100% band). The one hobby check found came out about 1.9× too stiff. Below about 2 N/µm, where every hobby router sits (0.03–2.5 measured), measurement uncertainty is as large as the value (Majda et al.).
- **So the honest output has three parts:** a band, every term ranked, and a three-way verdict against a target the user derives from tolerance and force, k ≥ F/δ.

**The router by hand** (derived, from R1's geometry, 30N; R2's first task replaces these with the model's figures):

| term | model | along X | along Y |
|---|---|---|---|
| the cutter, #201 45.5mm out of the ERM11 nut | carbide rod 0.7–0.8 × 6.35mm, E 600GPa, 3EI/L³ | 48–82µm | 48–82µm |
| the uprights swaying: two 15mm plates, 272.5mm to the beam, on machined 8mm angle feet (2 × M5 a leg) | portal, feet rigid to pinned (no data for a machined angle) | 8–33µm | <1µm |
| X's bed twisting: a milled 6061 U, 465mm between the uprights, tip 143.5–183mm below | F·h²·L/(4GJ), J ≈ 42–57cm⁴ (two hand estimates by Roark disagree; the slice settles it) | — | 5–11µm |
| X and Z carriages, 2 × 2 MGN12H Z0 each | Hiwin radial, lateral 0.7× (other makers) | ≈ 3.5µm together | ≈ 3µm together |
| the drive along the load (SFU1204, BK10, slit coupler 380 N·m/rad → 938 N/µm) | THK/Hiwin series | ≈ 2µm (X's) | ≈ 2µm (Y's, under the table) |
| the base, 585 × 534 × 12 on five feet, between the uprights and the Y bed | a point-supported plate | not priced | not priced |
| the spindle's nose and collet | unpublished | omitted | omitted |
| play (apart, not a slope) | nut ≤ 50µm (THK, rolled d ≤ 12); MGN Z0 0–3µm × h/d | apart | apart |

That is about 61–120µm along X and 58–98µm along Y: 0.25–0.5 N/µm, with the cutter two thirds or more of it. Against targets:
- **The router's own case, 0.1mm at its stated 30N (0.3 N/µm):**
  - **Y passes on the known terms, conditionally.** The spindle's nose must be stiffer than its break-even, about 5 N/µm at Z mid and 15 at Z low, where only 2µm are left.
  - **X straddles.** The foot angles' fixity and the cutter's band decide it.
- **Aluminium, ±0.025mm at 15N (0.6 N/µm): fails even at the stiff end.** The cutter alone is 24–41µm. At 30mm out it is 7–12µm at 15N, and the foot angles then decide it.

That is the check the agent needs: it names what to change (the stickout, then the feet) and what it doesn't know (the spindle, the motors' holding stiffness, the base).

**Buildable is the other half of "works".**
- **No CNC lints.** `PROCESSES["cnc"].lints` is empty and the `machining-parts` skill says "No CNC lints yet". The probe hand-wrote none.
- **Engagement in tapped aluminium is judged at 1×D.** The research gives about 2×D in aluminium against 1×D in steel. On `r1`, `screw_fits` passes the BK10's M6 at 7.5mm engaged (1.25×D) in the 6061 bed.
- **48 carriage screws are never reached.** Each stage checks the M3 between its plate and its four carriages with `screw_fits` (`lib/stage.py`), never with `reach`, because the payload (spoilboard, Z stage, spindle cradle) covers them. E1's `reach(..., without=)` exists, but it is an unchecked assumption: nothing verifies that the part taken off can come off, or that its own screws can be reached first.

## Principles

- **A budget, not a number.** Every tip result is a band with its terms ranked by share, a three-word verdict and the target it was judged against.
- **A fail is sound; a pass is conditional.** Omitted compliances can only soften the tip. A fail with omissions still fails; a pass names every omission in the same line.
- **Unknown is said, with what would change the answer.** A term with no data is never zero and never a guessed default. It is a parameter; when it is absent the result prints it omitted, with its **break-even**: the stiffness it would need for the verdict to hold (a pass's soft end, or a straddle's stiff end). That turns an unknown into a number the user can look up or measure.
- **One loop, derived, not named.** The agent names the tip and the work. aicad finds the structural loop between them (ISO 230-1's term) in the connection graph, reading through sub-assemblies as `belt_ok`'s frame rule already does. No internals need exporting.
- **One solver.** E1's frame model gains a spring element. `holds` and the tip check share it, so they can't disagree.
- **Joints are springs with bands.** Rigid and pinned stay, but only as outer sanity bounds. Play is a dead band, reported apart from compliance, in ISO's vocabulary.
- **Every number says what it is:** sourced, derived, unverified, typical, placeholder, given (the agent's), bounded (rigid to pinned, not modelled) or omitted. Each result counts them.
- **Two thresholds per lint.** Below "recommended" warns; below "feasible" errors. Where a source gives only one column, the lint has only that line.
- **Verify, don't search.** aicad checks the build and service states the agent declares. It proposes a state only from blockers `reach` already names, and only after the proposal passes the same checks.

## 1. Springs in the frame

The frame solver (`structure/frame.py`) solves Timoshenko members and constraint ties; it has no spring ("no penalty stiffness": penalties of 1e2–1e6 broke the solve). R2 adds one.
- **`Spring(i, j, K, frame)`:** a 6×6 stiffness between two nodes, assembled as [K −K; −K K] beside the members. Rigid ties stay ties. Catalog springs are physical stiffnesses within a few decades of the members', unlike the penalties that failed. *(Unsure: conditioning on the router's loop is checked in task 2 before anything is built on it.)*
- **Each term's share is its strain energy.** For a self-balanced tip–work load, F·δ = uᵀKu, and each element's ½·u_eᵀK_e·u_e over the whole is its share. The shares sum exactly to the tip's compliance (Clapeyron), so the ranking is additive in ISO's sense with no extra solves.

**Guides: a carriage on its rail.** Today a contact that bears one way and is free along the rail. R2 makes it a spring at the block, between the carriage and the part its rail is screwed to (the rail, bolted down its length, is taken as part of that part: about 0.2µm, Hiwin).
- **Radial:** the catalog's rigidity at the carriage's preload class (sourced: MGN12H 63/81 N/µm at Z0/Z1).
- **Lateral and reverse:** 0.7 × radial, band 0.5–1.0, labelled "other makers' ratios (NSK, Rexroth, Schneeberger); Hiwin publishes radial only" (unverified). `CarriageSpec.stiffness`'s docstring ("taken equal, unverified") is corrected.
- **One block's moments:** k_pitch ≈ k·L_b²/12, band from the 32.4mm body to the 45.4mm block (the fact-check); k_roll ≈ k·r², r ≈ M0X/C0. Derived, unverified.
- **Several blocks on one plate need no formula of their own:** the solver sums them (K = Σ Tᵀ·k·T), so unequal spacing and a single rail come out of one model.
- **Along the rail:** free. The drive holds it.
- **Preload range:** each block's load is computed. Beyond 2.8·P0 (THK) it warns `preload-exceeded` and its soft end takes the clearance curve (THK's 4.5× softer at zero clearance).
- **Unbranded blocks** (`preload="unbranded"`): Hiwin Z0 stiffness with ZF's 4–10µm clearance, labelled "unbranded: no measured data".

**The drive: a ball-screw pair along its slide.** A `mech.BallScrewPair` that drives a `Slide` becomes an axial spring between the nut's part and the fixed support's part, by THK's and Hiwin's series 1/K = 1/Ks + 1/Kn + 1/Kb + 1/Kc:
- **Ks** at the pose: A·E/(1000·a) on the root diameter, a the fixed bearing to the nut, so softest at the far end. Fixed–fixed has its own form.
- **Kn** by Hiwin's M39 for a nut with play, 0.8·K·(Fa/0.28C)^(1/3), as R1's research defaults table chose, from the catalog's K. TBI's 255 N/µm has no stated basis, and R1's research gives 46–100 N/µm over 50–500N. The band's soft end is 46, and the record says why. *(Task 1 checks the catalog K against the research's range.)*
- **Kb:** the support's rigidity (BK10 65 N/µm, THK, sourced).
- **Kc:** the coupler's torsional stiffness reflected through the lead, k_θ·(2π/l)² (derived). The router's 25mm slit (380 N·m/rad) gives 938 N/µm on its 4mm lead; Misumi's blue jaw (16 N·m/rad) gives 39, as soft as the screw.
- **Kh, the nut's bracket,** appears in no catalogue: the nut's part is on the loop, so the frame supplies it.
- **The motor's holding stiffness** is unpublished: a parameter, `Nema(..., holding=<N·m/rad>)`. When absent the drive's spring ends at the coupler and the term is omitted with its break-even.
- **Play:** the nut's (0.05mm on a rolled 1204, R1's data) is a dead band along the axis.

**The tool end.**
- **The cutter** (R1's `EndMill`): a carbide rod from the collet nut's face to the tip, equivalent diameter 0.7–0.8·D, E 600GPa (Mitsubishi Materials; carbide 530–700GPa). R1's 0.8·D becomes the stiff end.
- **The spindle's nose, collet included:** `Spindle(..., stiffness=<N/µm>)` (given), a radial spring at the nose. When absent the spindle is rigid from its clamp band to its nose and the term is omitted with its break-even: "passes if the spindle's nose is over 5 N/µm: `Spindle(..., stiffness=)`". The NTN 7005's 222.8 N/µm is a bearing, not a spindle: printed as context, never used. A spindle on the loop is no longer refused.
- **The clamp** (cradle and caps) is a `joint()` and stays rigid, named. A grip or slip rating needs a friction figure the research lacks (§10).

## 2. Joints that bend

Each screw group E1 recognises gets a rotational stiffness band. Rigid and pinned remain the outer bounds.

**Preloaded face-to-face joints:** plate on plate, a plate on carriages or a support, an extrusion's end face (E1's "spread" patterns).
- **Rigid below decompression,** M_dec ≈ ΣF_p·b/6 for a contact b wide (derived). Four M5 at about 5kN across 60mm give about 200N·m, sixteen times the tool's 12.5N·m.
- **Above it,** Σk·z² with k 10–25kN/mm, labelled "unverified extrapolation" (fact-check).
- **Two checks:** `decompresses` (a warning) compares the joint's moment with M_dec in the tip's load case; `slips` (a failure) compares the shear with μ·n·F_p.
- **The preload comes from a stated torque.** New: `screw_fits(..., torque=)` (it has no torque parameter today), through E1's F = T/(K·d), K 0.2–0.3. With no torque stated, the stiff end assumes the joint stays closed and the soft end takes the post-decompression spring at zero preload, so the band carries the unknown. The research has no sourced torque table for 8.8 or 12.9 screws into tapped aluminium, and E1 says so ("no torque cap (none sourced)"); there is no "typical" torque. The plan looks for a maker's chart and adds it as sourced only if found.

**`Joint.held` changes meaning, not result.** Today a spread pattern is rigid in both bounds, which is why the router's bounds coincided. For strength, E1's contract stands. In the tip check the pattern is the spring above. `holds`' message says so: "rigid in both bounds for strength: its stiffness is in tip_ok".

**T-slot brackets** (R1's `Bracket`), from the research's joint table, test-anchored on one row only (Güler & Karagülle, Bosch 45: 7–11 kN·m/rad, scaled by size³):

| joint | central (kN·m/rad) | band | kind |
|---|---|---|---|
| one bracket, 20-series (M5), in-plane | 0.7 | 0.4–1.8 (EC3's 5.6 only as an outer sanity bound) | derived |
| one bracket, 30-series | 2.5 | 1.5–6 | derived |
| one bracket, 40-series | 5.5 | 3.5–14 | derived |
| one bracket, 45-series (M8) | 8 | 5–20 | derived (one test) |
| two brackets on opposite faces | 2 × single | 1.5–2.5 × | derived |
| out of plane, or in the member's torsion | 0.25 × in-plane | pinned to 1 × | placeholder |
| end tap, 20-series M5 | rigid below M_dec, then 1.5 | 0.5–5 | unverified |
| end tap, 40/45-series M8 | rigid below M_dec, then 10 | 3–30 | unverified |
| joining plate, ≥ 2 T-nuts a leg | Σk_s·r² per leg, k_s 20kN/mm | k_s 10–35, valid below slip | unverified at M5 |
| diagonal brace at a | k_b·a²/2 | its end connections in series | derived |

- **A bracket's row is its own series** (its screw and size), not its profile's.
- **A single bracket in the tool's moment path is named** whatever the verdict (`single-bracket`, a warning). Where the band straddles, the message asks for a brace, a joining plate or a second bracket, each a row the model can price.
- **A screw group E1 can't classify** keeps E1's rigid and pinned as its band, labelled "bounded, not modelled". Examples are a stubby part's group, or an angle whose other leg is no beam: the router's machined foot angles. The research's EC3 component method with the aluminium lip coefficient (0.25, band −60/+30%) is calibrated on T-stubs, and no test anchors a machined angle. It is not used, so a straddle on these joints honestly says "stiffen it or test it".

## 3. Members the beam can't read

**Plates.** The research's rule decides when a plate is a beam: supported along two opposite edges, or edge-supported at an aspect ratio of 3 or more (Batista: 0.01309 against the strip's 0.01302).
- **Otherwise it is banded around the member's bending compliance.** This covers a carriage plate on four blocks, a table, and a base on feet.
  - **The soft end is ×2,** for corner points (the research's own Ritz 0.0255 against 0.01302 q·a⁴/D). It is labelled "own Ritz, not yet checked against Timoshenko §49", and task 7 cross-checks it.
  - **The stiff end is ×0.3,** for support along all four edges (Batista's 0.00406). Supports moved in from the corners also land inside this range: at 0.8a the research's Ritz is about 3× stiffer than at the corners.

  The band is wide on purpose. It says "plate" in the ranking, and it is cheap where a plate's term is small. On the hand budget the moving plates are a few µm.
- **E1's validity rules stay:** deflection under t/2, and in-plane L/h < 2 is `needs-fea`, bounded rigid-to-pinned and named.
- **The base is the open question.** The base (585 × 534 × 12, five feet) closes the loop between the uprights and the Y bed at points spread over its area, not along one axis. *(Unsure: whether a 1-D member with rigid offsets to those points closes the loop without a mechanism is task 1's first question. If it doesn't, the Ritz superelement, a polynomial basis constrained at the bolt points and condensed to the connection DOFs, moves from R3 into R2 for that case, and §8's split rule applies.)*

**Extrusion torsion, honestly.**
- **A catalog `Extrusion`** keeps R1's section. Its It is the maker's where item or Bosch publish one. Misumi's labelled typical 0.1·I becomes a band of 0.10–0.15·I: item's 20×20 is 0.097, item's and Bosch's 40×40s 0.13–0.15 (`frame_data.TORSION_TYPICAL`). Vention's 2× spread across nominally similar profiles is noted in the help.
- **No warping credit.** No maker publishes C_w, and restrained warping can only stiffen, so leaving it out is conservative.
- **A drawn T-slot profile, sliced, is refused** as a member, naming `Extrusion`. The research's hazard is that Bredt's closed-cell formula overstates a slotted section's It badly, and that would be a false pass on the term that governs an extrusion gantry. The criterion is a sliced section with an inner cell and slots open to its outside. *(Unsure: whether E1's slice classifier tells a slotted section from a tube cheaply. If not, every sliced section with an inner wire is held to its open-wall J at the soft end.)* A test slices a drawn 40×40 and compares it with item's 1.88cm⁴.
- **Two beams coupled by a carriage plate** need nothing new: the solver couples them, and twin 40×40s 100mm apart come out at the research's 8–31µm.

## 4. `tip_ok`: the tool tip's stiffness

```python
cut = cutting_force("hardwood", self.x.cutter, fz=0.04*mm, ap=2.5*mm, ae=6.35*mm)   # R1: prints its spread
yield mech.tip_ok(self.x.cutter.tip, self.y.spoil, load=CUT, within=0.1*mm, by=[self.x.travel, self.y.travel, self.x.ztravel])
```

Named like `belt_ok` and `feet_ok`: one check, a verdict and its reasons.

**Inputs.**
- **`tip`:** a tool's tip port (R1's `EndMill.tip`, a pen's tip).
- **`work`, required:** the part the work is held on (the spoilboard, a table, a bed). The force acts at the tip and, equal and opposite, at the tip's projection along the tool axis onto `work`'s nearest face. The loop is self-balanced, so where the machine stands doesn't matter, and a moving table's carriages and drive are in the loop. ISO 230-1's loop runs tool to workpiece; a load on the tip alone would drop half a moving-table machine.
- **`load`:** one of:
  - a force, applied in turn along the root's X, Y and Z;
  - a `Cut` from `cutting_force`: its in-plane resultant along each in-plane axis and its axial force along the tool;
  - a `Load` or a vector: that direction only.

  There is no default (R1's "the agent states the cut"). Each direction is applied with both signs, because one-way contacts make the frame nonlinear.
- **`within=` or `k=`, one required:** the allowed deflection (aicad derives k = F/δ and prints it with its inputs) or a stiffness target. A missing target is refused, naming the research's derived cases: wood ±0.1mm at 25N is 0.25 N/µm; aluminium ±0.025mm at 15N is 0.6 N/µm. New: a `um` unit (today stiffness prints in N/mm; R2 prints N/µm).
- **Poses, `by=`:** the slides that move the tip and the work, as `covers` takes them. The default is each slide at its two ends and its middle, with a vertical slide at its lowest only (the longest overhang): 9 poses on the router. That is the research's worst case (Z low, gantry mid-span) plus Laspas' variation across the workspace. `at=` takes explicit poses (`slide.to()`, a combination, a list).

**What it builds.**
- **The loop:** the parts on some connection path between the tip's part and the work's part. That is the biconnected blocks of the connection graph between them, found as `frame_path` finds `belt_ok`'s frame. Dangling branches carry no load and are left out (the drag chain, its tray, the board).
- **Its pieces:** members (E1's slices or a catalog section), springs (§1) and joints with their bands (§2).
- **A part on the loop with no stiffness data** that isn't a bought kind §1 knows is refused, naming the material or parameter to add.
- **A stubby part** (neither a beam nor a plate: the nut's boss, a cap) is taken rigid. It is listed as "rigid: a block, its give not priced", which counts as an omission.

**Solves.**
- **Per pose and direction, three solves:** every band at its stiff end, at its centre, and at its soft end. Rigid and pinned run once more each, as outer bounds only.
- **The ends bound the inside.** For a linear frame, softening any spring cannot stiffen the direct compliance, so the ends bound every combination within the ranges. One-way contacts break linearity, so each solve settles its own contacts (E1's active set). A property test samples interior points and checks that they lie inside.
- **Slicing happens once per part.** Poses move members and re-place the guide and drive springs. *(Unsure: E1 builds the frame once per check, and re-placing per pose without re-slicing is the plan's to prove. Today one `holds` case on 23 parts takes about 95s. Task 1 profiles where that goes before a budget is set; the target is about 30s on a cold router build.)*

**What it reports,** per direction, at the worst pose (named), in ISO 230-1's terms:
- the direct compliance as a band in µm and N/µm, with its centre;
- the cross compliance: the largest off-axis motion, as a share;
- the target with its inputs, beside the reference classes: 2 N/µm for long-overhang machines and 30 for stiff machine tools (Majda et al.); hobby routers measured 0.03–2.5;
- **the terms, ranked by share** at the centre: the part, joint or spring, its model, its kind and source, its µm band, its share. The top five print; the record carries all of them;
- **omitted,** each with its break-even: the spindle's nose, the motors' holding stiffness, blocks taken rigid;
- **play, apart:** each nut's and guide's dead band carried to the tip. `play-exceeds` warns when play alone passes `within`;
- **the kinds count:** "14 sourced, 6 derived, 4 unverified, 1 placeholder, 2 bounded, 3 omitted";
- **the accuracy line**, printed, not multiplied into the band: "uncalibrated: lumped models like this have been 11% to 2× off measured (Røsjordet & Hovland); one hobby check came in 1.9× too stiff". The joint bands already carry most of that error, so widening the band again would count it twice;
- **the first mode,** one more solve: Rayleigh's quotient on the static shape under the moving parts' masses (their `mass`). It is an upper bound, so `low-first-mode` warns only when even it is under 30Hz (the research's flag). Dunkerley's lower bound and chatter wait (§10).

**The verdict:**
- **"fails even at the stiff end"** fails the check. It names the top term and what halving it gives.
- **"passes even at the soft end"** passes. It still names the omissions with their break-evens in the same line.
- **"straddles"** passes with `stiffness-straddles`, as E1's `fixity-decides` does. It names the **deciding terms**: each uncertain term is moved alone across its band, and the ones whose swing crosses the target are listed. Each comes with its fix (a priced design move: a shorter stickout, a second bracket, a brace, twin beams, a closed section, a second rail, fixed–fixed screw supports) and its test (the measurement that would settle it).

```
tip_ok straddles: along x at x 0, y 0, z -40: 0.25–0.49 N/µm (61–120µm at 30N) against 0.30 (0.1mm at 30N, stated)
  1. x.cutter: carbide rod 45.5mm out of its nut, Ø4.4–5.1 (Mitsubishi 0.7–0.8·D; derived)       48–82µm   67%
  2. the uprights' feet: left.feet, right.feet (2 M5 a leg; bounded, not modelled)                  8–33µm    21%
  3. x drive: SFU1204 nut 380mm from its BK10, BK10 65N/µm, slit 938N/µm (THK, Hiwin, Misumi)       1.8–2.2µm
  ...
  omitted: x.spindle's nose (the stiff end holds only if it is over 0.8 N/µm: Spindle(..., stiffness=)); the motors' holding stiffness
  play, apart: x nut ≤ 50µm (THK, rolled d ≤ 12); x carriages ≤ 9µm (Hiwin Z0, × h/d)
  decides: x.cutter (a shorter stickout: 30mm out is 14–24µm; test: a dial at the tip) and the feet (a gusset
    or a face-to-face foot; test: a dial at the beam)
  terms: 14 sourced, 6 derived, 4 unverified, 2 bounded, 3 omitted; outer bounds 0.19 (pinned) to 0.61 (rigid)
  uncalibrated: lumped models like this have been 11% to 2× off measured (Røsjordet & Hovland)
  first mode along x ≤ …Hz (Rayleigh, an upper bound)
```

(Illustrative: from the hand budget, not pinned.)

**Errors,** at the line:
- `bad-check-args`: no target; a tip that isn't a tip port; a `work` the tip's motions don't move relative to.
- `bad-load`: a loop that doesn't close, naming where the graph stops. Examples are a carriage on no rail, or a slide with no drive: "x is held along its rails by nothing: declare its drive (`mech.BallScrewPair`)".
- A belt-driven slide on the loop is refused for now, naming §10.

## 5. What `holds` gains

From the shared model, not a second implementation:
- **Guides.** A carriage on its rail is a spring that carries force and moment across the rail, so the single `Stage` stops being a mechanism normal to its rails.
- **Carriage ratings.** Each block's load is rated against Hiwin's C0 and M0X/M0Y/M0Z from the catalog, answering the probe's "MGN12 … not rated".
- **Drives.** A load along a ball-screw slide runs through the nut and screw to the fixed support, rated against its permissible axial load (R1's thrust rule). The vacuous 0mm along X becomes a number. A load along a slide whose drive is off the path is `load-not-carried` (a warning), never a 0mm pass.
- **Bounds.** The rigid bound takes every spring at its stiff end and the pinned bound at its soft end, so the bounds still bracket.
- **Messages.**
  - "Moves its loads" becomes "the path's own give".
  - The parts that carried a load rigidly to the path are named, and a load on a tool's tip points to `tip_ok`.
  - Spread patterns say "rigid in both bounds for strength: their stiffness is in tip_ok".

## 6. CNC lints

`PROCESSES["cnc"]` gets body lints, as FDM has.
- **Holes and threads** come from their specs, so those lints are exact.
- **Corners, pockets, walls and undercuts** come from B-rep faces and edges, because a pocket may be any union of boxes, as the router's ribs are.
- **Setup directions** are the part's six local axes, as modelled (the machining STEP is in the part's own axes). A face is reachable from a direction when its normal doesn't face away and rays from it along that direction leave the part (Regli et al.).
- **Error-level lints are new in aicad.** Every lint today is a warning or info. An error lint fails the build like a failed check, and `allow(code, on=, reason=)` silences it, naming why.

| code | measures | warns (recommended) | errors (feasible) | source |
|---|---|---|---|---|
| `cnc-inside-corner` | a concave edge parallel to a setup direction between two walls: its radius r and the cavity's depth h | r < max(h/3, 1.25·r_tool) with `[cnc] cutter=`, else r < h/3 | sharp (r = 0) with no dog-bone or T-bone relief (a cylinder centred R/√2 along the bisector) | Hubs; the 1.25 from one worked example, labelled |
| `cnc-pocket-depth` | a floor below the part's top, depth over its narrowest width (the width the floor outline survives an inward offset of) | > 4 × | none published | Hubs |
| `cnc-thin-wall` | opposed parallel faces | < 0.8mm metal, 1.5mm plastic | < 0.5mm, 1.0mm | Hubs |
| `cnc-hole-depth` | a drilled hole's depth over its diameter | > 4 × (info past 10 ×, Hubs' "typical") | > 40 × | Hubs |
| `cnc-small-hole` | its diameter | < 2.5mm | none published | Hubs |
| `cnc-tap-depth` | a blind tapped hole's drill depth against thread + 0.5·D | short | none | Hubs |
| `cnc-thread` | the thread's size | info under M6 | none (Hubs to M1) | Hubs |
| `cnc-undercut` | a face no setup direction reaches | — | error; allow it naming the special cutter | DFMXpress; Hubs |
| `cnc-setups` | the fewest directions that reach every face (an exact set cover of at most 6) | info: more than 2 (a design choice, labelled) | none | Regli et al. |
| `cnc-stock` | the bounding box + 3mm against the cast-plate grid (5, 6, 8, 10, 12, 15, 16, 18, 20, 25, 30mm) | info: "faced from 16mm", or "rolled plate", and the part's mass against its stock's | none | Hubs; Gleich C250 |
| `rail-datum` | a face a rail is screwed to | info: skim it flat to 0.05mm per 200mm (MGN Z0/ZF; half for Z1 or two rails on one face) | none | Hiwin (fact-check) |

**Settings and engagement.**
- **Wood and MDF read the plastics column,** labelled assumed: the research gives metal and plastic only.
- **`[cnc] shop`:**
  - `"send-out"` is the default;
  - `"self"` makes the recommended column the error line, because a hobby router is one to two orders less stiff than a VMC (research). A part can say `shop = "self"`: the spoilboard, cut on the machine as its first job.
- **Engagement in tapped aluminium.** `screw_fits` into a tapped hole in an aluminium part warns `short-engagement` below 2×D (Project Materials). A failure line needs a source: IFI's 1.3×D for 8.8 into light alloys is a search summary, so it is fetched before anything fails on it, and until then it only warns.
- **Every finding points at the feature's line** (E1's `source`) and its faces (`flags`), so `allow(..., on=)` scopes it.

**Not in these lints:** edge breaks, the tool holder's envelope in the ray tests, standard drill sizes (no grid is sourced), sheet goods, and cost (§10).

## 7. Build and service states for `reach`

**One rule keeps it small.** For rigid parts, removing parts can only unblock a tool (Whitney's subset rule). A screw reachable in the finished machine is reachable in every build state that holds its parts, so **only screws that fail in the full assembly need a state.**

**`without=` becomes ordered and verified,** not a new concept. It reads "taken off in this order", which is equally "fitted after these screws, in reverse". So it serves both a build step ("the carriage screws go in before Z goes on") and a service ("the bed's screws, with the spoilboard off"). For each listed part, in order, with the earlier ones already off:
- **its own fastening screws are reached:** the screws joining it to what remains, from the connection graph. This is recursive (the research's "removable itself" rule), and screws reachable in full need nothing;
- **it sweeps straight out:** along `out=`, or else along its fastening screws' axes (head side), its contact faces' normals and the six axes in turn, the first clear one named. It travels its own extent plus 5mm (a design choice) clear of what remains. A blocker is named as an edge of the directional blocking graph: "x.z comes off along +y only past x.chain's moving end";
- **parts held to it only by `joint()` come off with it,** named: the cutter with the spindle.

Then the target screws are reached with the whole list off, as today. The close-up is the same checks in reverse, so it isn't declared.

```python
yield reach(self.plate.cscrews0, without=[self.cap_a, self.cap_b, self.spindle], out={self.spindle: "+z"})
yield reach(self.y.plate.cscrews0, without=[self.y.spoil], at=self.y.travel.to(150*mm))
```

- **`out={part: direction}`** declares a direction when inference is wrong. With no straight escape the check fails `no-straight-escape`: the part "may still come out on a bent path: declare `out=`". The record states the limits: straight lines only, rigid parts, no flexing covers.
- **Proposals.** When `reach` fails in the full assembly it already names the part in the way. It re-checks with `without=` set to those blockers, to a depth of 3, and offers the state only if every check above passes: "reachable with x.z off first (its four M5 reachable, it comes off along +y): reach(..., without=[self.x.z])". This is the research's greedy onion-skin, sound because every proposal passes the full check.
- **Unchanged:** removing the screws' own holder is still refused (E1); `at=`, `any_of` and the desk work as before.
- **Migration:** existing `without=` calls (the plotter's cover) now also check that the part comes off. The plan runs them and fixes any that newly fail.

## 8. Sequencing and size

**One milestone, two independent tracks.** Stiffness (§1–5) and buildability (§6–7) share no code. About 14 tasks, the size of E1, A1 and R1:
1. **Measure first (scratch).** Run the router's loop through today's model with hand springs. This settles:
   - which members read: the foot angles, the base, the Z plate with its cradle, X's U (its J);
   - the nut K against the research's range;
   - where the 95s goes.

   It pins the budget the tests compare against. It is the cheap discriminating experiment before building.
2. **The spring element and strain-energy shares** (solver; closed-form tests; conditioning on the router).
3. **Guides** (§1), with carriage ratings in `holds`.
4. **Drives and the tool end;** `holds` through a ball-screw slide and `load-not-carried`.
5. **Face-to-face joints:** decompression, slip, `screw_fits(torque=)`, and the `Joint.held` message.
6. **T-slot brackets, end taps, joining plates, braces;** unclassified groups bounded.
7. **Members:** the plate band (and the 0.0255 cross-check), the It band, the drawn-T-slot refusal.
8. **`tip_ok`:** the loop, poses, the three solves, the verdict, break-evens, deciding terms, the first-mode line.
9. **The router's `tip_ok`,** the weak router and the design-move test.
10. **Verified `without=`, `out=` and proposals;** the router's 48 carriage screws; the plotter's migration.
11. **CNC lints from features:** holes, threads, tap depth, aluminium engagement; the error level and its `allow`.
12. **CNC lints from B-rep:** corners, pockets, walls, undercuts, setups, stock, rail datums.
13. **Help and skills.**
14. **The after-probe.**

**The split if it runs long.** If the plan passes about 15 tasks, or tasks 11–12 find B-rep pocket width unreliable (the inward offset meets OCCT-048's `MakeOffset` refusals), **§6 splits off as R2b**. R2 still proves the router stiff and its screws reachable; R2b proves its parts machinable, against the same router. If task 1 finds the base needs the Ritz superelement, that task joins R2 and the lints split by default.

**Order.** Stiffness first: it is the router's open question, and R1's data was built for it. States next, because they are small and the router needs them. Lints last, so they can split.

## 9. Showcase and help

**`examples/router`:**
- **`tip_ok`** at its stated 30N against a stated wood tolerance (0.1mm), over the 9 poses. Expected from the hand budget: Y passes conditionally on the spindle's break-even; X straddles on the cutter and the feet. The example takes the move the check names and says why in its docstring, keeping the before and after.
  - *(Unsure: `EndMill(insert=)` sets how deep a cutter sits (R1). Whether the #201 can sit deeper in an ERM11 than it does is the plan's to check; if not, a shorter catalog cutter with its source.)*
- **A second `tip_ok`** at the research's aluminium point (0.025mm at 15N), after the stickout fix. It shows the feet deciding, and the example either stiffens them (a gusset, or a face-to-face foot the model reads) or states "test it", saying why.
- **`holds`** no longer vacuous along X.
- **The CNC lints** on every machined part, each fixed or allowed with a reason. The known ones are the BK10's M6 at 1.25×D (deeper taps or longer screws) and the blind M3 rail taps drilled to their thread's end.
- **Every carriage screw** reached in a verified state: the 16 M3 under each moving plate, Y's under the spoilboard, X's under the Z stage (`without=[self.x.z]`), Z's under the caps and spindle.
- **The spindle's `stiffness=`** left unset, so its break-even shows.

**A deliberately weak router** (`examples/router/parts/weak_router.py`, a `Router` subclass):
- the gantry beam is one Misumi `HFS5-4040` on single `HBLFSN5` brackets to its uprights;
- Z runs on one MGN12 rail.

It **fails even at the stiff end**: the beam's torsion alone is about 210–310µm at 30N (J 0.10–0.15 of its 8.89cm⁴), with the brackets in member torsion (a placeholder) and Z's roll beside it. A test then applies the research's design moves one at a time, each moving the verdict: a joining plate or a second bracket at each corner, then twin beams 100mm apart, then two Z rails. That is the "replace rotations with axial paths" story the research ends on. *(Unsure: mounting rails on an extrusion with R1's T-nuts. If it costs too much, the weak variant keeps the plate beam and makes only the single-rail and single-bracket changes, and must still fail at the stiff end with a joint or roll term first.)*

**Help and skills:**
- **`aicad help stiffness`** (MCP `aicad://reference/stiffness`):
  - the loop and its two ends;
  - the springs, the joint table with each row's evidence, the kinds, and how to read a band and a break-even;
  - the accuracy evidence (11%–2×, 60–70%, 1.9×);
  - the play;
  - the cheapest missing measurement: two 2020 pieces, one bracket, a 200mm arm and a dial indicator (1kg moves the tip about 0.6mm);
  - a worked weak-to-stiff example.
- **`help structure`** gains guides, drives, springs and the plate band.
- **`help addressing`** gains the ordered `without=`, `out=` and proposals.
- **`help lints`** gains the CNC lints with both thresholds and the shop setting.
- **`building-mechanisms`'** router section says to state a tolerance and a force, run `tip_ok`, and read the top term before buying stiffer rails.
- **`machining-parts`** drops "No CNC lints yet": each rule's `check()` becomes the lint, and the skill keeps what isn't linted (edge breaks, fits).

## 10. Out of scope, and what becomes R3

**R3 (the router's second stiffness pass):**
- **The Ritz plate superelement,** replacing §3's band (unless task 1 pulls it in).
- **The warping-function section solve** (`sectionproperties` on traced maker outlines), validated on the published It fixture, with warping credit once C_w is computed. aicad's drawn profiles are simplified, so a J solved from them would not be the maker's.
- **Dunkerley's lower bound** for the first mode; chatter stays refused (no source gives hobby damping).
- **Validation against measured machines:** HTMCNC's aluminium build (HGR15, SFU1605, 2040/2080, 0.50 N/µm X/Y) and the LongMill MK2 at 10N. Each passes when the band brackets the measurement or its centre is within 2×. Both need a second machine modelled, and the LongMill's V-wheels and ACME screws are nonlinear and not in the catalog.
- **Calibration:** `measured=` (a dial test with its resolution) scaling the joint terms only, refusing a factor outside 0.3–3× as "the model misses a term".
- **The bracket coupon,** a measurement for the user: offered in the help, not done by aicad.

**Later, by judgement:**
- the DFA scores (distinct key sizes, non-captive screws on removable parts, removal chains over 2–3) and access-opening sizes (ISO 15534-2 is paywalled);
- sheet-goods lints (a measured sheet thickness, 0.2mm a side, tabs);
- the tool holder in the setup ray tests, standard drill sizes, and a stock-cost estimate;
- a belt-driven slide's spring from G2b's belt EA (the plotter's);
- the spindle clamp's grip (no sourced friction);
- a sourced torque table for screws into tapped aluminium;
- servo and position-loop stiffness, and hysteresis.

**Not planned:** FEA, chatter prediction, assembly-sequence planning (partitioning is NP-complete: Kavraki & Latombe), bent removal paths.

## 11. Success criteria

1. **Units** reproduce the research's derived numbers:
   - **Carriages:** one MGN12H's roll about 2.7×10³ N·m/rad, and 185µm at 50N with the tool 100mm off a single rail's axis; 2 × 2 Z0 blocks 50mm apart pitch 6.7µm with the tip 145mm out (rigid plate).
   - **The drive:** an SFU1204 400mm from its BK10 sums to about 17 N/µm (about 12 with a jaw coupler); Misumi's 170 N·m/rad slit reflects to 420 N/µm on a 4mm lead and the router's 380 to 938; Hiwin's ranking holds (double preload +5%, fixed–fixed +45%).
   - **The lever** (Røsjordet & Hovland): 70–120 N/µm and 3.3×10⁵ N·m/rad at a 0.24m arm give 2.9–5.4 N/µm at the tip.
   - **The cutter:** a 6mm cutter 35mm out deflects 46–78µm at 50N.
   - **Torsion:** item's 40×40 (It 1.88cm⁴, 400mm, tool 150mm below) gives about 230µm at 50N; two 100mm apart give 8–31µm.
   - **Brackets:** a 2020 single bracket under 12.5N·m gives about 18mrad, about 4.5mm at 250mm.
   - **Joints:** four M5 at 5kN across 60mm decompress at about 200N·m; slip at μ·n·F_p.
   - **Plates:** Batista's 0.01309 and 0.00406 within 1%. The corner-supported 0.0255 is checked against Timoshenko & Woinowsky-Krieger §49, and the label changes if it differs.
   - **Targets:** 0.25 and 0.6 N/µm from the two worked tolerances.
   - **Solver:** the strain-energy shares sum to the tip's compliance within solver precision, and interior samples of a band lie inside its ends.
   - **Lints:** each fires at its thresholds on fixtures; `shop = "self"` tightens them.
   - **States:** `without=` verifies an ordered removal and refuses one whose part can't come straight out, naming the blocker.
2. **Honesty, tested:**
   - every term in every record has a kind and a source;
   - no stiffness prints without its band;
   - a missing spindle stiffness gives a break-even, never a number or a silent pass;
   - a straddle names its deciding terms, each with a fix and a test;
   - `holds` with a tip load on the router no longer passes 0mm along X, and names what it carried rigidly.
3. **Real models:**
   - **The router:** `examples/router` builds clean with `tip_ok` along X, Y and Z at 9 poses. Its terms land in the hand budget's ranges, or the Outcome says which differs and why: the cutter first, the feet deciding X.
   - **`holds` on one `Stage`:** a load normal to the rails is not a mechanism; a load along them reaches the BK10 and is rated; the carriages are rated against C0 and M0.
   - **Lints:** they run on every machined part with no unexplained allow.
   - **Reach:** all 48 carriage screws are reached in verified states, and the plotter's `without=[cover]` still passes or its fix is recorded.
   - **The weak router** fails at the stiff end, and the design-move test passes step by step.
   - **A drawn 40×40,** sliced, is refused or held to its open-wall J.
   - **Speed:** `tip_ok` adds no more than about 30s to a cold router build and replays from the cache *(unsure until task 1)*.
4. **Discovery:**
   - `aicad help stiffness`, `help lints` and `help addressing` cover their parts;
   - every refusal names what to add (a target, `Spindle(..., stiffness=)`, a drive, `out=`, a bracket's series).
5. **The after-probe:** a fresh agent on the router brief, extended to ask for a stated tolerance and force, machinable parts and a stated build order:
   - runs `tip_ok` with a tolerance it states and a force from `cutting_force`, and types no stiffness by hand;
   - reports the tip as a band with its top terms and omissions, as aicad printed them;
   - changes the design or the tolerance where the verdict fails or straddles, saying which;
   - leaves CNC lints clean or allowed with a reason;
   - reaches every screw, those under payloads in verified `without=` states;
   - needs no more tool calls than the R1 after-probe, with fewer stuck points (its report sets both numbers).

## Decisions

- **One milestone for stiff and buildable, with the lints as the splittable track.** The router counts as proven only when it is stiff enough and can be made and put together. The lints share no code with the frame model, so they split as R2b at no cost if the plan runs long, with the trigger fixed in advance.
- **`tip_ok(tip, work)`, not a path.** The probe's path needed 23 names, four extra exports (one clashing) and the spindle left off, and it was still a mechanism. The loop between two named ends is ISO 230-1's definition, and the connection graph already finds it.
- **The work end is required.** On a moving table, half the loop is under the work, and a tip-only load would drop the table's carriages and drive without saying so.
- **Extend `holds`' solver, don't write a second.** The research asks for the tip as the load point, springs for joints and carriages, and ISO's vocabulary "rather than a new solver". One solver means `holds` and `tip_ok` can't disagree, and the probe's stuck point 4 (a drive `holds` couldn't see) is fixed in both.
- **Bands from the terms' own ranges; rigid and pinned only as outer bounds.** On the router's portal alone, rigid to pinned spans 4×. The research's ranges are narrower and say where the data is thin.
- **The accuracy line is printed, not multiplied in.** The joint bands carry most of the research's 2.5–3.3× model error; widening every band by ±50% (or −50/+100%) would count it twice and make nearly every hobby verdict a straddle.
- **A straddle warns, a fail fails.** E1's `fixity-decides` is the precedent: when the data can't decide, the right move is a priced fix or a measurement, and the warning names both.
- **Omitted terms get break-evens, not refusals or defaults.** No maker publishes a spindle's or a stepper's stiffness. Refusing would block every router, and a default would be a guess; a break-even is a requirement the user can check.
- **No typical torque for screws into aluminium.** E1 records "no torque cap (none sourced)", and the research has no table. The preload is a parameter; without it the band runs from closed to zero preload.
- **Hiwin's nut formula, not TBI's K alone.** R1's research chose it because TBI's basis is unstated. The term is small either way, but a sourced formula beats an unexplained number.
- **The machined foot angles are bounded, not modelled.** EC3 with the aluminium lip coefficient is a T-stub calibration transplanted to a part no test anchors. Rigid-to-pinned is honest, and the straddle it produces names the fix and the test.
- **Plates as a wide labelled band now, the superelement in R3.** Most of the router's plates are a few µm, and the band says "plate" in the ranking. The base is the exception to measure first, and the superelement moves into R2 if it must.
- **Banded It, no warping credit, drawn T-slots refused.** All are conservative. A wrong J is a false pass on the term that governs an extrusion gantry (R1's Decisions), and a J solved from aicad's simplified outlines would look sourced when it isn't.
- **Rayleigh's upper bound only, as a one-sided warning.** One more solve gives a sound "< 30Hz" flag. Dunkerley needs per-subsystem masses, and the research's √(k/m) alone is not a bound, so neither ships.
- **Default poses: ends and middle of each slide, a vertical slide at its lowest.** That is the research's worst case plus the workspace's variation: 9 poses on the router, with `at=` to override.
- **Features for holes, B-rep for shapes, no ML.** aicad knows every hole it drilled. Corners and pockets may come from any union of boxes, so they are read from faces (Regli et al.).
- **Lint thresholds only where a source gives them.** Hubs' two columns are used as written. A rule with one published line has one line, and an unsourced failure (IFI's 1.3×D) only warns until it is fetched.
- **`without=` ordered and verified, plus `out=`, not a new `service()`.** A build step and a service are the same state: some parts absent. Making E1's argument honest (its own screws first, a straight way out) adds one parameter and no concept. The subset rule means only failing screws need a state, and proposals are re-verified, so the greedy search stays sound.
