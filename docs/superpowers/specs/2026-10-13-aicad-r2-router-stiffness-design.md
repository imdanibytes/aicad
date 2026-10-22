# R2: The tool tip's stiffness, and a router you can build

**Status:** approved 2026-10-14 (the user: "go for it"; technical decisions delegated to the controller). Drafted 2026-10-13: Claude chose this milestone (the router's north star; R1 §6 named it). Amended 2026-10-14 after the feasibility study and what landed since (the section after this list). It rests on:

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
- **The feasibility study** (§8 task 1, "measure first", done before the plan on master `09de6b39`, its notes at `4e9a5047`): `docs/superpowers/research/research_notes/Router stiffness and machining rules/r2_feasibility.md` and its checked probes in `r2_feasibility/`. Each of its claims was re-run by a second agent; only the checked forms are used here.
- **What landed since the draft:** W1's cables and W2's clips (the router at 318 checks, seven cables, nine clips), the per-check result cache (`src/aicad/check_cache.py`), `aicad build/test --only/--skip` and `--brief`, and `holds`' vacuous-pass warning (`holds-vacuous`). The section below says what each changes here.
- **The probes' frame-strength findings:** `docs/superpowers/practice/probe-metrics/FINDINGS.md`, theme 8 and capability gap 1. What fits R2 is folded in below; the rest is in §10.

## Changes after the feasibility study, and what landed since

Adopted (each section below carries the change; the item numbers are the study's §5):
- **The hand budget and §Why's two causes are replaced by the study's checked figures** (items 1–4, 30, 36). The 0mm along X is the gantry standing on the base on one-way contacts with the foot brackets off the path, grounded at its own load's entry, not the ball screw; `carry()` drops the tip's moment when it splits a load. The checked table adds Z, prices the base, X's plate, the Y table and the joints, and moves the spindle's break-even from 5–15 N/µm to 0.59–0.79. Why: the draft's figures were hand estimates the study re-derived and a second agent re-ran.
- **The solver fixes and the per-pose scheme** (items 5–8): springs are benign, but the relative mechanism cut and the relative "driven" test misread the real loop, so free motions are classified once with every spring stiff and "driven" is judged against the load itself; bought blocks are rigid, rails go into their beds and carriages into their plates, nearby attach points merge; the check is linear (guides and drives springs, screwed patches closed below decompression, checked after) and factored once per pose. Why: independent solves cost 32–54 minutes on the router; this scheme measured 29–55s. The budget is set by the plan's prototype (§8).
- **`holds`' grounding and `carry`** (item 8): a load split between holders keeps its moment, `tip_ok` never goes through `carry`, and the spare-grounding fallback never grounds a node that carries or locks a load. Why: these, not the ball screw, made X's 0mm pass.
- **Catalogue readings** (items 9–12): the preload clearance curve only where a preload is stated (not Z0); the nut's Kn by Hiwin's M39 at the cut's force, the soft end on Hiwin's K 182, the stiff end on the catalogue's 255; the cutter banded from a stepped rod (stiff) to the whole stickout at 0.7·D (soft); ER collets' least insertion (⅔ of the collet, REGO-FIX). Why: each was sourced or measured in the study, and each draft reading was off by the factor it gives.
- **Joints** (items 13–14): an unpreloaded face-to-face joint pivots about its compression edge, and a closure break-even is reported; a single bracket in a member's torsion is a friction pivot (a mechanism when pinned, so a straddle); a rail on T-nuts is bounded. Why: the centroid reading gave 29.7µm where the edge gives 6.85µm, and the weak router showed the bracket pivot.
- **Members** (items 15–18): the plate band's labels and its stiff end (×0.28, not ×0.3), its orientation, the base's own reading (no superelement), and drawn T-slots held to their open-wall J (E1's classifier reads any inner wire as closed: 2.56× too stiff on a drawn 40×40). Why: measured.
- **`tip_ok`'s ends and loop** (items 19–23): the work's reaction at the tip's own point carried rigidly into the work part, which is taken rigid and named (the spoilboard is MDF, with no stiffness data); a `joint()` across a gap or a T-nut off its profile is not a link; deciding terms ranked by swing, with "the combination decides"; `play-exceeds` expected at the aluminium point. Why: the draft's rules refused the example's own call or left a couple at the work.
- **The lints** (items 24–29, the study's §3): pocket width by double normals and the slice chord, never `MakeOffset` (refused on 229 of the router's 311 hole floors, and measuring the wrong width); corners read from the walls' faces; thin walls by double normals with taps grown to the thread's major diameter (the base's taps leave 0.076mm); slots open at both ends need a named T-slot cutter; a perf pass. Why: the study's double-normal reader was right on 133 of 133 pockets with facing walls.
- **The split** (item 37): neither trigger fires. Pocket width is reliable by double normals, and the base needs no Ritz superelement; the plan counts 13 tasks. **R2 stays one milestone.**
- **OpenCascade candidates renumbered** from OCCT-053 (049–052 were taken since): `MakeOffset` returns silently wrong loops (OCCT-053), offsets a hole loop the wrong way on `face.Reversed()` (OCCT-054), and collapses ambiguously (OCCT-055); `MakePrism` of a planar face along its own plane returns a zero-volume solid called valid (OCCT-056); OCCT-048's entry widens to any all-line hole.

Not adopted, or adopted differently:
- **Item 6's "keep 30s".** The 30s target was set before anything was measured. The plan's prototype measures the router's cold build back to back against master and sets the budget from it, at most 60s over master.
- **Item 16's ×3 for loads normal to a point-tied plate** is adopted as the base's soft end out of its plane (×3, not "bounded"): the base's FE gave 1.47× the ×2 end, and a number with its label ranks the term where "bounded" would only bracket it.
- **Item 28, the acute-edge lint,** is optional: the plan builds it only if it is cheap beside the B-rep readers.

What landed since:
- **The check cache.** `tip_ok` is declared at the root and reads only parts below it, so it is keyed like any check; each new check is keyed or listed uncached with its reason (`check_cache.py`). `reach`'s verified states read other parts' screws and sweeps: the plan proves they replay only when their inputs are unchanged.
- **W1 and W2.** Cables, chains and clips are dangling branches of the connection graph, so they are never on the loop; a clip's mount is a cut in its host's body, which the slicer reads as it reads any hole. The router's 318 checks are the baseline the showcase adds to.
- **`--only/--skip` and `--brief`.** `tip_ok` is a check name like any (`--only tip_ok`), so the agent can iterate on it without the router's 60s of `reach` and `turns`.
- **`holds-vacuous`.** It stays; `load-not-carried` names the case it now catches earlier (a load grounded at its own entry).

## Why

**What aicad says today is wrong by a factor of thirty in one direction and vacuous in another.** A scratch run put the router's 30N design cut on `x.cutter.tip` and ran `holds(x.bed, left, x.mplate, base)`:
- **Across the gantry (Y): 0.00194mm, "0.00194mm to 0.00194mm" in both bounds.** The cutter, the spindle, the Z plate, twelve carriages and three ball screws sit between the tip and that path, and `holds` carries the load to the path through all of them rigidly. `carry()` splits it 15N + 15N at the two rails' screw centroids with no moment, dropping 4.3N·m of the tip's 143.5mm lever (5.9N·m for X). The path's two joints are spread M5 patterns, which `frame_model.Joint.held` keeps rigid in both bounds, so the bounds coincide; the right upright is grounded at its spares.
- **Along the beam (X): "0mm to 0mm" (6.3e-32mm).** The gantry stands on the base on one-way contacts only, because the foot brackets are off the path, so `holds` grounds `x.bed` at its spares (its rails, BK10, BF10 and chain), which are where the carried load enters, and passes vacuously. The probe hit the same ("a 0 mm 'pass', dropped"). With the brackets on the path, X reads 13.6–25.0µm (the feasibility study, §1.1).

The cutter alone, a ¼in #201 45.5mm out of its ERM11 nut, bends 48–82µm under 30N on R1's own rod rule (0.7–0.8·D, E 600GPa).

**Naming a path through the machine doesn't work either.** The probe and these runs tried:
- **One `Stage`** (plate, carriages, rails, bed) under 30N:
  - across the rails it passes only with `fixity-decides`: the rail's 18-screw row is read as a lap seam ("the couple across this seam … over a lever of 6.69e-06mm"), and the plate and carriages are "not a beam: needs FEA";
  - normal to the rails it is a mechanism ("plate is free to turn about y"): a carriage on its rail is a one-way planar contact, not a guide.
- **The tip's path:**
  - naming it through the nested Z needed four more exports in `XStage`, and the refusal's suggested `self.port("plate", self.z.plate)` clashes with Stage's own `plate` export;
  - the spindle is refused ("no stiffness or strength data in aicad: leave it off the path");
  - the 23-part path is a mechanism. Its message names a rail turning, but the 33-part loop's true free motions are X's stage along X, Z's plate along Z and the screws spinning: the message names rounding, because the solver's "driven" test is relative and a spare grounded at the load's own entry locks the load (the feasibility study, §2.1);
  - three load cases hit the 120s kernel timeout. One took about 95s on top of a ~60s build: on the 33-part loop (1122 nodes) a solve attempt is 7–12s of dense linear algebra, and Y's rigid reading took 63 active-set passes, 147–220s.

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

**The router by hand** (the feasibility study's checked budget, §4, from R1's geometry at the worst of the 9 poses, Z low; R2's model replaces these with its own figures, and the Outcome says where they differ):

| term | model | along X | along Y | along Z |
|---|---|---|---|---|
| the cutter, #201 45.5mm out of the ERM11 nut | carbide rod, E 600GPa, 3EI/L³: the stiff end a stepped rod (the shank at 6.35mm, the flutes at 0.8·D), the soft end the whole stickout at 0.7·D | 21.8–81.9µm | 21.8–81.9µm | — |
| the uprights swaying: two 15mm plates, 272.5mm to the beam, on machined angle feet (2 × M5 a leg) | portal, feet rigid to pinned (no data for a machined angle; a derived 3.6–12.2 kN·m/rad puts them near pinned) | 3.98–8.38µm, the feet 0–24.6µm more | <1µm | — |
| the face-to-face joints at zero preload | Σk·z² about the contact's compression edge, k 10–25kN/mm (unverified) | 6.85µm | small | small |
| X's bed twisting: a milled 6061 U, J 60.5cm⁴ (Prandtl; the slicer reads 61.3) | F·h²·a·b/(G·J·L), h 183.5, G 26GPa | — | 7.45µm | 4.29–5.21µm (about its shear centre) |
| X and Z carriages, 2 × 2 MGN12H Z0 each | Hiwin radial 63 N/µm, lateral 0.7× (other makers) | 2.52–4.50 (X) and 1.46–2.96µm (Z) | 0.1–3.2µm | small |
| the drive along the load (SFU1204, BK10, slit coupler 380 N·m/rad → 938 N/µm) | THK/Hiwin series, the nut by Hiwin's M39 at 30N | ≈ 2µm (X's) | ≈ 2µm (Y's, under the table) | — |
| the base, 585 × 534 × 12 on five feet | plate FE, from footprint ties to bolt points, with each foot's moment | small | 0.94–2.44µm | 6.4–22.4µm |
| the Y table | plate band | — | small | 3.56–4.42µm |
| the spindle's nose and collet | unpublished | omitted | omitted | omitted |
| play (apart, not a slope) | nut ≤ 50µm (THK, rolled d ≤ 12); MGN Z0 0–3µm × h/d | 60–70µm a axis, apart | apart | apart |

That is 32.7–140.1µm along X, 35.8–106.9µm along Y and 18.4–45.7µm along Z with the cutter banded: 0.21–0.92 N/µm, the cutter first. The pose barely matters: the soft ends move under 3µm in X and Y and about 8µm in Z over the 9 poses. Against targets:
- **The router's own case, 0.1mm at its stated 30N (0.3 N/µm):**
  - **X straddles.** The cutter's band and the foot angles' fixity decide it.
  - **Y straddles on the cutter.** The spindle's nose break-even is 0.59–0.79 N/µm.
  - **Z passes** under every reading (nose ≥ 0.55 N/µm).
- **Aluminium, ±0.025mm at 15N (0.6 N/µm):** X 16.4 to at least 66.3µm and Y 17.9 to at least 52.0µm straddle; the whole-stickout reading alone fails even at its stiff end. At 30mm out the feet alone decide X. Play (60–70µm) exceeds the tolerance on its own: the firmware has to take the nut's play out.

That is the check the agent needs: it names what to change (the stickout, then the feet) and what it doesn't know (the cutter's reading, the spindle, the motors' holding stiffness, the feet's fixity).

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
- **Every number says what it is:** sourced, derived, unverified, typical, placeholder, given (the agent's), bounded (not modelled: rigid at its stiff end, EN 1993-1-8's nominally pinned limit at its soft end, pinned only in the outer bound; R2 fix C) or omitted. Each result counts them.
- **Two thresholds per lint.** Below "recommended" warns; below "feasible" errors. Where a source gives only one column, the lint has only that line.
- **Verify, don't search.** aicad checks the build and service states the agent declares. It proposes a state only from blockers `reach` already names, and only after the proposal passes the same checks.

## 1. Springs in the frame

The frame solver (`structure/frame.py`) solves Timoshenko members and constraint ties; it has no spring ("no penalty stiffness": penalties of 1e2–1e6 broke the solve). R2 adds one.
- **`Spring(i, j, K, frame)`:** a 6×6 stiffness between two nodes, assembled as [K −K; −K K] beside the members. Rigid ties stay ties. Catalog springs are physical stiffnesses within a few decades of the members', unlike the penalties that failed. The study measured them benign: the closed forms to 1.5e-12, and with no springs the solve is today's bit for bit.
- **Free motions are classified once, with every spring stiff.** On the router's loop the live spectrum already sits 36× above the mechanism cut (λmin/λmax 3.6e-11 against `SINGULAR`'s 1e-12), and soft springs push live modes under it. So the free motions are found once on a reference frame (every spring at a stiff reference), and each band is solved on their complement by Cholesky, with no relative cut.
- **A free motion is "driven" when the load does work on it,** judged against the load itself, not against the largest generalised force (`frame.py`'s relative test let rounding-level spins pass once a spare had locked the load). `_free_part` and `_free_motion` see rotations, so a spinning screw is named as one.
- **Each term's share is its strain energy.** For a self-balanced tip–work load, F·δ = uᵀKu, and each element's ½·u_eᵀK_e·u_e over the whole is its share. The shares sum exactly to the tip's compliance (Clapeyron), so the ranking is additive in ISO's sense with no extra solves.

**Guides: a carriage on its rail.** Today a contact that bears one way and is free along the rail. R2 makes it a spring at the block, between the carriage and the part its rail is screwed to (the rail, bolted down its length, is taken as part of that part: about 0.2µm, Hiwin).
- **Radial:** the catalog's rigidity at the carriage's preload class (sourced: MGN12H 63/81 N/µm at Z0/Z1).
- **Lateral and reverse:** 0.7 × radial, band 0.5–1.0, labelled "other makers' ratios (NSK, Rexroth, Schneeberger); Hiwin publishes radial only" (unverified). `CarriageSpec.stiffness`'s docstring ("taken equal, unverified") is corrected.
- **One block's moments:** k_pitch ≈ k·L_b²/12, band from the 32.4mm body to the 45.4mm block (the fact-check); k_roll ≈ k·r², r ≈ M0X/C0. Derived, unverified.
- **Several blocks on one plate need no formula of their own:** the solver sums them (K = Σ Tᵀ·k·T), so unequal spacing and a single rail come out of one model.
- **Along the rail:** free. The drive holds it.
- **Preload range:** each block's load is computed. Where a preload is stated, beyond 2.8·P0 (THK) it warns `preload-exceeded`. P0 is read by series and class, each Hiwin range at its top (R2 fix B, T2 I4): MGN Z1 and HG Z0 0.02·C, HG ZA 0.07·C, ZB 0.1·C; a block of your own in another class 0.02·C, assumed. As built its soft end does not take the clearance curve (THK's 4.5× softer at zero clearance): the warning says the band does not carry it (R2 fix B removed `clearance_softened` rather than wire it; a departure for the Outcome). Not for Z0: it is "reduced play to very light preload", P0 ≈ 0, and Hiwin's 63 N/µm is already Z0's stiffness (×4.5 would turn X's 4.50µm into 20.3µm). The router's blocks carry at most 37N each.
- **Unbranded blocks** (`preload="unbranded"`): Hiwin Z0 stiffness with ZF's 4–10µm clearance, labelled "unbranded: no measured data".

**The drive: a ball-screw pair along its slide.** A `mech.BallScrewPair` that drives a `Slide` becomes an axial spring between the nut's part and the fixed support's part, by THK's and Hiwin's series 1/K = 1/Ks + 1/Kn + 1/Kb + 1/Kc:
- **Ks** at the pose: A·E/(1000·a) on the root diameter, a the fixed bearing to the nut, so softest at the far end. Fixed–fixed has its own form.
- **Kn** by Hiwin's M39 for a nut with play, 0.8·K·(Fa/0.28C)^(1/3), at the cut's own axial force, as R1's research defaults table chose. The research's 46–100 N/µm over 50–500N rests on Hiwin 12-4B1's K 182 N/µm; the catalogue's TBI 255 N/µm is 1.40× it and has no stated basis. So the soft end takes K 182 and the stiff end the catalogue's 255: 33.4–53.9 N/µm at 30N, 26.5–42.8 at 15N (the feasibility study, §1.2). As built each maker's K is read at its own C (R2 fix B, T2 I1: Hiwin's 182 at its 5.59kN, TBI's 255 at its 8.85kN): 39.05–46.84 N/µm at 30N. The term is about 2µm either way.
- **Kb:** the support's rigidity (BK10 65 N/µm, THK, sourced).
- **Kc:** the coupler's torsional stiffness reflected through the lead, k_θ·(2π/l)² (derived). The router's 25mm slit (380 N·m/rad) gives 938 N/µm on its 4mm lead; Misumi's blue jaw (16 N·m/rad) gives 39, as soft as the screw.
- **Kh, the nut's bracket,** appears in no catalogue: the nut's part is on the loop, so the frame supplies it.
- **The motor's holding stiffness** is unpublished: a parameter, `Nema(..., holding=<N·m/rad>)`. When absent the drive's spring ends at the coupler and the term is omitted with its break-even.
- **Play:** the nut's (0.05mm on a rolled 1204, R1's data) is a dead band along the axis.

**The tool end.**
- **The cutter** (R1's `EndMill`): a carbide rod from the collet nut's face to the tip, E 600GPa (Mitsubishi Materials; carbide 530–700GPa), banded by how much of it is fluted. The stiff end is a stepped rod: the exposed shank at its own diameter, the flutes at 0.8·D (derived). The soft end is the whole stickout at 0.7·D (MMC as R1 read it). Both are labelled, MMC's figure is noted as a 4-flute end mill's, and the test that settles it is named: a dial at the tip. On the #201 45.5mm out at 30N that is 21.8–81.9µm. As built (R2 fix B, the controller's decision on T3 I2) the band follows the flute count: under 4 flutes the soft end takes the feasibility study's 0.6·D, labelled assumed, so the #201's three flutes read 21.8–152µm and the Onsrud 63-620's one 7.63–56.9µm, at 30N.
- **How deep a cutter sits.** An ER collet gets `insert_min`, ⅔ of the collet's length (12mm for an ER11: REGO-FIX, "never … less than 2/3 of the collet bore length"). `EndMill(insert=)` past the collet's length asks for the spindle's bore (`Spindle(..., bore=)`) or refuses, naming it; the refusal says "inside the collet or the spindle's bore". The #201 already stands at its least sourced stickout (the full 18mm collet), so a shorter stickout means a shorter catalogue cutter.
- **The spindle's nose, collet included:** `Spindle(..., stiffness=<N/µm>)` (given), a radial spring at the nose. When absent the spindle is rigid from its clamp band to its nose and the term is omitted with its break-even: "passes if the spindle's nose is over 0.8 N/µm: `Spindle(..., stiffness=)`". The NTN 7005's 222.8 N/µm is a bearing, not a spindle: printed as context, never used. A spindle on the loop is no longer refused.
- **The clamp** (cradle and caps) is a `joint()` and stays rigid, named. A grip or slip rating needs a friction figure the research lacks (§10).

## 2. Joints that bend

Each screw group E1 recognises gets a rotational stiffness band. Rigid and pinned remain the outer bounds.

**Preloaded face-to-face joints:** plate on plate, a plate on carriages or a support, an extrusion's end face (E1's "spread" patterns).
- **Rigid below decompression,** M_dec ≈ ΣF_p·b/6 for a contact b wide (derived). Four M5 at about 5kN across 60mm give about 200N·m, sixteen times the tool's 12.5N·m.
- **Above it,** Σk·z² with k 10–25kN/mm, labelled "unverified extrapolation" (fact-check), z each screw's distance from the contact's compression edge: an unpreloaded joint in contact pivots there, not about its centroid (on X's joints 6.85µm, not 29.7).
- **Two checks:** `decompresses` (a warning) compares the joint's moment with M_dec in the tip's load case; `slips` (a failure) compares the shear with μ·n·F_p.
- **The preload comes from a stated torque.** New: `screw_fits(..., torque=)` (it has no torque parameter today), through E1's F = T/(K·d), K 0.2–0.3. With no torque stated, the stiff end assumes the joint stays closed and the soft end takes the post-decompression spring at zero preload, so the band carries the unknown, and the record gives a closure break-even: "stays closed with ≥ 51N a screw: `screw_fits(..., torque=)`". The router's joints need 4–51N a screw, at most a sixth of an M5's 333N at 0.5N·m. The research has no sourced torque table for 8.8 or 12.9 screws into tapped aluminium, and E1 says so ("no torque cap (none sourced)"); there is no "typical" torque. The plan looks for a maker's chart and adds it as sourced only if found.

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
| a rail on T-nuts | rigid (its stiff end) | rigid to pinned | bounded, not modelled (as built: the rail goes into the extrusion its T-nuts sit in, rigid, as a rail into its bed; its band not priced, a carry-over) |

- **A bracket's row is its own series** (its screw and size), not its profile's.
- **A single bracket in a member's torsion turns about its own leg's screw,** a friction pivot. With no torque stated its row has no basis: the pinned bound prints "a mechanism" and the verdict is a straddle, not a number. As built (R2 fix C, G1) its torsion takes the out-of-plane placeholder, 0.25× in plane at the centre, 1× at the stiff end, pinned at the soft; the weak router, its beam on its two single brackets alone, reads along Y 1.12e3µm at the stiff end (it fails there), a mechanism at the soft end and 6.16e3µm at the centre.
- **A single bracket in the tool's moment path is named** whatever the verdict (`single-bracket`, a warning). Where the band straddles, the message asks for a brace, a joining plate or a second bracket, each a row the model can price.
- **A screw group E1 can't classify** is labelled "bounded, not modelled": rigid at its stiff end, and at its soft end EN 1993-1-8's nominally pinned limit, S·L/(E·I) = 0.5 over the member it joins (typical), never rigid at its soft end and never pinned inside the band; E1's pinned stays the outer bound only (R2 fix C, the controller's decision on T4 I3 and T7 I1; about a member's own torsion the limit is aicad's extension, EC3 classifying bending only). Examples are a stubby part's group, or an angle whose other leg is no beam: the router's machined foot angles. The research's EC3 component method with the aluminium lip coefficient (0.25, band −60/+30%) is calibrated on T-stubs, and no test anchors a machined angle, so it is not used; a derived 3.6–12.2 kN·m/rad says the router's feet sit near pinned, and a straddle on these joints honestly says "stiffen it or test it".

## 3. Members the beam can't read

**Plates.** The research's rule decides when a plate is a beam: supported along two opposite edges, or edge-supported at an aspect ratio of 3 or more (Batista: 0.01309 against the strip's 0.01302).
- **Otherwise it is banded around the member's bending compliance.** This covers a carriage plate on four blocks, a table, and a base on feet.
  - **The soft end is ×2,** for corner points: 0.025507·q·a⁴/D at ν 0.3, labelled "three independent solves (BFS FE, the research's Ritz, a Gorman-style series); T&W-K Table 48 at ν 0.25 reproduced (0.0257); not the book's ν 0.3 line, 0.0249 (Marcus 1932), which no ν gives". A point load's 0.039142·P·a²/D is Li et al. (Sci. Rep. 5:17054, 2015). Against aicad's E·I member these are ×1.78 (uniform) and ×1.71 (point), so ×2 holds as the soft end.
  - **The stiff end is ×0.28,** for support along all four edges (Batista's 0.00406, arXiv:1001.3016, against aicad's E·I member). Supports moved in from the corners also land inside this range: at 0.8a they are 2.97× stiffer than at the corners.
  - **The band multiplies the member's bending compliance,** its E·I terms only: the axial, torsion and Timoshenko shear terms are the member's own (shear adds 3–20% at span/t 10 to 4).
  - **Orientation:** the plate member runs along the long span between its support pairs. Corner supports on an a × 2a plate give 1.01× an E·I member along the long side but 16× one along the short side, so a plate the slicer can only read along its short span is refused the band and held "bounded".

  The band is wide on purpose. It says "plate" in the ranking, and it is cheap where a plate's term is small. On the hand budget the moving plates are a few µm.
- **E1's validity rules stay:** deflection under t/2, and in-plane L/h < 2 is `needs-fea`, bounded rigid-to-pinned and named.
- **The base needs no superelement, but a defined plate reading.** The base (585 × 534 × 12, five feet) closes the loop between the uprights and the Y bed at points spread over its area. A 1-D member closes it without a mechanism (the feasibility study, §1.1), but today's strip flips its validity with the path, and a strip can't hold the plate at the Y bed's 248 × 500 footprint. So the base is a strip of stated width, banded:
  - **in its plane,** ×0.28 to ×2 around the strip: a plate FE gives X 0.34–3.81µm against the band's 0.67–4.47, Y 1.89–11.21 against 2.25–15.01, and realistic 10mm clamp zones land within 10% of the member;
  - **normal to it,** ×0.28 to ×3: bolt points gave 27.85µm, 1.47× the ×2 end;
  - **the loop carries each foot's moment** (the Z cut puts Mx on each foot, the tip 180mm in front of the feet's centre: Z 6.4–22.4µm with it).

  It decides a verdict only on a few-µm margin (the hand table's Y becomes a straddle once it is priced). The Ritz superelement stays in R3.

**Extrusion torsion, honestly.**
- **A catalog `Extrusion`** keeps R1's section. Its It is the maker's where item or Bosch publish one. Misumi's labelled typical 0.1·I becomes a band of 0.10–0.15·I: item's 20×20 is 0.097, item's and Bosch's 40×40s 0.13–0.15 (`frame_data.TORSION_TYPICAL`). Vention's 2× spread across nominally similar profiles is noted in the help.
- **No warping credit.** No maker publishes C_w, and restrained warping can only stiffen, so leaving it out is conservative.
- **A drawn T-slot profile, sliced, is held to its open-wall J.** The research's hazard is that Bredt's closed-cell formula overstates a slotted section's It badly, and that would be a false pass on the term that governs an extrusion gantry. E1's classifier does not tell a slotted section from a tube: `kernel/sections.py` reads any region with an inner wire as closed, so a drawn 40 × 40 with a Ø8 bore reads 7.61cm⁴, at least 2.56× its own J by a Prandtl solve and 4.0× item's 1.88cm⁴. The criterion is read from loops the slicer already has: an inner wire, and an outline well under its convex hull (its slots open to the outside). Such a section is held to its open-wall J, and a help line names `Extrusion` for the maker's figure. A test slices a drawn 40×40 and compares it with item's 1.88cm⁴.
- **`_core`'s offset loops are validated.** `MakeOffset` can return a silently wrong loop (OCCT-053): `_core` then took a section 2.29× too stiff. Its loops are checked against the face they came from, and a wrong one falls back to `_loops_core`.
- **Two beams coupled by a carriage plate** need nothing new: the solver couples them. Twin 40×40s 100mm apart come out at 8–31µm with both ends held against twist, the load at mid-span, G 26GPa (Hydro) and St Venant only (aicad's Timoshenko members 8.3–32.3µm, plus 0.9–3.5µm of the beams' common bending); one item 40×40 under the same conditions is 230µm.

## 4. `tip_ok`: the tool tip's stiffness

```python
cut = cutting_force("hardwood", self.x.cutter, fz=0.04*mm, ap=2.5*mm, ae=6.35*mm)   # R1: prints its spread
yield mech.tip_ok(self.x.cutter.tip, self.y.spoil, load=CUT, within=0.1*mm, by=[self.x.travel, self.y.travel, self.x.ztravel])
```

As built (R2 fix B2, G1), the signature is `tip_ok(tip, work, *, load, within=None, k=None, by=(), at=None, torque=None, cut=None, name=None)`. `cut=` takes a `Cut` beside a force: the loop is held at the force (or at the cut's mean where that is more: a frame whose modes sit under tooth passing responds to the mean) and the cutter alone is read at the cut's peak, on one effective tooth when fz is under twice the runout. The runout is `cutting_force(..., runout=)`, else the spindle's listed one (`spindle=`: the DC52's 0.05mm), else R1's 30µm, assumed. The router's two checks (its `tip_cut`):

```python
wood = cutting_force("hardwood", self.end_mill, fz=self.fz, ap=2.5*mm, ae=self.end_mill.d, spindle=self.x.spindle)
aluminium = cutting_force("aluminium_6061", self.end_mill, fz=self.fz, ap=0.5*mm, ae=self.end_mill.d, spindle=self.x.spindle)
yield mech.tip_ok(self.x.cutter.tip, self.y.spoil, load=CUT, cut=wood, within=0.1*mm, by=[x, y, z], name="tip_ok wood")
yield mech.tip_ok(self.x.cutter.tip, self.y.spoil, load=15*N, cut=aluminium, within=0.025*mm, by=[x, y, z], name="tip_ok aluminium")
```

The aluminium point takes the same peak rule as wood (the controller's decision after Batch B): a 6061 full-width slot 0.5mm deep (the R1 research's) at the router's feed, 0.04mm a tooth on the Onsrud 63-620.

Named like `belt_ok` and `feet_ok`: one check, a verdict and its reasons.

**Inputs.**
- **`tip`:** a tool's tip port (R1's `EndMill.tip`, a pen's tip).
- **`work`, required:** the part the work is held on (the spoilboard, a table, a bed). The force acts at the tip and, equal and opposite, at the tip's own point carried rigidly into `work` (a projection onto its nearest face left a couple of 1.17N·m at Z mid, and at Z low the tip is 1mm into the board). The loop is self-balanced, so where the machine stands doesn't matter, and a moving table's carriages and drive are in the loop. ISO 230-1's loop runs tool to workpiece; a load on the tip alone would drop half a moving-table machine. The work part itself is taken rigid and named as an omission ("the work: rigid, not priced"): the spoilboard is MDF, which has no stiffness data, and the workpiece's own give is not the machine's.
- **`load`:** one of:
  - a force, applied in turn along the root's X, Y and Z;
  - a `Cut` from `cutting_force`: its in-plane resultant along each in-plane axis and its axial force along the tool;
  - a `Load` or a vector: that direction only.

  There is no default (R1's "the agent states the cut"). The check is linear (below), so a direction's two signs are one solve; a screwed joint that decompresses under either sign says so.
- **`within=` or `k=`, one required:** the allowed deflection (aicad derives k = F/δ and prints it with its inputs) or a stiffness target. A missing target is refused, naming the research's derived cases: wood ±0.1mm at 25N is 0.25 N/µm; aluminium ±0.025mm at 15N is 0.6 N/µm. New: a `um` unit (today stiffness prints in N/mm; R2 prints N/µm).
- **Poses, `by=`:** the slides that move the tip and the work, as `covers` takes them. The default is each slide at its two ends and its middle, with a vertical slide at its lowest only (the longest overhang): 9 poses on the router. That is the research's worst case (Z low, gantry mid-span) plus Laspas' variation across the workspace. `at=` takes explicit poses (`slide.to()`, a combination, a list).

**What it builds.**
- **The loop:** the parts on some connection path between the tip's part and the work's part. That is the biconnected blocks of the connection graph between them, found as `frame_path` finds `belt_ok`'s frame. Dangling branches carry no load and are left out (the drag chain, its tray, the board, cables and clips).
- **What is a link.** A `joint()` between parts that don't touch is not one (today `connections.Graph` reads one across 212mm), nor a T-nut placed `.on(slot)` off its profile; a contact with no screws, press fit or joint is not one either, because the check is linear and such a contact opens under one of a direction's signs. The refusal names the floating part.
- **Its pieces:** members (E1's slices or a catalog section), springs (§1) and joints with their bands (§2).
- **Bought blocks are rigid.** Carriages, nuts, BK and BF supports, couplers, caps, motors and the spindle's body are rigid bodies (one node, arms to where they join), not sliced; a rail goes into the part it is screwed to (about 0.2µm, Hiwin), so a guide spring joins the carriage to that part. Attach points closer than about a section's depth merge (the base's 0.15mm beams, the Z plate's 0.5mm ones spread the spectrum and gain nothing). On the router this takes 224 of the loop's 560 beams and 96 of its 166 one-way ties.
- **A part on the loop with no stiffness data** that isn't a bought kind §1 knows, and isn't the work, is refused, naming the material or parameter to add.
- **A stubby part** (neither a beam nor a plate: the nut's boss, a cap) is taken rigid. It is listed as "rigid: a block, its give not priced", which counts as an omission.

**Solves.**
- **The check is linear.** Guides and drives are springs; a screwed patch is closed below decompression, and decompression is checked after the solve. So a direction's two signs and the three directions are one factorisation's back-substitutions.
- **Per pose, the band's three ends:** every band at its stiff end, at its centre, and at its soft end, each one Cholesky of the reduced matrix (A + Σα·B over the springs). Rigid and pinned run once more each, as outer bounds only. The arms are condensed first (`frame._condense`), so the constraint null space is small.
- **The ends bound the inside.** For a linear frame, softening any spring cannot stiffen the direct compliance, so the ends bound every combination within the ranges. A property test samples interior points and checks that they lie inside.
- **Slicing happens once per part.** Members are sliced once, with every pose's attach points among their stations; each pose moves the carried parts' nodes rigidly and re-places the guide and drive springs. The feasibility study measured 3.2–6s a pose on the unreduced 33-part loop (29–55s for 9 poses, plus 7.8–9.2s of model build); the plan's prototype measures the reduced loop and sets the budget, at most 60s over master's cold router build.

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
- **"fails even at the stiff end"** fails the check. It names the top term and its fix (as built: "the top term is <term>: <fix>").
- **"passes even at the soft end"** passes. It still names the omissions with their break-evens in the same line.
- **"straddles"** passes with `stiffness-straddles`, as E1's `fixity-decides` does. It names the **deciding terms**: each uncertain term is moved alone across its band, and the ones whose swing crosses the target are listed, ranked by swing, the top few printed. When no single term crosses it, the line says "the combination decides" and lists the largest swings (the usual wood case under the banded cutter). As built (R2 fix D, the controller's decision on T7 I6) `decides:` names instead the smallest set of terms whose stiff ends, the rest at their soft ends, settle the verdict at every pose: each term alone, then pairs and threes of the six that lower the soft end most; with none, "no set of up to three settles it" and the test of the loop itself (a dial at the tip). Each comes with its fix (a priced design move: a shorter stickout, a second bracket, a brace, twin beams, a closed section, a second rail, fixed–fixed screw supports) and its test (the measurement that would settle it).

```
tip_ok straddles: along x at x 0, y 0, z -40: 0.21–0.92 N/µm (33–140µm at 30N) against 0.30 (0.1mm at 30N, stated)
  1. x.cutter: carbide rod 45.5mm out of its nut, stepped to whole at Ø4.4 (Mitsubishi 0.7–0.8·D; derived)  22–82µm   62%
  2. the uprights' feet: brackets_l, brackets_r (2 M5 a leg; bounded, not modelled)                 0–25µm    14%
  3. x drive: SFU1204 nut 380mm from its BK10, BK10 65N/µm, slit 938N/µm (THK, Hiwin, Misumi)       1.8–2.2µm
  ...
  omitted: x.spindle's nose (the stiff end holds only if it is over 0.8 N/µm: Spindle(..., stiffness=)); the motors' holding stiffness
  play, apart: x nut ≤ 50µm (THK, rolled d ≤ 12); x carriages ≤ 9µm (Hiwin Z0, × h/d)
  decides: x.cutter (a shorter cutter: the Onsrud 63-620 stands 32.8mm out, ×0.375 the term; test: a dial at the
    tip) and the feet (a gusset or a face-to-face foot; test: a dial at the beam)
  terms: 14 sourced, 6 derived, 4 unverified, 2 bounded, 3 omitted; outer bounds … (pinned) to … (rigid)
  uncalibrated: lumped models like this have been 11% to 2× off measured (Røsjordet & Hovland)
  first mode along x ≤ …Hz (Rayleigh, an upper bound)
```

(Illustrative: from the hand budget, not pinned. The router's real report at R2 fix G2 is quoted in `aicad help stiffness`, `stiffness_help.SAMPLE`, which `tests/test_r2_weak_router.py` holds to the build.)

**Errors,** at the line:
- `bad-check-args`: no target; a tip that isn't a tip port; a `work` the tip's motions don't move relative to.
- `bad-load`: a loop that doesn't close, naming where the graph stops. Examples are a carriage on no rail, or a slide with no drive: "x is held along its rails by nothing: declare its drive (`mech.BallScrewPair`)".
- A belt-driven slide on the loop is refused for now, naming §10.
- `ill-conditioned` (R2 fix A2, A3, A4): aicad can't tell a free motion from a soft one, so it refuses rather than guess. One code, three cases: the frame's softest motions under 1e-13 of its stiffest with no 1000× gap; a load whose work on a free motion is over 1e-6 of itself but within 10× its own reach of rounding (per load); a load under 1e-6 whose reach of rounding is over the cap of 1e-5 (capped: `Undecided`). Each names the motion and the members it bends, and the fix (hold the motion, square the load where it is meant to run free, or a stiffer section). Met inside a straddle's search for its deciding set, it never aborts a check whose verdict is decided: `decides:` says it can't tell.

## 5. What `holds` gains

From the shared model, not a second implementation:
- **Guides.** A carriage on its rail is a spring that carries force and moment across the rail, so the single `Stage` stops being a mechanism normal to its rails.
- **Carriage ratings.** Each block's load is rated against Hiwin's C0 and M0X/M0Y/M0Z from the catalog, answering the probe's "MGN12 … not rated".
- **Drives.** A load along a ball-screw slide runs through the nut and screw to the fixed support, rated against its permissible axial load (R1's thrust rule). A load along a slide whose drive is off the path is `load-not-carried` (a warning), never a 0mm pass.
- **Grounding.** The spare-grounding fallback never grounds a node that carries a load or locks one, and the verdict names what it grounded; where that leaves a case's load with nowhere to go, it is `load-not-carried`. That, with the foot brackets on the path, is what turns the vacuous 0mm along X into a number (13.6–25.0µm in the study).
- **`carry` keeps the moment.** A load split between several holders keeps Σ(p − p_h) × f at each share (the tip's 4.3N·m along Y was dropped). `tip_ok` never goes through `carry`: its loop holds the tip.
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
| `cnc-inside-corner` | a concave edge parallel to a setup direction between two walls, its radius r read from the walls' faces (a concave cylinder's radius; a concave line edge is sharp), and the cavity's depth h; an edge one of whose faces is reached along its own normal (a floor edge for another setup) is not a corner, so `cnc-setups` counts that side | r < max(h/3, 1.25·r_tool) with `[cnc] cutter=`, else r < h/3 | sharp (r = 0) with no dog-bone or T-bone relief (a cylinder centred R/√2 along the bisector) | Hubs; the 1.25 from one worked example, labelled |
| `cnc-pocket-depth` | a floor below the part's top, depth over its narrowest width: the shortest chord normal to the walls at both ends in the section halfway up them, min(BRepExtrema double normals, the slice chord); a pocket with no facing walls takes the plan's defined width; `Holes` faces are never walls or chord ends, and a dog-bone or slot end counts at its own diameter; no `MakeOffset`, no shapely | > 4 × | none published | Hubs |
| `cnc-thin-wall` | opposed faces, by BRepExtrema double normals testing edge and vertex supports, tapped holes grown to the thread's major diameter (the router's base: its M5 and M6 taps leave 0.076mm) | < 0.8mm metal, 1.5mm plastic | < 0.5mm, 1.0mm | Hubs |
| `cnc-hole-depth` | a drilled hole's depth over its diameter | > 4 × (info past 10 ×, Hubs' "typical") | > 40 × | Hubs |
| `cnc-small-hole` | its diameter | < 2.5mm | none published | Hubs |
| `cnc-tap-depth` | a blind tapped hole's drill depth against thread + 0.5·D | short | none | Hubs |
| `cnc-thread` | the thread's size | info under M6 | none (Hubs to M1) | Hubs |
| `cnc-undercut` | a face no setup direction reaches; a slot open at both ends reads as reachable along it, so a T-slot cutter must be named | — | error; allow it naming the special cutter | DFMXpress; Hubs |
| `cnc-setups` | the fewest directions that reach every face (an exact set cover of at most 6) | info: more than 2 (a design choice, labelled) | none | Regli et al. |
| `cnc-stock` | the bounding box + 3mm against the cast-plate grid (5, 6, 8, 10, 12, 15, 16, 18, 20, 25, 30, 35, 40, 50, 60, 70, 80mm; fix F: the research lists C250 to 80mm) | info: "faced from 16mm", or "a block" past 80mm, and the part's mass against its stock's | none | Hubs; Gleich C250 |
| `rail-datum` | a face a rail is screwed to | info: skim it flat to 0.05mm per 200mm (MGN Z0/ZF; half for Z1 or two rails on one face) | none | Hiwin (fact-check) |

**Settings and engagement.**
- **Wood and MDF read the plastics column,** labelled assumed: the research gives metal and plastic only.
- **`[cnc] shop`:**
  - `"send-out"` is the default;
  - `"self"` makes the recommended column the error line, because a hobby router is one to two orders less stiff than a VMC (research). A part can say `shop = "self"`: the spoilboard, cut on the machine as its first job.
- **Engagement in tapped aluminium.** `screw_fits` into a tapped hole in an aluminium part warns `short-engagement` below 2×D (Project Materials). A failure line needs a source: IFI's 1.3×D for 8.8 into light alloys is a search summary, so it is fetched before anything fails on it, and until then it only warns.
- **Every finding points at the feature's line** (E1's `source`) and its faces (`flags`), so `allow(..., on=)` scopes it.

- **An acute material edge** under 45° (X's motor plate's two 27.4° knife edges) is an info lint if the plan finds it cheap beside the B-rep readers; otherwise it is a carry-over.
- **As built, R2 fix H2** (final review I2; the after-probe's stuck point 5): a fillet beside a floor reached along its own axis is that floor's edge, as a sharp floor edge is, never a corner along the channel ("round it to r ≥ 20mm" in a 3mm channel); a run through the part excuses a floor only within 4 x its width; a round bottom's lowest line (a full round, or an arc under half a turn) is its floor. `cnc-setups` names, per setup, the features whose faces it alone of the cover reaches.
- **Cost.** The study's B-rep readers took 16.0–16.3s on the router's 14 machined bodies, unoptimised: the B-rep task includes a perf pass, and its share of the router's budget is measured.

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

- **`out={part: direction}`** declares a direction when inference is wrong. With no straight escape the check fails `no-straight-escape`. Its fix names a state that passes, verified (what is in the part's way taken off first, or its declared way dropped), or says none does and which part to change to open a straight way out. (Amended after the Task 9 review, I3: `out=` is a straight direction, swept like any other, so it cannot express a bent path and is never offered as one.) The part a target screw is driven into is never taken off (`bad-check-args`), nor (R2 fix H2, final review m9) a ply it clamps. The record states the limits: straight lines only, rigid parts, no flexing covers, what remains not checked as held; an offered state states them too (m10).
- **`empty=[holes]`** (R2 fix H2, the after-probe's stuck point 7): every clearance hole over a screw-taking hole reads as a screw, so a spoilboard's 36 clamp holes over the table's M6 grid were its own fastening screws, and the gantry had to come off first. Holes no screw is in at that step (a clamp grid, spare holes) are named in `empty=`: never a part's fastening screws, counted in the record ("its 4 M5 reached, 36 holes left empty (empty=)"); a blocked own screw's fix names it. The router's Y stage leaves its clamp grid empty.
- **Proposals.** When `reach` fails in the full assembly it already names the part in the way. It re-checks with `without=` set to those blockers, to a depth of 3, and offers the state only if every check above passes: "reachable with x.z off first (its four M5 reachable, it comes off along +y): reach(..., without=[self.x.z])". This is the research's greedy onion-skin, sound because every proposal passes the full check.
- **Unchanged:** removing the screws' own holder is still refused (E1); `at=`, `any_of` and the desk work as before.
- **Migration:** existing `without=` calls (the plotter's cover) now also check that the part comes off. The plan runs them and fixes any that newly fail.

## 8. Sequencing and size

**One milestone, two independent tracks.** Stiffness (§1–5) and buildability (§6–7) share no code. Task 1 of the draft ("measure first") was done before the plan as the feasibility study, so the plan has 13 tasks, the size of E1, A1 and R1:
1. **The spring element, strain-energy shares and an absolute mechanism test** (solver; closed-form tests; free motions classified with every spring stiff; "driven" against the load; rotations named).
2. **Guides and drives** (§1): the catalogue springs, `holds` through carriages and ball screws, carriage ratings, the grounding fix, `carry`'s moment and `load-not-carried`.
3. **The tool end:** the cutter's band, ER collets' least insertion and `EndMill(insert=)`, `Spindle(stiffness=, bore=)`, `Nema(holding=)`.
4. **Joints that bend** (§2): face-to-face decompression and slip about the compression edge, `screw_fits(torque=)`, the `Joint.held` message, T-slot rows, unclassified groups bounded.
5. **Members** (§3): the plate band, the base's reading, the It band, drawn T-slots held to their open-wall J, `_core`'s loops validated (OCCT-053 to 055).
6. **`tip_ok`'s loop, model and solves:** the loop and its links, bought blocks rigid, poses, the factorisation per pose.
7. **`tip_ok`'s report:** the verdict, the ranked terms, break-evens, deciding terms, play and the first mode.
8. **The router's `tip_ok`,** the weak router and the design-move test.
9. **Verified `without=`, `out=` and proposals;** the router's 48 carriage screws; the plotter's migration.
10. **CNC lints from features:** holes, threads, tap depth, aluminium engagement; the error level and its `allow`.
11. **CNC lints from B-rep:** corners, pockets, walls, undercuts, setups, stock, rail datums (OCCT-056).
12. **Help and skills.**
13. **The after-probe,** the final review, the fuzz run, the suite, the budget and the close.

**The split if it runs long.** If the plan passes about 15 tasks, or tasks 10–11 find B-rep pocket width unreliable, **§6 splits off as R2b**. R2 still proves the router stiff and its screws reachable; R2b proves its parts machinable, against the same router. The feasibility study settled both of its own triggers: the inward offset is unreliable (refused on 229 of the router's 311 hole floors), so pocket width is read by double normals, right on 133 of 133 pockets with facing walls; and the base needs no Ritz superelement. Neither trigger fires, and the plan counts 13 tasks: **R2 stays one milestone.**

**Order.** Stiffness first: it is the router's open question, and R1's data was built for it. States next, because they are small and the router needs them. Lints last, so they can split.

## 9. Showcase and help

**`examples/router`:**
- **`tip_ok`** at its stated 30N against a stated wood tolerance (0.1mm), over the 9 poses. Expected from the hand budget under the banded cutter: X straddles on the cutter and the feet; Y straddles on the cutter (the spindle's break-even 0.59–0.79 N/µm); Z passes. The example takes the move the check names and says why in its docstring, keeping the before and after.
  - The #201 cannot sit deeper on sourced data: it already stands at the full 18mm collet, and past it the shank enters the DC52's bore, whose depth no drawing gives. So the stickout move is a shorter catalogue cutter, the LMT Onsrud 63-620 (1/4in, 3/8in flute, 2in long, single-flute upcut: Penn Tool, labelled typical, its `cutting_force` restated for one flute), standing 32.8mm out (×0.375 the term; as built ×0.35 at the stiff end, ×0.375 at the soft, both under 4 flutes), or `insert=` with a measured bore.
- **A second `tip_ok`** at the research's aluminium point (0.025mm at 15N), after the stickout fix. It shows the feet deciding under every cutter reading, and the example either stiffens them (a gusset, or a face-to-face foot the model reads) or states "test it", saying why. `play-exceeds` fires there (60–70µm of play against 25); the docstring says the firmware takes the nut's play out. As built (R2 fix G1, the controller's decision on T8 I3) the play is 56µm (the nut's 50, the guides' Z0 3 + 3), and the allow's reason says a preloaded (double-nut) SFU1204 takes it out: firmware backlash compensation acts on commanded reversals only, never where the cut reverses its force on the nut.
- **`holds`** no longer vacuous along X.
- **The CNC lints** on every machined part, each fixed or allowed with a reason. The known ones are the BK10's M6 at 1.25×D (deeper taps or longer screws), the blind M3 rail taps drilled to their thread's end, the base's 0.076mm walls beside its M5 and M6 taps, and X's motor plate's two 27.4° knife edges.
- **Every carriage screw** reached in a verified state: the 16 M3 under each moving plate, Y's under the spoilboard, X's under the Z stage (`without=[self.x.z]`), Z's under the caps and spindle.
- **The spindle's `stiffness=`** left unset, so its break-even shows.

**A deliberately weak router** (`examples/router/parts/weak_router.py`, a `Router` subclass):
- the gantry beam is one Misumi `HFS5-4040` on a single `HBLFSN5` a side, its axis at z 328.5 (the lever 199.5mm at Z mid);
- X runs on one MGN12 on 18 HNTT5-3 T-nuts, its BK10 and BF10 on T-nutted blocks;
- Z runs on one MGN12 rail.

It builds with today's aicad (the feasibility study: 155 checks, 76.8s cold, 192 code lines, 90 of them copies of `Stage` and `Router` that a rail-offsets parameter on `lib/stage.py` and a beam-joint method on `Router` bring to about 90). It **fails even at the stiff end**: at 30N along Y, Z mid, the beam's torsion alone is 400–600µm (J 0.10–0.15 of its 8.89cm⁴, G 26GPa); the single brackets in the beam's torsion add 332µm at 1.8 kN·m/rad and 853 at 0.7 (a friction pivot: §2); X's single rail rolls 200µm; Z's rolls 15–17µm. A test then applies the research's design moves one at a time, each moving the verdict: a joining plate or a second bracket at each corner, then twin beams 100mm apart (restoring X's second rail, one on each), then two Z rails. That is the "replace rotations with axial paths" story the research ends on.

As built (R2 fix G1; the figures are fix-G1-report's, at 30N along Y against 0.1mm, the router's wood cut): the weak router is `examples/router/variants/weak_router.py`, its beam on its two single brackets alone (its inherited end screws removed, T8 I1). It fails even at its stiff end, 1.12e3µm, the brackets x.br_r–x.mplate its top term (left–x.br_l, the Bracket–TNut joints, x.bed and the rails after); at its soft end both pivots are pinned and the beam rolls on them, a mechanism. `TwoZRails` reads 1.1e3µm, still the brackets; the router passes, 30.7 to 88.9µm. The test swaps whole designs (the weak router, Z on two rails, the router), not each move in turn (Decision 7's carry-over). The router itself (the Onsrud 63-620 at 0.04mm a tooth, its cutter read at the cut's peak on the DC52's listed 0.05mm runout): wood X straddles 34.7–186µm (the left upright's plate band and the cutter settle it together), Y passes, Z straddles 23.7–101µm (the base's plate band settles it, 1µm over on a band edge); every aluminium axis straddles. The R2 baseline probe's own model read the router as received, the #201 45.5mm out, at a static 30N: X 57, Y 38, Z 26µm (its REPORT's table). Like for like is the #201 with its cutter read at its cut's 27.3N peak, x1.02 (`LowRunout` in tests/test_r2_weak_router.py: every flute cutting, 15µm of runout), which reads X 48.9–282, Y 45.1–185, Z 23.6–101µm (measured at R2 fix H2): X and Z lie inside, while Y's 38 sits under the stiff end, 45.1, because the baseline took every plate but the base as rigid (its stuck point 9, "model limits"), where R2's stiff end still prices them at x0.284; its cutter alone, 21.7µm (57% of 38), is R2's stiff-end cutter, 21.8µm (`test_r2_tool_end.py`). (Final review I5: this line compared the baseline's #201 with the router's Onsrud bands.) The baseline's own "R2 design" (a 32.8mm stub, 20mm uprights, a 16mm base: 28.8, 23.4 and 16.5µm) is a different machine, not compared.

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
- **The Ritz plate superelement,** replacing §3's band (the feasibility study found the base needs none in R2).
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

**The probes' frame-strength findings not in R2** (FINDINGS theme 8, capability gap 1; R2 takes speed on the tip's loop, vacuous passes, rail, carriage and drive stiffness, plates as a labelled band, and slip and decompression for metal face-to-face joints):
- `holds`' speed on a whole frame (the CoreXY's 25 minutes and 7–9GB a case): R2's reductions (bought blocks rigid, rails into their beds, one factorisation) are `tip_ok`'s loop; `holds` keeps E1's slicing and active set for its strength readings;
- summed load cases (both of a CoreXY's belts together) and several slicing axes per part (an L-shaped post's moment);
- bearings as supports and joints (a SCARA's and an orrery's rotary bearings);
- plates as true 2-D members (R3's superelement);
- rated metal joints beyond slip and decompression: T-nut pull-out and screw proof loads into tapped metal, which still pass "capacity unknown".

**Not planned:** FEA, chatter prediction, assembly-sequence planning (partitioning is NP-complete: Kavraki & Latombe), bent removal paths.

## 11. Success criteria

1. **Units** reproduce the research's derived numbers:
   - **Carriages:** one MGN12H's roll 2.66×10³ N·m/rad (63 N/µm × (M0X/C0)², a geometric estimate, labelled), and 188µm at 50N with the tool 100mm off a single rail's axis (185–190); 2 × 2 Z0 blocks 50mm apart pitch 6.7µm with the tip 145mm out on radial springs only (rigid plate), 5.2–5.9µm with §1's per-block moment springs on.
   - **The drive:** an SFU1204 400mm from its BK10 sums to about 17 N/µm (about 12 with a jaw coupler); Misumi's 170 N·m/rad slit reflects to 420 N/µm on a 4mm lead and the router's 380 to 938; Hiwin's ranking holds (double preload +5%, fixed–fixed +45%).
   - **The lever** (Røsjordet & Hovland, MIC 40(1) 2019, Eqs. 4–6): Ks 7e7/7e7/1.2e8 N/m, Kθ 3.3e5/3.3e5/5.2e5 N·m/rad, Lz 241.8mm and Ly 267.8mm give 2.91, 5.39 and 4.32 N/µm.
   - **The cutter:** a 6mm cutter 35mm out deflects 46–78µm at 50N on the whole-stickout rule (labelled so); the #201 45.5mm out deflects 21.8µm at 30N as a stepped rod, the band's stiff end.
   - **Torsion:** item's 40×40 (It 1.88cm⁴, 400mm, tool 150mm below; both ends held against twist, the load at mid-span, G 26GPa, St Venant only) gives about 230µm at 50N; two 100mm apart give 8–31µm under the same end conditions.
   - **Brackets:** a 2020 single bracket under 12.5N·m gives about 18mrad, about 4.5mm at 250mm.
   - **Joints:** four M5 at 5kN across 60mm decompress at about 200N·m; slip at μ·n·F_p.
   - **Plates:** Batista's 0.01309 and 0.00406 within 1% (Batista only: T&W-K's Tables 47 and 48 are 3-digit checks, Table 47 off by up to 1.5%); the corner-supported square's 0.025507 at ν 0.3, labelled as three independent solves, and Li et al.'s point load 0.039142.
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
   - **The router:** `examples/router` builds clean with `tip_ok` along X, Y and Z at 9 poses. Its terms land in the hand budget's ranges, or the Outcome says which differs and why: the cutter first, the feet deciding X with the cutter, Z passing.
   - **`holds` on one `Stage`:** a load normal to the rails is not a mechanism; a load along them reaches the BK10 and is rated; the carriages are rated against C0 and M0.
   - **Lints:** they run on every machined part with no unexplained allow.
   - **Reach:** all 48 carriage screws are reached in verified states, and the plotter's `without=[cover]` still passes or its fix is recorded.
   - **The weak router** fails at the stiff end, and the design-move test passes step by step.
   - **A drawn 40×40,** sliced, is held to its open-wall J, never Bredt's closed reading.
   - **Speed:** R2 adds no more than the plan's measured budget (at most 60s) to the router's cold build against master's, back to back, and `tip_ok` replays from the check cache.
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
- **Plates as a wide labelled band now, the superelement in R3.** Most of the router's plates are a few µm, and the band says "plate" in the ranking. The base was the exception to measure first: the feasibility study found a strip with an in-plane band brackets it, so the superelement stays in R3.
- **Banded It, no warping credit, drawn T-slots held to their open-wall J.** All are conservative. A wrong J is a false pass on the term that governs an extrusion gantry (R1's Decisions), and a J solved from aicad's simplified outlines would look sourced when it isn't.
- **Rayleigh's upper bound only, as a one-sided warning.** One more solve gives a sound "< 30Hz" flag. Dunkerley needs per-subsystem masses, and the research's √(k/m) alone is not a bound, so neither ships.
- **Default poses: ends and middle of each slide, a vertical slide at its lowest.** That is the research's worst case plus the workspace's variation: 9 poses on the router, with `at=` to override.
- **Features for holes, B-rep for shapes, no ML.** aicad knows every hole it drilled. Corners and pockets may come from any union of boxes, so they are read from faces (Regli et al.).
- **Lint thresholds only where a source gives them.** Hubs' two columns are used as written. A rule with one published line has one line, and an unsourced failure (IFI's 1.3×D) only warns until it is fetched.
- **`without=` ordered and verified, plus `out=`, not a new `service()`.** A build step and a service are the same state: some parts absent. Making E1's argument honest (its own screws first, a straight way out) adds one parameter and no concept. The subset rule means only failing screws need a state, and proposals are re-verified, so the greedy search stays sound.
- **A linear tip check, factored once per pose** (2026-10-14, after the feasibility study). Independent solves of the draft's 270 cases cost 32–54 minutes on the router; with guides and drives as springs and screwed patches closed below decompression (checked after), each pose is one factorisation, and its signs, directions and bands are back-substitutions and Choleskys. Contacts that would open under one sign are not links.
- **Bought blocks rigid on the tip's loop.** A carriage, a nut or a support has no published give of its own beyond its catalogue spring, and slicing it adds hundreds of short beams that spread the solver's spectrum. Its spring carries its stiffness; its body is a rigid body.
- **The cutter as a band from a stepped rod to the whole stickout** (2026-10-14). Mitsubishi's 0.7–0.8·D doesn't say over what length, and illustrates a 4-flute end mill; the two readings differ by 2–4×, the largest single term on the router. A band with its test (a dial at the tip) is honest; picking one reading is not.

## Outcome

R2 was built from master `e220b97b`. Master moved once during R2, to `ead51021`, by merging the baseline probe's docs. The branch is 63 commits and one merge (`git log master..r2`), 222 files, +25,203/−452. Plan Tasks 1 to 12 built the milestone, one reviewed commit each. Sixteen fix batches (A to G2) followed, then Batch H (H1, H2 and H3) from the final review and the after-probe. Task 13 is this close.
- **Twelve task reviews** (`.superpowers/sdd/task-N-review.md`): two Critical, both the same flaw in the fast solver (Tasks 1 and 6: `Linear` read "Cholesky didn't throw" as "positive definite", so a free motion a load drives came back as a finite deflection), and a run of Important. The Importants shared causes:
  - the mechanism test: it misread real frames in both directions, and went through four passes (batches A to A4);
  - an unchecked OpenCascade offset in the section cores, which went through three passes (C to C3);
  - the force that loads the loop: the cut's peak was put through the whole frame (B2);
  - the cutter's remedies, which named what the router already had (H1).
- **Sixteen fix batches, A to G2** (the plan in `.superpowers/sdd/r2-fix-batches.md`; each report is `fix-*-report.md`, each re-review `fix-*-rereview.md`). Re-reviews found more in A, A2, A3, B, B2, C, C2, D and F, and approved E. A4, C3, D2, F2, G1 and G2 had no re-review of their own: the final review read them in full.
- **The final whole-branch review** (`e220b97b..e66229a4`, `.superpowers/sdd/final-review.md`): no Critical, six Important, "Ready after fixes". The six: a belt refusal that regressed for a `tip_ok` with no `by=`/`at=` (I1); a deep through channel with filleted floor corners getting an impossible fix (I2); `FIXES["cutter"]` offering the cutter already fitted and two remedies that make a one-flute cutter worse (I3); three Jacobi scalings that disagreed on a zero diagonal (I4); the spec's baseline cross-check comparing different cutters (I5); and an ellipse hole that crashes or hangs OpenCascade's boolean (I6). All six and the 14 must-fix minors went into Batch H (H1 the code, H2 the CNC lints, states, router and docs, in parallel), then H3.
- **The after-probe** (below) added 7 stuck points to fix before merge. All were in H1 or H2.
- **The fuzz profile** found three more after the final review: a shallow arc floor read as a corner (`a153c16e`), two slivers left by an ellipse's erosion (H1), and OCCT-063 (pre-existing, unreached). H3 (`25469d27`) fixed a dumbbell whose neck half-gap equals the wall thickness, which took the round-cornered offset: 7.3% more core than the true one (so about 1% too little effective area, too soft), and up to 25% more past the boundary (t = 2.9 on the small dumbbell). An edge whose offset collapses (`_eaten`) now goes to the erosion, and so does a face whose round corners take more than 1% (`ROUNDED`) over the mitred core.
- **The full suite and the budget** (below).

The ledger is `.superpowers/sdd/`: the briefs, reports, re-reviews and reviewers' probes (`probes/`). The plan's Measured and Decisions record the planning (`docs/superpowers/plans/2026-10-14-aicad-r2-router-stiffness.md`). Bisectability: `41460fa8` alone doesn't build (it takes in D2's `_LOOPS` lines before D2's commit) and `50e4aaf5` alone fails three pins. The branch head builds.

**What shipped** (§1 to 9), with the changes review made:
- **Springs in the frame (§1):**
  - Guides and drives are springs with bands, and `holds` runs through carriages and ball screws. Blocks and drives are rated, a load split between holders keeps its moment, and a spare is never grounded at a load's own entry (`load-not-carried`).
  - The nut is read at its own maker's C: 39.05 to 46.84 N/µm at 30N (Decision 1 restated: the plan's 53.93 became 46.84). Reverse-radial and lateral rows are banded 0.5 to 1.0. `Carriage(preload=)` and `Spindle(stiffness=, bore=)` survive copies and patterns. `preload-exceeded` is read by series and class, each Hiwin range at its top (ZA 0.07·C); an MGN ZF is a clearance class with no preload.
  - **The mechanism test is the root of the milestone's solver work.** Free motions are classified on a reference scaled to the frame, by a spectral gap (a factor of about 1e3, aicad's), the same in `solve` and `Linear`. A load drives a free motion when its work passes `DRIVEN`, judged per load and per unit of the motion. Between that and its own rounding it is refused. An undriven load whose own reach passes `REACH_CAP` (1e-5, aicad's) is refused, never read as finite. With no clear gap the frame is refused as `ill-conditioned` (three cases under one code), naming the motion in the user's terms and the members it bends. Every refusal in the tip's terms says what to hold or square.
- **Joints that bend (§2):**
  - A face-to-face joint pivots about its compression edge, with a decompression moment and a slip limit (`decompresses`, `slips`).
  - A bounded joint gets EN 1993-1-8's nominally pinned limit as its soft end, S·L/(E·I) = 0.5 over the member it joins (typical), rigid at the stiff end and pinned only in the outer bound. Its torsion is labelled aicad's extension.
  - A single bracket in a member's torsion is a friction pivot: a mechanism when pinned, so a straddle. T-slot rows, `screw_fits(torque=)` and spread patterns are in.
- **Members (§3):**
  - A plate band: ×0.284 to ×2 in plane and ×3 out, and a plate read across its short span on the Ritz corner factor. Orientation is a labelled soft end, not a refusal (a departure from §3, below).
  - Drawn T-slots are held to their open wall's J. A typical It band.
  - **Exact section cores.** A round loop is offset exactly (`_disc`). Any other loop is offset only short of its necks, and accepted only as one valid loop at its exact area. A face neither reading takes is eroded by booleans. Every reading passes `_core_ok`, and a face no reading takes is refused with the fix `[fdm] infill = 1`. OpenCascade's offset is never called on a path known to crash.
- **`tip_ok(tip, work, ...)` (§4):**
  - **The report:** the band and its centre against the stated target, every term ranked with a kind and a source, omissions with break-evens (the spindle's nose, motor holding), play apart, outer bounds, the accuracy line and the first mode (`low-first-mode`).
  - **The three-way verdict:** a band that fails even at its stiff end fails; one that passes even at its soft end passes; one that straddles passes with `stiffness-straddles`. The warning names the smallest set of up to three terms whose stiff ends settle the verdict, each with its fix and its test, or says no set does and names the test of the loop itself (a dial at the tip). A pose that is a mechanism at a band end makes that end unsolved, so it can't pass; it is a straddle at best.
  - **Cut force with runout:** `tip_ok(cut=)` takes a `Cut`. The loop is held at the stated force, or at the cut's mean where that is more. Only the cutter follows the cut's peak (with the radial share, ×1.118). One effective tooth when the feed per tooth is under twice the runout, from the `Cut`, else the spindle's listing, else 30µm (assumed). The head and the load line say which force each read.
  - **Per-pose checks and sharing:** 9 poses, factored once each. The wood and aluminium checks of one run share one loop's geometry, keyed on exactly what it reads. Bands bind per check.
  - **Bounded and refused:** a belt-driven slide is refused naming §10, by role and not by name. Every plate-like member is sliced and banded, so the spindle's mount and the foot brackets are no longer taken rigid.
- **`holds` (§5):** no longer 0mm along X. It names what it carried and what the path gives. A load whose drive is off the path is `load-not-carried`. An `ill-conditioned` on a drive path names the drive parts missing from it.
- **CNC lints (§6):** on a part with `process = "cnc"`, from features and from the B-rep:
  - features: `cnc-hole-depth`, `cnc-small-hole`, `cnc-tap-depth`, `cnc-thread`;
  - B-rep: `cnc-inside-corner`, `cnc-pocket-depth` (to the cavity's own rim, by double normals), `cnc-thin-wall`, `cnc-undercut`, `cnc-setups` (names the features that force each setup), `cnc-stock`, `cnc-acute-edge` and `rail-datum`.
  - `[cnc] shop` and `cutter`, and an error level that fails the build until allowed. `short-engagement` for screws into tapped aluminium, scoped by the `into=` holes it flags, and `screw_fits` into a through tap capped at the plate's thickness.
- **Build states for `reach` (§7):** `without=` ordered and verified, `out=`, `no-straight-escape` (its fix is a verified state or says none exists), proposals that pass when pasted, and **`empty=`** (new, below). A verified state never takes off a part a target screw is driven into, or a ply it clamps. An offer says what it does not check.
- **Showcase and help (§9):** `examples/router` and `examples/router/variants/weak_router.py` (below); `aicad help stiffness` (`aicad://reference/stiffness`) quotes a real report, held to the build by a test. `help structure`, `lints`, `addressing`, `cutting` and the skills (`building-mechanisms`, `machining-parts`) follow. `--only` and `--skip` also match a check's function name (`--only tip_ok`).

**The router's tip, as built** (30N along each axis against 0.1mm in wood, 15N against 0.025mm in 6061; the Onsrud 63-620 at 0.04mm a tooth on the DC52's listed 0.05mm runout; every figure is the build's, pinned by `test_the_docstrings_tip_numbers_are_the_builds`):

| | X | Y | Z |
|---|---|---|---|
| Wood, 30N | 34.7 to 186µm, straddles | 30.7 to 88.9µm, passes | 23.7 to 101µm, straddles |
| 6061, 15N | 18 to 97.3µm, straddles | 16 to 48.8µm, straddles | 11.9 to 50.8µm, straddles |
| What settles it | the left upright's plate band and the cutter's, together at their stiff ends (78.7µm; neither alone) | wood: nothing to settle. Aluminium: the cutter | wood: the base at its stiff end (45.1µm). Aluminium: the base |

- **Z's wood straddle is 1µm over, on a band edge.** The foot brackets (50 × 40 × 8mm angles) are read as plates with an assumed in-plane ×3.11, and their joints at EC3's limit (typical). It is a straddle, not a pass, and the docstring says so.
- **Play alone is 56µm along each axis** (the nut's 50, the guides' Z0 3 + 3), over the aluminium point's 25µm. A preloaded double nut takes it out. Firmware backlash compensation acts only on commanded reversals, never where the cut reverses its force on the nut. The straddle allow's reason says this, and not the earlier wrong remedy (T8 I3).
- The spindle's nose is left unstated, so its break-even shows: X's stiff end holds while the nose is over 0.46 N/µm. The first mode's upper bound is 37.7Hz along X, 84.9 along Y and 32.2 along Z.
- **The cutter, chosen from `tip_ok`'s own output:** the Onsrud (32.8mm out, one flute) at 0.04mm a tooth beats the #201 (45.5mm out) on every axis. Its peak is 27.3N there (30.5N with the radial share), and 81.9N at 0.12mm a tooth, where it would be worse than the #201 at 30N: feed is a router setting (`Router.fz`), so the docstring states it. The choice depends on the spindle's runout: below 20µm the #201 ties it.
- **Against the hand budget (§Why):** the cutter is first (29% on X). But X is settled by the left upright's plate band with the cutter, not the feet; Y passes where the budget expected a straddle on the cutter; and Z straddles where the budget expected a pass (the base and the sliced foot brackets).
- **The baseline probe's own model** (X 57, Y 38, Z 26µm at 30N, the #201 as received) restated like for like (final review I5; the spec's first claim compared different cutters). The #201 with its cutter at its cut's 27.3N peak, ×1.02, gives X 48.9 to 282, Y 45.1 to 185, Z 23.6 to 101µm. X and Z lie inside. Y's 38 is under the stiff end, 45.1, because the baseline took every plate but the base as rigid, where R2's stiff end still prices them at ×0.284. Its cutter alone (21.7µm) equals R2's stiff-end cutter (21.8µm).
- **The weak router** (`examples/router/variants/weak_router.py`): its beam on its two single brackets alone (its inherited end screws removed, T8 I1). It fails even at its stiff end, 1.12e3µm, the brackets `x.br_r`–`x.mplate` its top term; at the soft end both pivots are pinned and the beam rolls on them, a mechanism. `TwoZRails` reads 1.1e3µm, still the brackets. The router passes Y. The test swaps whole designs (the weak router, Z on two rails, the router), not each move in turn (Decision 7's carry-over).
- **The rest of the router:** 332 checks (W2's 318), ten warnings allowed in eight rows with their reasons. The 21 `short-engagement` warnings went to 7 on four joints no stock length brings to 2·d, each allowed in the build that drives its screws; the spindle caps took M5x40. Every carriage screw is reached in its build state. Y's table leaves its 36 clamp holes `empty=`. The 0.076mm wall between two tapped holes in the base is resolved (the router's docstring says how). R2's CNC lints found it on the starting project, a real defect.

**The after-probe** (`docs/superpowers/practice/router-stiffness-probe-after/`, its `COMPARISON.md`). Two fresh Sonnet agents, the same brief and the same starting project (`examples/router` at `d5d9dd7f`), each in its own worktree. The baseline ran on master `e220b97b`, before R2 (`router-stiffness-probe-baseline/`, on master). The after-probe ran on `r2` at `e66229a4`: every task and fix batch, before Batch H. From `evals/probe_runs.py`:

| | baseline (master) | after (R2) |
|---|---|---|
| tool calls | 84 | 111 (+32%) |
| wall time | 32m 04s | 39m 56s |
| builds, tests, renders, exports | 7m 08s (22% of wall) | 16m 21s (41%) |
| lookups (missed) | 39 (2) | 35 (1) |
| failed builds | 11 | 7 |
| final checks passing | 318 | 327, with 27 `short-engagement` warnings (the baseline has them too) |
| stuck points | 9 | 12 |
| cold `aicad test` (controller) | 59s | 136s at load about 2 |
| tokens: input, cache writes, cache reads, output | 164; 328,722; 17,608,248; 25,157 | 218; 340,031; 24,916,463; 10,250 |
| cost, API-equivalent (Sonnet-class list prices) | $6.89 | $8.90 |

- **It took more calls and more time, and did more with them.** The baseline wrote its own 400-line beam-and-spring model and judged machinability by eye. The after-probe ran `tip_ok` on four load cases, changed the design five times (each on the term `tip_ok` named: a 2-flute stub cutter 32.8mm out, a 20mm base on six feet, a 25mm left upright, a 17mm right upright, preloaded nuts), cleared every CNC error, and verified its build order with three ordered `reach(..., without=[...])` checks taken from aicad's own suggested orders.
- **Builds are a bigger share of wall time** because `tip_ok` is real work: about 12s a check, and 9 poses at 4 band ends in each.
- **Cost:** both costs are floors (the analyser undercounts output tokens). The after-probe cost 29% more. For scale, R1's after-probes (a different brief) took 57 to 68 calls.
- **The baseline's tip figures fall inside `tip_ok`'s bands** for the same starting machine (X 48 to 280, Y 45 to 183, Z 24 to 101µm). The after-probe's final design reads, wood roughing at 30N: X 27 to 127µm (straddles), Y 27 to 84, Z 20 to 53; wood finishing at 20N: X 18 to 87, Y 18 to 56, Z 13 to 35 (all pass).
- **Contamination:** `aicad help --find` showed snippet lines from `examples/router` (a preloaded double nut, cutter choice). The agent says it opened nothing there. The same condition as W2's probe.

**Plan Task 13's scoring, and §11's success criteria:**
1. **Units and properties:** met, each pinned (`.superpowers/sdd/final-review.md`'s criteria table gives the test per row). The carriage, drive, lever, cutter, torsion, bracket, joint and plate figures reproduce the research. The solver's shares sum, and interior samples lie inside the ends.
2. **Honesty:** met. Every term has a kind and a source. A missing spindle stiffness gives a break-even, never a number. A straddle names its deciding terms with a fix and a test. `holds` is no longer vacuous along X.
3. **Real models:**
   - The router builds clean with `tip_ok` on all three axes at 9 poses, with the differences from the hand budget above.
   - `holds` on one `Stage` is no longer a mechanism in any direction, and runs along the rails through the drive into the BK10, rated.
   - The CNC lints pass on every machined part with no unexplained allow. The allows are scoped to the whole child (a departure, below).
   - 48 carriage screws are reached in their build states, and the plotter's `without=` works.
   - The weak router fails at its stiff end and its design moves lower the band.
   - **Speed:** met on the means, inside the plan's 30s budget; the worst pairing was +32.3s on a loaded machine. See the budget.
4. **Discovery:** met. `help stiffness`, `lints` and `addressing` cover their parts, every refusal names what to add, and the newcomer can act on a straddle from `aicad help stiffness` alone.
5. **The after-probe:** mostly met. Each criterion in plan Task 13's list:
   - `tip_ok` with a stated tolerance and a force from `cutting_force`, no stiffness typed by hand: met (four checks).
   - The tip reported as a band with its top terms and omissions as aicad printed them: met.
   - A design or tolerance change where the verdict straddled, saying which: met (five changes; X still straddles at 30N roughing, so it promises a 0.3mm roughing allowance, and ±0.025mm in aluminium only for skim passes).
   - CNC lints clean or allowed with a reason: met.
   - Every screw reached, the build order stated: met (the five-step order is stated in full).
   - **"No more tool calls than the R1 after-probe, with fewer stuck points": not met.** The after-probe took 111 calls and had 12 stuck points; the baseline took 84 and had 9; R1's after-probes took 57 to 68 on a different brief. The after-probe asked more of aicad (a tip check, CNC lints, ordered states), so more calls went on design, and its extra stuck points were mostly R2's own and were fixed in Batch H.

**Stuck points of the after-probe** (12), and what became of each:

| # | Stuck point | Fate |
|---|---|---|
| 1 | One worst pose per direction, with no per-pose table or corner figures | carry-over: a per-pose table under `--checks` |
| 2 | A light cut's peak (20 to 26× its mean) decides aluminium, but the verdict line hid it | **fixed (H1):** the head names the cutter's peak and the load line leads with it |
| 3 | `cradle_x` ignores `EndMill(insert=)` | **fixed (H2):** the cradle follows the cutter's grip |
| 4 | `play=0*mm` on a replaced `BallScrewSpec` crashed ("'Quantity' object has no attribute 'source'") | **fixed (H1):** a coded `bad-card` naming `sourced(...)` |
| 5 | `cnc-setups` names axes but not the faces that force them | **fixed (H2):** it names the features each setup alone reaches |
| 6 | No bulk way to set tap depths | carry-over |
| 7 | A spoilboard's 36 clamp holes counted as its fastening screws; no written build-order list | clamp holes **fixed (H2):** `reach(empty=)`. The build-order list goes to F1 |
| 8 | `holds` needs a hand-listed path; `ill-conditioned` until the nut, screw and BK10 were added; no numbers on a pass | message **fixed (H1):** it names the drive parts missing from the path. The rest is a carry-over |
| 9 | Feet placed by hand as the mass grew | carry-over |
| 10 | Spindle nose and motor holding unpublished | data gap |
| 11 | Output volume: about 60 `cnc-*` info lines; the agent didn't find `--brief` | carry-over: discoverability (as in W2's probe) |
| 12 | `--only tip_ok` was `unknown-check`, because checks are named by `name=` | **fixed (H1):** `--only` and `--skip` also match the function name |

**OpenCascade:** OCCT-053 to OCCT-063 are catalogued (`docs/superpowers/occt-issues.md`), each with a pure-OCP repro test (`tests/occt/test_occt_0NN.py`) asserting today's bug. OCCT-048's entry is widened to any all-line hole. The next free ID is OCCT-064.
- **053:** `MakeOffset` returns a silently wrong loop (a disc with a small square hole).
- **054:** `MakeOffset` on `face.Reversed()` offsets a hole loop the wrong way.
- **055:** `MakeOffset`'s collapse past the inscribed radius reads "not done" or "done, no wires".
- **056:** `MakeOffset` ignores a reversed single-circle wire in a forward face, and `Perform(+t)` shrinks it.
- **057:** valid wrong loops past a pinch (one loop 4.8% too big; loops crossing each other).
- **058:** done with no wires past a pinch while material remains.
- **059:** a segfault on a valid disc with a slot and a round hole.
- **060:** a segfault on any inward offset of a one-edge circle of r ≤ 1 (a printed bar's Ø2 bore).
- **061:** a self-crossing loop past a dumbbell's neck, on its plane turned over.
- **062:** `BRepAlgoAPI_Cut` segfaults or hangs cutting a small grown one-edge ellipse. Found by the final review.
- **063:** `BRepAlgoAPI_Common` of a solid turned by a rotation with about 1e-215 entries loses the section's hole. Found by the fuzz profile; pre-existing and unreached, status open.

**Departures from the spec**, each with its reason:
1. **`clearance_softened` removed (§1).** The spec's soft end takes the preload's clearance curve. It was never applied. It was removed rather than wired, and the warning says the soft end doesn't carry the curve (THK: 4.5× softer at zero clearance). The router never triggers it: its blocks are MGN12H Z0, exempt.
2. **The hole-depth info tier (§6).** The research's lint sketch warns past 4×. Built: 4 to 10× is an info, past 10× a warning, past 40× an error (Hubs' feasible). The reason: a jobber drill goes 10× D routinely, and 4× is the end mill's figure. The tier is labelled "aicad's choice" in the message, the help and the spec. `[cnc] shop = "self"` errs past 4×.
3. **`short-engagement` allows are scoped to the whole child (§9; F2).** The controller's decision was that an allow sits on the router's own instances or its own build, never on a shared part's taps. Under `allow(on=)` today the narrowest scope is a part, so an allow on the base or a plate covers every screw into it, not only the named taps. A new short screw into the base would be silenced with the base's reason. `test_router`'s 7-row pin is the guard. Feature- or joint-scoped allows are a carry-over.
4. **`reach(empty=[holes])` is new API near the close (§7; H2, the after-probe's stuck point 7).** The geometry gives no signal that separates a clamp grid (a clearance hole over a tap) from a fastening. The declarations that would (a `screw_fits` on the pair) live in sub-assemblies' `checks()`, not readable at the checking node and not keyed by the check cache. So it is a declaration field, cached by value, refused for a non-`Holes` or a target.
5. **The mechanism test classifies on a reference scaled to the frame, not a kinematic one (§1).** The cure for the root cause is a "kinematic" reference, every member at a well-conditioned stiffness of the same null space, which would put each load's reach at rounding. That would empty the grey band between a load's rounding and the drive limit, the reach cap, and the refusal of 1.2mm wires. It changes A2's decision, so A3 left it as a direction fork for the controller. The final review ruled it a carry-over, and the whole-motion guarantee stands (m2, below).
6. **The lift-off rule is in `tip_ok` only, not `holds` (B2 m3).** A pure lift-off of every block in a guide group reads reverse-radial's own 0.5 to 1.0 in `tip_ok`. `holds` keeps the push-pull mean, and the band's words say so. Only the pinned bound would move.
7. **A straddle's allow also covers a later soft-end mechanism on that check (final review m1).** `allow("stiffness-straddles", ...)` written for an honest band covers a pose that is later a mechanism at the soft end, since the check passes both as a straddle. A distinct code is a carry-over. The help says "never passes at its soft end: a straddle at best, warned" (the earlier "never passes" contradicted the code).
8. **A fresh baseline on master, like for like (§11.5; the plan's Task 13).** §11.5 names no baseline. The plan chose a fresh one: no existing probe fits (R1's after-probes designed a router from scratch, before cables, clips, the cache and `--only`; W2's baseline is about cables). A baseline on master with the same brief and the same starting project costs one run and makes every comparison number mean what it says.
9. **The frame takes the mean cut force, only the cutter the peak (B2; amends the T8 I2 decision).** The first decision stated the Onsrud's force as its peak and loaded the loop with it. The B-rereview showed the frame responds to the mean: tooth-passing (about 200Hz for one flute at 12,000rpm) lies above the frame's first modes (about 34 to 48Hz), and only the cutter, whose own mode is far higher, follows the peak. The research (`Router drive parts and tool tip.md:61`) and the batch's own `PEAK` note already said so. The peak put through the loop had made Z's straddle an artifact. The runout rule for effective teeth applies to every cutter alike.
10. **Plate orientation is a labelled Ritz soft end, not a refusal (§3; T5 I2).** A member running the short way is bounded by the Ritz corner factor at its aspect, labelled, where §3 said "bounded or refused".
11. **The `holds` readings that moved.** The ones that moved went toward the exact answer: up to 0.7% on slender spring chains (47 of 1,800 readings, A's re-review). On the 158 spring solves in the test files none moved over 1e-9. The two solvers agree to `SLENDER`, 1e-3 of the largest reading (worst measured 5.2e-4). The router's undriven loads sit 810× under `DRIVEN`, and its driven loads are at least 1.15e4× over their own limit (A4).

**Testing practice:**
- **Fuzz:** 20 `test_fuzz_r2_*` files under `ci` and `fuzz`, one per area. The fuzz profile found bugs before merge: the shallow arc floor (`a153c16e`); the ellipse's erosion slivers (H1); OCCT-063; a residual in `split` at 1.1e-9 against a 1e-9 tolerance; and a zero-diagonal degeneracy (I4: 40 degenerate zero-row PSD matrices read a false mechanism on the old code).
- **Properties that fail on the old code:** the re-reviews each asked for tests that discriminate, and a property that agrees with `solve` on random frames failed on A's first fix. `test_the_docstrings_tip_numbers_are_the_builds` reads the docstring's figures from the build; the help's sample report is held to the router's real one line by line.
- **OCCT:** a repro per entry (053 to 063), 059 and 060 in a subprocess with the `crash` marker, 062 with the hang killed after 15s. No test calls `_core` on a holed face in pytest's own process.
- **The check cache:** `tip_ok` is keyed by value (the `Cut`'s effect is frozen into `loads`, `peak` and the teeth text at declare time, so runout and the spindle's listing are keyed), and a torque or runout change re-runs it. Its siblings and `reach`'s states are keyed or listed with a reason. The cache tests discriminate.
- **Nothing weakened:** every edit to a pre-existing test file was read in the final review. One historical practice project was edited to pass (`docs/superpowers/practice/m2d/rerun/pillow_block/parts/pillow_block.py`, an accurate `cnc-inside-corner` allow).
- **The full suite** on `r2` at the close: 12,913 passed, 6 skipped, 3 failed (1h17m). The three were fixed in fix I with no source change (reach's help signature with `empty=`; the router tool-tip recipe built, `tests/skills/test_r2_recipes.py`; the nested-vs-flat reach property, below), and their files rerun green: 12,916 passing. Every R2 fuzz file under `--hypothesis-profile=fuzz`: 69 passed (39m).

**The budget** (the plan's: at most 30s over master's cold build, measured back to back; the spec's 60s was replaced when the plan's prototype measured).
- **Router cold build, r2 against master at the close** (back to back, twice, load about 3, 2026-10-21): master 57.4s and 57.7s, r2 79.0s and 78.1s: **+21.0s** on the means, within the 30s budget.
- **Along the way:** after Batch D the router's two `tip_ok` checks took 32.3s (from 24.4s), and sharing their loop (D2) set the cold build at 81.9s against master's 59.2s (+22.7s). G1 measured +15.9s. The final review measured, twice each back to back, master 61.7s and 58.5s, r2 90.8s and 78.1s: +24.4s on the means, and +32.3s for the worst pairing on a loaded machine (load 3.4 to 6.3).
- **The cause:** each `tip_ok` solves 9 poses at 4 band ends, about 12s a check. The after-probe's cold `aicad test` took 136s at load about 2, against 59s.
- **The cache:** `tip_ok` replays from the check cache on an unchanged rebuild (`test_r2_tip_cache.py`, `test_r2_tip_shared.py`).

**Carry-overs:**
- **Next:** F1, the fab pack (BOM, STEP and STL, hole tables, cut list, build order), the router's finish line. It reads W2's to-buy block, and now takes the build order's list (stuck point 7), which nothing writes out today.
- **R3** (§10): the Ritz plate superelement, the warping-function section solve, Dunkerley's bound, validation against measured machines, calibration (`measured=`), the bracket coupon.
- **The kinematic reference** (A3 concern 2, final review): the root cure for the mechanism test. It removes the grey band, the cap and the false mechanisms A2 left on 1.8 to 2m × 2 to 2.6mm rods.
- **The solver and `holds`:**
  - **`REACH_CAP` bounds the whole-motion reach, not the per-node reach** (final review m2). Rod–block–rod chains can read finite at 460mm with a true drive per unit, only on frames reading hundreds of mm. The whole-motion guarantee holds; testing bound over size × share is free on the router (1400× under) and leaves the weak router at least 2.3× under.
  - The fallbacks bypass the verdict (m3); reached only when a band end's Kr isn't positive definite off the reference's free motions, which no finite table reaches today.
  - One `Undecided` load refuses the whole `Linear` batch, so the whole `tip_ok` (one help line to add).
  - The largest σ dilutes a second free motion (A4); `_reference_scales` and `_node_stiffness` have no unit tests (A2).
  - `-o` can't set `Carriage(preload=)` or `Spindle(stiffness=, bore=)` (B).
  - T2: the pitch/yaw centre rule; `holds` reads the nut at the case's load (twin screws 1.26× stiff); the spare-grounding post-check is partial; no property for `guide_of`/`drives_on`.
- **Joints, members and sections:**
  - T4's minors (two brackets' kind; `series_of` silent on the nearest row; band words "10 to 25"; `cite()` drops "unverified"/"placeholder" — **first in line**, a source-honesty edge).
  - `_slotted` has no wall test (a bored gear's J reads 35% low, the soft side); `_bounded`'s torsion words lack "aicad's extension" (C2).
  - `_bored` fills the whole pie sector of a concave cylinder, so a thin curved shell reads rigid, the unconservative way (m14); `_rider` ranks "not a Rod" above "shorter" (m15).
  - `_bracket_corner` counts a bracket to two beams as two (T8 m6); a pinned term's share at a solved soft end reads about 0.
  - **Perf:** erosion p95 296ms, max 959ms (m27, C3), 2.5× the loop path; `_cutters` makes `MakeEdge` raise on a sliver arc or a curve under about 6e-6mm (an `_eroded` refusal); `cnc_brep._pieces` runs a `BRepExtrema` per pair with no box prefilter (m21).
- **`tip_ok` and the report:**
  - A per-pose table under `--checks` (stuck point 1).
  - The nut is read at the largest load, not the axial force along a Z screw (m18, predates D2).
  - `_teeth` mislabels provenance (the default runout reads "datasheet") and parses `cut.text` (m16): put the words and provenance on `Cut` as fields. The head says "stated" on a load raised to the mean (B2rr m5).
  - A shared loop can carry user code past the check cache's watch: a body-only user edit can replay stale, as `_GRAPHS` does (m17).
  - `help structure`'s literals (2.8×, 4.5×, the P0 classes, 1e-13, 1000×, 1e-6, 10×, 1e-5) are typed by hand, not tied to the constants (m20).
  - T6 m3 and m4 are user-visible and first in line: an ambiguous drive dropped and then "declare its drive", and a head whose stiff value is from another pose than its label.
  - Break-evens ignore projection, and `GUIDE_PLAY` reads an unknown class as 0 silently (T7 m2, m4).
  - **Data and sources:** `C3D_ER11_8` has no `insert_min`, so `EndMill(insert=5*mm)` in it is accepted (m8); a stickout ≤ 0 guard, E/ν "assumed:" in the band words, `REGO-FIX`'s url and kind (T3).
- **Machine data:** the spindle's nose stiffness and motor holding (published nowhere; the break-even shows instead); a sourced friction for 6061 faying faces (`slips` is a warning until one is fetched).
- **Build states:**
  - The support of what remains is unchecked, including a host standing on or jointed to a removed part. `LIMITS` and the offer text say so; the support model is a carry-over.
  - The `Off.unplaced` and "unmeasured in every position" paths have no test; when only the desk blocks, the plain message doesn't mention `desk=False`; 12 verifications for 3 states.
  - Nothing writes a build-order list out (F1).
- **CNC lints:**
  - **Allow scope:** feature- or joint-scoped allows (departure 3).
  - Documented limits: through cuts (from both faces its reach halves, which can still be past 4×), drafted walls, and a tapped wall over its relief. Through pilots in plastic are uncapped (G1 concern 5). `screw_fits` into a tap with a depth past its plate and no `thread_length` can read up to 0.5mm more engagement than the plate holds (m22).
  - A bulk way to set tap depths (stuck point 6). About 60 `cnc-*` info lines of output: `--brief` exists and the agent didn't find it (stuck point 11; name `--brief` in the probe brief and in a failure's first line).
- **The router and the machine:** the feet were placed by hand as the mass grew (stuck point 9; a placement suggestion). The catalogue has no preloaded or double nut (the baseline's stuck point 4: no DFU1204), which the aluminium point's play needs.
- **Docs:** the `when-to-build` timings (`src/aicad/skills/designing-an-object/resources/when-to-build.md`) need a fresh row at the router's 332 checks (H2's cold build: 77.2s). `aicad help --find` shows `examples/router` snippets to a probe agent.
- **Reach in a nested machine:** a verified `without=` offer names only what the checking node can name (`states._removable`), so past an unexported rail the nested rig offers nothing, and elsewhere it names the whole sub-assembly (`self.y`) where the flat twin names its rail. `test_fuzz_a1`'s nested-vs-flat property allows that (fix I). Carry-over: offer "export it with `self.port(...)`, then `without=[...]`".
- **Section cores (H3's re-review minors):** `_loop_offset` is now test-only while docstrings and the OCCT-060/062 guard strings still name it; `_eaten` also flags edges already shorter than `NEAR`·t (conservative: the face is eroded, still a true core).
- **Every remaining minor** is in the final review's triage tables (`.superpowers/sdd/final-review.md`) and the batch reports' Concerns (`.superpowers/sdd/fix-*-report.md`).
