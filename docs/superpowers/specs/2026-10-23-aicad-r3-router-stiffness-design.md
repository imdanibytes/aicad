# R3: The router's second stiffness pass

**Status:** approved for the build 2026-10-23. Daniel approved running R3 in parallel with F1 (the project's "Parallel roadmap plan" decision); technical decisions are delegated to the controller (CLAUDE.md). Drafted 2026-10-23 and amended the same day after the research and two feasibility studies (the section after this list). It rests on:
- **R2's §10 and Outcome** (`docs/superpowers/specs/2026-10-13-aicad-r2-router-stiffness-design.md`): R3 is the Ritz plate superelement, the warping-function section solve, Dunkerley's bound, validation against measured machines, `measured=` calibration and the bracket coupon. It also takes R2's carry-over "the kinematic reference" (departure 5), the root cure for the mechanism test.
- **The research:** `docs/superpowers/research/reports/Router stiffness and machining rules.md` (its plate, torsion, first-mode and validation sections) and its notes, above all `router_validation_cases.md`.
- **R3's research** (`docs/superpowers/research/research_notes/Router stiffness R3/`), from plain HTTP fetches:
  - `htmcnc_geometry.md`: HTMCNC's full extrusion, rail and screw list with lengths, its plate stock, the exact load-point series, and the X plate at 15mm (not the Z plate, as the earlier note said). Its frame geometry is not published anywhere reachable: no plate outlines, beam spacings, block counts or stickout, and the router mount, which its author calls the biggest difference, is undescribed. The Onshape model blocks robots.
  - `longmill_and_vwheels.md`: a Delrin V-wheel's stiffness and a Delrin anti-backlash nut's are published nowhere. The ACME screw (derived, 4.0 to 5.5 N/µm) and a stepper's holding (an upper value only) can be banded. The geometry beyond the BOM is behind Onshape. Sienci now reads its "25N" runs as probably 50N.
  - `extrusion_outlines.md` and `.json`: traced outlines of the six Misumi profiles (areas within 1.5% except HFS5-4040, +5.8%) and two item fixture profiles, solved with `sectionproperties`: item's 20×20 J 5.3% under its published It, its 40×40 6.9% under. No fixture has a closed joint cell, so the multi-module profiles' J (0.43 to 0.88·I, not 0.1) is untested.
- **Two feasibility studies** ("measure first", master `07c99c7`, nothing in `src/` changed): `r3_feasibility_plates.md` and `r3_feasibility_solver.md`, their probes in `r3_feasibility/`.
- **The parallel rules** (the coordinator's, 2026-10-23): F1 runs at the same time. R3 owns OCCT IDs 070 to 079. R3 doesn't edit main spec §10, the roadmap, CLAUDE.md's Next line or project memory except in its merge commit after rebasing on master. F1 owns `examples/router`, so R3's router edits are additive (its docstring figures and allow rows) and the validation machine is its own example. Parts catalogue changes are additive. Whichever branch merges second rebases, reruns the full suite and re-measures the router's cold build against the combined budget.

## Changes after the research and the feasibility studies

Adopted (each section below carries the change):
- **The plate superelement's design is the study's** (plates, Takeaway and Decisions 1 to 9). N 16, an orthonormalised basis, condensation through the SVD null space of the coupling rows, rigid motions projected out, and exactly six asserted. The band is the coupling: rigid at the screw centres (three or more non-collinear screws) at the stiff end, the RBE3 mean at the soft end. A patch's rotation is never held, and a rigid ring or disc is never used, because both lock (by 5 to 84% in the fixtures). A plate gate (volume over area × thickness ≤ 1.2) and a boss cap (2·t). Plates are no longer sliced. Why: the fixtures came within 0.1% under the mean coupling, N 16 and N 28 agree within 1.3% at the tip, and on the router Z stops straddling.
- **R2's plate stiff end was too stiff.** The superelement's rigid coupling, a stiff-side bound, reads X 48.4 and Z 38.3µm where R2's stiff end read 34.7 and 23.7. The Outcome restates the router's bands.
- **The foot brackets stay banded.** They are angles: they break the mid-plane assumption. A folded-plate superelement is a carry-over.
- **Single-threaded BLAS inside the dense element work** (threadpoolctl). Threaded OpenBLAS ran a 975-square Cholesky 60× slower on a shared 4-core box.
- **The section solve runs on every slice but a plain rectangle, a circle or an annulus** (solver A1 to A3). The class rules are within −6 to +2% on textbook shapes, but on the router's real slices they read 0.71 to 1.73× the solve. The unsafe misses are non-rectangular regions read "solid" through Roark's equivalent rectangle (+73% on y.bed and x.z.bed) and the drawn T-slot's open wall (+10 to 11.5%).
- **The section solve needs a persistent cache.** The router's loops slice 689 regions: 241 distinct, 110 needing a solve, 30 to 45s cold at load 2 to 10. That is over any budget, so solves are cached on disk by the normalised polygon, beside the user's cache, not the project's `.aicad`. The superelement removes the plates' slices from the count; the plan re-counts.
- **Warping is a band on open thin-walled members, not a credit** (solver A4, A decision 5). On the X bed's open U the restrained twist is ×0.37 of St Venant's at its length, but its ends are four M5 into the uprights. So the stiff end takes Vlasov's factor where both ends are joined by a spread pattern, the soft end takes St Venant alone, and the load form (mid-span or end torque) comes from where the loop's torque enters.
- **The shear centre is named, not modelled.** The X bed U's sits 30mm off its centroid, and the frame's beams lie on their centroid lines. An open section whose shear centre is off its centroid by more than 10% of its depth says so in its term. An eccentric beam is a carry-over.
- **The first mode is the lumped model's own, bracketed** (solver B). The unit-load columns that give Dunkerley give the full mass-point compliance, and the exact first mode of the lumped model is one small eigenproblem. On the router: Dunkerley 16.4 to 17.9Hz, the exact lumped mode 23.3 to 25.7Hz, Rayleigh 32.2 to 91.6Hz. Rayleigh alone cleared the 30Hz flag where the model's own mode does not.
- **`low-first-mode` warns on the lumped model's mode** (decided here, solver B decision 2). The flag is the research's (under 30Hz). The router, at 23 to 26Hz, now warns, and its allow states why: static stiffness governs wall position, and the research's measured industrial gantries sit at 22 to 47Hz. The mass model gains every loop part's mass (not only the moving parts') and each part's rotary inertia (solver B decision 4: both are cheap with the compliance in hand, and both lower the figure).
- **The kinematic reference uses one global length scale** (solver C). Per-beam scaling made a real frame's reference itself ill-conditioned. Each load's reach of rounding falls from up to 1.25e-3 to at most 1.4e-9, every `Undecided` case gets a verdict matching a 50-digit check, and no router verdict changes. `REACH_CAP`, `FREE_LEAK` and the `Undecided` path retire. A new refusal takes their place, because the finite solve's own conditioning becomes the limit: 0.5mm wires would otherwise fall to a false mechanism. "What it bends" is read from the true stiffness, not the reference. Six existing tests change outcome, each listed in the plan with its new reading.
- **`sectionproperties` is a required dependency.** It has wheels for Python 3.13 and 3.14 on Linux and on macOS arm64 and x86-64 (cytriangle 3.0.2's `macosx_15_0` wheels), and pulls in about 40 packages (scipy, matplotlib, shapely, cytriangle). The kernel imports it lazily, so a build that solves no section pays nothing.
- **The LongMill is not modelled.** Its V-wheels and Delrin nut have no sourced stiffness, and they are where most of its measured compliance must sit. Its geometry beyond the BOM is behind Onshape. The Outcome records it.
- **HTMCNC is a reconstruction, and its assumptions are fixed before its model is built.** Its downstream geometry is unpublished, so the example is built from the parts list and plate stock with every unknown assumed by a rule stated in the plan (the research's ranked assumptions) before the first `tip_ok` runs. No assumption moves after a result is seen. The test then reads the band against the measurement and the sensitivity to the top three assumptions.
- **Misumi's multi-module profiles keep the typical band at the soft end.** Their solved J (0.43 to 0.88·I) is untested by any fixture with a closed cell, and item's look-alike 40×20 publishes an It 27% under the traced 2040's solve. So a multi-module profile's band runs from the solve at its stiff end to R2's typical 0.10·I at its soft end. A single-module profile (2020, 3030) takes the solve banded by the fixture's error.

Not adopted:
- **The solver study's "or an optional extra"** (A decision 7): a fallback to the class rules would leave two behaviours and two sets of numbers; the wheels exist for every platform the project runs on.
- **Reporting the first mode at every pose:** the worst pose per direction (at most three per check), as R2's Rayleigh line, unless the plan measures all nine as cheap.

## Why

**The router's verdict turns on terms R2 could only bracket.** R2's tip along X (wood, 30N) is 34.7 to 186µm, a straddle settled by "the left upright's plate band and the cutter's, together". Three of X's top five terms are plates banded ×0.284 to ×3: the left upright 18%, the X motor plate 16% and the base 7%. That is a factor of ten between a plate's stiff and soft ends, from a table of plate coefficients rather than from the plate itself. Z's straddle is the base's band again. The band was honest, and after the cutter's it was the widest thing in the report.

**What R2 left labelled, R3 can compute.**
- **Plates.** A plate's stiffness between the places it is screwed is a two-dimensional problem with a cheap answer that is exact enough: a Ritz solve over its real outline, condensed to its attach points. What stays uncertain is how its patches grip, which is a far narrower band than "four edges to four corners". The feasibility study measured it: on the router, the rigid-to-mean spread is about 3% at the tip.
- **Torsion.** A slice's J is chosen by its class (Roark, Σbt³/3, Bredt, πd⁴/32). On the router's real slices those rules read 0.71 to 1.73× the section's own solve. The warping-function solve is the research's named method (`sectionproperties`, JOSS), with the published It values as its fixture. Misumi publishes no It, so its profiles carry a typical 0.10 to 0.15·I band; a solve on their traced outlines replaces it where a fixture backs it.
- **The first mode.** R2 prints Rayleigh's upper bound only. The lumped model's own first mode and Dunkerley's lower bound come from the same unit loads, and on the router the model's mode sits under the flag Rayleigh cleared.

**A model never checked against a machine is a hypothesis.** The research's accuracy line (11% to 2×, joints 60 to 70%, one hobby check 1.9× too stiff) is printed beside every band, but nothing in aicad has been held to a measured machine. HTMCNC's aluminium build measured 0.50 N/µm along X and Y and 0.41 along Z, on parts aicad's catalogue already has (HGR15, SFU1605, 2040 and 2080, brackets).

**A user with a dial indicator has no way to tell aicad what they measured.** The joints carry most of the band. One dial test of the built machine fixes their scale. `measured=` is how the check takes it, and it refuses a factor so large that the model must be missing a term.

**The mechanism test still has a grey band.** R2 classifies free motions on a reference scaled to the frame. A load whose reach sits between its rounding and the drive limit is `Undecided`, and long thin rods (1.8 to 2m by 2 to 2.6mm) read as false mechanisms. A kinematic reference puts each load's reach on the true free motions at rounding.

## Principles

R2's stand unchanged: a budget, not a number; a fail is sound and a pass conditional; the unknown is said with its break-even; one loop, derived; one solver; joints are springs with bands; every number says what it is. R3 adds three:
- **Compute before you label.** Where aicad can solve a term from the geometry it holds (a plate, a section), it solves it. The band is then what the solve can't know (how a patch grips, a traced outline's error). A typical ratio stays only where nothing can be solved or no fixture backs the solve.
- **A model is validated against a machine, or it says it isn't.** A validation is a test: the band brackets the measurement, or its centre lies within 2× of it (the research's criterion). A reconstruction fixes its assumptions before it sees a result. A machine aicad can't model honestly is said so, with what is missing.
- **A measurement scales what the model is least sure of, and only that.** Calibration scales the joint terms, the 60 to 70% of a machine's compliance the research puts there. It refuses a factor outside 0.3 to 3×, as "the model misses a term".

## 1. Plates as superelements

A plate-like member becomes one **plate superelement** in the frame instead of a chain of banded beams. That is any member `member_bands.plate` bands today, the short-span "bounded" ones included, that passes the gate.
- **The gate:** two antiparallel planar faces whose two largest cover at least 80% of the part's planar area, and volume over (area × nominal thickness) at most 1.2. A part that fails the gate (the foot brackets, an angle at 1.72) keeps R2's band, and its term says why.
- **Its domain:** the mid-plane between the two largest antiparallel faces, from the B-rep's triangulation projected onto it, through-holes as holes. Its thickness at each integration point is the solid's chord along the normal (pockets and bosses), capped at 2·t (a boss is a modelling choice, said in the term). It bends about its own mid-plane: a one-sided pocket's eccentricity is not modelled, and the term is labelled so.
- **Its fields:** Kirchhoff bending and plane-stress membrane. Each is a total-degree-16 Legendre basis on the outline's minimum-area bounding rectangle, orthonormalised over the real domain (the research's Ritz, `joints_plates_torsion_plate_ritz.py`, and the study's `plate_se.py`), and integrated by collapsed Gauss per triangle.
- **Its attachments:** each place the loop attaches to the plate (a screw group, a carriage, a drive's support, the tip's point) couples to the plate's field.
  - **The stiff end:** a group of three or more non-collinear screws couples rigidly at its screw centres.
  - **The soft end:** the RBE3 mean over the same screw centres, so the stiff end is never softer than the soft one, exactly (Task 3's review: adding washer rings to a group of three or more made the soft end 3% stiffer than the stiff end about the normal; the study's router figures used the centres alone). A group of one or two screws, a carriage and a drive support are mean at both ends, over a 12-point washer ring and their centres.
  - **What is never used:** a held rotation, a rigid ring or a rigid disc. All three lock. The code enforces this; the user can't choose it.
  - **The details:** a screw lying in the plate's plane gets points ±1.5·d along its axis. Nodes that share one patch (a drive nut at three poses) ride on one node through rigid arms. A node off the plate is carried by an exact rigid offset.
- **Condensation:** exact, through the SVD null space of the coupling rows (no penalty, no augmented Lagrangian). It is condensed to its attach nodes' six dofs each, with the six rigid motions projected out. Two things are asserted: the null space is exactly six, and |K·rigid|/|K| < 1e-12. The dense work runs single-threaded. The condensed stiffness is cached by the plate's geometry and its attach points, in the same store as the section cache.
- **In the frame:** `Frame` gains a multi-node element (`Super(nodes, K, tag)`). It takes part in assembly, the kinematic reference, the per-pose factorisation, strain-energy shares and "what it bends" exactly as a beam does. A plate superelement's part is not sliced.
- **Its term:** "derived (Ritz, degree 16)". Its band is the two couplings; its model names the outline, the patches and any cap. A part that fails the gate falls back to R2's plate band, which stays only for that use and says why.
- **Concentrated moments** at a one- or two-screw group don't converge in degree (a log singularity). The term says so where such a group carries a moment on the loop.
- **Scope:** `tip_ok`'s loop only. `holds` keeps E1's slicing for its strength readings; a plate's stresses are a carry-over.

## 2. Sections solved

- **The warping-function solve** (`sectionproperties`, called from the kernel only): a slice's face becomes a polygon, its arcs discretised to a stated chord error. It is meshed at a maximum triangle area of A/400 (A/200 agrees to 0.32% over the router's 241 sections) and solved for J, the warping constant C_w and the shear centre.
- **Where it replaces the class rule:** every slice except a plain rectangle (four vertices: Roark is exact enough), a circle or an annulus (exact). The class rule stays as the fallback where the conversion or the solve fails, labelled as such.
- **The cache:** keyed by the normalised polygon (centroid at the origin, 1µm, mirror-folded). It is persistent, on disk in the user's cache directory, so a cold build of an unchanged design pays nothing and the router's sections are solved once per machine. In-process, identical stations share one lookup.
- **Drawn sections** read their own solve, the drawn T-slot included: the solve is of the section drawn, so it is that part's J. A drawn profile's term says its outline is the user's, not a maker's, and `Extrusion` with the maker's It stays the recommended path.
- **Catalogue extrusions:** the six Misumi profiles carry their traced outlines (`extrusion_outlines.json`, each dimension stated or inferred, copied into the catalogue as data).
  - **A single-module profile** (HFS5-2020, HFS6-3030) has an It from the solve on its traced outline, "derived (warping solve on a traced outline)". It is banded by the fixture's error, the item profiles' solved J against their published It: −5.3% and −6.9%, so ±7%.
  - **A multi-module profile** (2040, 2080, 4040, 3060) runs from its solve at the stiff end to R2's typical 0.10·I at the soft end, because no fixture has a closed joint cell.
  - **A profile with a published It** keeps it.
- **Warping, a band on open thin-walled members:** with C_w known, a member whose section is open and thin-walled has Vlasov's factor at its stiff end where both its ends are joined to the loop by spread patterns. That factor is 1 − tanh(kL/4)/(kL/4) for a torque entering at mid-span, or kL/2 for one entering at an end, with k = √(GJ/(E·C_w)). Its soft end takes St Venant alone. Closed, solid and round sections take no warping term (C_w ≈ 0, or 1-D theory isn't their model).
- **The shear centre:** an open section whose shear centre lies off its centroid by more than 10% of its depth says so in its term ("its shear centre … off its centroid: a transverse load's twist is not modelled").

## 3. The first mode as a band

`tip_ok`'s first mode is the lumped model's own, bracketed by its bounds, at each direction's worst pose: "first mode 23.3Hz (lumped; Dunkerley 16.4 ≤ f ≤ Rayleigh 32.2)".
- **The mass model:** every part on the loop except the work (R2 lumped only the moving parts), each at its centre with its own rotary inertia, a 6×6 lumped mass carried rigidly from its nearest node of its own, as R2's `_first_mode` carries it.
- **The solve:** unit loads at each mass point on the pose's factorisation give the mass-point compliance F. Dunkerley is 1/√trace(F·M); the lumped mode is the largest eigenvalue of M½·F·M½; Rayleigh stays as R2's. The ordering Dunkerley ≤ lumped ≤ Rayleigh is asserted, and a property holds it.
- **`low-first-mode`** warns when the lumped mode is under the research's 30Hz. The words say what the model leaves out (the omitted compliances and the work's ground), each of which lowers it.
- **Chatter** is still refused (no damping data).

## 4. Validation against a measured machine

**HTMCNC, the aluminium build** (`examples/htmcnc`), a reconstruction:
- **Its parts:** 2× 2080 600mm Y beams, 3× 2040 600mm base members, 2× 2040 700mm gantry beams stacked (one X rail each), HGR15 rails (600mm ×4, 300mm ×2 for Z) on HGH15CA blocks, SFU1605 screws (500, 600 and 300mm), corner brackets, a 15mm X plate within its 300×130 stock, and the Makita RT0701 in a machined mount.
- **Its assumptions:** fixed in the plan from the research's ranked list before the model is built, and stated in the docstring. They cover the beam and rail spacings, block counts and spacing, the gantry sides, the Z plate, the router mount, the parked axes (centred, Z mid-travel), and the 6mm pin 25mm out (the research's 20 to 30). No assumption moves after a result is seen.
- **Missing parts:** the catalogue gains what the machine needs, additively and sourced. That includes the 7001 angular-contact pair and its housing, or BK12/BF12, whichever the plan reads the kit as.
- **The test:** each axis's band (X and Y against 0.50 N/µm, Z against 0.41) brackets the measurement, or its centre lies within 2× of it. The load-point series (X: 0.06mm of 0.14 at the gantry top and at the X plate) is a second test where the model can place its pushes. The sensitivity to the top three assumptions is printed in the test's report, not asserted.
- **A miss is a result, not a test to loosen.** If the band misses by more than 2×, a fix batch looks for the term that misses. If none is found, the miss and its likely cause go in the Outcome, and the test pins what was found.

**The LongMill MK2** is not modelled (above), and the Outcome says why: no sourced stiffness for its V-wheels or Delrin nut, and no reachable geometry.

## 5. Calibration: `measured=`

`tip_ok(..., measured=[Dial(along="x", moved=0.06*mm, force=50*N, resolution=0.01*mm, at=<pose label>)])` takes one dial reading per direction measured.
- **What it scales:** the joint terms only (face-to-face, bracket and bounded joints), by one factor s. With every other term at its centre, s is fitted so the band's centre matches the dial at that pose, then refined by re-solving. Its interval comes from the dial's resolution. The calibrated check reads the joints at s's interval and every other term on its own band.
- **What it refuses:**
  - an s outside 0.3 to 3× is `calibration-out-of-range`, an error. It names the factor and says "the model misses a term", listing the omitted terms with their break-evens and what a dial includes that the model doesn't (play, the bench);
  - a dial whose resolution is over half its reading is `bad-check-args`;
  - so is a direction with no joint term on its loop.
- **The report:** a line "calibrated: joints ×s (s₀ to s₁), from a dial of …", the joint terms' kind `calibrated`, and the accuracy line replaced by the calibration's for that direction.
- **The bracket coupon's result has a home.** `aicad help stiffness` already describes the coupon (R2). R3 adds the way to state its result: `Bracket(..., stiffness=)` (N·m/rad, kind `given`) replaces the table's placeholder row for that bracket. The help says how to turn the dial's reading into it.

## 6. The kinematic reference

The mechanism test classifies free motions on a **kinematic reference**:
- **Its elements:** every beam, spring and superelement is s·D·P·D, where P projects off the element's own rigid motions in coordinates with rotations times one global length ℓ (the median beam length). Ties stay exact. Per-element scaling is ruled out.
- **Its free motions:** they are the reference's null space at rounding. A load is driven when its work on them is over `DRIVEN` of itself, and undriven otherwise. No grey band remains.
- **What retires:** `REACH_CAP`, `FREE_LEAK` and the `Undecided` path. `ill-conditioned` stays in two forms:
  - **no clear gap on the kinematic reference**, which only geometry can make. It is a guard that says a modelling error, with a property that the reference's softest real mode stays over 1e3·`FREE_CUT` on random frames;
  - **"too soft to read"** (new): the true stiffness's held Cholesky fails its pivot test, or its condition passes about 1e13. It names the softest members from the true stiffness's response under the load, where today a relative-cut fallback would call such a frame a mechanism.
- **"What it bends"** names members from the true stiffness's response, never from the reference's soft modes.
- **One rule in both solvers:** `solve` and `Linear` stay on it, R2's invariant.
- **The tests:** six existing tests change outcome. Two become mechanisms, one reads finite at a stated accuracy, one is the new refusal, one has a reworded member list, and one is a pass. The plan restates each with its reason; R2's drive-missing hint is kept for the case still refused.

## 7. Help and discovery

- `aicad help stiffness`: the plate superelement and its coupling band; the section solve and the warping band; the first mode as a band; validation (the machine, its measurement, its assumptions and what aicad read); `measured=` and the coupon's `Bracket(stiffness=)`.
- `help structure`: the superelement and the section solve beside the slicer's classes, and "too soft to read".
- The router's docstring figures (pinned by `test_the_docstrings_tip_numbers_are_the_builds`) and its allows are restated from the build. Both are additive edits F1 merges.

## 8. Sequencing and size

There are three tracks: the solver (§6, then the frame's multi-node element), the members (§1, §2) and the machine-level work (§3, §4, §5).
1. **The kinematic reference** (§6): it comes first, because the superelement enters the same classification.
2. **The frame's multi-node element:** assembly, reference, shares, `Linear`, "what it bends", the single-threaded guard.
3. **The Ritz plate** (pure): basis, domain integration, couplings, condensation, the asserts; the plate fixtures.
4. **Plates on the loop:** the kernel's domain, thickness and gate; couplings from the connection graph; the cache; the term and its words; the router's numbers.
5. **The section solve:** the kernel's polygon and mesh, the solve, the persistent cache, where it replaces the class rule; the closed-form fixtures.
6. **Catalogue sections and warping:** the traced outlines, the It fixture, Misumi's It bands, the warping band, the shear-centre words.
7. **The first mode** (§3).
8. **`measured=`** and `Bracket(stiffness=)` (§5).
9. **HTMCNC** (§4): its assumptions, its parts, its example, its test.
10. **Help and skills** (§7).
11. **The close:** the final review, the after-probe against a fresh baseline, the fuzz run, the suite, the budget, the Outcome.

**The split if it runs long.** If the plan passes about 14 tasks, the validation track (§4, §5) splits off as R3b. R3 still narrows the router's plates and sections; R3b holds the model to a machine.

**The budget.** The router's cold build gains at most what the plan measures and budgets, and no more than **+10s** against master, back to back, with the section cache warm. The cold-cache figure is measured and reported too. R2's 30s budget is spent (+21s). The superelement removes the plates' slices, and the study measured it at about +2 to +6s net.

## 9. Out of scope

- `holds` on superelements (plates' stresses), a folded-plate superelement (the angles), an eccentric beam for an open section's shear centre, chatter, FEA, servo stiffness, a belt-driven slide's spring, and R2's "later, by judgement" list, unchanged.
- The LongMill (above), the CNC MK3 (its geometry is offline), and any machine at loads where its own data show it nonlinear.
- Hysteresis, and play as anything but apart (R2).

## 10. Success criteria

1. **Units:**
   - **Plates:** the superelement reproduces the corner-supported square's 0.025507·q·a⁴/D (uniform), Li et al.'s 0.039142·P·a²/D (a central point) and Batista's 0.00406235 (four supported edges), each within 1% under the mean coupling. Its null space is exactly six on every gated plate (a property). Degrees 16 and 24 agree within 2% at the loaded node on the fixtures.
   - **Sections:** the solve reproduces Roark's rectangle and πd⁴/32 within 1%, and a thin strip's bt³/3 within 2%. The traced item fixture lands within its stated ±7%. The cache returns identical values for a mirrored or moved polygon.
   - **The first mode:** a two-mass chain's closed form; Dunkerley ≤ lumped ≤ Rayleigh on every frame (a property).
   - **Calibration:** a frame whose joints are scaled by a known s recovers s from its own dial; an s outside 0.3 to 3× refuses.
   - **The kinematic reference:** every R2 mechanism and non-mechanism fixture is classified as before or, where it changes, as the plan's list says. The long-rod false mechanisms pass, no `Undecided` remains, and the reference's softest real mode stays over 1e3·`FREE_CUT` on random frames (a property).
2. **Honesty, tested:**
   - every superelement and solved section names its kind, its degree or mesh, and its band;
   - a gated-out plate falls back to R2's band and says why;
   - the validation machine's docstring states every assumption, fixed before its first result (the plan's commit order shows it);
   - a calibration names what it scaled.
3. **Real models:**
   - **The router:** its X, Y and Z bands narrow where the plates and sections decided them. The Outcome gives before and after, the verdicts and what now decides them, and `low-first-mode` is allowed with its reason.
   - **HTMCNC:** each axis's band brackets the measurement or its centre is within 2×, or the Outcome records the miss and its cause.
   - **Speed:** within the plan's budget, at most +10s on the router's cold build against master, back to back, with the cache warm; the cold-cache figure reported.
4. **Discovery:** `help stiffness` covers the superelement, the section solve, the first mode's band, validation and `measured=`; every new refusal names what to add or change.
5. **The after-probe:** a fresh agent runs R2's after-probe brief against a fresh baseline on master. It reports the tip as aicad prints it, acts on what now decides it, and needs no more tool calls than R2's after-probe (111), with fewer stuck points (12).

## Decisions

- **The superelement serves `tip_ok` only.** The loop needs a plate's stiffness. `holds` needs its stress, which a Ritz field can give but which nothing checks yet.
- **The band is the patch's grip, not the plate.** R2's ×0.284 to ×3 was the spread over support conditions the model couldn't see. The superelement sees where the plate is held, so what is left is how hard a screwed patch holds: rigid at its screws or their mean. Held rotations and rigid discs are not a softer or stiffer reading. They lock, so they are not in the band.
- **A fixed degree, not an adaptive one.** N 16 and N 28 agree within 1.3% at the router's tip, and adaptivity in N costs the budget. Degree 24 is a test-time check, not a build-time one.
- **`sectionproperties`, not a solver of our own.** It is the research's named, peer-reviewed tool. It gives J, C_w and the shear centre together, and its mesher is robust. A solver of our own would be more code to review for no gain, and wheels exist for every platform the project runs on.
- **Drawn sections read their own solve.** R2 held drawn T-slots to their open wall because Bredt was wrong for them, not because the drawing was. A solve of the drawn section is that part's J. Only a catalogue part, whose drawing is aicad's simplification, needs the maker's outline.
- **Fixtures decide how far a traced solve is trusted.** The single-module traces are backed by two item profiles within 7%. No fixture has a closed joint cell, so a multi-module profile's solve is its stiff end only.
- **Warping as a band, at the stiff end only.** Restrained warping can only stiffen, so a soft end without it stays sound. Hobby joints rarely stop a section warping, so the credit is never assumed at the centre.
- **The model's own first mode, flagged honestly.** R2 warned on the upper bound because nothing better was computed. With the lumped mode in hand, warning on Rayleigh would keep a flag the model itself contradicts. The router's allow says why 23Hz is not a defect there.
- **A reconstruction fixes its assumptions first.** With HTMCNC's downstream geometry unpublished, a model tuned after seeing its band would match any measurement. Stating the assumptions in the plan, before the model runs, is what makes the comparison mean something.
- **Calibration scales joints only.** The research puts 60 to 70% of the compliance there, and the joint bands carry most of the model error. Scaling every term would let a dial test hide a missing term; refusing outside 0.3 to 3× keeps it visible.
- **The kinematic reference before the superelement,** because the superelement's null space enters the reference, so the reference's form is settled first. **One global length**, because per-beam lengths made a real frame's reference ill-conditioned.
- **A persistent section cache outside the project.** Sections are geometry, not design state: the same 2040 in two projects is one solve. Keeping it outside `.aicad` means "cold build" keeps meaning "this project's checks re-run", not "every section on this machine re-solved".

## Outcome

R3 was built in a cloud thread alongside F1, from master `07c99c7`, on branch `claude/project-thread-3ismqv` (draft PR #4). Master moved twice during R3: first with the roadmap's parallel-tracks addendum and the project allowlist (merged in at `e4ca9d1`), then with F1 (`83dddcf`, merged in at `7e013e1`). R3 merged second. The branch is 77 commits plus the merges. Against master after F1 it is 228 files, +46,082/−1,292; the research notes and feasibility studies make up most of the rest.

**How it ran.**
- Plan Tasks 1 to 10 were each built by a subagent and reviewed by a fresh one. Every review asked for changes, and each fix batch was re-read by the controller.
- The reviews found:
  - Task 1: welded rods read as mechanisms, because springless frames still used E1's relative cut.
  - Task 2: a BLAS guard that raised the thread count instead of capping it.
  - Task 3: a quadrature order blind to aspect ratio, up to ×3875 wrong on narrow plates.
  - Task 6: an It band inverted on the compliance.
  - Task 7: a first mode held at the work, so the 10kg base swung on Y's guides; it read 20Hz where the bench-held figure is 34Hz.
  - Task 8: a mixed corner that scaled its given brackets, and soft ends calibrated on rows the dial never loaded.
  - Task 9: the bench holding HTMCNC's Y beams at one point where its assumptions said their bottom faces.
- The final whole-branch review (`07c99c7..e4ca9d1`) found no Critical and five Important. Its fix batch (`5989488`) did three things:
  - made `holds` take the conservative end of a catalogue section's torsion band (below);
  - corrected the docs on the kinematic reference;
  - removed two pickles from the research folder.
- The after-probe found one more gap: the dial refusal said nothing about where the reading sat. That was fixed before merge (`9386bc7`, as cherry-picked).
- Tasks 4, 6, 8 and 9 ran partly in parallel: Task 8 in its own worktree, cherry-picked in, and the others on files the rest did not touch.

**What shipped** (§1 to §7):
- **Plates as superelements (§1):**
  - Every gated plate on `tip_ok`'s loop is one Ritz `Super`, degree 16, condensed to its patches.
  - The router's five plates qualify. The four foot brackets fall back to R2's band, saying why ("cover 41% … under 80%: an angle").
  - A screw group of three or more off one line is rigid at its screw centres at the stiff end and an RBE3 mean at the soft. Any other patch is a mean at both ends (a group of one or two over a 12-point washer ring).
  - The centre is the mean of the two ends' compliances.
  - K is stored by a key over the geometry, the patches, the material and a hash of every constant in both plate modules.
- **Sections solved (§2):**
  - Every slice except a rectangle, circle or annulus is solved by sectionproperties at A/200, with the class rule as the labelled fallback.
  - The six Misumi profiles have traced outlines (`parts/extrusion_outlines.json`), solved once at A/2000 (`tools/solve_extrusions.py`).
  - `tip_ok` bands the solved J: ±7% on a single-module profile, the solve to 0.1·I on a multi-module one. It credits restrained warping at the stiff end only (Vlasov, mid-span or end form by where torque enters), and names the shear centre.
  - The solves persist in a store outside the project (`$AICAD_CACHE_DIR` or the user cache).
- **The first mode as a band (§3):** each part is a 6×6 lumped mass at its centre with its own inertia. The line reads "first mode 34.2Hz (lumped; Dunkerley 22.8 ≤ f ≤ Rayleigh 63.8)", and the ordering is asserted. `low-first-mode` warns on the lumped mode.
- **Validation (§4):** `examples/htmcnc` and `tests/test_r3_htmcnc.py` (below).
- **Calibration (§5):**
  - `tip_ok(measured=mech.Dial(...))` fits one factor on the joints' rotation rows, less any given share, at the dial's pose.
  - Outside 0.3 to 3× it refuses with `calibration-out-of-range` (new, an error), naming the omitted terms and the stiffness each would need.
  - A dial the joints barely move is refused as `bad-check-args`, and the refusal says where the reading sits against the band.
  - `Bracket(stiffness=)` takes a coupon's N·m/rad.
- **The kinematic reference (§6):** every element on a reference scaled by one global length (the median beam). `REACH_CAP`, `FREE_LEAK` and Undecided are gone. "Too soft to read" (`TOO_SOFT` 1e13 on the estimate) is `ill-conditioned`.
- **Help (§7):** `help stiffness` gains Members (the superelement), Sections, the first mode's reading, Calibrating with a dial, the coupon and Validation. `help structure`, `help cutting`, building-mechanisms, the guides and main spec §4.2 follow.

**The router, before and after** (30N in wood against 0.1mm, 15N in 6061 against 0.025mm; the build's figures, pinned by `test_the_docstrings_tip_numbers_are_the_builds`):

| | R2 (master) | R3 |
|---|---|---|
| Wood X | 34.7 to 186µm, straddles; settled by the left upright and the cutter together | 44.6 to 119µm, straddles; the cutter alone settles it |
| Wood Y | 30.7 to 88.9µm, passes | 28.6 to 89.1µm, passes |
| Wood Z | 23.7 to 101µm, straddles; the base settles it | 36.2 to 71.6µm, **passes** |
| 6061 X / Y / Z | 18 to 97.3 / 16 to 48.8 / 11.9 to 50.8µm | 22.9 to 63.8 / 14.9 to 48.9 / 18.2 to 35.9µm, all straddle |
| First mode | Rayleigh ≤ 37.7 / 84.9 / 32.2Hz | lumped 34.2 / 35.2 / 34.2Hz, held at its feet |

- **The band narrows where the plates decided it.** X and Z soft ends fall by a third because the plates are no longer R2's ×3 out-of-plane band. Their stiff ends rise because the stiff end is no longer a rigid plate.
- **Y did not narrow:** its soft end is set by the cutter and the nut, not the plates.
- **`low-first-mode`:** held at its feet the router reads 34Hz, so it no longer warns, and §10.3's allow is moot.
- **The #201 fixture** (`test_r2_tip_report`) now fails along X even at its stiff end (29.3µm against 25), where it straddled before.

**HTMCNC (§4).** It is reconstructed from its parts list and plate stock.
- Every unknown was fixed in `examples/htmcnc/ASSUMPTIONS.md` (`5e98226`). It was corrected twice before the first `tip_ok`, for buildability: slot pitches against BK12's 46mm holes, and the nut's flange against the cross members.
- The freeze held from the first result (`a487734`).
- Against the author's dial, at the corrected bench hold:

| Axis | Model band | Centre against reading | Verdict |
|---|---|---|---|
| X | 88 to 201µm | 1.42× (0.10mm) | the band brackets it |
| Y | 137 to 242µm | 2.04× (0.10mm) | **misses**, pinned |
| Z | 225 to 390µm | 1.92× (0.17mm) | within 2× |

- The load-point splits miss by 2.0 to 4.4×. X's corner carries 0.88 of the tip's give against the author's 0.43.
- No bug in the kernel or the model was found, by loop dumps and hand checks (`SENSITIVITY.md`). The three most sensitive assumptions move the centres by at most 8%.
- Turning the beams on edge makes Y and Z worse.
- The steel rails' section, unmodelled, is a candidate but is not shown to be the cause: as a full composite upper bound it brings Y to 95µm but leaves X's split at 0.92. The router's own give on a pin tip cannot be modelled.
- **The miss stands as the result:** on this machine the model reads about 2× soft along Y and puts X's give in the gantry, where the author's dial puts it below.

**Departures from this spec:**
- The section mesh is A/200, not A/400. They agree to 0.32%, and A/200 errs stiff by at most that (the controller's call, Task 5's review).
- The first mode holds the root at its feet, as well as the work. Each part's mass is carried as the mean of rigid carries from all its own nodes, not its nearest node; that is conservative by 6 to 8%.
- The plate's stiff end is rigid at the screw centres, which is not a proven bound: a clamped washer and contact can be stiffer. So on a loop of plates, "fails even at its stiff end" assumes this coupling. The fail line says so, and a truly rigid outer bound is a carry-over.
- Carriage and drive-support patches of three or more screws are a mean over their centres, with no washer ring.
- `holds` reads the conservative end of a catalogue section's torsion band (the solve less 7%, or 0.1·I_min on a multi-module profile). The catalogue's J is the solve. The catalogue's J values changed in place, which the spec required, though the parallel rule asks for additive changes.
- The kinematic reference covers frames with no springs too, replacing E1's relative cut.
- `Linear` runs BLAS on half the cores, a cap and never a raise. The plan asked for one.
- `Bracket(stiffness=)` reads kind `placeholder`, by its weakest row: its out-of-plane and torsion rows stay the 0.25× placeholder.
- Calibration widens a soft end only on rows that carry at least 1% of the joints' energy at the dial's pose.
- Brackets screwed into T-nuts on both legs read the corner's bracket row (new). A corner of several brackets reads one term, with the count's row split over them. R2 gave each bracket the whole row, a bug.

**Carry-overs:**
- None for dial fitting: Daniel chose refuse-and-report with no opt-in fit of an omitted term ("a mismatch is a mismatch", 2026-10-23). Adding the omitted term itself (a stated spindle nose) stays the user's move.
- A true stiff-end bound for plate patches (clamped washers and contact).
- The 2040's torsion soft end: 0.1·I_min is 4.2× under item's published 40×20 on a non-square profile.
- A rail screwed along a member as a composite section.
- The router's own compliance on a pin tip.
- A `tip_ok` push at an arbitrary point; HTMCNC's load-point series is read by reciprocity in its test.
- Z high in the default pose set, and a per-pose table.
- Feet and bench compliance in the first mode, and more modes than the first.
- A preloaded nut in the catalogue, with its drag in `drives`.
- Measured 2028 bracket data.
- The warping form per pose.
- An exact condition estimate for "too soft".
- The Triangle crash reported upstream.
- §9 unchanged, including `holds` on superelements and the LongMill.

**The after-probe** (`docs/superpowers/practice/router-r3-probe-after/COMPARISON.md`):
- Fresh Sonnet agents ran one brief against a fresh baseline on master `bca81a5`. The brief was R2's accuracy item plus a dial reading and a chatter question.
- The after-probe took 63 calls in 39m 30s ($4.42) against the baseline's 47 in 45m 21s ($3.58). Both had nine stuck points; R2's after-probe took 111 calls and had 12.
- R3's narrower bands turned the dial into a finding: X and Y beyond the soft end, a missing radial compliance at the spindle. The baseline judged the same readings mostly inside R2's wide bands.
- The probe's two R3 stuck points (a dial refusal with no comparison, and no nose at a nut tip) were fixed before merge.

**The suite and the budget:** PR #4 merged before the full suite finished, so the suite ran afterwards on master's code (F1 and R3 together, at `7e013e1` with the fixes below), in three parts on the 4-CPU Linux box:
- Part 1: 4448 passed, 2 failed. Both are `test_m2d_lint_criterion`, which needs commit `f6ab7e0` that the cloud clone lacks; they fail on `bca81a5` too.
- Part 2: 4156 passed.
- Part 3: 4892 passed, 4 failed:
  - `test_errors`'s stray-builtin check: R3's sites in `structure/plates.py`, `kernel/solve_store.py` and `kernel/plates.py` now raise `AicadError` subclasses (PR #7); F1's site in `fab/gaps.py` is fixed by F1's PR #6.
  - `test_m2c_examples`'s exactly-these check: `examples/htmcnc` was unregistered. PR #7 registers it, with its `.gitignore`.
  - `docs/guide/fab.md`'s doc block: F1's, fixed by PR #6.
  - `test_worker_actions`' unwritable out dir: the container runs as root, so a read-only directory is writable. It fails on `bca81a5` too.
- The R3 fuzz files under `--hypothesis-profile=fuzz` (11 files, 17 min): 33 passed, 1 failed. The long run found a dial whose resolution is the whole reading refused without naming a field to change; the message now ends "(resolution= at most moved=/2)" (PR #7), and the help property and `test_r3_measured.py` pass under the fuzz profile.

The router's cold `aicad test`, on a fresh copy, back to back, OMP at one thread:

| Tree | Run 1 | Run 2 |
|---|---|---|
| Before F1 and R3 (`bca81a5`) | 248.9s | 252.5s |
| F1 only (`83dddcf`) | 258.7s | 255.5s |
| F1 and R3, solve store cold | 264.0s | 270.3s |
| F1 and R3, solve store warm | 233.8s | 228.7s |

With the store warm, R3 is about 26s faster than F1-only master, inside its +10s budget, and the combined build is under the pre-F1 figure. With the store cold (a first build on a machine) it is about 10s slower, at the budget's edge. These are Linux figures; the 78s in CLAUDE.md is the Mac's.

R3 used none of its OCCT block (070 to 079). The Triangle segfault met in Task 5 is not OpenCascade's; `occt-issues.md` notes it without an ID.
