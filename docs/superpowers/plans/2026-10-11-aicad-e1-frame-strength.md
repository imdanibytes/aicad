# E1: frame strength for printed machines — implementation plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Give aicad what the G2b after-probe lacked to tell a printed machine that holds from one that folds: printed materials' stiffness and strength by orientation and their composed allowables (`aicad.structure.data`, `[fdm] walls/infill/safety`, `Part.service_temp`); a load-path check, `holds()`, that slices each printed part into beam members, finds what joins them (screws, contacts, press fits, joints), generates the loads from the model (belt tension, weight, drives' peaks, the agent's own `Load`s), solves the frame twice (joints rigid and pinned) and reads each member's stress against its print direction, each joint against its fasteners' capacity and each answer's validity; `screw_fits(load=)`; `belt_ok`'s `frame` rule; `fdm.split` with lap, pin and dovetail seams; `reach(without=)` and `at=any_of(...)`; a cheaper cold `turns`; the help, skills and example that teach them.

**Architecture:** The data, the section math, the frame solver and the declarations are pure (`aicad.structure`: `data`, `sections`, `frame`, `holds`, `joints`, `help`; numpy only); the kernel does the geometry and the measuring (`kernel/sections.py` slices with `BRepAlgoAPI_Common` and `BRepGProp`; `kernel/connections.py` finds screws, contacts and press fits between children; `kernel/members.py` makes a part a graph of Timoshenko beams; `kernel/loads.py` generates and carries loads and finds supports; `kernel/frame_model.py` ties the path for each bound; `kernel/structure.py` solves, reads and judges). The frame solver eliminates rigid arms, joints and contacts through the constraints' null space (no penalty stiffness), releases one-way contacts that pull, and names a free motion the loads drive. `fdm.split` is a kit call whose pieces are subclasses of the user's part with datum-plane cuts and seam holes, all pure features.

**Tech Stack:** Python 3.14, numpy 2.5 (already a dependency), build123d 0.13 / OCP 8.0.1 (kernel only: `BRepAlgoAPI_Common`, `BRepGProp`, `BRepOffsetAPI_MakeOffset`, `BRepExtrema_DistShapeShape`, `BRepClass_FaceClassifier`, the existing `hole_checks.Rays`), the aicad CLI and MCP server, pytest.

**Spec:** `docs/superpowers/specs/2026-10-11-aicad-e1-frame-strength-design.md` (approved 2026-10-11; binding). The probe: `docs/superpowers/practice/plotter-probe-after/project/REPORT.md` and its model (`parts/plotter.py`). Research: `docs/superpowers/research/reports/Frame strength for printed machines.md`; its notes `docs/superpowers/research/research_notes/Frame strength for printed machines/` (`printed_material_properties.md`, `joints_in_printed_parts.md`, `stiffness_without_fea.md`). Model for style: `docs/superpowers/plans/2026-10-10-aicad-g2b-belts-plotter.md` and the G2b spec's Outcome; the G2b constraints file `.superpowers/sdd/g2b-constraints.md`.

## Measured while planning (2026-10-11, OCCT 8.0.1, `uv run python tools/quiet.py`)

Scratch scripts in the planner's scratchpad (`e1plan/`), not kept. The code of every task below (1 to 11) ran together in a copy of the repository: each task's tests passed there, and so did these existing files: `tests/test_meta.py`, `tests/test_process.py`, `tests/test_profile.py` (with Task 1's pin edits), `tests/test_build.py`, `tests/test_tree.py`, `tests/core/test_assembly.py`, `tests/test_errors.py`, `tests/test_d1_discovery.py`, `tests/test_reference.py`, `tests/test_project.py`, `tests/test_skills.py`, `tests/skills/test_d1_recipes.py`, `tests/skills/test_g2b_recipes.py`, `tests/holes/test_screw_fits.py`, `tests/holes/test_nut_trap.py`, `tests/reach/test_reach.py`, `tests/reach/test_g2b_reach.py`, `tests/reach/test_probe.py`, `tests/mech/test_belt_ok.py`, `tests/mech/test_belt_motion.py`, `tests/test_g2b_discovery.py` (with Task 8's pin edit) and `tests/test_plotter_axis.py` (with Task 11's).

1. **The frame model on the probe's own plotter, against the research's hand calculation.** The X belt loop (`xbridge, arm_l, tile_c, arm_r, xmount`; the X belt at Gates' general 44.5N a span; PETG E 1500MPa; `[fdm] infill = 1`, the research's solid sections):

   | | the model | the research's hand numbers |
   |---|---|---|
   | the base's bending moment at tile_c's middle | **12.11 N·m** (and 3.56 N·m about the vertical: the belt runs 40mm off the tile's centre line) | 12.1 N·m (89N x 136mm) |
   | the motor tower alone, held at its four M3 into the arm | **0.447mm** sway (screws fixed) to **1.54mm** (each leg free to turn about its two screws' row) | 0.34mm (fixed bases) to 1.37mm (pinned) |
   | the loop's tower tops closing, linear | **127mm** (joints rigid) to **202mm** (pinned); the frame turns **0.94 to 1.52 rad** | about 54mm; 0.41 rad |
   | each half-lap seam | **672N** a screw rigid, **1.59kN** pinned (a 2.02 to 4.77kN couple in shear on its three M3); the shoulder in contact bears 2.10 to 4.86kN | 2.42kN couple, 807N a screw |
   | the bridge's 6mm tabs, across their layers | 63MPa (pinned) to 130MPa (rigid) | 8 to 29MPa |
   | the verdict | **folds** (1.1 rad, outside small-deflection theory), names tile_c, arm_l, arm_r and the joint tile_c–arm_r; its members and joints over their allowables | the base folds; the seams and tabs fail |

   - The moment and the tower's sway agree (the sway 12 to 31% over: the model keeps the motor plate's own flexibility, Timoshenko shear and the 15mm from the legs' top to the pulley, which the hand portal drops).
   - The closing is 2.3 to 3.7 times the research's 54mm because the research took each half-lap as the full 10mm plate. The model passes the moment through one 5mm ply and the couple across the plies, which is what the research's own seam paragraph says happens ("the full moment passes either through one 5 mm ply ... or through a couple"). Both readings are far past linear theory's validity, so the verdict is the same: it folds.
   - The seam's force agrees within 20% with the joints rigid. With them pinned the couple's lever shrinks to the 2.5mm between the shoulder and the plies' interface, so it doubles.
   - The tabs read higher than the research's because the model adds the foot's own moment (rigid bound) and the twist from the belt's 40mm offset (both bounds) to the research's pure uplift. Against an allowable of 3.06MPa (PETG across its layers at 50°C beside the motor), both fail.
   - At the default `[fdm] infill = 0.4`: sway 0.57 to 2.05mm, closing 140 to 225mm (144 to 241mm in `holds`' own case, whose wraps' nodes differ slightly), the same verdict.
   - **With the X rods bearing on both towers** (the rods lengthened to butt the motor bridge's inner leg, and a widened idler pedestal), at the default infill: the loop closes **0.09 to 0.18mm**, the worst member is at x0.16 of its allowable, and nothing folds. **It still fails, on the bridge's 6mm foot tabs:** across their layers they bend at 18.5MPa against 3.06MPa in the rigid bound (the legs still carry the belt's moment between the pulley and the rods' height). With the feet made 20mm blocks (the screws counterbored in them, so no tab stands outside the leg), **it passes**, with `printed-near-heat` (the PETG bridge touches the motor). Task 7's fixture therefore has both changes behind its `STRUT` flag.
   - `belt_ok`'s frame rule on the probe at the default infill: the frame (xbridge, arm_l, tile_c, arm_r, xmount, xslider) closes 144 to 241mm, and "the tensioner reaches only 3.71N a span (2.21N with its joints pinned), not 44.5N". The research's figure was "near 10N", from its 54mm. On the strutted frame it passes: 0.25 to 0.44mm of belt slack against 24mm of take-up.
2. **Timing on the probe.** Slicing the loop's five parts: 97 slices in 0.43s (0.47s with the walls-and-infill core); the connection graph of all 56 children: 0.30s (94 box-touching pairs; 68 screws, 63 contacts); one solve of the loop: 43 to 67ms (with one-way contacts' passes); one `holds` on the probe's loop ≈ 1.2s inside a 3.4s build (2.3s of it the probe's own evaluation and other checks); `belt_ok`'s frame rule ≈ 1s.
3. **Penalty stiffness fails; constraints work.** Rigid arms and joints as stiff springs (1e2 to 1e6 x the stiffest member) left the probe's frame unsolvable: a relative residual of 3% and spurious free modes, from 0.8mm stations next to 100mm spans. Eliminating the arms, joints and contacts through the null space of their constraint rows (SVD), with Jacobi scaling, solves it to machine precision (a Timoshenko cantilever's tip to 1e-12). Short stations are kept, and beams integrate their compliance over the stations they span.
4. **Slicing.** `BRepAlgoAPI_Common(solid, a 10m plane face)` gives each region of a station as a face, holes as inner wires, about 4ms a station. `BRepGProp.SurfaceProperties`' matrix of inertia I gives S = ∫ r rᵀ dA = tr(I)/2·Id − I, exact. Two traps:
   - stations at fixed spacing missed the probe bridge's 5mm plate, leaving its legs unjoined; stations at the middle of each interval between breakpoints (every vertex's height and every edge's tight extent) find every step;
   - `Bnd_Box.Get()` does not convert in OCP: use `CornerMin()`/`CornerMax()`.
5. **The core under the walls.** A 2D inward offset of the slice (`BRepOffsetAPI_MakeOffset`, `GeomAbs_Intersection`, by walls x nozzle) takes 0.1 to 2ms:
   - a 20 x 10 rectangle gives 17.6 x 7.6;
   - a box with a round hole gives the shrunk outline and the grown hole (two wires);
   - a 1mm-walled tube gives no wire (all walls);
   - a square tube with a round bore gives four corner pieces, which must be read as four outlines, not one outline with three holes.
6. **Contacts and press fits.**
   - Coplanar opposed planar faces give their common area by `BRepAlgoAPI_Common(face, face)`. The probe's half-lap shows three contacts (two 290mm² shoulders and the 1361mm² plies), the bridge's feet two of 1344mm².
   - A press bore's rod is modelled 0.05mm clear and a slide bore's 0.2mm (`BRepExtrema`), so a touch within 0.1mm finds a press fit and not a slide fit.
   - Edge-only touches (two tiles' corners) must not count: only a cylindrical touch is a connection.
   - A screw belongs to the contact patch its axis passes through, carried along the axis. Testing the point itself put a nut trap's mouth (on the far face) on a shoulder's edge.
7. **`fdm.split` as pure features works.** A 400 x 200 x 10 PETG plate split at x=0 gives two pieces, −200..15 and −15..200 (215mm each, on a 220 bed). Each is a subclass of the plate with:
   - cuts on datum frames (normal ±x: u is −y or +y, v is +z);
   - a countersunk row on the upper ply and nut traps from below;
   - an M3_FLAT x10 that the kit chose, which passes `screw_fits` (0.7mm past the nut).

   A `holds` on the two pieces with a 5N tip load passes (6.3 to 8.1mm), once the joint sits on the plies' contact plane. At the nut's mouth it made a hinge below the shoulder, and the pinned bound folded. The template part must be marked consumed (`_check_all_assigned`), and the tree's kit record must take an unplaced part.
8. **Cold `turns`: the face splitting is the belts' bands, not the rigid units.** On the probe plotter (cold, in process, `AICAD_TIMING`):
   - `check.divide-faces` was 1386 calls and 17.9s. Of these, 1330 calls (17.3s) were `_Bands.placed`, a band re-solved at a step or probe. Only 56 calls (1.0s) were rigid units, and those are already divided once per run (`_UNITS`).
   - `check.distance` was 7522 calls and 25.5s.
   - With the bands measured on their whole faces, the distance time and count are unchanged (25.55s, 7522), all 167 checks give identical messages, and the build falls from **50.5s to 33.4s**.

   So the spec's "cache split faces per unit across steps" becomes "do not split a band's faces" (Decision 30).
9. **Units.** A second moment (mm⁴) is a pure length to the fourth power, which `Quantity` refuses (L1's rule). Section properties stay floats internally and print as text ("9000mm⁴"); stresses are `Quantity(..., "stress")` (MPa), moments `"torque"`.
10. **Prototyping Tasks 5 to 11 end to end changed six rules** (each is now in its decision, with what was measured):
    - the member axis follows the load's travel (Decision 11);
    - a joint's parts are the screws' own, heads first (Decision 14);
    - supports the agent gives hold balanced cases too (Decision 18);
    - a strut's compression is averaged along it (Decision 20);
    - pins are not counted, and dovetail keys have an outline (Decision 26);
    - `examples/plotter_axis` needs its towers screwed down, an ASA bridge on its side and an allowed `needs-fea` (Decision 33).

    The tests of every task below ran green on that prototype, and so did the existing files each task lists.
11. **No OpenCascade misbehaviour found while planning** (next free ID: OCCT-048).

## Decisions made while planning

Where the spec is open, or conflicts with the code or with what was measured, this plan decides. Each decision keeps the spec's principles: loads come from the model, a frame model rather than FEA, bounds instead of false precision, printed parts weak across their layers, and every value sourced or labelled.

*Data (Task 1)*

1. **The printed materials' data is a table of its own,** `aicad.structure.data.PRINTED` (and `METAL` for a steel rod on a path), keyed by `aicad.process.MATERIALS`' names. `MATERIALS` keeps its densities (a float per name, so `material_density`, `help materials`' density lines and every density test are unchanged) and gains `asa` 1.07, `pa` 1.12 and `pa_wet` 1.12 (typical, assumed: the research gives no density). `aicad.process.mechanical_of(part, profile)` reads the table, so the spec's "`MATERIALS` entries gain mechanical data" holds by name.
2. **Source kinds.**
   - A technical data sheet is `maker`.
   - A peer-reviewed paper is `public`, with the note "peer-reviewed": Amza 2021, Krawulski 2025, Gkougkousi 2024, Timoshenko, Roark, MechaniCalc, Saint-Venant, plate bending.
   - A community test is `typical`, with the note "community test": CNC Kitchen, Prusa's blog.
   - The research's own proposals are `typical`, with a note beginning "assumed:" or "design choice:". These are the orientation factors, the k_temp ramp, the safety factors, the torque caps, the creep factor for a material without data, and Kt 3.
3. **One maker's recipe per material.**
   - PLA and PETG take Prusament's E, in-plane strength and HDT (one recipe: 2 perimeters, 100% infill). Their across-layer share is the lowest true-Z sheet's: BASF's 0.61 for PLA, Bambu's 0.81 for PETG. Compressive strength is Amza's 78.06 and 65.94MPa. A week's clamp loss is Amza's: 0.9 PLA, 0.8 PETG. Friction against steel is Gkougkousi's: 0.215 and 0.098.
   - ABS, ASA, PA and PA wet take Polymaker's sheets. ABS and ASA take CNC Kitchen's practical 110°C for HDT. Values none of these sources gives stand as "none sourced": compressive strength falls back to σ_XY (conservative), creep to 0.8 assumed, and μ to 0.1 assumed.
4. **Across the layers.**
   - The strength across the layers is σ_XY times the lower of the orientation factor and the datasheet's Z share. The factor is the research's 0.5, built from the bond tests' 0.3–0.55; ABS and ASA printed without an enclosure take CNC Kitchen's 0.3.
   - That is the spec's "the lower governing": PA wet's datasheet 0.40 governs its 0.5. The bond-test band is recorded, not computed with.
   - PETG sustained: **11.75MPa along, 5.875MPa across** (the spec's "about 12, about 6").
5. **Walls and infill.**
   - A printed (`fdm`) part's section is shell plus core: E·A_eff = E·(A − (1−φ)·A_core) and E·I_eff = E·(I − (1−φ)·I_core). The core is the slice offset inward by `[fdm] walls` x nozzle; φ is Krawulski's printed-ASA modulus share at `[fdm] infill` (0.563 at 40%), labelled.
   - Stresses are read at the walls on that section, so `holds` takes k_infill = 1 and says why. `allowable(infill=)` keeps Krawulski's strength share (0.54 at 20%) for a caller with a nominal section.
   - A fastener's pull-out is multiplied by its boss's share. The share is 1 when the walls are at least a quarter of the hole (SPIROL's 1.5x-knurl boss; M3: 1.0mm against 1.2mm), else the infill (SPIROL: linear).
6. **Heat.**
   - k_temp is 1 up to HDT − 30°C and falls linearly to 0 at HDT − 5°C. This is the research's guesses read as a ramp: PETG at 50°C gets 0.52 and PLA at 50°C gets 0.
   - A part's service temperature is `Part.service_temp`: a class attribute, a plain number in °C (aicad has no temperature unit), inherited like `print_direction`, and `bad-profile` at its class line unless it is a number from −50 to 300.
   - Otherwise it is 50°C for a path part touching a `Nema` (the research's 40–60°C, assumed), else 25°C.
   - `printed-near-heat` warns when the service temperature is at least HDT − 20°C.
7. **`[fdm]` keys.** `walls = 3`, an integer of 1 or more. `infill = 0.4`, over 0 and at most 1. `safety` is absent by default (E1's 2.5 short and 4 sustained): a number of 1 or more applies to both kinds, or `{ short = 2.5, sustained = 4 }`. Each is `bad-profile` naming the fix.

*Sections and members (Tasks 2, 4)*

8. **J by the slice's class.**
   - One circle (a tube's two circles too) is "round": πd⁴/32, exact.
   - One loop with P²/A ≤ 30 is "solid": Roark's rectangle, ab³/3 − 0.21b⁴ + 0.0175b⁸/a⁴, of the equivalent rectangle (its area and smaller I). The research note's search summary printed the last sign "−"; Roark's form gives "+", checked against a square's exact 0.1406a⁴.
   - One loop with P²/A > 30 is "open": Σbt³/3 with U = P/2 and t = A/U.
   - A loop with holes is "closed": Bredt's 4A_m²·A/L_m², with A_m and L_m from the outer and inner wires, at most the solid J of its outline (a thick wall round a screw hole is nearly solid).
   - Pieces of one station that a hole splits are a "composite": J summed (conservative).
9. **Stations.** Breakpoints are every vertex's height along the axis and every edge's tight extent, with heights within 0.05mm merged. Each interval between them is sampled at its middle and subdivided to at most span/10. Every slab of a box-built part gets a station: a 5mm plate under 116mm legs is found.
10. **A part is a graph of beams, not one beam.**
    - Regions of neighbouring stations that overlap in the plane are linked. Pieces of one station that overlap one and the same region before and after are one composite, a hole's split; a portal's legs overlap different regions below them and stay two.
    - Chains of single links between junctions are the members. Each has a node at its two faces, at every attach height on it and about every span/10.
    - A beam integrates 1/EA, 1/EI and 1/GJ over the stations it spans (the spec's "its stiffness is integrated").
    - Chains that meet (a leg on its plate) are tied by a rigid arm across their shared plane.
    - So the probe bridge's sway is a portal's, not a composite section's, which would be 13 times too stiff.
11. **One slicing axis per part.**
    - The axis is the part's own axis (x, y or z as placed) nearest the line the load travels along it: from a load on it (a carried load's point) to the farthest place it leaves (a join with another path part, a support). A part with no load on it takes the line between its two farthest joins; one that joins the path in one place, its two farthest attach points; with fewer than two, its own z.
    - Measured: the first rule (joins only) sliced `examples/plotter_axis`' motor bridge along y, between its two rods' contacts, and called it "not a beam" (L/d 0.71). From the pulley's pull to the board's screws it is sliced along z, a portal.
    - A part loaded across that axis (an L's other leg, a foot's tab) is carried rigidly to the nearest station. The joint check reads a tab (Decision 23); anything else is an honest limit, named in `aicad help structure`.
12. **Modulus.** A member's E is the material's in-plane E, times its across-layer share when the member's axis is within 45° of the print direction (a tower printed upright). G = E/(2(1+ν)), with ν 0.3 and κ 5/6, both the research's (Timoshenko, Cowper). A metal's E is typical.

*Connections, loads and supports (Tasks 4, 5)*

13. **What joins two children.**
    - Screws: a `hole.clearance` Holes of one coaxial within 0.2mm (parallel within cos 0.999) with an insert, pilot, nut trap, tapped or clearance Holes of the other (a clearance into a clearance is a nut beyond).
    - Contacts: planar faces facing each other, coplanar within 0.01mm, with a common area of 0.5mm² or more.
    - Press fits: a cylindrical touch within 0.1mm. A press bore is modelled 0.05mm clear, a slide bore 0.2mm. Edge and corner touches join nothing.
    - A bare `joint()` with none of these.
    - Boxes first; each pair memoised for one `run_checks` (`kernel.connections._GRAPHS`).
14. **Joints and bonds between path parts.**
    - A joint is the screws through one contact patch, each axis carried to the patch's plane (else one screw alone). It sits at their centroid on the plane, framed (n, row, n × row). Its pattern is "single", "line" (within 0.5mm of a row) or "spread".
    - Its parts are the screws' own: `a` the heads' part, `b` the part they are driven into, whatever order the link names them. Its nodes, its plies and its force's sign follow that order (measured: taking the link's order flipped a seam's pull to a push and read its plies as 0mm).
    - Rigid bound: all six held. Pinned bound: a line is free about its row, a single screw every way, and a spread group is rigid in both (its screws' couple holds it; the record says so).
    - A contact is one-way along its normal, released while it pulls (up to 8 passes), with no friction. A press fit is held across its rod's axis. A bare `joint()` is rigid, or a ball in the pinned bound, with capacity unknown.
15. **The solver.**
    - Rigid arms, joints, contacts and supports are constraint rows, eliminated through their null space (SVD, rank at 1e-10 of the largest singular value). The reduced system is Jacobi-scaled and eigen-decomposed.
    - A free motion (an eigenvalue under 1e-12 of the largest) that the loads drive (their projection over 1e-6 of the largest) raises `Unsolved` with its mode. One the loads do no work on is left out: a rod bearing endwise between two faces may slide sideways.
    - Measured (Measured 3): penalties failed, this does not.
16. **Load cases.**
    - Each belt alone, at its span tension: a new `mech.Belt(..., tension=)`, else Gates' general. Sustained.
    - The weight: each child's mass at its centre of mass, along world −z. Sustained.
    - Each `drives` check's peak: m·a plus its slide's friction (`kernel.sizing._friction`) at the moved mass's centre, along the slide. Short.
    - The agent's `Load`s, by kind. A force is along its port's `load=`, else into its face (−n), or a three-force vector; a moment is three torques.
    - Each case is solved on its own and judged against its kind's allowable. One-way contacts make cases non-additive, so they are not summed; the help says so.
    - `loads=` narrows the cases (a belt, a Load, a drives check, "weight", or a list); the default is all.
17. **Carrying a load to the path.**
    - A load on a path part stays where it is. Otherwise it goes through the fewest parts off the path that hang on it. Belts are left out, since a band touches its pulleys. A part standing on feet is ground: its loads go to the floor.
    - Reaching one holder, the load stays at its own point, on a rigid arm to the holder: a belt's pull at the pulley, 15mm above the motor's plate, keeps its lever.
    - Reaching several at one depth, it is shared equally at the links that enter them: a rod across two towers is simply supported.
    - Reaching none, it is left out and listed in the record.
18. **Supports.**
    - A case whose loads balance (each belt alone, both pulls on the path) is held against rigid motion only: one node fixed, no reactions. A machine on feet does not pull its feet down.
    - Supports the agent gives (`supports=`) hold every case, balanced or not: a tower screwed to a board it stands on is held there, or it tips about the rods that bear on it (measured on `examples/plotter_axis`). `belt_ok`'s frame rule takes them from the `holds` whose path it uses.
    - A case that does not balance is held by:
      - `supports=`, when given:
        - a port of a path part, "fixed" or "pinned";
        - a child off the path, held where it joins, per screw group;
        - a path part with "feet": each Foot touching it.
      - else the feet under the path, held in place;
      - and the parts off it that stand on feet, per screw group: fixed in the rigid bound, by the group's pattern in the pinned;
      - else every part off the path that joins it.
    - A support is a ground node tied to its path node in the group's frame, so a row's hinge is honest.
    - If the loads still drive a path part free, the parts off the path that hold it are added and named in the record (a rod's weight, held by its press-fit upright). When none can be added, the result is `structure-unsolved` in the rigid bound and `fixity-decides` in the pinned.
19. **Stresses.**
    - At each station of each beam, forces are interpolated linearly between the beam's ends (no distributed load: weight acts at centres of mass).
    - σ = N/A_eff + My·z/I1_eff − Mz·y/I2_eff over the section's boundary points; τ = 1.5V/A_eff + T·t/J; the stress checked is von Mises, √(σ² + 3τ²), as the CAD tools report.
    - Kt 3 applies at a hole's edge (inner wires, or a split's gap). This is typical, the textbook value the research did not fetch, and Peterson underpredicts by 24%.
    - A station within its bending depth of a joint, a contact, a load or a support is in the Saint-Venant zone. It is not reported as a beam stress; the joint check covers it.
    - Along or across: the member's axis against its part's print direction, at 45°.
20. **Validity.**
    - L/d is the member's face-to-face length over its depth in the bending plane at its most stressed station. Under 2 it is "not a beam: needs FEA" (`needs-fea`); from 2 to 5 it is "approximate".
    - A rotation over 0.1 rad, or a member's sag from its chord over 10% of its length, is outside small-deflection theory and **fails "folds"** (assumed: 0.1 rad keeps the small-angle error near 0.5%). The message names the three members the frame turns across most and the joint that carries most.
    - A section changing by more than 1.5x between two stations of one member, outside the zones, is an unrecognised notch: a step whose peak stress is unknown (`needs-fea`).
    - A member in compression is checked as a strut, against Euler's π²EI_min/(KL)² or Johnson's below π√(2E/σ_XY), divided by the safety factor. K is 1.0 when the member is held near both ends and 2.1 otherwise (MechaniCalc's recommended values). The research's 324mm X rod buckles at 3.8kN.
      - The section is the member's weaker bending stiffness and its area integrated over its length, as its beams' compliance is (each station's largest region: a strut is its main section, not a sliver beside a pocket). "Held near an end" is a joint, contact or support (not a load) within a tenth of its length of it.
      - The compression is the member's axial compression averaged over its length (tension counted 0): a strut is compressed end to end. Measured: the largest station's compression called a split strip's 5mm ply in a lap a buckling strut at a twentieth of its seam's load.
    - Positions in messages ("at Xmm along it") are measured from the member's first face.
    - A plate (a member whose middle section is at least 5x wider than deep, assumed) whose sag passes half its thickness is outside small-deflection theory (Roark's w < t/2) and **folds**.
    - Struts and plates are judged only in readings linear theory still describes (rotation at most 0.1 rad): a folded frame already fails, and its compressions are not real.
21. **Verdicts and warning codes.**
    - It fails (the check fails) on:
      - a mechanism with the joints rigid (`structure-unsolved`, naming the free motion);
      - a large deflection in either bound ("folds");
      - a member over its allowable in either bound;
      - a joint over its capacity (Task 6's ratings);
      - a deflection over `deflection=` with the joints rigid;
      - a bad path or support (`bad-load`).
    - It passes with one warning code, the first that applies: `fixity-decides` (only the pinned bound fails), `needs-fea` (a stubby member, a step), `capacity-unknown` (a joint aicad cannot rate), `printed-near-heat`.
    - `measured` is the rigid bound's largest deflection or belt closing; `expected` is `deflection=`.
    - The record (`inputs`) gives each member's worst station's stress with its allowable's terms, each joint's ratings, and each belt's slack.

*Joints (Task 6; `holds` reads them in Task 7)*

22. **A screw group's shares.**
    - The pull apart (−Fn) is shared evenly.
    - Prying: a moment about an in-plane axis turns the joint about the edge of its contact patch that loads the worst screw most, each screw taking |M|·c/Σc². Without a patch it turns about the screws' centroid.
    - A lap's moment about its row is the couple across its plies, which the frame puts into the screws' shear.
    - Shear is shared evenly, plus the twist Mn·r/Σr².
23. **A screw's rating** (spec §4), each check divided by the safety factor:
    - pull-out against `data.capacity` × the boss share × (sustained) the week's creep;
    - the head's bearing, σ_c × π/4(D_head² − D_hole²);
    - shear by friction (μ against steel × the preload T/(K·d) at the torque cap, K 0.3, × creep), else the shank's bearing on the thinner ply, σ_c × d × t;
    - the torque cap is reported.
    - A tab: the screws standing outside the section of the part that runs along them (a foot beyond its leg) bend it, 6·T·e/(w·t²). T is their pull on that side, e the nearest screw's distance out (the near screw holds the tab), w the section's width, t the ply. This is judged along or across the layers like a member.
    - A lap's message says "the couple across this seam" with its shear and the plies' spacing. A contact bears σ_c × area.
    - A joint whose fastener has no data (an M2 insert, a press fit, a bare `joint()`) carrying load is `capacity-unknown`.
24. **`screw_fits(..., load=, shear=, kind="sustained")`.**
    - `load` is the pull along the screws and `shear` the force across, each a force in total, shared evenly.
    - When the fit passes, each screw is rated as above and the check fails on a rating over 1, naming the governing line. Capacity unknown warns `capacity-unknown`.
    - Without `load` or `shear`, the check is unchanged.

*The belt's frame rule (Task 8)*

25. **`belt_ok` gains `frame`** (RULES has 11 items, so `belt_ok` yields one more check). Its frame is:
    - the path of a `holds` in the same checks() whose loads take the belt or are all;
    - else every part on a route between the parts holding its first wrap and its tensioner (or its last wrap) whose cost is under the cheapest + 2. A screw or joint costs 1, a contact 2, a press fit 3; a dead end off the route costs 2 and is left out. Feet and belts are excluded, and so are parts with no stiffness data, which carry their load rigidly.
    - On the probe that is the motor tower, the base's three tiles, the idler mount and its slider; with the strut, the rods too.

    The belt's tension alone is solved in both bounds:
    - Its slack is Σ F·δ / T (the length the frame's give takes up).
    - The rule fails when even rigid joints slacken it past the tensioner's take-up (the length change over its range), giving "the frame closes Xmm under 44.5N a span ...: the tensioner reaches only YN a span", where Y = T × take-up / slack. (The spec's "2 × closing" is the slack of two wraps closing straight at each other; Σ F·δ / T is the same where that holds and right where the pulls are not collinear.)
    - It warns `fixity-decides` when only pinned joints slacken it past the take-up.
    - Without a tensioner it reports the slack against a tooth's 2mm.
    - A frame it cannot model passes with the reason.

*Splitting (Task 9)*

26. **`fdm.split(part, at, *, seam="lap", screws=None, pitch=30*mm, overlap=None, fastener="nut_trap", extent=None, reason=None)`** is a kit call (`screws=None` is `M3_FLAT`).
    - Assigned as `self.base = fdm.split(...)`, it registers `self.base_0`, `self.base_1`, ... (`self.base[i]`, `.pieces`, `.seams`); cut on both axes, `self.base_0_0`, ... (`self.base[i, j]`, x index first).
    - The template is consumed (`Part._consumed_by`, which `_check_all_assigned` skips). A template already assigned or already split, and a piece of another split, are refused at the line (Fix C2).
    - A piece is a subclass of the template's class (its params; its placement; its seams as class state `fdm_split`, which the build cache keys and which marks a piece), its `build()` the template's plus datum-plane `Extrude` cuts and seam `Holes`. These are pure features: no kernel step.
    - Cuts lie square to a flat plate, along x, y or both in one call (Fix C2: splitting a piece again, the earlier way to cut both, failed on duplicate seam names, read the template's whole size and left the parent assigned; it is refused). Each piece is the template cut to its slab on each axis; a cut is a `Seam` per row (or column) of pieces it crosses, with its own screws. Where two cuts cross, the lap across x runs on through the crossing for the pieces before the y cut, and those after it stop short (a through cut of the crossing's square), so the four pieces meeting there share no volume and leave no gap.
    - The size comes from the template's recorded Boxes and Cylinders placed with `.at()`/`.at_each()`; else `extent=((x0, y0, z0), (x1, y1, z1))`, else `bad-feature-args` naming it.
    - The overlap is 3 x the thickness by default (the research's rule). Each cut needs half the overlap each side (plus a dovetail key's 2·d): cuts closer together or nearer the part's end are refused, naming the nearest plane that fits (Fix C2).
    - Each piece keeps one ply on all its seams: the lower when its index (both axes: i + j) is even; the others keep the upper plies and print upside down (`print_direction = (0, 0, -1)`), so every tongue lies on the bed.
    - Screws run in one row along the seam's middle, at least two, from 2·d in from its ends (off any crossing) at about `pitch`: through a countersink (flat heads) or counterbore (socket heads) in the upper ply into nut traps from below (or `fastener="insert"`, `M3_HEATSET`, refused when the ply is thinner than the insert's hole). A seam too short for two screws with their heads apart is refused. A socket head's counterbore floor, printed upside down, is a short bridge round its bore: `potential-overhang` is allowed on the seam's screws alone, with its span.
    - The kit chooses the stock length (`_fastening`; Task 9 replaced "the shortest whose tip passes the nut by a pitch", whose M3x10 stood out of a 10mm plate): the tip inside the plate and one pitch past its nut, the nut's pocket deepened (`Seam.pocket`) and the head sunk (`Seam.recess`) to leave equal walls over the nut and under the seat, the length leaving most; a plate too thin for any length to leave a `[fdm] min_wall` there is refused, naming the plate it needs (M3_FLAT and M3: 8.5mm; Fix C2). An insert's (`Seam.insert`) engages its length less 1mm without bottoming. Each seam's `screw_fits` is added automatically (`kits.fdm.seam_checks`, appended to the assembly's checks beside `auto_checks`, named "<name> seam <k>: screw_fits", both axes "<name> seam <k> (<piece>–<piece>): screw_fits").
    - "pins" adds a 3mm steel dowel pin's press bore (typical) between each pair of screws through each piece's ply. The pins locate the pieces; the frame model does not count them (no pin is a part, and a press fit in a print has no capacity data).
    - "dovetail" adds a dovetail key between each pair of screws: from the upper ply's end into a socket cut in the next piece's upper ply, its neck 2·d, its tail 3·d, 2·d long (a 1:4 flank, assumed), counterclockwise in plan.
    - Seam capacity is the screws' (§4) plus the shoulders' bearing, labelled "no seam test data: screws and bearing only".
    - The spec's `screws=M3` reads as a screw: `M3` gives counterbores, `M3_FLAT` (the default) countersinks.
27. **`aicad help fdm`** is a new topic (no fdm page exists): print direction, splitting and its seams, and the across-layer rule (`kits.fdm.fdm_text`, MCP `aicad://reference/fdm`).

*Reach and turns (Task 10)*

28. **`reach(..., without=[parts])`** leaves those children's bodies out of the tool's way (a cover off). **`at=any_of([pos, ...])`** passes a screw reachable in at least one position; the message names the position that clears each screw, and a screw blocked in every position fails, naming its block at the first position in full and its blocker at each other (Fix C2). A position where a belt cannot run clears nothing and is named; its failure is the check's only when no position can be measured. `without=` takes a part pattern (refused when it holds the target), `[]` as none, and a part left out does not seat a screw's head.
29. **`any_of`** is exported from `aicad` beside `reach`.
30. **Cold `turns`: a band's faces are not split** (Measured 8): `_Unit(built, divide=False)` for the bands `_Bands.placed` makes; rigid units unchanged. This replaces the spec's "cache split faces per unit across steps": rigid units are already split once per run, and the 17s was bands.

*Discovery (Task 11)*

31. **`aicad help structure`** (`aicad.structure.help.structure_text`, MCP `aicad://reference/structure`) covers loads, supports, paths and members, the bounds, validity and "needs FEA", allowables and their factors, joints, seams, the limits, and a worked tower-and-base example that its test builds. `help materials` gains the strength table with each source and specimen recipe.
32. **The skills fold the new rules into existing items**, since both skills have 12 items (the cap):
    - building-mechanisms' `load-path` becomes "holds(...) on each belt loop and on the heaviest load path passes, and belt_ok's frame rule; a load hangs from no screw in tension", with a recipe "A stiff belt loop" (the load path at the belt's height: the rods bearing on both towers, ribs);
    - designing-for-fdm's `layers` gains the across-layer rule ("a tab or lug that bends across its layers is the classic printed failure: holds checks it"), and `bed-face` gains `fdm.split` for a part larger than the bed.
33. **`examples/plotter_axis` gets `holds` on its belt loop.** Its base is plywood, which has no strength data (wood is out of scope, spec §8), so the loop is closed at the belt's height: the rods (244mm, from x −120 to 124) bear on the motor bridge's inner leg and the idler mount's pedestal (widened to 50mm). Prototyped while planning, it needed more than numbers:
    - the bridge and the mount are screwed down to the board (four M3 each from under the board into inserts), and the check is `holds(self.bridge, self.rods, self.mount, loads=self.belt, supports=Support(self.base))`: free-standing, they tip about the rods;
    - the bridge is ASA, printed on its side (`print_direction = (0, 1, 0)`), its legs 12mm and its plate 70mm: printed upright its legs bent across their layers at 4.85MPa over ASA's 3.28MPa, and PETG beside the motor warns `printed-near-heat`;
    - its pilot is `hole.bore(22 * mm, fit="slide")` (a teardrop on its side, as the probe's), and the mount's insert roofs are allowed as short bridges;
    - the mount is a solid block (L/d about 1): its `needs-fea` is allowed with that reason;
    - result: closing 0.16mm, the worst member at x0.17, belt_ok's frame rule passing with 0.32mm of slack; `tests/test_plotter_axis.py` passes.

*Codes and names*

34. **New codes.** `bad-load` and `structure-unsolved` (STOPPING: errors, the first raised at the line, both a failed check's code at measure time). `fixity-decides`, `needs-fea`, `capacity-unknown` and `printed-near-heat` (ALLOWABLE: a passing check's warning; the spec names `printed-near-heat`, and the other three are the warnings its §3 and §4 describe). Each goes in main spec §4.2 in the task that adds it.
35. **Exports.** `aicad` exports `holds`, `Load`, `Support` (from `aicad.structure`) and `any_of` (from `aicad.access`). `aicad.kits.fdm` exports `split`, `Split`, `Seam`, `fdm_text`. `aicad.structure` joins `tests/test_meta.py`'s `PURE` (its one edit: a new pure layer).

## File structure

- **Pure, new (`aicad.structure`):**
  - `src/aicad/structure/__init__.py`: the package; exports `Holds`, `Load`, `LoadError`, `Support`, `holds`, and `structure_text` from Task 11.
  - `src/aicad/structure/data.py`: the sourced numbers: printed materials and metals, the allowable's factors, safety factors, validity limits, fasteners' capacities.
  - `src/aicad/structure/sections.py`: `Section`, J by class, principal axes, the walls-plus-infill section, composites.
  - `src/aicad/structure/frame.py`: the solver.
  - `src/aicad/structure/holds.py`: `Load`, `Support`, `Holds`, `holds`, `LoadError`.
  - `src/aicad/structure/joints.py`: screws' shares and ratings, the tab.
  - `src/aicad/structure/help.py`: `structure_text`, `STRUCTURE_EXAMPLE`.
- **Pure, new kit:** `src/aicad/kits/fdm.py`: `split`, `Split`, `Seam`, `extent`, `seam_checks`, `fdm_text`.
- **Kernel, new:**
  - `src/aicad/kernel/sections.py`: breakpoints, stations, slicing into `Section`s.
  - `src/aicad/kernel/connections.py`: screws, contacts, press fits, joints; `Graph`, `graph`, `_GRAPHS`.
  - `src/aicad/kernel/members.py`: a part as beams; its axis, modulus and walls.
  - `src/aicad/kernel/loads.py`: forces from belts, weight, drives and Loads; carrying them to the path; supports.
  - `src/aicad/kernel/frame_model.py`: joints, bonds, supports; one frame per bound.
  - `src/aicad/kernel/structure.py`: cases, readings, the verdict, `measure_holds`; joint readings (Task 7); `frame_path`, `belt_frame` (Task 8).
- **Modified:**
  - `src/aicad/process.py`: `asa`, `pa`, `pa_wet`; `mechanical_of`; `service_temp_of`; `check_parts`.
  - `src/aicad/profile.py`: `walls`, `infill`, `safety`.
  - `src/aicad/core/part.py`: `service_temp`; `_consumed_by` in `_check_all_assigned`.
  - `src/aicad/core/graph.py`: `PART_ATTRIBUTES` and its `_WHY`.
  - `src/aicad/tree.py`: a kit's unplaced part.
  - `src/aicad/help_pages.py`: the strength table; the API's areas.
  - `src/aicad/checks.py`: `ScrewFits.load/shear/kind`.
  - `src/aicad/kernel/hole_checks.py`: `screw_fits`' ratings.
  - `src/aicad/kernel/measure.py`: `Holds` dispatch, `declared` passed down, `_GRAPHS`, a band's whole faces, the kit's seam checks.
  - `src/aicad/kits/mech/belt.py`: `tension=`.
  - `src/aicad/kits/mech/belt_checks.py`: `RULES` + `"frame"`.
  - `src/aicad/kits/mech/help.py` and `src/aicad/kits/mech/__init__.py`: the frame rule in `aicad help belts` and the kit's docstring.
  - `src/aicad/kernel/belt_checks.py`: `_frame`, `measure_belt_rule(node, decl, profile, declared, reader)`.
  - `src/aicad/access.py`: `without=`, `any_of`, `AnyOf`.
  - `src/aicad/kernel/access.py`: `without`, any-of poses.
  - `src/aicad/checks.py`: `Reach.without`.
  - `src/aicad/diagnostics.py`: the codes.
  - `src/aicad/__init__.py`: exports.
  - `src/aicad/cli.py` and `src/aicad/mcp_server.py`: `help structure`, `help fdm`.
  - `README.md`.
- **Skills:**
  - `src/aicad/skills/building-mechanisms/`: `SKILL.md`, `resources/decisions.md`, `resources/numbers.md`.
  - `src/aicad/skills/designing-for-fdm/`: `SKILL.md`, `resources/decisions.md`, `resources/numbers.md`.
  - `examples/plotter_axis/parts/axis.py`.
- **Docs:**
  - main spec `docs/superpowers/specs/2026-09-26-aicad-design.md`: §4.2 codes; §10 at the close.
  - `docs/superpowers/occt-issues.md`: OCCT-048 onward, only if found.
  - the roadmap, and the E1 spec's Outcome (Task 12).
- **Tests, new:**
  - `tests/structure/__init__.py`, `tests/structure/test_materials.py` (Task 1);
  - `test_sections.py` and `test_slicing.py` (2);
  - `test_frame.py` (3);
  - `test_members.py` (4);
  - `test_loads.py` (5);
  - `test_joints.py` (6);
  - `test_holds.py` (7);
  - `test_probe_frame.py` (7: the probe's loop);
  - `test_belt_frame.py` (8);
  - `test_split.py` (9);
  - `tests/reach/test_e1_reach.py` and `tests/mech/test_band_faces.py` (10);
  - `tests/test_e1_discovery.py` and `tests/skills/test_e1_recipes.py` (11);
  - `tests/fixtures/plotter_probe/` (Task 7: the probe's `parts/plotter.py` and `project.toml`, copied, with one class flag for the strutted variant).
- **Tests, edited:** listed in each task, with the reason.

## Global Constraints

From the spec (verbatim):

- "**Loads come from the model.** A belt's tension, a motor's drive force and the parts' weight are generated from `mech.Belt`, `drives` and `mass`. The agent declares only external loads, such as a pen pressing or a hand pushing."
- "**A frame model, not FEA.** Parts on a load path become beam members. Their section properties are computed by slicing the real solid. The frame is solved by the direct stiffness method. Every answer reports its validity: where a member is too stubby, a point lies within a joint's Saint-Venant zone, or a plate deflects past half its thickness, the check says "outside the beam model: needs FEA" rather than a number it can't stand behind."
- "**Bounds, not false precision.** Support and joint fixity are uncertain, so stiffness is reported as fixed and pinned bounds, and a verdict holds only when both bounds pass, or it names which assumption decides it."
- "**Printed parts are weak across layers.** Each member's stress is resolved against the part's `print_direction`. Across-layer stress is judged against the across-layer allowable, which is roughly 0.3–0.55 of in-plane strength from bond tests."
- "**Sourced or labelled,** as before. Safety factors are design choices, labelled as such and overridable, never presented as standards."
- Error codes: "`bad-load` (error, at the line): a load on no port, a path that isn't connected, a support on nothing." "`structure-unsolved` (error): a mechanism, not a structure (a singular frame), naming the free motion." "`printed-near-heat` (warning, allowable)."
- Out of scope (spec §8): FEA, meshing and solid elements; plate and shell analysis beyond Roark's; buckling beyond Euler/Johnson struts; dynamics, resonance and fatigue (fatigue noted, not checked); long-term creep beyond the 7-day clamp-loss data; CNC, sheet-metal and wood structures (only printed allowables are sourced; metals' E and yield are typical); a parameter-range check, kinematic option comparison, wiring.
- Success criteria (spec §9) are pinned by the tests in "Success criteria → their tests or evidence".

Project rules:

- **Purity.** `aicad.structure` (data, sections, frame, holds, joints, help), `aicad.kits.fdm`, `aicad.checks`, `aicad.access`, `aicad.process`, `aicad.profile` and `aicad.parts` are pure Python: they never import OCP or `aicad.kernel` (`tests/test_meta.py`'s `PURE`; Task 1 adds `"aicad.structure"` to it). numpy is allowed in the pure layers (a dependency). All geometry is the kernel's: slicing, contacts, rays, distances (`src/aicad/kernel/`).
- **Sourced or labelled.**
  - Every number a check uses is a `Sourced` value or a `Factor` on a `Source` in `aicad.structure.data` (kind `maker`, `public`, `standard` or `typical`), with its URL.
  - An assumed value's note begins "assumed:", a design choice's "design choice:".
  - A check's message or its record (`inputs`) names the source of every value it rests on.
  - No new number appears in a task without its entry in `data.py`, its label and its source. "The numbers" below lists them all.
- **Messages name the fix.** Every failure and warning says what to change ("stiffen the frame between the wraps (a path at the belt's height: the rods bearing on both towers, ribs)", "ABS or ASA, or keep it off the motor", "give supports=[Support(...)]"). A check's message names the rule's source.
- **One formatter.**
  - Forces print through `aicad.core.units.force_text`, and every other quantity in a record through `record_text` (three significant figures; the JSON keeps every digit). In the kernel that is `_n(newtons)` and `_mm(length)`, which wrap them.
  - Stresses print as `f"{sigma:.3g}MPa"`, rotations as `f"{rad:.2g} rad"`.
  - No new rounding helper.
- **Quantities.**
  - Lengths are `Quantity` in `mm`, forces `N`, torques `N·m`, stresses `"stress"` (MPa), masses `g`. Internals compute in floats (N, mm, MPa, rad).
  - A second moment (mm⁴) is a pure length⁴, which `Quantity` refuses, so it stays a float and prints as text.
  - Tests compare Quantities through their values with a tolerance (`assert q.value == pytest.approx(x)`, or `abs(q.value - x) < 1e-9`), never `==` on computed Quantities.
- **Old behaviour** is unchanged except where the spec changes it. Every edit to an existing test is listed in its task with its reason; no other existing test may change.
  - Pin edits that a task makes because it adds an entry to a registry or a set (the built-in materials' list, the unknown-material message's list, the belt_ok rule count, `PURE`, the API areas, the help topics, the reach declaration's fields) are pre-ratified when the task lists them.
  - **If a test outside the task's list fails, stop and report it: the change is wrong, not the test.**
- **Errors.**
  - Every refusal is an `AicadError` with a code, at the user's line (`caller_source()`), naming the fix. There are no stray built-in exceptions (`tests/test_errors.py`).
  - A pure declaration refuses at the line (`LoadError`, `bad-load`); a measured failure is a failed check with its code (`bad-load`, `structure-unsolved`).
  - Every new code goes in a set in `aicad.diagnostics` and in main spec §4.2, in the task that introduces it (`tests/test_meta.py`).
- **Interfaces.** The CLI and MCP give the same text; the reply schema stays 1; JSON keys are only added (a `CheckResult`'s `inputs` carry the records).
- **OCCT.** Run OpenCascade probes with `uv run python tools/quiet.py probe.py`. Every OpenCascade misbehaviour found gets an entry in `docs/superpowers/occt-issues.md` (next free ID: **OCCT-048**), with its Index row, in the same commit as its guard. Binding quirks are not misbehaviour: `Bnd_Box.Get()` does not convert in OCP, so use `CornerMin()`/`CornerMax()`.
- **TDD.** Each task writes its failing tests first, sees them fail, then implements, then sees them pass.
- **Tests.**
  - Run with `uv run pytest <files> -q`, naming each test file explicitly: no globs, no braces.
  - **Check the command's file list before running it.** In G2b a zsh glob that matched nothing emptied a pytest file list twice and started the full suite.
  - **No full-suite run inside a task**: the controller runs the only one, in Task 12, about 20 minutes. A task runs its own new test files plus the existing ones its "Files" list names.
  - Keep new tests fast: share built parts through module-scoped fixtures (`@pytest.fixture(scope="module")`). Build the probe fixture once per test file.
  - Never run two suites at once. Sweep stray python processes of your own afterwards (`pgrep -fl python`, kill only those you started).
- **Scratch Python** (a probe, a timing) runs as `uv run python tools/quiet.py <script>`, in your scratchpad, never in the repository.
- **Size caps.** Each `SKILL.md` stays at 130 lines or fewer and 12 Check items or fewer (`tests/test_skills.py`).
- **Commits.** Local only, never push, on branch `e1`. Every commit message ends with the line `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`.
- **Size.** Build the product; once a feature is correct and tested, stop. Evaluation is one after-probe session (Task 12), with no scored harness.

## Names used in every task

| name | where | task |
|---|---|---|
| `MPA`; `Factor(value, source)`; sources `PRUSAMENT_PLA`, `PRUSAMENT_PETG`, `POLYMAKER_PETG`, `BAMBU_PETG`, `BASF_PLA`, `POLYMAKER_ABS`, `POLYMAKER_ASA`, `POLYMAKER_COPA`, `CNC_HOOKS`, `AMZA`, `KRAWULSKI`, `GKOUGKOUSI`, `PROPOSAL`, `SAFETY`, `CNC_INSERTS`, `CNC_HOLES`, `CNC_PLA_SCREW`, `PEM_M3`, `PEM_M4`, `PEM_M6`, `SPIROL`, `TORQUE_CAPS`, `PRELOAD`, `SEAM`, `TIMOSHENKO`, `SAINT_VENANT`, `PLATES`, `MECHANICALC`, `PETERSON`, `ROARK`, `METALS`, `TEMP_SOURCE`, `STEPPER_SOURCE`; `Printed(name, e, e_ratio, s_xy, z_ratio, bond, k_across, s_c, hdt, tg, creep, mu)` `.s_z .compressive`; `PRINTED`, `Metal(name, e, yield_)`, `METAL`, `material(name)`; `K_ACROSS`, `K_OPEN`, `CREEP_ASSUMED`, `MU_ASSUMED`; `INFILL_E`, `INFILL_S`, `core_stiffness(infill)`, `infill_strength(infill)`; `TEMP_FULL`, `TEMP_NONE`, `NEAR_HEAT`, `STEPPER_TEMP`, `ROOM_TEMP`, `temperature_factor(printed, temp)`; `SF_SHORT`, `SF_SUSTAINED`, `KINDS`, `safety(kind, profile)`; `Allowable(value, strength, k_orient, k_infill, k_temp, sf, along)` `.text()`, `allowable(printed, along, kind, *, infill=1.0, temp=25.0, profile=None)`; `NU`, `KAPPA`, `SLENDER`, `STUBBY`, `LARGE_ROTATION`, `LARGE_DEFLECTION`, `PLATE_DEFLECTION`, `PLATE_RATIO`, `KT_HOLE`, `STEP_RATIO`, `K_FIXED_FREE`, `K_PINNED`, `strut_load(e, i_min, area, length, k, s_y)`; `PEM_M3_ABS`, `PRINTED_SHARE`, `Capacity(pull, source, strip, cap, cap_source, note)`, `capacity(kind, size, material, slot=False)`, `K_NUT`, `K_NUT_LOW`, `preload(torque_nm, d_mm, k=0.3)` | `aicad.structure.data` | 1 |
| `MATERIALS["asa"/"pa"/"pa_wet"]`; `mechanical_of(part, profile) -> (name, Printed | Metal | None)`; `service_temp_of(part, profile) -> Resolved` | `aicad.process` | 1 |
| `Profile.walls: int = 3`, `.infill: float = 0.4`, `.safety: tuple | None = None`; `[fdm] walls/infill/safety` | `aicad.profile` | 1 |
| `Part.service_temp: float | None = None`; `PART_ATTRIBUTES` + `"service_temp"` | `aicad.core.part`, `aicad.core.graph` | 1 |
| `strength_lines() -> list[str]` (appended to `materials_text()`) | `aicad.help_pages` | 1 |
| `THIN`, `GAP`; `roark_rectangle(a, b)`, `open_thin(perimeter, area)`, `bredt(area, enclosed, median)`, `round_j(d_out, d_in=0)`, `principal(S, n) -> (i1, i2, e1, e2)`, `about(S, n, axis)`; `Section(area, centre, normal, i1, i2, e1, e2, j, kind, area_eff, i1_eff, i2_eff, edge, holes, S, S_eff, hole_edge=())` `.extent(direction) .depth .box(a, b)`; `overlaps(s, t, axis)`, `effective(S, area, core, phi, centre)`, `torsion(kind, area, perimeter, i2, *, outer=None, enclosed=0, median=0, round_d=None)`, `make(...)`, `composite(sections, normal)` | `aicad.structure.sections` | 2 |
| `props(shape) -> (area, centre, S)`, `breakpoints(shape, axis)`, `stations(shape, axis, n=10) -> [(s, w)]`, `region(face, normal, walls_t, phi) -> Section`, `slice_regions(shape, axis, s, walls_t=0, phi=1) -> [Section]` | `aicad.kernel.sections` | 2 |
| `SINGULAR`; `Beam(i, j, E, G, A, Iy, Iz, J, Ay, Az, y, tag)`, `Tie(i, j, frame, held, one_way, arm, tag)`, `Frame(nodes, beams, ties)` `.node(p)`; `beam_local(...)`, `_axes(p, q, y) -> (L, R)`; `Solution(u, beam_ends, tie_forces, reactions, released)`; `Unsolved(mode)`; `solve(frame, fixed, loads, *, passes=8)` | `aicad.structure.frame` | 3 |
| `Screw(a, b, point, axis, screw, kind, slot, through, into)`, `Contact(a, b, centre, normal, area, faces)`, `Touch(a, b, point, axis)`, `Jointed(a, b, point)`, `Link(screws, contacts, touch, jointed)`; `screws(a, b)`, `contacts(a, b)`, `touch(a, b)`, `on_face(contact, point, axis)`; `Graph(node)` `.kids .link(a, b) .neighbours(a)`; `graph(node)`; `_GRAPHS` | `aicad.kernel.connections` | 4 |
| `SPAN_NODES`; `own_axes(b)`, `member_axis(b, points)`; `Group(s, w, section)`, `MemberBeam(beam, groups, h0, h1)`, `Member(name, built, axis, e, g, groups, nodes, beams, slices, chains)` `.length .nearest(frame, p) .attach(frame, p, tag)`; `build_member(frame, b, e, attach, *, walls_t, phi, axis, n)`; `member_modulus(data, part, profile, axis, built)`, `section_reduction(part, profile, data) -> (walls_t, phi)` | `aicad.kernel.members` | 4 |
| `WEIGHT = "weight"`, `SUPPORTS`; `LoadError` (`bad-load`); `Load(port, force, *, moment=None, kind="sustained")`; `Support(target, kind="fixed")`; `Holds(path, loads, supports, deflection)`; `holds(*path, loads=None, supports=None, deflection=None, name=None)` | `aicad.structure.holds` (and `aicad`) | 5 |
| `Belt(..., tension=None)` `.tension` | `aicad.kits.mech.belt` | 5 |
| `G_MM`; `Force(part, point, force, moment, kind, case, what)`, `Carried(holder, point, force, moment, via, of)`, `Held(holder, point, dofs, pinned_dofs, what, foot, frame)`; `child_of(node, part)`, `belt_forces(node, belt, tension, case)`, `weight_forces(node, reader, names, case)`, `drive_forces(node, decl, reader, case)`, `user_force(node, load, case)`, `entry(link)`, `carry(graph, force, path)`, `stands(graph, start, path)`, `held_at(graph, p, nb, what)`, `default_supports(graph, path)`, `neighbour_supports(graph, path)`, `balanced(forces)` | `aicad.kernel.loads` | 5 |
| `Share(tension, shear)`, `shares(points, force, moment, edge=None, lap=False)`, `Rating(use, governs, lines, unknown)`, `rate(share, *, kind, screw, into, through, case_kind, profile, t_through, t_into, slot=False, boss=1.0)`, `tab_stress(tension, lever, width, thickness)`; `JointReading`; `screw_fits(..., load=None, shear=None, kind="sustained")`; code `capacity-unknown` | `aicad.structure.joints`, `aicad.kernel.structure`, `aicad.checks` || 6 |
| `BOUNDS = ("rigid", "pinned")`, `LINE`; `Joint(a, b, screws, point, frame, pattern, contact, lap, lever, nodes, edge, plies)` `.held(bound) .name`; `Model(frame, members, joints, bonds, load_nodes, supports, spares, anchor, base_ties)` `.tied(bound, supports=True, extra=())`; `_group(screws, contacts)`, `_joint(a, b, screws, contact)`, `build_model(node, graph, path, profile, links, carried, held, spare=())` | `aicad.kernel.frame_model` || 7 |
| `Case`, `Station`, `Reading`, `Path`; `measure_holds(node, decl, profile, declared, reader)`, `verdict(...)`; codes `structure-unsolved`, `fixity-decides`, `needs-fea`, `printed-near-heat` | `aicad.kernel.structure`, `aicad.diagnostics` || 7 |
| `RULES` + `"frame"`; `frame_path(node, belt, profile, declared) -> (path, why, holds or None)`, `belt_frame(node, belt, profile, declared, reader) -> (path, readings, why)`; `measure_belt_rule(node, decl, profile=None, declared=(), reader=None)` | `aicad.kits.mech.belt_checks`, `aicad.kernel.structure`, `aicad.kernel.belt_checks` | 8 |
| `split(part, at, *, seam="lap", screws=None, pitch=30*mm, overlap=None, fastener="nut_trap", extent=None, reason=None)`, `Split(KitJoint)` `.pieces .seams [i] len`, `Seam(index, axis, at, z0, z1, overlap, kind, positions, screw, fastener, length)` `.mid`, `plate_extent(part, source)`, `seam_checks(part)`, `fdm_text()`, `KEY_NECK`, `KEY_TAIL`, `KEY_LENGTH`, `PIN`; `Part._consumed_by`; `FDM_URI = "aicad://reference/fdm"` | `aicad.kits.fdm`, `aicad.core.part`, `aicad.mcp_server` | 9 |
| `reach(..., without=None)`, `any_of(positions) -> AnyOf`, `AnyOf(moveds)` `.label`, `Reach.without`; `kernel.access._reach(node, decl, profile, only=None) -> (result, blocked labels or None, heads)`, `_any_of`, `_left_out`; `_Unit(built, divide=True)` | `aicad.access`, `aicad.checks`, `aicad.kernel.access`, `aicad.kernel.measure` | 10 |
| `structure_text()`, `STRUCTURE_EXAMPLE`, `STRUCTURE_URI = "aicad://reference/structure"` | `aicad.structure.help`, `aicad.mcp_server` | 11 |

## The numbers (shared by Tasks 1 to 9)

All in `aicad.structure.data`, each with its label and source; "notes" means the research notes, `docs/superpowers/research/research_notes/Frame strength for printed machines/`.

- **Printed materials** [maker unless named; `printed_material_properties.md` §1–4]. Each line gives E, then its Z share; σ_XY, then its Z share; compressive strength; HDT (0.45 MPa); Tg; a week's clamp left; μ against steel.
  - **PLA:** E 2300MPa (Prusament PLA), Z 0.92 (BASF Ultrafuse 2131/2308). σ_XY 51MPa (Prusament, yield), Z 0.61 (BASF 21.2/34.7). Compressive 78.06MPa [public: Amza 2021]. HDT 55°C (Prusament); Tg 61°C (BASF). Clamp left 0.9 [public: Amza, derived]. μ 0.215 [public: Gkougkousi 2024].
  - **PETG:** E 1500MPa (Prusament PETG), Z 0.77 (Bambu 1120/1460). σ_XY 47MPa (Prusament, yield), Z 0.81 (Bambu 39/48). Compressive 65.94MPa [public: Amza]. HDT 68°C (Prusament); Tg 68°C (Bambu DSC). Clamp left 0.8 [public: Amza]. μ 0.098 [public: Gkougkousi].
  - **ABS:** E 2246.6MPa, Z 0.93; σ_XY 33.4MPa, Z 0.89 (Polymaker PolyLite ABS). HDT 110°C [typical: CNC Kitchen, ASA "gives at 110"]. The rest none sourced.
  - **ASA:** E 2379MPa, Z 0.83; σ_XY 43.8MPa, Z 0.73 (Polymaker PolyLite ASA). HDT 110°C [typical: CNC Kitchen].
  - **PA (CoPA, dry):** E 2703MPa, Z 0.82; σ_XY 78.0MPa, Z 0.59; HDT 111°C; Tg 66°C (Polymaker PolyMide CoPA).
  - **PA wet (70% RH):** E 724MPa, Z 0.91; σ_XY 34.3MPa, Z 0.40; HDT 111°C; Tg 66°C (Polymaker CoPA).
  - **Bond-test bands, recorded, not computed with:**
    - PLA 0.33–0.55 [maker: Prusa interlayer 17MPa / 51; typical: CNC Kitchen hooks 55%];
    - PETG 0.38–0.46 [Prusa 18MPa / 47; CNC Kitchen 46%];
    - ABS and ASA 0.29 [typical: CNC Kitchen's ASA hook, no enclosure].
  - Densities [typical, assumed: the research gives none]: `asa` 1.07, `pa` and `pa_wet` 1.12 g/cm³.
- **The allowable** (`printed_material_properties.md` §5; the report's "composed allowable"): σ_allow = σ_XY × k_orient × k_infill × k_temp / SF [typical: assumed, the research's proposal].
  - k_orient: 1.0 along; across, the lower of 0.5 (built from the bond tests' 0.3–0.55) and the datasheet's Z share; 0.3 for ABS and ASA printed without an enclosure [typical: CNC Kitchen hooks 29%].
  - k_infill: Krawulski's printed-ASA strength share, 23.43, 26.37, 28.59, 34.09 and 43.56MPa at 20, 40, 60, 80 and 100% (0.54 at 20%: the research's ~0.55), linear between [public: Krawulski 2025].
  - k_temp: 1 at HDT − 30°C or below, linearly to 0 at HDT − 5°C or above [typical, assumed: the research's guesses: 1 at 23°C, about 0.5 for PETG at 50–60°C, 0 for PLA at 50°C or above]. `printed-near-heat` fires at HDT − 20°C (assumed). A part touching a stepper sits at 50°C [typical, assumed: the research's 40–60°C].
  - SF: 2.5 short, 4 sustained [typical, design choice: "SF 2–3 for static loads and 4 or more for a sustained load"; no published convention].
  - PETG sustained: 11.75MPa along, 5.875MPa across. PETG short: 18.8 along, 9.4 across.
- **Walls and infill** (`printed_material_properties.md` §3): core stiffness φ is Krawulski's ASA modulus share: 1046, 1084, 1234, 1553 and 1924MPa at 20, 40, 60, 80 and 100% (0.563 at 40%) [public]. Four 0.4mm walls round a 20 x 20 section carry 1 − (16.8/20)⁴ ≈ 0.50 of its bending stiffness [derived: the research].
- **The frame model** (`stiffness_without_fea.md`):
  - ν 0.3 and κ 5/6 [public: Timoshenko, Cowper's rectangle 0.833].
  - Validity limits [typical, the research's rules]:
    - L/d over 5 plain; 2 to 5 Timoshenko, "approximate"; under 2 "not a beam: needs FEA". The shear term adds 0.78(h/L)²: 3% at 5, 9% at 3, 20% at 2.
    - Saint-Venant zone: one section depth [public: JoVE].
    - Plate: w < t/2 [public: Wikipedia, Bending of plates].
    - Large deflection: a rotation over 0.1 rad or a sag over 10% of a member's length [typical, assumed].
  - Kt 3 at a hole [typical, assumed: the textbook value, not fetched; Peterson underpredicts shoulder fillets by 24%, Machine Design].
  - A step over 1.5x is an unrecognised notch [typical, assumed].
  - Struts [public: MechaniCalc]: Euler P_cr = π²EI/(KL)², Johnson below π√(2E/S_y); K 2.1 fixed-free, 1.0 pinned-pinned.
  - J [public: Roark via Wikipedia/MIT 16.20]:
    - rectangle ab³/3 − 0.21b⁴ + 0.0175b⁸/a⁴;
    - thin open Σbt³/3;
    - Bredt 4A_m²/∮ds/t;
    - round πd⁴/32.
  - Metals [typical: Engineering ToolBox]: steel 200GPa, 250MPa; stainless 316 193GPa, 205MPa; aluminium 6061 69GPa, 276MPa; brass 100GPa, 200MPa.
- **Fasteners** (`joints_in_printed_parts.md`):
  - **M3 heat-set insert:** PETG 1170N, insert spun at 3N·m [typical: CNC Kitchen, 4 perimeters 100% infill]; PLA 1400N, 3–4N·m [typical: CNC Kitchen, as-printed holes 3.6–4.0mm].
  - **Inserts in ABS and ASA:** PEM's moulded M3 680 and 730N (mean 705N), 1.6N·m; M4 963N, 4.1N·m; M6 2130N, 11.7N·m [maker: PEM], each × 0.7 for a print [maker: SPIROL, 70–80%].
  - **M4 and M6 in PLA or PETG:** the M3 figure × 963/705 and × 2130/705 [typical, derived: PEM's ratio].
  - **Direct M3 screw into a pilot:** PLA 1390N, PETG 1160N, stripping at about 1N·m [typical: CNC Kitchen].
  - **M3 nut trap (PETG):** 1630N loaded into solid material, 840N side-loaded (a slotted pocket), crushing at 2N·m [typical: CNC Kitchen]. Other materials take PETG's, assumed.
  - **Torque caps** [typical, assumed: the research's proposals]: insert 1.5N·m (ABS 0.8), direct screw 0.5, nut trap 1; M4 × 2.5 (PEM).
  - **Preload:** F = T/(K·d), K 0.3 [typical: Amza's; 0.2 for dry steel]. M3 at 1N·m gives 1111N (K 0.3) to 1667N (K 0.2).
  - **Bearing:** σ_c × area under the head, π/4(D_head² − D_hole²) [derived]. M3 socket over a 3.4mm hole in PLA: 14.7mm² × 78MPa ≈ 1.15kN. Shank bearing σ_c × d × t: M3 in 5mm PETG ≈ 1kN short-term.
  - **Slip:** μ × preload × creep [derived; "typical, against steel: no printed-on-printed figure"].
  - **Boss:** pull-out × 1 for a solid boss, walls ≥ a quarter of the hole (SPIROL: 1.5 to 2x the knurl), else × infill (SPIROL: linear in infill).
  - **Seams:** "no seam test data: screws and bearing only" [typical: the research]. A 3mm dowel pin [typical].
- **The probe's frame, by hand** (the report's table, for Task 7's test and the Outcome):
  - the base moment 12.1 N·m;
  - tower sway 0.34 (fixed) / 1.37mm (pinned);
  - closing about 54mm;
  - the seam's couple 2.4kN, 807N a screw;
  - the tabs 8–29MPa;
  - the X rods buckle at 3.8kN.

---
### Task 1: Printed materials, allowables, `[fdm]` walls, infill and safety, `service_temp` (model: sonnet)

**Files:**
- Create: `src/aicad/structure/__init__.py` (the package's docstring only; Task 5 adds exports), `src/aicad/structure/data.py`, `tests/structure/__init__.py` (empty), `tests/structure/test_materials.py`.
- Modify: `src/aicad/process.py` (`MATERIALS` + `asa`, `pa`, `pa_wet`; `mechanical_of`, `_temp_ok`, `service_temp_of`; `check_parts`), `src/aicad/profile.py` (`walls`, `infill`, `safety` fields, validators, `_parse_safety`, the `[fdm]` key parsing), `src/aicad/core/part.py` (`Part.service_temp`), `src/aicad/core/graph.py` (`PART_ATTRIBUTES`, `_WHY["service_temp"]`), `src/aicad/help_pages.py` (`strength_lines()` appended to `materials_text()`).
- Modify (tests): `tests/test_meta.py` (`PURE` gains `"aicad.structure"`: a new pure layer), `tests/test_process.py` (`test_the_builtin_materials`' set gains `"asa", "pa", "pa_wet"`; `test_an_unknown_material_stops_the_build_listing_the_known_ones`' expected prefix becomes `"unknown material 'unobtainium' (materials: abs, aluminium_6061, asa, brass, default, fr4, gt2_belt, nylon, oak, "`: the list gains `asa`). Both pre-ratified (a material set's entries).

**Interfaces:**
- *Consumes:* `aicad.cards._core.Source`, `Sourced`, `sourced`; `aicad.core.units.Quantity`; `aicad.process.material_of`, `_declared`, `_origin`, `_setter_source`, `Resolved`.
- *Produces:* everything in "Names used in every task" for Task 1. `Profile.walls`, `.infill`, `.safety` are read through the profile's recording hook, so a part's cache key holds them (nothing to do: every field is).

- [ ] **Step 1: Write the failing tests.** `tests/structure/__init__.py` empty; `tests/structure/test_materials.py`:

```python
"""Printed materials, allowables and the [fdm] keys (E1 Task 1, spec §1, §9.1): PETG's E and strengths from the
datasheet table, the sustained allowable along (~12MPa) and across (~6MPa) the layers, the lower across-layer share
governing, the infill and heat factors, the profile's walls, infill and safety, service_temp."""
import pytest

from aicad import Box, Part, build, mm
from aicad.core.units import Quantity
from aicad.process import MATERIALS, mechanical_of, service_temp_of
from aicad.profile import Profile, ProfileError, load_profile
from aicad.structure import data as d

MPA = Quantity(1.0, "stress")


def test_petg_from_the_datasheet_table():
    p = d.PRINTED["petg"]
    assert p.e == 1500 * MPA and p.e.source.kind == "maker" and "Prusament PETG" in p.e.source.title
    assert p.s_xy == 47 * MPA and p.z_ratio.value == 0.81 and "Bambu" in p.z_ratio.source.title
    assert abs(p.s_z.value - 23.5) < 1e-9  # 47 x min(0.5, 0.81)
    assert p.s_c.value == pytest.approx(65.94) and p.s_c.source.kind == "public"  # Amza, peer-reviewed
    assert p.hdt.value == 68 and p.creep.value == 0.8 and p.mu.value == pytest.approx(0.098)


def test_the_petg_sustained_allowable_is_about_12_along_and_6_across():
    along = d.allowable(d.PRINTED["petg"], True, "sustained")
    across = d.allowable(d.PRINTED["petg"], False, "sustained")
    assert along.value.value == pytest.approx(11.75) and across.value.value == pytest.approx(5.875)
    assert along.sf.value == 4 and "design choice" in along.sf.source.note
    assert across.k_orient.value == 0.5 and "assumed" in across.k_orient.source.note
    assert along.text() == "11.8MPa (47MPa x 1 along the layers x 1 infill x 1 heat / 4)"
    assert d.allowable(d.PRINTED["petg"], True, "short").value.value == pytest.approx(18.8)


def test_the_lower_across_layer_share_governs():
    wet = d.allowable(d.PRINTED["pa_wet"], False, "sustained")  # the datasheet's Z 0.40 under the proposal's 0.5
    assert wet.k_orient.value == 0.40 and wet.value.value == pytest.approx(34.3 * 0.40 / 4)
    abs_ = d.allowable(d.PRINTED["abs"], False, "sustained")  # unenclosed ABS/ASA: CNC Kitchen's 0.3
    assert abs_.k_orient.value == 0.3


def test_infill_and_heat_factors():
    assert d.core_stiffness(0.4).value == pytest.approx(1084 / 1924)
    assert d.infill_strength(0.2).value == pytest.approx(23.43 / 43.56)  # ~0.54 at 20% (the research's 0.55)
    petg, pla = d.PRINTED["petg"], d.PRINTED["pla"]
    assert d.temperature_factor(petg, 25).value == 1.0
    assert d.temperature_factor(pla, 50).value == 0.0  # PLA at 50°C: do not use
    assert d.temperature_factor(petg, 50).value == pytest.approx(0.52)  # ~0.5 at 50–60°C
    assert "assumed" in d.temperature_factor(petg, 50).source.note


def test_struts_buckle_by_euler_and_johnson():
    import math

    rod = d.strut_load(200000, math.pi * 8 ** 4 / 64, math.pi * 16, 324, d.K_PINNED.value, 250)
    assert rod == pytest.approx(3781, rel=1e-3)  # the research's 324mm X rod: 3.8kN
    stocky = d.strut_load(1500, 10 * 10 ** 3 / 12, 100, 20, 1.0, 47)  # a 10mm PETG square, 20mm long: Johnson
    assert 0.9 * 4700 < stocky < 4700 and d.K_FIXED_FREE.value == 2.1 and d.K_PINNED.source.kind == "public"


def test_new_materials_and_the_lookup():
    assert MATERIALS["asa"] == 1.07 and MATERIALS["pa"] == 1.12 and MATERIALS["pa_wet"] == 1.12
    assert d.material("steel").e.value == 200000 and d.material("plywood") is None

    class Printed(Part):
        material = "petg"

        def build(self):
            self.body = Box(10 * mm, 10 * mm, 10 * mm)

    result = build(Printed())
    name, data = mechanical_of(result.built.part, result.profile)
    assert name == "petg" and data is d.PRINTED["petg"]


def test_service_temp():
    class Warm(Part):
        service_temp = 50

        def build(self):
            self.body = Box(10 * mm, 10 * mm, 10 * mm)

    class Cold(Part):
        def build(self):
            self.body = Box(10 * mm, 10 * mm, 10 * mm)

    assert service_temp_of(Warm(), Profile()).value == 50.0
    assert service_temp_of(Cold(), Profile()).value == 25.0

    class Bad(Part):
        service_temp = "hot"

        def build(self):
            self.body = Box(10 * mm, 10 * mm, 10 * mm)

    [diag] = build(Bad()).diagnostics
    assert diag.code == "bad-profile" and "service_temp" in diag.message and "°C" in diag.message


def test_the_fdm_keys(tmp_path):
    toml = tmp_path / "project.toml"
    toml.write_text('[fdm]\nwalls = 4\ninfill = 1.0\nsafety = { short = 2, sustained = 3 }\n')
    p = load_profile(toml)
    assert (p.walls, p.infill, p.safety) == (4, 1.0, (2.0, 3.0))
    toml.write_text("[fdm]\nsafety = 3\n")
    assert load_profile(toml).safety == (3.0, 3.0)
    assert (Profile().walls, Profile().infill, Profile().safety) == (3, 0.4, None)
    assert d.safety("sustained", load_profile(toml)).value == 3.0
    for bad, words in (("walls = 0", "whole number"), ("infill = 1.5", "at most 1"), ("safety = 0.5", "1 or more"),
                       ("safety = { short = 2 }", "short = 2.5, sustained = 4")):
        toml.write_text(f"[fdm]\n{bad}\n")
        with pytest.raises(ProfileError, match=words):
            load_profile(toml)


def test_help_materials_has_the_strength_table():
    from aicad.help_pages import materials_text

    text = materials_text()
    assert "  petg  1.27g/cm³" in text.splitlines()  # the density lines unchanged (D1's pin)
    assert "  petg  1500MPa  x0.77  47MPa  23.5MPa (x0.5)  65.94MPa  68°C  0.8" in text
    assert "Prusament PETG technical data sheet" in text and "Amza et al." in text
    assert "11.8MPa along the layers, 5.88MPa across" in text
```

- [ ] **Step 2: Run them to see them fail.**

Run: `uv run pytest tests/structure/test_materials.py -q`
Expected: FAIL, `ModuleNotFoundError: No module named 'aicad.structure'`.

- [ ] **Step 3: The package and the data.** `src/aicad/structure/__init__.py`:

```python
"""Frame strength for printed machines (E1): loads and supports (`Load`, `Support`), the load-path check `holds`,
the printed materials' allowables (`data`), section properties (`sections`) and the frame solver (`frame`); the
kernel measures them (`aicad.kernel.structure`). `aicad help structure` explains it all.

Pure Python: never imports OCP or `aicad.kernel`."""
```

`src/aicad/structure/data.py` (every number from "The numbers"; Tasks 2 to 9 read the frame-model, fastener and seam constants from here, so it is whole now):

```python
"""Frame strength's sourced data (E1 spec §1, §4): printed materials' stiffness, strength by orientation, heat and
creep; metals' stiffness and yield; the factors an allowable is composed of; the safety factors (design choices); the
frame model's validity limits; the fasteners' capacities in printed parts. Every value is a `Sourced` value or a
`Factor` on a `Source`: `maker` (a technical data sheet, printed specimens: Prusament, Polymaker, Bambu, BASF; PEM,
SPIROL), `public` (peer-reviewed: Amza 2021, Krawulski 2025, Gkougkousi 2024, Dogan 2022, Ahn 2002), `typical`
(community tests: CNC Kitchen, Prusa's blog; the research's own proposals, their notes beginning "assumed:" or
"design choice:"). A material without a table entry has no allowable: `holds` names the ones that do.

The numbers come from docs/superpowers/research/research_notes/Frame strength for printed machines/
(printed_material_properties.md, joints_in_printed_parts.md, stiffness_without_fea.md) and its report, retrieved
2026-10-11.

Pure Python: never imports OCP or `aicad.kernel`."""
import math
from dataclasses import dataclass

from aicad.cards._core import Source, Sourced, sourced
from aicad.core.units import Quantity

MPA = Quantity(1.0, "stress")  # 1 MPa = 1 N/mm²


@dataclass(frozen=True)
class Factor:
    """A sourced plain number (a ratio, a factor, a coefficient)."""

    value: float
    source: Source


# --- sources ---------------------------------------------------------------------------------------------------------

PRUSAMENT_PLA = Source("Prusament PLA technical data sheet v1.1 (2022)", "tensile, flexural, HDT; ISO 527-1",
                       "maker", url="https://www.matterhackers.com/r/xFvGl8",
                       note="i3 MK3, 0.2mm layers, 2 perimeters, 0 top/bottom, 100% rectilinear infill; its 'vertical' "
                            "bars are printed on edge (XZ), still loaded in the layer plane")
PRUSAMENT_PETG = Source("Prusament PETG technical data sheet v1.1 (2022)", "tensile, HDT; ISO 527-1", "maker",
                        url="https://www.3dprintergear.com.au/assets/files/technical-data-sheet%20(1).pdf",
                        note="i3 MK3, 0.2mm layers, 2 perimeters, 0 top/bottom, 100% rectilinear infill")
POLYMAKER_PETG = Source("Polymaker PolyLite PETG technical data sheet", "tensile XY and Z (ISO 527)", "maker",
                        url="https://wiki.polymaker.com/polymaker-products/more-about-our-products/documents/"
                            "technical-data-sheets/petg-pet/polylite-tm-petg",
                        note="100% infill, 2 walls, 3 top/bottom, fan off")
BAMBU_PETG = Source("Bambu PETG Basic technical data sheet v2.0", "tensile XY and Z, DSC (ISO 527)", "maker",
                    url="https://www.additive-x.com/shop/mpattachments/file/viewonline/id/580/product_id/2330",
                    note="100% infill, annealed and dried 65°C/8h before testing")
BASF_PLA = Source("BASF Ultrafuse PLA technical data sheet v4.3 (2020)", "tensile XY and ZX, Tg (ISO 527, "
                  "ISO 11357-2)", "maker",
                  url="https://info.sculpteo.com/hubfs/Material%20documentation/Big%20Rep%20PLA/"
                      "Ultrafuse_PLA_TDS_EN_v4.3.pdf", note="specimen infill not stated")
POLYMAKER_ABS = Source("Polymaker PolyLite ABS technical data sheet V5.5", "tensile XY and Z", "maker",
                       url="https://polymaker.com/wp-content/uploads/lana-downloads/PolyLite-ABS_TDS_EN_V5.5.pdf",
                       note="values from the indexed sheet; specimen settings not retrieved")
POLYMAKER_ASA = Source("Polymaker PolyLite ASA technical data sheet V5.4", "tensile XY and Z", "maker",
                       url="https://polymaker.com/wp-content/uploads/lana-downloads/PolyLite_ASA_TDS_EN_V5.4.pdf",
                       note="values from the indexed sheet; specimen settings not retrieved")
POLYMAKER_COPA = Source("Polymaker PolyMide CoPA technical data sheet V5.5 (2026)", "tensile XY and Z, dry and "
                        "conditioned 70% RH; HDT; DSC", "maker",
                        url="https://polymaker.com/wp-content/uploads/lana-downloads/"
                            "TDS_Polymaker_PolyMide-CoPA_V5.5_2026-01-06_EN.pdf",
                        note="100% infill, 2 shells, 3 top/bottom, fan off")
CNC_HOOKS = Source("CNC Kitchen, Comparing PLA, PETG & ASA", "hooks printed upright vs flat: 55%, 46%, 29% (ASA, "
                   "no enclosure)", "typical", url="https://cnckitchen.com/blog/comparing-pla-petg-amp-asa-feat-prusament",
                   note="community test; ASA 'gives' at 110°C, fails at 120°C")
AMZA = Source("Amza et al., Polymers 13:4132 (2021)", "15mm cubes in compression along Z; an M6 bolted joint's "
              "7-day clamp loss", "public", url="https://pmc.ncbi.nlm.nih.gov/articles/PMC8659210/",
              note="peer-reviewed; 100% grid infill, 2 contours, 0.2mm layers; one week-long M6 test")
KRAWULSKI = Source("Krawulski et al., Sci. J. Gdynia Maritime Univ. 136 (2025)", "printed ASA, honeycomb infill: "
                   "E and strength at 20/40/60/80/100%", "public",
                   url="https://sjgmu.umg.edu.pl/index.php/sjgmu/article/download/506/362/1250",
                   note="peer-reviewed; whole specimens (walls and infill), wall count not stated")
GKOUGKOUSI = Source("Gkougkousi et al., Materials 17:1215 (2024)", "ball-on-disk friction of printed surfaces",
                    "public", url="https://pmc.ncbi.nlm.nih.gov/articles/PMC10933746/",
                    note="peer-reviewed; against a steel ball: no printed-on-printed figure exists")
RESEARCH = "docs/superpowers/research/reports/Frame strength for printed machines.md"
PROPOSAL = Source("E1 research: Frame strength for printed machines", "σ_allow = σ_XY × k_orient × k_infill × "
                  "k_temp / SF", "typical", url=RESEARCH,
                  note="assumed: the research's proposal built from the data above; no standards body publishes FDM "
                       "allowables")
SAFETY = Source("E1 research: Frame strength for printed machines", "safety factors", "typical", url=RESEARCH,
                note="design choice: SF 2 to 3 for static loads, 4 or more for a sustained load (belt tension, "
                     "weight); no published convention for printed parts")
CNC_INSERTS = Source("CNC Kitchen, Helicoils vs Threaded Inserts vs Embedded Nuts", "M3 in PETG, 4 perimeters, 100% "
                     "infill: insert 1.17kN / 3N·m, direct screw 1.16kN / 1N·m, nut trap 1.63kN (bottom) and 0.84kN "
                     "(side) / 2N·m", "typical",
                     url="https://www.cnckitchen.com/blog/helicoils-threaded-insets-and-embedded-nuts-in-3d-prints-"
                         "strength-amp-strength-assessment", note="community test, about 3 samples per point")
CNC_HOLES = Source("CNC Kitchen, Are Our Heat-Set Insert Datasheets Wrong?", "M3 inserts in PLA, as-printed holes of "
                   "3.6 to 4.0mm: about 1.4kN", "typical",
                   url="https://www.cnckitchen.com/blog/are-our-heat-set-insert-datasheets-wrong",
                   note="community test; printed holes come out about 0.25mm small")
CNC_PLA_SCREW = Source("CNC Kitchen, Threaded Inserts Cheap vs Expensive", "M3 screw straight into a 2.7mm hole in "
                       "PLA: 1.39kN, about 1N·m", "typical",
                       url="https://www.cnckitchen.com/blog/threaded-inserts-for-3d-prints-cheap-vs-expensive",
                       note="community test")
PEM_M3 = Source("PEM ISB-M3 and IUTA-M3 heat-set inserts", "in moulded ABS: 680 and 730N, 1.6N·m", "maker",
                url="https://www.pemnet.com/de/products/product-finder/isb-m3/", note="moulded test sheets, not prints")
PEM_M4 = Source("PEM IUTFC-M4 heat-set insert", "in moulded ABS: 963N, 4.1N·m", "maker",
                url="https://stageaws.pemnet.com/products/product-finder/iutfc-m4/", note="moulded, not printed")
PEM_M6 = Source("PEM IUTF series", "M6 in moulded ABS: 2130N, 11.7N·m", "maker",
                url="https://www.pemnet.com/products/product-finder/iutfa-024/", note="moulded, not printed")
SPIROL = Source("SPIROL, How to Select a Threaded Insert for Your 3D Printed Assembly", "printed parts carry 70 to "
                "80% of the moulded figure; performance rises linearly with infill; a solid boss 1.5 to 2x the knurl",
                "maker", url="https://www.spirol.com/assets/files/inserts-for-3d-printed-assemblies-us.pdf")
TORQUE_CAPS = Source("E1 research: Frame strength for printed machines", "torque caps about half the measured strip "
                     "or torque-out", "typical", url=RESEARCH,
                     note="assumed: the research's proposals (insert 1.5N·m, direct screw 0.5, nut trap 1, insert in "
                          "ABS 0.8; M4 by PEM's 2.5x)")
PRELOAD = Source("F = T / (K·d)", "the nut factor K, 0.2 dry steel to 0.3 (Amza's choice)", "typical",
                 note="general bolting practice, as the research applies it")
SEAM = Source("E1 research: Frame strength for printed machines", "seams", "typical", url=RESEARCH,
              note="no seam test data: screws and bearing only (Prusa's single-sample glue test and an abstract on "
                   "interlocking teeth are all the data there is)")
TIMOSHENKO = Source("Timoshenko–Ehrenfest beam theory", "δ = PL³/3EI + PL/κGA; κ 5/6 for a rectangle (Cowper)",
                    "public", url="https://en.wikipedia.org/wiki/Timoshenko%E2%80%93Ehrenfest_beam_theory")
SAINT_VENANT = Source("Saint-Venant's principle", "beam stresses unreliable within about one section depth of a "
                      "load, support or joint", "public", url="https://www.jove.com/science-education/15604/"
                      "saint-venant-s-principle")
PLATES = Source("Bending of plates", "small-deflection theory while w < t/2", "public",
                url="https://en.wikipedia.org/wiki/Bending_of_plates")
MECHANICALC = Source("MechaniCalc, Column Buckling", "Euler above π√(2E/S_y), Johnson below; K 2.1 fixed-free, 1.0 "
                     "pinned-pinned (recommended)", "public", url="https://mechanicalc.com/reference/column-buckling")
PETERSON = Source("Peterson's stress concentration factors", "a small round hole in a wide plate: Kt 3", "typical",
                  url="https://www.machinedesign.com/3d-printing-cad/fea-and-simulation/article/21832451/"
                      "shoulderfillet-stresses-finesse",
                  note="assumed: the textbook value, not fetched by the research; Peterson's charts underpredict "
                       "shoulder fillets by 24% against refined FEA")
ROARK = Source("Roark's Formulas for Stress and Strain", "torsion constants: a rectangle ab³/3 − 0.21b⁴ + "
               "0.0175b⁸/a⁴; a thin open wall Σbt³/3; a thin closed cell 4A_m²/∮ds/t (Bredt)", "public",
               url="https://en.wikipedia.org/wiki/Torsion_constant",
               note="the research's search summary printed the rectangle's last sign as −; Roark's form gives + (a "
                    "square's J 0.1406a⁴)")
METALS = Source("Engineering ToolBox", "Young's modulus and yield of common metals", "typical",
                url="https://www.engineeringtoolbox.com/young-modulus-d_417.html",
                note="typical values; a rod or extrusion's datasheet replaces them")


# --- printed materials ------------------------------------------------------------------------------------------------


@dataclass(frozen=True)
class Printed:
    """A printed material's data (spec §1): `e` its in-plane modulus and `e_ratio` the across-layer one's share (the
    lowest datasheet's: stiffness barely depends on direction); `s_xy` its in-plane tensile strength, `z_ratio` the
    datasheets' lowest across-layer share, `bond` the bond tests' band (record only), `k_across` the orientation
    factor across layers (the research's proposal); `s_c` its compressive strength (None: none sourced, its `s_xy`
    stands in); `hdt` its heat deflection temperature (°C, 0.45 MPa), `tg` its glass transition (°C, None: none
    sourced); `creep` the share of a bolted joint's clamp left after a week (None: none sourced); `mu` its friction
    against steel (None: none sourced); `infill_k` the share of an insert's or a pilot's pull-out a wall-only boss
    keeps (SPIROL: linear in infill)."""

    name: str
    e: Sourced
    e_ratio: Factor
    s_xy: Sourced
    z_ratio: Factor
    bond: tuple
    k_across: Factor
    s_c: Sourced | None
    hdt: Factor
    tg: Factor | None
    creep: Factor | None
    mu: Factor | None

    @property
    def s_z(self) -> Quantity:
        """The across-layer strength: σ_XY × the lower of `k_across` and the datasheets' `z_ratio` (spec §1: the
        lower governs)."""
        return self.s_xy * min(self.k_across.value, self.z_ratio.value)

    @property
    def compressive(self) -> Quantity:
        """Its compressive strength, else its in-plane tensile strength (conservative: none sourced)."""
        return self.s_c if self.s_c is not None else self.s_xy


def _f(v: float, source: Source) -> Factor:
    return Factor(v, source)


K_ACROSS = _f(0.5, PROPOSAL)  # across the layers (bond tests 0.3–0.55 of in-plane)
K_OPEN = _f(0.3, CNC_HOOKS)  # ABS and ASA printed without an enclosure (CNC Kitchen's ASA hook, 29%)

PRINTED = {
    "pla": Printed("pla", sourced(2300 * MPA, PRUSAMENT_PLA), _f(0.92, BASF_PLA), sourced(51 * MPA, PRUSAMENT_PLA),
                   _f(0.61, BASF_PLA), (0.33, 0.55), K_ACROSS, sourced(78.06 * MPA, AMZA), _f(55.0, PRUSAMENT_PLA),
                   _f(61.0, BASF_PLA), _f(0.9, AMZA), _f(0.215, GKOUGKOUSI)),
    "petg": Printed("petg", sourced(1500 * MPA, PRUSAMENT_PETG), _f(0.77, BAMBU_PETG),
                    sourced(47 * MPA, PRUSAMENT_PETG), _f(0.81, BAMBU_PETG), (0.38, 0.46), K_ACROSS,
                    sourced(65.94 * MPA, AMZA), _f(68.0, PRUSAMENT_PETG), _f(68.0, BAMBU_PETG), _f(0.8, AMZA),
                    _f(0.098, GKOUGKOUSI)),
    "abs": Printed("abs", sourced(2246.6 * MPA, POLYMAKER_ABS), _f(0.93, POLYMAKER_ABS),
                   sourced(33.4 * MPA, POLYMAKER_ABS), _f(0.89, POLYMAKER_ABS), (0.29, 0.29), K_OPEN, None,
                   _f(110.0, CNC_HOOKS), None, None, None),
    "asa": Printed("asa", sourced(2379 * MPA, POLYMAKER_ASA), _f(0.83, POLYMAKER_ASA),
                   sourced(43.8 * MPA, POLYMAKER_ASA), _f(0.73, POLYMAKER_ASA), (0.29, 0.29), K_OPEN, None,
                   _f(110.0, CNC_HOOKS), None, None, None),
    "pa": Printed("pa", sourced(2703 * MPA, POLYMAKER_COPA), _f(0.82, POLYMAKER_COPA),
                  sourced(78.0 * MPA, POLYMAKER_COPA), _f(0.59, POLYMAKER_COPA), (), K_ACROSS, None,
                  _f(111.0, POLYMAKER_COPA), _f(66.0, POLYMAKER_COPA), None, None),
    "pa_wet": Printed("pa_wet", sourced(724 * MPA, POLYMAKER_COPA), _f(0.91, POLYMAKER_COPA),
                      sourced(34.3 * MPA, POLYMAKER_COPA), _f(0.40, POLYMAKER_COPA), (), K_ACROSS, None,
                      _f(111.0, POLYMAKER_COPA), _f(66.0, POLYMAKER_COPA), None, None),
}

CREEP_ASSUMED = _f(0.8, Source("E1 research", "a bolted joint's clamp left after a week", "typical", url=RESEARCH,
                               note="assumed: PETG's 0.8 for a material with no creep data (Amza tested PLA and PETG "
                                    "only)"))
MU_ASSUMED = _f(0.1, Source("E1 research", "friction against steel", "typical", url=RESEARCH,
                            note="assumed: PETG's 0.1 for a material with no figure"))


@dataclass(frozen=True)
class Metal:
    """A metal on a frame's path (a steel rod, an aluminium extrusion): `e` and `yield_`, typical."""

    name: str
    e: Sourced
    yield_: Sourced


METAL = {
    "steel": Metal("steel", sourced(200000 * MPA, METALS), sourced(250 * MPA, METALS)),
    "stainless_316": Metal("stainless_316", sourced(193000 * MPA, METALS), sourced(205 * MPA, METALS)),
    "aluminium_6061": Metal("aluminium_6061", sourced(69000 * MPA, METALS), sourced(276 * MPA, METALS)),
    "brass": Metal("brass", sourced(100000 * MPA, METALS), sourced(200 * MPA, METALS)),
}


def material(name: str):
    """The `Printed` or `Metal` entry named `name`, or None (no stiffness or strength data)."""
    return PRINTED.get(name) or METAL.get(name)


# --- the allowable's factors -----------------------------------------------------------------------------------------

# Krawulski's printed ASA (honeycomb): modulus and strength at 20/40/60/80/100% infill, as shares of 100%'s
INFILL_E = ((0.2, 1046 / 1924), (0.4, 1084 / 1924), (0.6, 1234 / 1924), (0.8, 1553 / 1924), (1.0, 1.0))
INFILL_S = ((0.2, 23.43 / 43.56), (0.4, 26.37 / 43.56), (0.6, 28.59 / 43.56), (0.8, 34.09 / 43.56), (1.0, 1.0))


def _interp(table, x: float) -> float:
    if x <= table[0][0]:
        return table[0][1] * max(x, 0.0) / table[0][0]  # to zero at no infill (below the data: assumed linear)
    for (x0, y0), (x1, y1) in zip(table, table[1:]):
        if x <= x1:
            return y0 + (y1 - y0) * (x - x0) / (x1 - x0)
    return 1.0


def core_stiffness(infill: float) -> Factor:
    """φ(ρ): the infill core's stiffness share (spec §1: the ASA infill curve, applied to the core under the walls)."""
    return Factor(_interp(INFILL_E, infill), KRAWULSKI)


def infill_strength(infill: float) -> Factor:
    """k_infill: a section's strength share at `infill` (Krawulski's ASA, whole specimens; ~0.54 at 20%)."""
    return Factor(_interp(INFILL_S, infill), KRAWULSKI)


TEMP_FULL = 30.0  # °C below HDT: k_temp 1 at or below HDT − 30
TEMP_NONE = 5.0  # °C below HDT: k_temp 0 at or above HDT − 5
NEAR_HEAT = 20.0  # °C below HDT: printed-near-heat at or above HDT − 20
STEPPER_TEMP = 50.0  # °C: a part touching a stepper's case (the research's 40–60°C, its middle)
ROOM_TEMP = 25.0
TEMP_SOURCE = Source("E1 research: Frame strength for printed machines", "k_temp", "typical", url=RESEARCH,
                     note="assumed: the research's guesses (1 at 23°C, about 0.5 for PETG at 50–60°C, 0 for PLA at "
                          "50°C or above) read as a ramp from HDT − 30°C to HDT − 5°C; PLA next to a motor is a known "
                          "failure; Dogan 2022: every printed specimen but PC broke at 60°C in 3h")
STEPPER_SOURCE = Source("E1 research: Frame strength for printed machines", "a stepper's case runs 40–60°C",
                        "typical", url=RESEARCH, note="assumed: 50°C, the middle")


def temperature_factor(printed: Printed, temp: float) -> Factor:
    """k_temp at `temp` °C: 1 up to HDT − 30, falling linearly to 0 at HDT − 5 (assumed)."""
    full, none = printed.hdt.value - TEMP_FULL, printed.hdt.value - TEMP_NONE
    k = 1.0 if temp <= full else 0.0 if temp >= none else (none - temp) / (none - full)
    return Factor(k, TEMP_SOURCE)


SF_SHORT = _f(2.5, SAFETY)
SF_SUSTAINED = _f(4.0, SAFETY)
KINDS = ("sustained", "short")


@dataclass(frozen=True)
class Allowable:
    """An allowable stress and its terms (spec §1): `value` = σ × k_orient × k_infill × k_temp / SF, each term with
    its source, and `along` (in the layers) or across."""

    value: Quantity
    strength: Quantity
    k_orient: Factor
    k_infill: Factor
    k_temp: Factor
    sf: Factor
    along: bool

    def text(self) -> str:
        """`5.88MPa (47MPa x 0.5 across the layers x 1 x 1 / 4)`."""
        where = "along the layers" if self.along else "across the layers"
        return (f"{self.value.value:.3g}MPa ({self.strength.value:g}MPa x {self.k_orient.value:g} {where} x "
                f"{self.k_infill.value:.2g} infill x {self.k_temp.value:.2g} heat / {self.sf.value:g})")


def safety(kind: str, profile=None) -> Factor:
    """The safety factor for a `kind` of load: `[fdm] safety` when the project sets it, else 2.5 short, 4 sustained
    (design choices)."""
    if profile is not None and profile.safety is not None:
        value = profile.safety[0 if kind == "short" else 1]
        return Factor(value, Source("project.toml", "[fdm] safety", "typical", note="declared"))
    return SF_SHORT if kind == "short" else SF_SUSTAINED


def allowable(printed: Printed, along: bool, kind: str, *, infill: float = 1.0, temp: float = ROOM_TEMP,
              profile=None) -> Allowable:
    """The allowable stress of `printed` for a stress along (or across) its layers under a `kind` of load ("short" or
    "sustained"), at `infill` (1.0: the walls carry the stress, the effective section has counted the infill) and
    `temp` °C."""
    k_orient = _f(1.0, PROPOSAL) if along else (printed.k_across if printed.k_across.value <= printed.z_ratio.value
                                                else printed.z_ratio)
    k_infill = infill_strength(infill) if infill < 1.0 else _f(1.0, KRAWULSKI)
    k_temp = temperature_factor(printed, temp)
    sf = safety(kind, profile)
    value = printed.s_xy * k_orient.value * k_infill.value * k_temp.value / sf.value
    return Allowable(value, printed.s_xy, k_orient, k_infill, k_temp, sf, along)


# --- the frame model -------------------------------------------------------------------------------------------------

NU = _f(0.3, TIMOSHENKO)  # Poisson's ratio (the research's; printed polymers 0.3–0.4)
KAPPA = _f(5 / 6, TIMOSHENKO)  # shear coefficient
SLENDER = _f(5.0, Source("E1 research: Frame strength for printed machines", "L/d over 5: plain beam theory; 2 to 5: "
                         "Timoshenko, approximate; under 2: not a beam", "typical", url=RESEARCH,
                         note="the shear term adds about 0.78(h/L)²: 3% at L/h 5, 9% at 3, 20% at 2"))
STUBBY = _f(2.0, SLENDER.source)
LARGE_ROTATION = _f(0.1, Source("E1 research", "linear theory's validity", "typical", url=RESEARCH,
                                note="assumed: a rotation over 0.1 rad (5.7deg) or a deflection over 10% of a "
                                     "member's length is outside small-deflection theory"))
LARGE_DEFLECTION = _f(0.1, LARGE_ROTATION.source)
PLATE_DEFLECTION = _f(0.5, PLATES)  # a plate's deflection over half its thickness
PLATE_RATIO = 5.0  # a section wider than 5x its depth is a plate (assumed)
KT_HOLE = _f(3.0, PETERSON)
STEP_RATIO = 1.5  # a section changing more than 1.5x between stations: a step, an unrecognised notch (assumed)
K_FIXED_FREE = _f(2.1, MECHANICALC)
K_PINNED = _f(1.0, MECHANICALC)


def strut_load(e: float, i_min: float, area: float, length: float, k: float, s_y: float) -> float:
    """The axial load a strut buckles at (N; MPa, mm⁴, mm², mm): Euler's π²EI/(KL)² at a slenderness KL/r at or over
    the transition π√(2E/S_y), Johnson's A·(S_y − (S_y·KL/r)²/(4π²E)) below it (MechaniCalc). The research's 324mm,
    8mm steel X rod pinned at both ends: 3.78kN."""
    r = math.sqrt(i_min / area)
    slender = k * length / r
    if slender >= math.pi * math.sqrt(2 * e / s_y):
        return math.pi ** 2 * e * i_min / (k * length) ** 2
    return area * (s_y - (s_y * slender) ** 2 / (4 * math.pi ** 2 * e))


# --- fasteners in printed parts ---------------------------------------------------------------------------------------

PEM_M3_ABS = 705.0  # N: PEM's two M3 inserts in moulded ABS, 680 and 730 (their mean scales M4 and M6)
PRINTED_SHARE = _f(0.7, SPIROL)  # a printed part carries 70–80% of the moulded figure: the low end


@dataclass(frozen=True)
class Capacity:
    """A fastener's pull-out (`pull`, N, None: no data) and its source, the torque that strips it (`strip`, N·m) and
    the cap the research proposes (`cap`, N·m), each sourced; `note` names what it rests on."""

    pull: float | None
    source: Source
    strip: float | None
    cap: float | None
    cap_source: Source
    note: str = ""


def _scaled(m3: float, ratio: float, source: Source, what: str) -> tuple[float, Source]:
    return m3 * ratio, Source(source.title, f"{source.where}; {what} by PEM's ratio to M3", "typical",
                              url=source.url, note="derived: the research scales M4 by PEM's 963/705 and M6 by "
                                                   "2130/705 (moulded ABS)")


def capacity(kind: str, size: str, material: str, slot: bool = False) -> Capacity:
    """A fastener's pull-out in a printed `material` (spec §4): `kind` "insert", "pilot" (a screw straight into a
    pilot), "nut_trap" (a side pocket when `slot`) or "tapped"; `size` "M3", "M4", ... Measured M3 values (CNC
    Kitchen) where they exist; M4 and M6 inserts by PEM's moulded ratios (×0.7 for prints, SPIROL); ABS and ASA from
    PEM's moulded figures ×0.7; anything else `pull` None (capacity unknown)."""
    caps = {"insert": 1.5, "pilot": 0.5, "nut_trap": 1.0, "tapped": None}
    cap = caps.get(kind)
    if kind == "insert" and material in ("abs", "asa"):
        cap = 0.8
    if size == "M4" and cap is not None:
        cap *= 2.5
    none = Capacity(None, SPIROL, None, cap, TORQUE_CAPS, f"no pull-out data for an {size} {kind} in {material}")
    if kind == "insert":
        if material in ("abs", "asa"):
            base = {"M3": PEM_M3_ABS, "M4": 963.0, "M6": 2130.0}.get(size)
            if base is None:
                return none
            src = {"M3": PEM_M3, "M4": PEM_M4, "M6": PEM_M6}[size]
            return Capacity(base * PRINTED_SHARE.value, src, 1.6 if size == "M3" else None, cap, TORQUE_CAPS,
                            f"PEM's moulded figure x{PRINTED_SHARE.value:g} for a print (SPIROL)")
        m3 = {"pla": (1400.0, CNC_HOLES, 3.0), "petg": (1170.0, CNC_INSERTS, 3.0)}.get(material)
        if m3 is None:
            return none
        if size == "M3":
            return Capacity(m3[0], m3[1], m3[2], cap, TORQUE_CAPS)
        if size in ("M4", "M6"):
            ratio = (963.0 if size == "M4" else 2130.0) / PEM_M3_ABS
            pull, src = _scaled(m3[0], ratio, m3[1], size)
            return Capacity(pull, src, None, cap, TORQUE_CAPS, "scaled from M3")
        return none
    if kind == "pilot" and size == "M3":
        found = {"pla": (1390.0, CNC_PLA_SCREW), "petg": (1160.0, CNC_INSERTS)}.get(material)
        return none if found is None else Capacity(found[0], found[1], 1.0, cap, TORQUE_CAPS,
                                                   "its thread strips at about 1N·m: size the torque")
    if kind == "nut_trap" and size == "M3":
        pull = 840.0 if slot else 1630.0
        note = ("a side pocket: the load pulls the nut toward its open slot" if slot else
                "a pocket loaded into solid material") + ("" if material == "petg" else "; PETG's figure (assumed)")
        return Capacity(pull, CNC_INSERTS, 2.0, cap, TORQUE_CAPS, note)
    return none


K_NUT = _f(0.3, PRELOAD)  # Amza's; 0.2 for dry steel gives more preload (less conservative for slip)
K_NUT_LOW = _f(0.2, PRELOAD)


def preload(torque_nm: float, d_mm: float, k: float = K_NUT.value) -> float:
    """F = T / (K·d), in N, for `torque_nm` N·m on a screw of `d_mm`."""
    return torque_nm * 1000 / (k * d_mm)
```

- [ ] **Step 4: Materials and the service temperature (`src/aicad/process.py`).** In `MATERIALS`, after `"abs": 1.04,`:

```python
    # E1: printed ASA and PolyMide CoPA (dry, and conditioned at 70% RH), typical (assumed: no density in the research's
    # sources; makers list about 1.07 and 1.12)
    "asa": 1.07,
    "pa": 1.12,
    "pa_wet": 1.12,
```

Before `def check_parts(`:

```python
def mechanical_of(part, profile):
    """`(name, data)`: `part`'s effective material and its stiffness and strength (`aicad.structure.data.Printed` or
    `Metal`), or `(name, None)` when aicad has none for it (E1)."""
    from aicad.structure.data import material

    name = material_of(part, profile).value
    return name, material(name) if isinstance(name, str) else None


def _temp_ok(value: object) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value) and -50 <= value <= 300


def service_temp_of(part, profile) -> Resolved:
    """`part`'s service temperature in °C (E1 spec §1): its class's `service_temp`, else its nearest ancestor's, else
    25°C (`"project"`: aicad's default). A value that is not a number from -50 to 300 is `bad-profile` at the class
    line that set it."""
    value, where = _declared(part, "service_temp")
    if where is None:
        return Resolved(25.0, "project")
    if not _temp_ok(value):
        raise AicadError(f"service_temp is the part's temperature in use, in °C, a number like 50 (beside a stepper's "
                         f"40-60°C case), got {_shown(value) if isinstance(value, str) else repr(value)}",
                         path=where.path, source=_setter_source(where, "service_temp"), code="bad-profile")
    return Resolved(float(value), _origin(part, where))
```

and in `check_parts`, after `print_direction_of(root, profile)`, add `service_temp_of(root, profile)`. Add to the module docstring, after the print-direction paragraph: "**Mechanical data and service temperature** (E1): `mechanical_of` reads a material's stiffness and strength (`aicad.structure.data`); `service_temp_of` a part's `service_temp` (°C, a class attribute, inherited; 25°C by default), `bad-profile` when it is not a number from -50 to 300."

`src/aicad/core/part.py`, after `print_direction: tuple | None = None` in `class Part`:

```python
    # E1: the part's temperature in use, °C (a number), as `aicad.process.service_temp_of` reads it; None defers to the
    # nearest ancestor, then 25°C
    service_temp: float | None = None
```

`src/aicad/core/graph.py`: `PART_ATTRIBUTES = frozenset({"process", "material", "print_direction", "service_temp"})`, and after `_WHY["print_direction"] = ...`:

```python
_WHY["service_temp"] = ("it is the part's temperature in use (E1): set it as a class attribute in °C, "
                        "e.g. service_temp = 50", "my_service_temp")
```

- [ ] **Step 5: The `[fdm]` keys (`src/aicad/profile.py`).** In `Profile`, after `nut_allowance`:

```python
    # E1: `[fdm] walls`, the perimeters a slicer lays round every section (a count), `[fdm] infill`, the core's density
    # (0 to 1), and `[fdm] safety`, the safety factors (short, sustained) or None for E1's design choices (2.5, 4):
    # `aicad.structure` reads them (the walls-plus-infill section, the allowable)
    walls: int = 3
    infill: float = 0.4
    safety: tuple | None = None
```

In `__post_init__`, after the `nut_allowance` check:

```python
        for key, problem in (("walls", _bad_walls(get("walls"))), ("infill", _bad_infill(get("infill"))),
                             ("safety", _bad_safety(get("safety")))):
            if problem is not None:
                raise ProfileError(problem, path=f"fdm.{key}")
```

Before `def _unknown_process(`:

```python
def _bad_walls(walls: object) -> str | None:
    """Why `walls` is not a wall count (a whole number, 1 or more), or None (E1)."""
    if isinstance(walls, int) and not isinstance(walls, bool) and walls >= 1:
        return None
    return f"walls is how many perimeters the slicer lays, a whole number like 3, got {walls!r}"


def _bad_infill(infill: object) -> str | None:
    """Why `infill` is not an infill density (a number over 0, at most 1), or None (E1)."""
    if isinstance(infill, (int, float)) and not isinstance(infill, bool) and 0 < infill <= 1 and math.isfinite(infill):
        return None
    return f"infill is the core's density, a number over 0 and at most 1 like 0.4 (40%), got {infill!r}"


def _bad_safety(safety: object) -> str | None:
    """Why `safety` is not a pair of safety factors (short, sustained), each 1 or more, or None (E1)."""
    if safety is None:
        return None
    if (isinstance(safety, tuple) and len(safety) == 2
            and all(isinstance(v, (int, float)) and not isinstance(v, bool) and v >= 1 and math.isfinite(v)
                    for v in safety)):
        return None
    return (f"safety is a factor of 1 or more for both kinds of load (safety = 3), or one each (safety = {{ short = "
            f"2.5, sustained = 4 }}), got {safety!r}")
```

In `load_profile`'s `[fdm]` loop, after the `build_volume` branch:

```python
        elif key in ("walls", "infill"):
            problem = (_bad_walls if key == "walls" else _bad_infill)(raw)
            if problem is not None:
                raise _bad(filename, where, problem)
            kwargs[key] = raw
        elif key == "safety":
            kwargs[key] = _parse_safety(raw, filename, where)
```

and before `def _parse_density(`:

```python
def _parse_safety(raw: object, filename: str, key: str) -> tuple:
    """`safety = 3` (both kinds of load) or `safety = { short = 2.5, sustained = 4 }` as (short, sustained) (E1)."""
    if isinstance(raw, dict):
        unknown = set(raw) - {"short", "sustained"}
        if unknown or len(raw) != 2:
            raise _bad(filename, key, f"expected {{ short = 2.5, sustained = 4 }}, got {raw!r}")
        value = (raw["short"], raw["sustained"])
    else:
        value = (raw, raw)
    problem = _bad_safety(value)
    if problem is not None:
        raise _bad(filename, key, problem)
    return tuple(float(v) for v in value)
```

(`_KNOWN_PRINTER_KEYS` is every `Profile` field less the excluded ones, so the three keys are known without an edit.) Add to the module docstring's `[fdm]` line: "walls (a count, 3), infill (0 to 1, 0.4) and safety (a factor, or { short, sustained }; E1)".

- [ ] **Step 6: `help materials` (`src/aicad/help_pages.py`).** In `materials_text()`, before `return "\n".join(lines)`, add `lines += ["", *strength_lines()]`, and after the function:

```python
def strength_lines() -> list[str]:
    """E1: the printed materials' stiffness and strength, as `holds` reads them, each value with its source and
    specimen recipe; the metals' typical E and yield; how an allowable is composed."""
    from aicad.structure import data as d

    out = ["Strength (aicad help structure; holds reads these): printed specimens, 100% infill, as the makers test them",
           "  material  E  across-layer E  in-plane strength  across the layers  compressive  HDT  week's clamp left"]
    for p in d.PRINTED.values():
        comp = f"{p.s_c.value:g}MPa" if p.s_c is not None else f"none sourced ({p.s_xy.value:g}MPa stands in)"
        creep = f"{p.creep.value:g}" if p.creep is not None else f"none sourced ({d.CREEP_ASSUMED.value:g} assumed)"
        out.append(f"  {p.name}  {p.e.value:g}MPa  x{p.e_ratio.value:g}  {p.s_xy.value:g}MPa  {p.s_z.value:.3g}MPa "
                   f"(x{min(p.k_across.value, p.z_ratio.value):g})  {comp}  {p.hdt.value:g}°C  {creep}")
    out.append("  sources:")
    seen = []
    for p in d.PRINTED.values():
        for src in (p.e.source, p.e_ratio.source, p.s_xy.source, p.z_ratio.source, p.k_across.source,
                    *((p.s_c.source,) if p.s_c is not None else ()), p.hdt.source):
            if src not in seen:
                seen.append(src)
    out += [f"    {src} ({src.kind}{': ' + src.note if src.note else ''})" for src in seen]
    out.append("  metals on a path (typical, Engineering ToolBox: a datasheet replaces them): " + ", ".join(
        f"{m.name} E {m.e.value / 1000:g}GPa, yield {m.yield_.value:g}MPa" for m in d.METAL.values()))
    out += ["  allowable = in-plane strength x k_orient (1 along the layers; 0.5 across, 0.3 ABS/ASA unenclosed; the "
            "datasheet's Z share when lower) x k_infill x k_temp / SF (2.5 short, 4 sustained: design choices; "
            "[fdm] safety overrides)",
            "  PETG, sustained: 11.8MPa along the layers, 5.88MPa across (aicad help structure)"]
    return out
```

- [ ] **Step 7: The pins.** `tests/test_meta.py`: `PURE` gains `"aicad.structure"`. `tests/test_process.py`: the two edits listed under Files.

- [ ] **Step 8: Run them to see them pass.**

Run: `uv run pytest tests/structure/test_materials.py tests/test_process.py tests/test_profile.py tests/test_meta.py tests/test_d1_discovery.py -q`
Expected: all pass (`test_meta`'s §4.2 pin waits for no code here: Task 1 adds none).

- [ ] **Step 9: Commit.**

```bash
git add src/aicad/structure/__init__.py src/aicad/structure/data.py src/aicad/process.py src/aicad/profile.py \
  src/aicad/core/part.py src/aicad/core/graph.py src/aicad/help_pages.py tests/structure/__init__.py \
  tests/structure/test_materials.py tests/test_meta.py tests/test_process.py
git commit -m "E1 Task 1: printed materials' stiffness and strength by orientation, the composed allowable, [fdm] walls/infill/safety, service_temp, help materials' strength table

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

---
### Task 2: Section math and slicing (model: opus)

**Files:**
- Create: `src/aicad/structure/sections.py` (pure), `src/aicad/kernel/sections.py` (OCP), `tests/structure/test_sections.py`, `tests/structure/test_slicing.py`.

**Interfaces:**
- *Consumes:* `aicad.kernel.faces.edges_of`, `faces_of`, `vertices_of`; OCP (`BRepAlgoAPI_Common`, `BRepGProp`, `BRepOffsetAPI_MakeOffset`, `BRepClass_FaceClassifier`, `BRepBndLib`).
- *Produces:* the Task 2 rows of "Names used in every task". `Section` is what every later task reads: `area`, `centre` (world), `normal`, `i1 ≥ i2` and their in-plane axes `e1`, `e2`, `j`, `kind` ("round", "solid", "open", "closed", "composite"), the effective `area_eff`, `i1_eff`, `i2_eff` (walls plus infill), `edge` and `hole_edge` (boundary points in (e1, e2) from the centre), `S`/`S_eff` (the 3x3 second-moment tensors). `slice_regions(shape, axis, s, walls_t, phi)` gives one `Section` per region of the plane `axis · x = s`.

Decisions 8, 9, 10 (sections), and Measured 4, 5 hold the why. Second moments are floats (Measured 9).

- [ ] **Step 1: Write the failing tests.** `tests/structure/test_sections.py`:

```python
"""Section properties (E1 Task 2, spec §3, §9.1): a rectangle's J by Roark, the classes' torsion constants, principal
axes, the walls-plus-infill section, composites."""
import math

import numpy as np
import pytest

from aicad.structure.sections import bredt, composite, effective, make, open_thin, principal, roark_rectangle, round_j


def test_a_rectangles_j_by_roark():
    assert roark_rectangle(20, 10) == pytest.approx(20 * 1000 / 3 - 0.21 * 1e4 + 0.0175 * 1e8 / 20 ** 4)
    assert roark_rectangle(20, 10) == pytest.approx(0.229 * 20 * 10 ** 3, rel=2e-3)  # the series' β at 2:1
    assert roark_rectangle(10, 10) == pytest.approx(0.1406 * 10 ** 4, rel=2e-3)  # a square's exact 0.1406a⁴
    assert roark_rectangle(10, 20) == roark_rectangle(20, 10)


def test_the_other_classes():
    assert round_j(8) == pytest.approx(math.pi * 8 ** 4 / 32)
    assert round_j(10, 8) == pytest.approx(math.pi * (10 ** 4 - 8 ** 4) / 32)
    assert open_thin(2 * (50 + 1), 50) == pytest.approx(51 * (50 / 51) ** 3 / 3)  # a 50 x 1 strip: bt³/3
    assert bredt(76, 19 * 19, 76) == pytest.approx(4 * 361 ** 2 * 76 / 76 ** 2)  # a 20 x 20 x 1 tube: 6859


def _rect_S(b, h):
    """S = ∫ r rᵀ dA of a b (x) by h (y) rectangle about its centre."""
    return np.diag([h * b ** 3 / 12, b * h ** 3 / 12, 0.0])


def test_principal_axes_of_a_rectangle():
    i1, i2, e1, e2 = principal(_rect_S(20, 10), (0, 0, 1))
    assert i1 == pytest.approx(10 * 20 ** 3 / 12) and i2 == pytest.approx(20 * 10 ** 3 / 12)
    assert abs(np.dot(e1, (0, 1, 0))) == pytest.approx(1)  # i1 is about the axis across the 20mm width
    assert abs(np.dot(e2, (1, 0, 0))) == pytest.approx(1)


def test_four_walls_carry_half_a_20mm_squares_bending_stiffness():
    """The research: four 0.4mm walls round a 20 x 20 section carry 1 − (16.8/20)⁴ ≈ 0.50 of its solid stiffness."""
    S = _rect_S(20, 20)
    core = [(16.8 ** 2, (0, 0, 0), _rect_S(16.8, 16.8), 1.0)]
    area, S_eff = effective(S, 400.0, core, 0.0, (0, 0, 0))
    assert S_eff[1, 1] / S[1, 1] == pytest.approx(1 - (16.8 / 20) ** 4) and S_eff[1, 1] / S[1, 1] == pytest.approx(
        0.50, abs=0.01)
    area, S_eff = effective(S, 400.0, core, 0.563, (0, 0, 0))  # 40% infill: the core at φ 0.563
    assert S_eff[1, 1] / S[1, 1] == pytest.approx(0.502 + 0.563 * (16.8 / 20) ** 4, abs=1e-3)
    assert effective(S, 400.0, [], 0.5, (0, 0, 0))[0] == 400.0  # no core: all walls


def test_a_composite_of_two_bars_is_one_section_about_their_joint_centroid():
    a = make(100, (-10, 0, 0), (0, 0, 1), _rect_S(10, 10), "solid", 1406.0, 100, _rect_S(10, 10),
             [(-15, -5, 0), (-5, 5, 0)], 0)
    b = make(100, (10, 0, 0), (0, 0, 1), _rect_S(10, 10), "solid", 1406.0, 100, _rect_S(10, 10),
             [(5, -5, 0), (15, 5, 0)], 0)
    c = composite([a, b], (0, 0, 1))
    assert c.area == 200 and c.centre == pytest.approx((0, 0, 0)) and c.kind == "composite"
    assert c.i1 == pytest.approx(2 * (10 ** 4 / 12 + 100 * 10 ** 2))  # parallel axes
    assert c.j == pytest.approx(2 * 1406.0) and c.holes == 1
    assert c.extent((1, 0, 0)) == pytest.approx(30)
```

`tests/structure/test_slicing.py`:

```python
"""Slicing a placed part (E1 Task 2, spec §3): exact integrals of a slice against the textbook values, the classes,
the walls and infill, stations at every step of a box-built part."""
import math

import pytest

from aicad import Box, Cylinder, Holes, Part, build, mm
from aicad.kernel.sections import breakpoints, slice_regions, stations


def _shape(part):
    result = build(part)
    assert result.ok, result
    return result.built.shape


class Bar(Part):
    process = "fdm"
    material = "petg"

    def build(self):
        self.body = Box(20 * mm, 10 * mm, 100 * mm)


class Tube(Part):
    def build(self):
        self.body = Box(20 * mm, 20 * mm, 50 * mm)
        self.bore = Holes(18 * mm).through(self.body.top)


class Rod(Part):
    def build(self):
        self.body = Cylinder(4 * mm, 50 * mm)


class Step(Part):
    """A 40 x 40 x 10 foot under a 10 x 10 x 60 post: a step."""

    def build(self):
        self.foot = Box(40 * mm, 40 * mm, 10 * mm)
        self.post = Box(10 * mm, 10 * mm, 60 * mm).at(0 * mm, 0 * mm, 10 * mm)


def test_a_bars_slice_is_exact():
    [s] = slice_regions(_shape(Bar()), (0, 0, 1), 50.0)
    assert s.area == pytest.approx(200) and s.centre == pytest.approx((0, 0, 50))
    assert s.i1 == pytest.approx(10 * 20 ** 3 / 12) and s.i2 == pytest.approx(20 * 10 ** 3 / 12)
    assert s.kind == "solid" and s.j == pytest.approx(20 * 1000 / 3 - 0.21e4 + 0.0175e8 / 20 ** 4)
    assert s.extent((1, 0, 0)) == pytest.approx(20) and s.extent((0, 1, 0)) == pytest.approx(10)
    assert s.area_eff == s.area and s.holes == 0


def test_walls_and_infill_reduce_the_section():
    [s] = slice_regions(_shape(Bar()), (0, 0, 1), 50.0, walls_t=1.2, phi=0.563)
    core = (20 - 2.4) * (10 - 2.4)
    assert s.area_eff == pytest.approx(200 - (1 - 0.563) * core, rel=1e-6)
    assert s.i1_eff == pytest.approx(10 * 20 ** 3 / 12 - (1 - 0.563) * 7.6 * 17.6 ** 3 / 12, rel=1e-6)
    [tube] = slice_regions(_shape(Tube()), (0, 0, 1), 25.0, walls_t=1.2, phi=0.563)
    assert tube.area - 15 < tube.area_eff < tube.area - 5  # its 1mm sides are all walls: a core only in its corners
    [thin] = slice_regions(_shape(Tube()), (0, 0, 1), 25.0, walls_t=6.0, phi=0.563)
    assert thin.area_eff == pytest.approx(thin.area)  # walls thicker than the section: no core


def test_a_tube_is_closed_and_a_rod_round():
    [t] = slice_regions(_shape(Tube()), (0, 0, 1), 25.0)
    assert t.kind == "closed" and t.holes == 1
    # Bredt's thin square tube, 20 x 20 outside, round 18 hole: about 4·A_m²·A/L_m²
    assert t.j < 22500 and t.j > 5000
    [r] = slice_regions(_shape(Rod()), (0, 0, 1), 25.0)
    assert r.kind == "round" and r.j == pytest.approx(math.pi * 8 ** 4 / 32, rel=1e-6)


def test_every_step_has_a_station():
    shape = _shape(Step())
    assert breakpoints(shape, (0, 0, 1)) == pytest.approx([0.0, 10.0, 70.0])
    found = stations(shape, (0, 0, 1), 10)
    assert any(0 < s < 10 for s, _ in found) and sum(w for _, w in found) == pytest.approx(70)
    assert max(w for _, w in found) <= 7.0 + 1e-9
    [foot] = slice_regions(shape, (0, 0, 1), 5.0)
    [post] = slice_regions(shape, (0, 0, 1), 40.0)
    assert foot.area == pytest.approx(1600) and post.area == pytest.approx(100)
```

- [ ] **Step 2: Run them to see them fail.**

Run: `uv run pytest tests/structure/test_sections.py tests/structure/test_slicing.py -q`
Expected: FAIL, `ModuleNotFoundError: No module named 'aicad.structure.sections'`.

- [ ] **Step 3: The pure section math.** `src/aicad/structure/sections.py`:

```python
"""Section properties (E1 spec §3): a slice's region as a frame member reads it. Its area, centroid and second
moments come from the kernel's exact face integration (`aicad.kernel.sections`); here are the principal axes, the
torsion constant by the slice's class (Roark's rectangle for a solid, Σbt³/3 for a thin open wall, Bredt for a
closed cell, πd⁴/32 for a round), the walls-plus-infill effective section (spec §1: E·I_eff = E·(I − (1 − φ)·I_core),
the core the region inside the walls) and several regions of one station taken as one (a member a hole splits for a
moment). mm, mm², mm⁴. Pure: numpy only."""
import math
from dataclasses import dataclass

import numpy as np

THIN = 30.0  # a single-loop region with perimeter²/area over this is a thin open wall (a 4:1 rectangle is 25, 10:1 48.4)


def roark_rectangle(a: float, b: float) -> float:
    """J of a solid a x b rectangle (Roark: ab³/3 − 0.21b⁴ + 0.0175b⁸/a⁴, a the long side; a square's 0.1406a⁴)."""
    a, b = max(a, b), min(a, b)
    return a * b ** 3 / 3 - 0.21 * b ** 4 + 0.0175 * b ** 8 / a ** 4


def open_thin(perimeter: float, area: float) -> float:
    """J of a thin open wall: Σbt³/3, with the median length U = P/2 and t = A/U."""
    u = perimeter / 2
    return u * (area / u) ** 3 / 3


def bredt(area: float, enclosed: float, median: float) -> float:
    """J of a thin closed cell (Bredt): 4·A_m²/∮ds/t, the wall t = A/L_m: 4·A_m²·A/L_m²."""
    return 4 * enclosed ** 2 * area / median ** 2


def round_j(d_out: float, d_in: float = 0.0) -> float:
    """J of a round bar or tube: π(D⁴ − d⁴)/32 (exact: only for a circle is J the polar moment)."""
    return math.pi * (d_out ** 4 - d_in ** 4) / 32


def _basis(n) -> tuple[np.ndarray, np.ndarray]:
    n = np.asarray(n, float) / np.linalg.norm(n)
    a = np.cross(n, (1.0, 0.0, 0.0) if abs(n[0]) < 0.9 else (0.0, 1.0, 0.0))
    a /= np.linalg.norm(a)
    return a, np.cross(n, a)


def principal(S, n) -> tuple[float, float, tuple, tuple]:
    """`(i1, i2, e1, e2)` of a planar region with S = ∫ r rᵀ dA about its centroid and unit normal `n`: i1 ≥ i2 its
    principal second moments, i1 about the axis e1 (bending about e1 strains along e2, the deeper direction)."""
    S = np.asarray(S, float)
    a, b = _basis(n)
    M = np.array([[a @ S @ a, a @ S @ b], [b @ S @ a, b @ S @ b]])
    w, V = np.linalg.eigh(M)
    deep = V[:, 1][0] * a + V[:, 1][1] * b  # the direction the region spreads most along
    shallow = V[:, 0][0] * a + V[:, 0][1] * b
    return float(w[1]), float(w[0]), tuple(shallow), tuple(deep)


def about(S, n, axis) -> float:
    """The second moment of a region about the in-plane `axis` (unit): ∫ (r·(n×axis))² dA."""
    w = np.cross(np.asarray(n, float), np.asarray(axis, float))
    return float(w @ np.asarray(S, float) @ w)


@dataclass(frozen=True)
class Section:
    """One station's region as a member reads it (mm): its `area`, `centre`, `normal` (the slicing axis), principal
    `i1` ≥ `i2` about `e1` and `e2` (unit, in its plane), torsion constant `j` and the `kind` that chose it ("solid",
    "open", "closed", "round", "composite"); the effective (walls and infill) `area_eff`, `i1_eff`, `i2_eff`; its
    boundary as points (p, q) along e1 and e2 from the centre (`edge`); `holes`, the loops inside it (a hole through
    the member: Kt); `S` and `S_eff` (∫ r rᵀ dA, 3x3)."""

    area: float
    centre: tuple
    normal: tuple
    i1: float
    i2: float
    e1: tuple
    e2: tuple
    j: float
    kind: str
    area_eff: float
    i1_eff: float
    i2_eff: float
    edge: tuple
    holes: int
    S: tuple
    S_eff: tuple
    hole_edge: tuple = ()  # boundary points (p, q) on a hole's edge (a hole inside it, or the gap a hole split): Kt

    def extent(self, direction) -> float:
        """The region's width along the in-plane `direction` (unit): its depth for a bending that strains along it."""
        d = np.asarray(direction, float)
        e1, e2 = np.asarray(self.e1), np.asarray(self.e2)
        values = [p * (e1 @ d) + q * (e2 @ d) for p, q in self.edge]
        return max(values) - min(values)

    @property
    def depth(self) -> float:
        """Its largest extent across (the Saint-Venant zone's length, the L/d test's d when bending is unknown)."""
        return max(self.extent(self.e1), self.extent(self.e2))

    def box(self, a, b) -> tuple[float, float, float, float]:
        """Its bounds along the in-plane directions `a` and `b`, from the slicing plane's origin (`overlaps`)."""
        c = np.asarray(self.centre)
        pts = [c + p * np.asarray(self.e1) + q * np.asarray(self.e2) for p, q in self.edge]
        pa, pb = [x @ np.asarray(a) for x in pts], [x @ np.asarray(b) for x in pts]
        return min(pa), max(pa), min(pb), max(pb)


def overlaps(s: Section, t: Section, axis) -> bool:
    """Whether two regions of neighbouring stations overlap seen along `axis` (their in-plane boxes share more than
    0.01mm both ways): a member runs from one to the other."""
    a, b = _basis(axis)
    a0, a1, b0, b1 = s.box(a, b)
    c0, c1, d0, d1 = t.box(a, b)
    return min(a1, c1) - max(a0, c0) > 0.01 and min(b1, d1) - max(b0, d0) > 0.01


def effective(S, area: float, core: list, phi: float, centre) -> tuple[float, np.ndarray]:
    """`(area_eff, S_eff)`: the walls carry full stiffness, the core under them φ of it (spec §1, the shell-plus-core
    estimate): A − (1 − φ)·A_core, S − (1 − φ)·S_core. `core` is the core's loops as `(area, centre, S, sign)`, sign +1
    an outline and -1 a hole in one (each S about its own centre: moved to `centre` here); [] when the walls fill the
    section (no core)."""
    if not core or phi >= 1.0:
        return area, np.asarray(S, float)
    core_area, core_S = 0.0, np.zeros((3, 3))
    for a, c, s, sign in core:
        d = np.asarray(c, float) - np.asarray(centre, float)
        core_area += sign * a
        core_S += sign * (np.asarray(s, float) + a * np.outer(d, d))
    return area - (1 - phi) * core_area, np.asarray(S, float) - (1 - phi) * core_S


def torsion(kind: str, area: float, perimeter: float, i2: float, *, outer: tuple | None = None,
            enclosed: float = 0.0, median: float = 0.0, round_d: tuple | None = None) -> float:
    """J by the slice's class (spec §3): "round" πd⁴/32 (`round_d` = (D, d)); "solid" Roark's rectangle of the
    equivalent rectangle (the region's area and smaller I); "open" Σbt³/3; "closed" Bredt's, at most the solid J of
    its outline (`outer` = (area, smaller I)): a thick wall round a small hole is near solid."""
    def rect(a, i_small):
        h = math.sqrt(12 * i_small / a)
        return roark_rectangle(a / h, h)

    if kind == "round":
        return round_j(*round_d)
    if kind == "open":
        return open_thin(perimeter, area)
    if kind == "solid":
        return rect(area, i2)
    return min(bredt(area, enclosed, median), rect(*outer))


def make(area: float, centre, normal, S, kind: str, j: float, area_eff: float, S_eff, edge_points, holes: int,
         hole_points=()) -> Section:
    """A `Section` from a region's integrals: principal axes from `S`, the effective moments about the same axes from
    `S_eff`, the boundary points (3D) as (p, q) from the centre, those on a hole's edge too (`hole_points`)."""
    i1, i2, e1, e2 = principal(S, normal)
    c = np.asarray(centre, float)

    def pq(points):
        return tuple((float((np.asarray(p) - c) @ np.asarray(e1)), float((np.asarray(p) - c) @ np.asarray(e2)))
                     for p in points)

    return Section(float(area), tuple(float(x) for x in c), tuple(float(x) for x in normal), i1, i2, e1, e2, float(j),
                   kind, float(area_eff), about(S_eff, normal, e1), about(S_eff, normal, e2), pq(edge_points), holes,
                   tuple(map(tuple, np.asarray(S, float))), tuple(map(tuple, np.asarray(S_eff, float))),
                   pq(hole_points))


GAP = 10.0  # mm: a piece's boundary point this near another piece's lies on the edge of the hole between them


def composite(sections: list, normal) -> Section:
    """Several regions of one station as one section: areas summed, S about their joint centroid, J summed
    (conservative: each piece twists alone); each piece's boundary points within `GAP` of another piece's are the
    hole's edge (Kt)."""
    A = sum(s.area for s in sections)
    c = sum(s.area * np.asarray(s.centre) for s in sections) / A
    A_eff = sum(s.area_eff for s in sections)
    S, S_eff = np.zeros((3, 3)), np.zeros((3, 3))
    for s in sections:
        d = np.asarray(s.centre) - c
        S += np.asarray(s.S) + s.area * np.outer(d, d)
        S_eff += np.asarray(s.S_eff) + s.area_eff * np.outer(d, d)
    def world(s, pts):
        return [np.asarray(s.centre) + p * np.asarray(s.e1) + q * np.asarray(s.e2) for p, q in pts]

    pieces = [np.array(world(s, s.edge)) for s in sections]
    gap = []
    for i, mine in enumerate(pieces):
        others = np.vstack([o for k, o in enumerate(pieces) if k != i])
        near = np.min(np.linalg.norm(mine[:, None, :] - others[None, :, :], axis=2), axis=1) < GAP
        gap += list(mine[near])
    holes = [p for s in sections for p in world(s, s.hole_edge)]
    return make(A, c, normal, S, "composite", sum(s.j for s in sections), A_eff, S_eff,
                [p for piece in pieces for p in piece], sum(s.holes for s in sections) + len(sections) - 1,
                gap + holes)
```

- [ ] **Step 4: Slicing in the kernel.** `src/aicad/kernel/sections.py` (Bnd_Box's corners through `CornerMin()`/`CornerMax()`: `Get()` does not convert in OCP):

```python
"""Slicing a placed part (E1 spec §3, Task 2): the stations along an axis where a member is read, and each station's
regions as `aicad.structure.sections.Section`s: a planar face from `BRepAlgoAPI_Common` of the body with a large
plane face, its area, centroid and second moments by `BRepGProp.SurfaceProperties` (exact for the face), its class
from its loops (one circle: round; holes: closed; else solid or thin open by perimeter²/area), and the core under the
walls by a 2D inward offset of the face (`BRepOffsetAPI_MakeOffset`, the walls' thickness). Measured while planning:
about 4ms a slice on the probe plotter's parts (97 slices, 0.38s; 0.42s with the core)."""
import math

import numpy as np
from OCP.BRep import BRep_Tool
from OCP.BRepAdaptor import BRepAdaptor_Curve
from OCP.BRepAlgoAPI import BRepAlgoAPI_Common
from OCP.BRepBndLib import BRepBndLib
from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeFace, BRepBuilderAPI_Transform
from OCP.BRepGProp import BRepGProp
from OCP.BRepOffsetAPI import BRepOffsetAPI_MakeOffset
from OCP.BRepTools import BRepTools
from OCP.Bnd import Bnd_Box
from OCP.GeomAbs import GeomAbs_Circle, GeomAbs_Intersection
from OCP.GProp import GProp_GProps
from OCP.TopAbs import TopAbs_WIRE
from OCP.TopExp import TopExp_Explorer
from OCP.TopoDS import TopoDS
from OCP.gp import gp_Ax3, gp_Dir, gp_Pln, gp_Pnt, gp_Trsf

from aicad.kernel.faces import edges_of, faces_of, vertices_of
from aicad.structure.sections import THIN, Section, effective, make, principal, torsion

MERGE = 0.05  # mm: breakpoints closer than this are one
BIG = 1e4  # mm: the half-size of the plane face a slice is cut with
EDGE_STEP = 2.0  # mm: a boundary point every this along each edge (the extreme fibres)


def props(shape) -> tuple[float, np.ndarray, np.ndarray]:
    """`(area, centre, S)` of a face (or faces): S = ∫ r rᵀ dA about the centre, from OCCT's matrix of inertia
    I = ∫ (r²·Id − r rᵀ) dA: S = tr(I)/2·Id − I."""
    p = GProp_GProps()
    BRepGProp.SurfaceProperties_s(shape, p)
    c = p.CentreOfMass()
    m = p.MatrixOfInertia()
    inertia = np.array([[m.Value(i, j) for j in (1, 2, 3)] for i in (1, 2, 3)])
    return abs(p.Mass()), np.array((c.X(), c.Y(), c.Z())), np.trace(inertia) / 2 * np.eye(3) - inertia


def _length(shape) -> float:
    p = GProp_GProps()
    BRepGProp.LinearProperties_s(shape, p)
    return p.Mass()


def _wires(shape) -> list:
    out = []
    explorer = TopExp_Explorer(shape, TopAbs_WIRE)
    while explorer.More():
        out.append(TopoDS.Wire(explorer.Current()))
        explorer.Next()
    return out


def breakpoints(shape, axis) -> list[float]:
    """The heights along the unit `axis` where a section can change: every vertex's and every edge's tight extent
    (a horizontal hole's top and bottom), in the axis' frame, sorted, those within `MERGE` merged."""
    trsf = gp_Trsf()
    trsf.SetTransformation(gp_Ax3(gp_Pnt(0, 0, 0), gp_Dir(*axis)))
    local = BRepBuilderAPI_Transform(shape, trsf, True).Shape()
    hs = [BRep_Tool.Pnt_s(v).Z() for v in vertices_of(local)]
    for e in edges_of(local):
        box = Bnd_Box()
        BRepBndLib.AddOptimal_s(e, box, False, False)
        hs += [box.CornerMin().Z(), box.CornerMax().Z()]
    hs.sort()
    out: list[float] = []
    for h in hs:
        if not out or h - out[-1] > MERGE:
            out.append(h)
    return out


def stations(shape, axis, n: int = 10) -> list[tuple[float, float]]:
    """`(s, w)`: a station at the middle of each interval between breakpoints, each interval longer than the span / n
    cut into equal parts, and the length `w` it stands for: every piece of a box-built part, however thin, has one."""
    bp = breakpoints(shape, axis)
    step = (bp[-1] - bp[0]) / n
    out = []
    for a, b in zip(bp, bp[1:]):
        k = max(1, math.ceil((b - a) / step - 1e-9))
        out += [(a + (b - a) * (i + 0.5) / k, (b - a) / k) for i in range(k)]
    return out


def _boundary(face) -> list:
    pts = []
    for e in edges_of(face):
        c = BRepAdaptor_Curve(e)
        k = max(2, int(_length(e) / EDGE_STEP) + 1)
        u0, u1 = c.FirstParameter(), c.LastParameter()
        for i in range(k + 1):
            p = c.Value(u0 + (u1 - u0) * i / k)
            pts.append((p.X(), p.Y(), p.Z()))
    return pts


def _circle_d(wire) -> float | None:
    """The diameter of a wire that is one circle, else None."""
    edges = edges_of(wire)
    if len(edges) != 1:
        return None
    c = BRepAdaptor_Curve(edges[0])
    return 2 * c.Circle().Radius() if c.GetType() == GeomAbs_Circle else None


def _core(face, t: float) -> list | None:
    """The core under `t` of walls: the face offset inward, as `(area, centre, S, sign)` loops, each loop's sign +1 for
    an outline and -1 for a hole inside one (a loop with a point inside a larger outline); [] when the walls fill the
    face, None when OCCT could not offset it."""
    from OCP.BRepClass import BRepClass_FaceClassifier
    from OCP.TopAbs import TopAbs_IN

    try:
        made = BRepOffsetAPI_MakeOffset(face, GeomAbs_Intersection)
        made.Perform(-t)
        if not made.IsDone():
            return None
        loops = []
        for wire in _wires(made.Shape()):
            f = BRepBuilderAPI_MakeFace(wire, True)
            if f.IsDone():
                loops.append((f.Face(), wire))
    except Exception:  # builtin-ok: OCCT refuses some offsets; the caller falls back to the equivalent rectangle
        return None
    loops.sort(key=lambda fw: -props(fw[0])[0])
    out, outlines = [], []
    for f, wire in loops:
        point = BRep_Tool.Pnt_s(vertices_of(wire)[0])
        inside = any(BRepClass_FaceClassifier(o, point, 1e-6).State() == TopAbs_IN for o in outlines)
        if not inside:
            outlines.append(f)
        area, c, S = props(f)
        out.append((area, c, S, -1.0 if inside else 1.0))
    return out


def _rect_core(area: float, S, normal, centre, t: float) -> list:
    """The equivalent rectangle's core (its area and smaller I give b x h; the core (b − 2t) x (h − 2t) on the same
    axes), when OCCT's offset fails: [] when the walls fill it."""
    i1, i2, e1, e2 = principal(S, normal)
    h = math.sqrt(12 * i2 / area)  # its thickness along e1 (the smaller I, about e2, is ∫(r·e1)²)
    b = area / h  # its width along e2
    cb, ch = b - 2 * t, h - 2 * t
    if cb <= 0 or ch <= 0:
        return []
    e1, e2 = np.asarray(e1), np.asarray(e2)
    S_core = (cb * ch ** 3 / 12) * np.outer(e1, e1) + (ch * cb ** 3 / 12) * np.outer(e2, e2)
    return [(cb * ch, np.asarray(centre), S_core, 1.0)]


def region(face, normal, walls_t: float = 0.0, phi: float = 1.0) -> Section:
    """One region of a slice as a `Section`: its integrals, its class and J, its effective section under `walls_t` of
    walls and a core of stiffness share `phi`."""
    area, c, S = props(face)
    wires = _wires(face)
    outer = BRepTools.OuterWire_s(face)
    perimeter = _length(outer)
    inner = [w for w in wires if not w.IsSame(outer)]
    _, i2, _, _ = principal(S, normal)
    d_out = _circle_d(outer)
    d_in = [_circle_d(w) for w in inner]
    if d_out is not None and len(inner) <= 1 and all(d is not None for d in d_in):
        kind, j = "round", torsion("round", area, perimeter, i2, round_d=(d_out, d_in[0] if d_in else 0.0))
    elif inner:
        oa, _, oS = props(BRepBuilderAPI_MakeFace(outer, True).Face())
        _, oi2, _, _ = principal(oS, normal)
        median = (perimeter + sum(_length(w) for w in inner)) / 2
        kind = "closed"
        j = torsion(kind, area, perimeter, i2, outer=(oa, oi2), enclosed=(2 * oa - area) / 2, median=median)
    else:
        kind = "open" if perimeter ** 2 / area > THIN else "solid"
        j = torsion(kind, area, perimeter, i2)
    area_eff, S_eff = area, S
    if phi < 1.0 and walls_t > 0:
        core = _core(face, walls_t)
        if core is None:
            core = _rect_core(area, S, normal, c, walls_t)
        area_eff, S_eff = effective(S, area, core, phi, c)
    return make(area, c, normal, S, kind, j, area_eff, S_eff, _boundary(face), len(inner),
                [p for w in inner for p in _boundary(w)])


def slice_regions(shape, axis, s: float, walls_t: float = 0.0, phi: float = 1.0) -> list[Section]:
    """The regions of `shape` (placed, world) on the plane `s` along the unit `axis`, each a `Section`."""
    a = np.asarray(axis, float)
    plane = BRepBuilderAPI_MakeFace(gp_Pln(gp_Pnt(*(s * a)), gp_Dir(*a)), -BIG, BIG, -BIG, BIG).Face()
    common = BRepAlgoAPI_Common(shape, plane)
    return [region(f, a, walls_t, phi) for f in faces_of(common.Shape())]
```

- [ ] **Step 5: Run them to see them pass.**

Run: `uv run pytest tests/structure/test_sections.py tests/structure/test_slicing.py tests/test_meta.py -q`
Expected: all pass (`test_meta`'s purity test covers `aicad.structure.sections`).

- [ ] **Step 6: Commit.**

```bash
git add src/aicad/structure/sections.py src/aicad/kernel/sections.py tests/structure/test_sections.py \
  tests/structure/test_slicing.py
git commit -m "E1 Task 2: section properties from the real solid: exact slices, J by class (Roark, Bredt, open, round), principal axes, the walls-plus-infill section, stations at every step

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

---
### Task 3: The frame solver (model: opus)

**Files:**
- Create: `src/aicad/structure/frame.py` (pure, numpy), `tests/structure/test_frame.py`.

**Interfaces:**
- *Consumes:* numpy only.
- *Produces:* `Beam`, `Tie`, `Frame`, `beam_local`, `_axes`, `Solution`, `Unsolved`, `solve` (Task 3 row). Conventions every later task relies on:
  - a node's six dofs are (ux, uy, uz, rx, ry, rz), world axes; N, mm, N·mm, MPa;
  - `Beam(i, j, E, G, A, Iy, Iz, J, Ay, Az, y)`: `y` the beam's local y in world (its local x runs i to j);
  - `Tie(i, j, frame, held, one_way=False, arm=False, tag=None)`: `arm=True` is a rigid arm (all six held, j moving with i rigidly); else `held` are rows in `frame` ((n, u, v): 0–2 along, 3–5 about); `one_way` a contact bearing along `frame[0]` only (released while it pulls);
  - `solve(frame, fixed, loads)` → `Solution(u, beam_ends, tie_forces, reactions, released)`: `u[k]` node k's six displacements; `beam_ends[b]` beam b's 12 end forces in its local axes; `tie_forces[t]` the six forces, in the tie's rows, that j receives from i; `released` the one-way ties that pulled. It raises `Unsolved(mode)` for a free motion the loads drive.

Decision 15 and Measured 3 hold the why.

- [ ] **Step 1: Write the failing test.** `tests/structure/test_frame.py`:

```python
"""The frame solver (E1 Task 3, spec §3, §9.1): a Timoshenko cantilever's tip within 1% of PL³/3EI + PL/κGA, a
portal's sway, arms, joints pinned about an axis, a mechanism the loads drive, one they do not, one-way contacts, the
forces a tie carries."""
import numpy as np
import pytest

from aicad.structure.frame import Beam, Frame, Tie, Unsolved, beam_local, solve

E, NU = 1500.0, 0.3
G = E / (2 * (1 + NU))
B, H = 14.0, 50.0  # a printed leg, 14 x 50mm
A, IY, IZ = B * H, B * H ** 3 / 12, H * B ** 3 / 12
KAPPA = 5 / 6


def _bar(frame, p, q, n=1):
    """`n` beams from p to q, local y along x (so a load along x bends about local z, IZ)."""
    nodes = [frame.node(np.add(p, np.subtract(q, p) * k / n)) for k in range(n + 1)]
    for a, b in zip(nodes, nodes[1:]):
        frame.beams.append(Beam(a, b, E, G, A, IY, IZ, 0.1 * A * B * B, KAPPA * A, KAPPA * A, (1, 0, 0)))
    return nodes


@pytest.mark.parametrize("n", [1, 4])
def test_a_cantilevers_tip_is_pl3_over_3ei_plus_shear(n):
    f = Frame()
    nodes = _bar(f, (0, 0, 0), (0, 0, 116.5), n)
    P = 44.5
    sol = solve(f, {nodes[0]: range(6)}, {nodes[-1]: np.array([P, 0, 0, 0, 0, 0])})
    expected = P * 116.5 ** 3 / (3 * E * IZ) + P * 116.5 / (G * KAPPA * A)
    assert sol.u[nodes[-1]][0] == pytest.approx(expected, rel=0.01)
    assert sol.u[nodes[-1]][0] == pytest.approx(expected, rel=1e-9)  # exact for end loads
    assert sol.reactions[nodes[0]][0] == pytest.approx(-P) and sol.reactions[nodes[0]][4] == pytest.approx(-P * 116.5)


def test_the_local_stiffness_is_symmetric_and_has_six_rigid_modes():
    k = beam_local(E, G, A, IY, IZ, 1000.0, KAPPA * A, KAPPA * A, 100.0)
    assert np.allclose(k, k.T)
    assert int((np.abs(np.linalg.eigvalsh(k)) < 1e-6 * np.abs(k).max()).sum()) == 6


def test_a_portal_with_a_rigid_top_sways_as_two_fixed_guided_legs():
    """The research's tower: two legs fixed at the base, joined at the top: δ = F·h³/(24EI) + the shear term."""
    f = Frame()
    left = _bar(f, (-29, 0, 0), (-29, 0, 116.5), 4)
    right = _bar(f, (29, 0, 0), (29, 0, 116.5), 4)
    f.ties.append(Tie(left[-1], right[-1], arm=True))  # a rigid plate across the tops
    sol = solve(f, {left[0]: range(6), right[0]: range(6)}, {left[-1]: np.array([89.0, 0, 0, 0, 0, 0])})
    bending = 89.0 * 116.5 ** 3 / (24 * E * IZ)
    assert bending == pytest.approx(0.342, abs=1e-3)  # the research's 0.34mm
    plain = bending + 44.5 * 116.5 / (G * KAPPA * A)
    # the legs also stretch and shorten (one pulled, one pushed), tilting the top: a few % over the hand formula
    assert plain < sol.u[left[-1]][0] < 1.1 * plain


def test_an_arm_carries_a_load_from_beside_the_tip():
    f = Frame()
    nodes = _bar(f, (0, 0, 0), (0, 0, 100))
    side = f.node((0, 0, 115))  # a pulley 15mm above the tip
    f.ties.append(Tie(nodes[-1], side, arm=True))
    sol = solve(f, {nodes[0]: range(6)}, {side: np.array([10.0, 0, 0, 0, 0, 0])})
    assert sol.reactions[nodes[0]][4] == pytest.approx(-10.0 * 115)
    assert sol.tie_forces[0][:3] == pytest.approx([-10.0, 0, 0])  # what the pulley's node takes from the tip: the load back


def test_a_joint_pinned_about_y_under_a_moment_is_a_mechanism():
    f = Frame()
    a = _bar(f, (0, 0, 0), (0, 0, 50))
    b = _bar(f, (0, 0, 50), (0, 0, 100))
    f.ties.append(Tie(a[-1], b[0], held=(0, 1, 2, 3, 5)))  # free about y (dof 4)
    with pytest.raises(Unsolved) as found:
        solve(f, {a[0]: range(6)}, {b[-1]: np.array([1.0, 0, 0, 0, 0, 0])})
    mode = found.value.mode
    assert abs(mode[b[-1]][0]) > 0 and abs(mode[a[0]]).max() == pytest.approx(0)
    rigid = Frame()
    a = _bar(rigid, (0, 0, 0), (0, 0, 50))
    b = _bar(rigid, (0, 0, 50), (0, 0, 100))
    rigid.ties.append(Tie(a[-1], b[0]))
    assert solve(rigid, {a[0]: range(6)}, {b[-1]: np.array([1.0, 0, 0, 0, 0, 0])}).u[b[-1]][0] > 0


def test_a_free_motion_the_loads_do_no_work_on_is_left():
    """A rod bearing endwise between two posts slides sideways freely; an end load does no work on that."""
    f = Frame()
    rod = _bar(f, (0, 0, 0), (100, 0, 0))
    wall = f.node((0, 0, 0))
    f.ties.append(Tie(wall, rod[0], frame=((1, 0, 0), (0, 1, 0), (0, 0, 1)), held=(0,)))
    f.ties.append(Tie(wall, rod[0], frame=((1, 0, 0), (0, 1, 0), (0, 0, 1)), held=(3,)))
    sol = solve(f, {wall: range(6)}, {rod[-1]: np.array([-50.0, 0, 0, 0, 0, 0])})
    assert sol.u[rod[-1]][0] == pytest.approx(-50.0 * 100 / (E * A))
    with pytest.raises(Unsolved):
        solve(f, {wall: range(6)}, {rod[-1]: np.array([0, 5.0, 0, 0, 0, 0])})  # pushed sideways: it moves


def test_a_one_way_contact_holds_in_compression_and_lets_go_in_tension():
    def stack(load):
        f = Frame()
        low = _bar(f, (0, 0, 0), (0, 0, 50))
        high = _bar(f, (0, 0, 50), (0, 0, 80))
        f.ties.append(Tie(low[-1], high[0], frame=((0, 0, 1), (1, 0, 0), (0, 1, 0)), held=(0,), one_way=True))
        f.ties.append(Tie(low[-1], high[0], frame=((0, 0, 1), (1, 0, 0), (0, 1, 0)), held=(1, 2, 3, 4, 5)))
        fixed = {low[0]: range(6), high[-1]: (2,)} if load > 0 else {low[0]: range(6)}
        return solve(f, fixed, {high[-1]: np.array([0, 0, load, 0, 0, 0])})

    pressed = stack(-10.0)
    assert pressed.tie_forces[0][0] == pytest.approx(10.0) and pressed.released == []
    pulled = stack(10.0)
    assert pulled.tie_forces[0][0] == pytest.approx(0.0, abs=1e-9)
```

- [ ] **Step 2: Run it to see it fail.**

Run: `uv run pytest tests/structure/test_frame.py -q`
Expected: FAIL, `ModuleNotFoundError: No module named 'aicad.structure.frame'`.

- [ ] **Step 3: The solver.** `src/aicad/structure/frame.py`:

```python
"""A 3D frame solved by the direct stiffness method (E1 spec §3): Timoshenko beams (Przemieniecki's 12x12) between
nodes; rigid arms, joints and contacts as constraints between nodes, eliminated through the constraints' null space
(no penalty stiffness: measured while planning, penalties 1e2 to 1e6 times the stiffest member left the probe
plotter's frame unsolvable at a residual of 3%); one-way contacts released while they pull; a free motion the loads
drive is a mechanism (`Unsolved`, its mode), one they do no work on is left where it is. Units N, mm, MPa (N/mm²),
rad. Pure: numpy only."""
from dataclasses import dataclass, field

import numpy as np

SINGULAR = 1e-12  # a scaled eigenvalue under this: the frame moves freely (a mechanism)


@dataclass
class Beam:
    """A member between nodes `i` and `j`: E, G (MPa), A, Ay, Az (shear areas), Iy, Iz (about its local y and z), J;
    `y` a direction for its local y (square to i→j after projection)."""

    i: int
    j: int
    E: float
    G: float
    A: float
    Iy: float
    Iz: float
    J: float
    Ay: float
    Az: float
    y: tuple
    tag: object = None


@dataclass
class Tie:
    """Nodes `i` and `j` held together: an arm (`arm`: j moves rigidly with i, any distance apart), or, at one point,
    a joint or contact holding the dofs `held` (0, 1, 2 along `frame`'s rows; 3, 4, 5 about them); `one_way` (a
    contact): only dof 0, and only while j presses on i (its force along row 0 negative)."""

    i: int
    j: int
    frame: tuple = ((1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0))
    held: tuple = (0, 1, 2, 3, 4, 5)
    one_way: bool = False
    arm: bool = False
    tag: object = None


@dataclass
class Frame:
    nodes: list = field(default_factory=list)  # (x, y, z) mm
    beams: list = field(default_factory=list)
    ties: list = field(default_factory=list)

    def node(self, p) -> int:
        self.nodes.append(tuple(float(c) for c in p))
        return len(self.nodes) - 1


def _axes(p, q, y_hint):
    x = np.subtract(q, p)
    L = float(np.linalg.norm(x))
    x = x / L
    y = np.asarray(y_hint, float)
    y = y - x * float(x @ y)
    if np.linalg.norm(y) < 1e-6:
        y = np.cross(x, (0.0, 0.0, 1.0) if abs(x[2]) < 0.9 else (1.0, 0.0, 0.0))
    y = y / np.linalg.norm(y)
    return L, np.vstack([x, y, np.cross(x, y)])


def beam_local(E, G, A, Iy, Iz, J, Ay, Az, L) -> np.ndarray:
    """The 12x12 Timoshenko beam stiffness in its own axes (Przemieniecki), dofs u v w θx θy θz at i, then j."""
    k = np.zeros((12, 12))
    py = 12 * E * Iz / (G * Ay * L * L) if Ay > 0 else 0.0
    pz = 12 * E * Iy / (G * Az * L * L) if Az > 0 else 0.0
    ea, gj = E * A / L, G * J / L
    k[0, 0] = k[6, 6] = ea
    k[0, 6] = k[6, 0] = -ea
    k[3, 3] = k[9, 9] = gj
    k[3, 9] = k[9, 3] = -gj
    a = E * Iz / (1 + py)
    k[1, 1] = k[7, 7] = 12 * a / L ** 3
    k[1, 7] = k[7, 1] = -12 * a / L ** 3
    k[1, 5] = k[5, 1] = k[1, 11] = k[11, 1] = 6 * a / L ** 2
    k[7, 5] = k[5, 7] = k[7, 11] = k[11, 7] = -6 * a / L ** 2
    k[5, 5] = k[11, 11] = (4 + py) * a / L
    k[5, 11] = k[11, 5] = (2 - py) * a / L
    b = E * Iy / (1 + pz)
    k[2, 2] = k[8, 8] = 12 * b / L ** 3
    k[2, 8] = k[8, 2] = -12 * b / L ** 3
    k[2, 4] = k[4, 2] = k[2, 10] = k[10, 2] = -6 * b / L ** 2
    k[8, 4] = k[4, 8] = k[8, 10] = k[10, 8] = 6 * b / L ** 2
    k[4, 4] = k[10, 10] = (4 + pz) * b / L
    k[4, 10] = k[10, 4] = (2 - pz) * b / L
    return k


@dataclass
class Solution:
    u: np.ndarray  # (n, 6): displacements (mm) and rotations (rad)
    beam_ends: list  # per beam: (12,) end forces in its own axes, at i then j (N, N·mm)
    tie_forces: list  # per tie: (6,) force and moment j takes from i, in the tie's frame (an arm's in world axes)
    reactions: dict  # node -> (6,)
    released: list  # one-way ties found pulling


class Unsolved(Exception):
    """The frame moves freely: `mode` (n, 6), the free motion."""

    def __init__(self, mode):
        super().__init__("the frame is a mechanism")
        self.mode = mode


def _skew(r):
    return np.array([[0.0, -r[2], r[1]], [r[2], 0.0, -r[0]], [-r[1], r[0], 0.0]])


def _rows(frame, t, n):
    """The tie's constraint rows (each (6n,)), and per row the tie's dof it holds."""
    rows = []
    i, j = 6 * t.i, 6 * t.j
    if t.arm:
        r = np.subtract(frame.nodes[t.j], frame.nodes[t.i])
        S = _skew(r)  # θ x r = -r x θ = -S θ ... u_j = u_i + θ_i x r = u_i - S θ_i
        for k in range(3):
            row = np.zeros(6 * n)
            row[j + k] = 1.0
            row[i + k] = -1.0
            row[i + 3:i + 6] += S[k]
            rows.append((row, k))
        for k in range(3):
            row = np.zeros(6 * n)
            row[j + 3 + k] = 1.0
            row[i + 3 + k] = -1.0
            rows.append((row, 3 + k))
        return rows
    R = np.asarray(t.frame, float)
    for d in t.held:
        row = np.zeros(6 * n)
        off = 3 if d >= 3 else 0
        row[j + off:j + off + 3] = R[d % 3]
        row[i + off:i + off + 3] = -R[d % 3]
        rows.append((row, d))
    return rows


def _null(C, ncols):
    if C.shape[0] == 0:
        return np.eye(ncols)
    U, s, Vt = np.linalg.svd(C, full_matrices=True)
    rank = int((s > 1e-10 * s[0]).sum())
    return Vt[rank:].T


def solve(frame: Frame, fixed: dict, loads: dict, *, passes: int = 8) -> Solution:
    """`fixed` node -> dofs (0..5) held at zero; `loads` node -> (6,) force and moment. One-way ties that pull are
    released and the frame solved again, up to `passes` times."""
    n = len(frame.nodes)
    K = np.zeros((6 * n, 6 * n))
    kept = []
    for b in frame.beams:
        L, R = _axes(frame.nodes[b.i], frame.nodes[b.j], b.y)
        kl = beam_local(b.E, b.G, b.A, b.Iy, b.Iz, b.J, b.Ay, b.Az, L)
        T = np.kron(np.eye(4), R)
        idx = np.r_[6 * b.i:6 * b.i + 6, 6 * b.j:6 * b.j + 6]
        K[np.ix_(idx, idx)] += T.T @ kl @ T
        kept.append((T, kl, idx))
    F = np.zeros(6 * n)
    for node, f in loads.items():
        F[6 * node:6 * node + 6] += f
    released: set = set()
    for _ in range(passes):
        rows, owner = [], []
        for k, t in enumerate(frame.ties):
            if k in released:
                continue
            for row, d in _rows(frame, t, n):
                rows.append(row)
                owner.append((k, d))
        for node, dofs in fixed.items():
            for d in dofs:
                row = np.zeros(6 * n)
                row[6 * node + d] = 1.0
                rows.append(row)
                owner.append((("fixed", node), d))
        C = np.array(rows) if rows else np.zeros((0, 6 * n))
        Z = _null(C, 6 * n)
        Kr = Z.T @ K @ Z
        Fr = Z.T @ F
        d = np.sqrt(np.maximum(np.abs(np.diag(Kr)), 1e-300))
        Ks = Kr / d[:, None] / d[None, :]
        w, V = np.linalg.eigh(Ks)
        live = w > SINGULAR * w[-1]
        g = V.T @ (Fr / d)
        # a free motion the loads drive: a mechanism; one they do no work on (a rod free to slide sideways between
        # two faces it bears on) is left where it is
        if (~live).any() and np.abs(g[~live]).max() > 1e-6 * max(np.abs(g).max(), 1e-300):
            k = int(np.argmax(np.where(~live, np.abs(g), -1)))
            raise Unsolved((Z @ (V[:, k] / d)).reshape(n, 6))
        q = (V[:, live] @ (g[live] / w[live])) / d
        u = Z @ q
        # the ties' and supports' forces: Cᵀ λ = K u − F
        lam = np.linalg.lstsq(C.T, K @ u - F, rcond=None)[0] if rows else np.zeros(0)
        forces = {}
        for (k, dof), value in zip(owner, lam):
            forces.setdefault(k, np.zeros(6))[dof] = value
        pulling = [k for k, t in enumerate(frame.ties)
                   if t.one_way and k not in released and forces.get(k, np.zeros(6))[0] < -1e-9]
        if not pulling:
            break
        released |= set(pulling)
    ends = [kl @ (T @ u[idx]) for T, kl, idx in kept]
    # K u = F + Cᵀλ: λ is the force each row's constraint puts on j along the row (and −λ on i): what j takes from i;
    # a support's λ its reaction on the frame
    tie_forces = [forces.get(k, np.zeros(6)) for k in range(len(frame.ties))]
    reactions = {node: np.array([forces.get(("fixed", node), np.zeros(6))[d] for d in range(6)]) for node in fixed}
    return Solution(u.reshape(n, 6), ends, tie_forces, reactions, sorted(released))
```

- [ ] **Step 4: Run it to see it pass.**

Run: `uv run pytest tests/structure/test_frame.py tests/test_meta.py -q`
Expected: all pass.

- [ ] **Step 5: Commit.**

```bash
git add src/aicad/structure/frame.py tests/structure/test_frame.py
git commit -m "E1 Task 3: the frame solver: Timoshenko beams, rigid arms, joints and one-way contacts eliminated through their constraints' null space, a free motion the loads drive named

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

---
### Task 4: Members from parts, and what joins them (model: opus)

**Files:**
- Create: `src/aicad/kernel/connections.py`, `src/aicad/kernel/members.py`, `tests/structure/test_members.py`.
- Modify: `src/aicad/kernel/measure.py` (`run_checks` sets `connections._GRAPHS` for the run, as it sets `_UNITS`).

**Interfaces:**
- *Consumes:* Task 2 (`kernel.sections.props`, `slice_regions`, `stations`; `structure.sections.composite`, `overlaps`), Task 3 (`Beam`, `Frame`, `Tie`), Task 1 (`data.KAPPA`, `NU`, `core_stiffness`, `Printed`; `process.print_direction_of`, `process_of`); `kernel.hole_checks.hole_axes`, `_world`; `kernel.evaluate.Built`, `port_frame`, `placed_direction`; `kernel.faces.faces_of`, `plane_normal`.
- *Produces:* the Task 4 rows. `Graph(node).link(a, b)` is a `Link(screws, contacts, touch, jointed)` or None; `Graph.neighbours(a)`; `graph(node)` the run's memoised one. `build_member(frame, b, e, attach, walls_t=, phi=, axis=)` adds a part's beams to `frame` and returns its `Member` (`nodes`, `beams` as `MemberBeam`s with their station `groups`, `chains`, `length`, `start` (its first face along its axis), `attach(frame, p)` a node at `p` on a rigid arm, `nearest`).

Decisions 9 to 13 hold the why; Measured 6 the traps (an edge-only touch, a nut trap's mouth).

- [ ] **Step 1: Write the failing test.** `tests/structure/test_members.py`:

```python
"""Parts as frame members and what joins them (E1 Task 4, spec §2, §3): stations at every step, a portal's two legs
meeting at its plate, a hole's split joined back, the beams' integrated stiffness, screws, contacts, a rod's touch and
a joint() found between children."""
import numpy as np
import pytest

from aicad import M3, M3_HEATSET, Assembly, Box, Cylinder, Datum, Holes, Part, build, hole, mm, xyz
from aicad.kernel.connections import Graph, on_face
from aicad.kernel.members import build_member, member_axis
from aicad.structure.frame import Frame


class Portal(Part):
    """Two 14 x 50 legs 100 tall under a 72 x 50 x 5 plate: the probe's motor bridge, simplified."""

    process = "fdm"
    material = "petg"

    def build(self):
        self.plate = Box(72 * mm, 50 * mm, 5 * mm).at(0 * mm, 0 * mm, 100 * mm)
        self.legs = Box(14 * mm, 50 * mm, 100 * mm).at_each([(-29 * mm, 0 * mm), (29 * mm, 0 * mm)])


class Drilled(Part):
    """A 20 x 10 x 100 bar with a 4mm hole across it at mid-length."""

    def build(self):
        self.body = Box(20 * mm, 10 * mm, 100 * mm)
        self.hole = Holes(4 * mm, at=[xyz(x=0 * mm, z=50 * mm)]).through(self.body.front)


@pytest.fixture(scope="module")
def portal():
    result = build(Portal())
    assert result.ok
    return result.built


def test_a_portals_legs_are_two_chains_meeting_at_its_plate(portal):
    frame = Frame()
    m = build_member(frame, portal, 1500.0, [(-29, 0, 0), (29, 0, 0), (0, 0, 115)])
    assert np.allclose(m.axis, (0, 0, 1))
    assert len(m.chains) == 3  # two legs and the plate
    legs = [c for c in m.chains if len(c[0]) > 1]
    assert {round(frame.nodes[c[2][0]][0]) for c in legs} == {-29, 29}
    assert all(frame.nodes[c[2][0]][2] == pytest.approx(0) for c in legs)  # each leg starts at the part's face
    meets = [t for t in frame.ties if t.tag and t.tag[0] == "meet"]
    assert len(meets) == 2  # each leg held to the plate across their shared plane
    leg = next(b.beam for b in m.beams if abs(frame.nodes[b.beam.i][0] + 29) < 1e-6)
    assert leg.A == pytest.approx(700) and leg.Iz == pytest.approx(50 * 14 ** 3 / 12)
    assert m.length == pytest.approx(105)


def test_nodes_lie_at_attach_heights(portal):
    frame = Frame()
    m = build_member(frame, portal, 1500.0, [(-29, 0, 0), (29, 0, 0), (-29, 0, 37.5), (0, 0, 115)])
    heights = {round(frame.nodes[k][2], 6) for k in m.nodes.values()}
    assert 37.5 in heights and 0.0 in heights and 105.0 in heights


def test_a_hole_split_joins_back(portal):
    result = build(Drilled())
    frame = Frame()
    m = build_member(frame, result.built, 1500.0, [(0, 0, 0), (0, 0, 100)])
    assert all(len(station) == 1 for station in m.groups)  # the station through the hole: one composite
    holed = [g[0].section for g in m.groups if g[0].section.area < 199]
    assert holed and holed[0].kind == "composite" and holed[0].holes >= 1
    assert holed[0].area == pytest.approx(200 - 4 * 10)


def test_the_axis_is_the_parts_own_nearest_the_attach_line(portal):
    assert np.allclose(member_axis(portal, [(-29, 0, 0), (0, 10, 115)]), (0, 0, 1))
    assert np.allclose(member_axis(portal, [(0, 0, 50)]), (0, 0, 1))


class Base(Part):
    process = "fdm"
    material = "petg"

    def build(self):
        self.plate = Box(120 * mm, 60 * mm, 10 * mm).at(0 * mm, 0 * mm, -10 * mm)
        self.inserts = Holes(hole.insert(M3_HEATSET), at=[xyz(x=40 * mm, y=-15 * mm), xyz(x=40 * mm, y=15 * mm)]
                             ).through(self.plate.top)


class Post(Part):
    process = "fdm"
    material = "petg"

    def build(self):
        self.foot = Box(20 * mm, 40 * mm, 5 * mm)
        self.post = Box(20 * mm, 10 * mm, 60 * mm)
        self.foot_top = Datum.offset(self.origin, 5 * mm)
        self.mount = Holes(hole.clearance(M3), at=[xyz(x=0 * mm, y=-15 * mm), xyz(x=0 * mm, y=15 * mm)]).through(
            self.foot_top)


class Rodded(Part):
    process = "none"
    material = "steel"

    def build(self):
        self.rod = Cylinder(4 * mm, 30 * mm)


class Frame3(Assembly):
    def build(self):
        self.base = Base()
        self.post = Post().at(40 * mm, 0 * mm, 0 * mm)
        self.rod = Rodded().at(-40 * mm, 0 * mm, 0 * mm)


def test_screws_contacts_and_touches_are_found():
    result = build(Frame3())
    assert result.ok, result
    g = Graph(result.built)
    link = g.link("base", "post")
    assert len(link.screws) == 2 and {s.kind for s in link.screws} == {"insert"}
    assert link.screws[0].screw.name == "M3" and link.screws[0].a == "post" and link.screws[0].b == "base"
    [contact] = link.contacts
    assert contact.area == pytest.approx(20 * 40 - 2 * np.pi * (3.4 / 2) ** 2, rel=0.05)
    assert np.allclose(contact.normal, (0, 0, -1) if contact.a == "post" else (0, 0, 1))
    assert all(on_face(contact, s.point, s.axis) for s in link.screws)
    rod = g.link("base", "rod")
    assert rod.contacts and rod.contacts[0].area == pytest.approx(np.pi * 16, rel=1e-3)
    assert g.neighbours("post") == ["base"]
```

- [ ] **Step 2: Run it to see it fail.**

Run: `uv run pytest tests/structure/test_members.py -q`
Expected: FAIL, `ModuleNotFoundError: No module named 'aicad.kernel.connections'`.

- [ ] **Step 3: What joins two children.** `src/aicad/kernel/connections.py`:

```python
"""What joins an assembly's children (E1 spec §2, Task 4): screws (a `hole.clearance` Holes of one child coaxial with
a screw-taking Holes of another, within 0.2mm and parallel: a joint and its fastener), contacts (planar faces of two
children facing each other, coplanar within 0.01mm, their common area at least 0.5mm²: one-way, in compression), a
rod touching a bore (a cylindrical touch within 0.02mm), and `joint()`s (two children joined with neither). Found
pair by pair, boxes first, and memoised for one `run_checks` (`graph`): measured while planning, every pair of the
probe plotter's 56 children took 0.47s (94 pairs whose boxes touch: 68 screws, 63 contacts)."""
from contextvars import ContextVar
from dataclasses import dataclass, field

import numpy as np
from OCP.BRepAdaptor import BRepAdaptor_Surface
from OCP.BRepAlgoAPI import BRepAlgoAPI_Common
from OCP.BRepBndLib import BRepBndLib
from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeFace
from OCP.BRepClass import BRepClass_FaceClassifier
from OCP.BRepExtrema import BRepExtrema_DistShapeShape
from OCP.BRepTools import BRepTools
from OCP.Bnd import Bnd_Box
from OCP.GeomAbs import GeomAbs_Cylinder, GeomAbs_Plane
from OCP.TopAbs import TopAbs_OUT
from OCP.gp import gp_Pnt

from aicad.kernel.evaluate import Built
from aicad.kernel.faces import faces_of, plane_normal
from aicad.kernel.sections import props

COAXIAL = 0.2  # mm: a screw's two holes on one axis within this (screw_fits' own)
PARALLEL = 0.999  # their axes' cosine
FLUSH = 0.01  # mm: two planar faces this close are in contact
LEAST = 0.5  # mm²: the least common area a contact counts
TOUCH = 0.1  # mm: two bodies this close touch: a rod in a press bore (modelled 0.05mm clear), not a slide bore (0.2)
INTO = ("insert", "pilot", "nut_trap", "tapped", "clearance")  # a clearance into a clearance: a nut beyond


@dataclass(frozen=True)
class Screw:
    """One screw between children `a` (its head's: the clearance hole's) and `b` (the hole it is driven into): the
    into hole's mouth `point` (world) and the unit `axis` from a into b; the `screw` (a catalog `Bolt`), its `kind`
    (the into hole's purpose: insert, pilot, nut_trap, tapped; clearance: a nut beyond), `slot` (a side pocket), and
    the two `Holes` (`through`, `into`)."""

    a: str
    b: str
    point: tuple
    axis: tuple
    screw: object
    kind: str
    slot: bool
    through: object
    into: object


@dataclass(frozen=True)
class Contact:
    """Children `a` and `b` touching on planar faces: the common faces' `centre` (world), the unit `normal` out of a
    into b, their common `area` (mm²), and the common `faces` (OCCT, world: what a screw's point is tested in)."""

    a: str
    b: str
    centre: tuple
    normal: tuple
    area: float
    faces: tuple = field(compare=False, repr=False)


@dataclass(frozen=True)
class Touch:
    """Children `a` and `b` touching but not on facing planes (a rod pressed in a bore): the closest `point` and, for
    a cylinder, its unit `axis` (None: a point touch)."""

    a: str
    b: str
    point: tuple
    axis: tuple | None


@dataclass(frozen=True)
class Jointed:
    """Children `a` and `b` joined by a `joint()` with no screw, contact or touch: the anchor's `point` (world)."""

    a: str
    b: str
    point: tuple


def _box(shape, grow: float = 0.0) -> Bnd_Box:
    box = Bnd_Box()
    BRepBndLib.Add_s(shape, box)
    if grow:
        box.Enlarge(grow)
    return box


def _vec(v) -> tuple:
    return (v.X(), v.Y(), v.Z())


def screws(a: Built, b: Built) -> list[Screw]:
    """Screws between `a` and `b`, either way round: each clearance hole of one coaxial with a screw-taking hole of
    the other (`hole_checks.hole_axes`, as placed)."""
    from aicad.kernel.hole_checks import _world, hole_axes

    out = []
    for x, y in ((a, b), (b, a)):
        for hx in x.part.features:
            sx = getattr(hx, "spec", None)
            if sx is None or sx.purpose != "clearance":
                continue
            heads = [_world(x, ax) for ax in hole_axes(x, hx)]
            for hy in y.part.features:
                sy = getattr(hy, "spec", None)
                if sy is None or sy.purpose not in INTO:
                    continue
                for ip, idr, _ in (_world(y, ax) for ax in hole_axes(y, hy)):
                    for tp, td, _ in heads:
                        if abs(float(np.dot(td, idr))) < PARALLEL:
                            continue
                        v = np.subtract(ip, tp)
                        off = np.linalg.norm(v - np.dot(v, td) * np.asarray(td))
                        if off <= COAXIAL:
                            item = sy.item.bolt if sy.purpose == "insert" else sy.item
                            out.append(Screw(x.part.name, y.part.name, tuple(ip), tuple(td), item, sy.purpose,
                                             bool(getattr(sy, "slot", None)), hx, hy))
    return out


def _planes(shape) -> list:
    out = []
    for f in faces_of(shape):
        if BRepAdaptor_Surface(f).GetType() == GeomAbs_Plane:
            out.append((f, np.asarray(plane_normal(f)), props(f)[1], _box(f, FLUSH * 2)))
    return out


def contacts(a: Built, b: Built) -> list[Contact]:
    """`a`'s and `b`'s planar faces that face each other flush, as `Contact`s (normal out of a)."""
    out = []
    pb = _planes(b.shape)
    for fa, na, ca, ba in _planes(a.shape):
        for fb, nb, cb, bb in pb:
            if na @ nb > -0.9999 or ba.IsOut(bb) or abs((cb - ca) @ na) > FLUSH:
                continue
            common = faces_of(BRepAlgoAPI_Common(fa, fb).Shape())
            if not common:
                continue
            parts = [props(c) for c in common]
            area = sum(p[0] for p in parts)
            if area < LEAST:
                continue
            centre = sum(p[0] * p[1] for p in parts) / area
            out.append(Contact(a.part.name, b.part.name, tuple(centre), tuple(na), float(area), tuple(common)))
    return out


def touch(a: Built, b: Built) -> Touch | None:
    """A touch between `a` and `b` that is not a planar contact: within `TOUCH`, on a cylinder (a rod in a press bore,
    a shaft in a pulley): its point and the cylinder's axis; else None (two parts meeting only along an edge or at a
    corner hold nothing)."""
    dist = BRepExtrema_DistShapeShape(a.shape, b.shape)
    if not dist.IsDone() or dist.NbSolution() < 1 or dist.Value() > TOUCH:
        return None
    p = dist.PointOnShape1(1)
    axis = None
    for shape in (a.shape, b.shape):
        for f in faces_of(shape):
            s = BRepAdaptor_Surface(f)
            if s.GetType() == GeomAbs_Cylinder:
                cyl = s.Cylinder()
                o, d = cyl.Axis().Location(), cyl.Axis().Direction()
                v = np.subtract(_vec(p), _vec(o))
                dv = np.asarray(_vec(d))
                if abs(np.linalg.norm(v - (v @ dv) * dv) - cyl.Radius()) <= TOUCH:
                    axis = tuple(dv)
                    break
        if axis is not None:
            break
    return Touch(a.part.name, b.part.name, _vec(p), axis) if axis is not None else None


def on_face(contact: Contact, point, axis, tol: float = 0.05) -> bool:
    """Whether a screw at `point` along `axis` passes through `contact`'s common area: the patch square to the screw,
    the point carried along the axis onto its plane inside it (its holes filled: the screw passes through one)."""
    n = np.asarray(contact.normal, float)
    a = np.asarray(axis, float)
    if abs(float(n @ a)) < 0.9:
        return False
    p = np.asarray(point, float)
    p = p - a * float((p - np.asarray(contact.centre)) @ n) / float(a @ n)
    for f in contact.faces:
        filled = BRepBuilderAPI_MakeFace(BRepTools.OuterWire_s(f), True).Face()
        if BRepClass_FaceClassifier(filled, gp_Pnt(*p), tol).State() != TopAbs_OUT:
            return True
    return False


@dataclass
class Link:
    """What joins two children: its screws, contacts, touch (or None) and `joint()` (or None)."""

    screws: list
    contacts: list
    touch: Touch | None
    jointed: Jointed | None

    def __bool__(self) -> bool:
        return bool(self.screws or self.contacts or self.touch or self.jointed)


class Graph:
    """The children of an evaluated assembly `node` and what joins them, found pair by pair on demand (boxes first)
    and kept: `link(a, b)`, `neighbours(a)`."""

    def __init__(self, node: Built):
        self.node = node
        self.kids = {name: c for name, c in node.children.items()
                     if c.part.kind != "tool" and c.solids()}
        self.boxes = {name: _box(c.shape, TOUCH * 2) for name, c in self.kids.items()}
        self._links: dict = {}
        self._joints = _joined(node)

    def link(self, a: str, b: str) -> Link:
        key = tuple(sorted((a, b)))
        if key not in self._links:
            x, y = self.kids[key[0]], self.kids[key[1]]
            if self.boxes[key[0]].IsOut(self.boxes[key[1]]):
                found = Link([], [], None, None)
            else:
                sc, ct = screws(x, y), contacts(x, y)
                tc = None if (sc or ct) else touch(x, y)
                found = Link(sc, ct, tc, None)
            if not found and key in self._joints:
                found.jointed = Jointed(key[0], key[1], self._joints[key])
            self._links[key] = found
        return self._links[key]

    def neighbours(self, a: str) -> list[str]:
        return [b for b in self.kids if b != a and self.link(a, b)]


def _joined(node: Built) -> dict:
    """`(a, b)` (sorted names of two direct children) -> the anchor's world point, for each `joint()` recorded by
    `node`'s part between ports of two direct children."""
    from aicad.core.part import Port
    from aicad.kernel.evaluate import port_frame

    def child_of(part):
        while part is not None and part.__dict__.get("_owner") is not node.part:
            part = part.__dict__.get("_owner")
        return part.name if part is not None and part.name in node.children else None

    out = {}
    for j in node.part.joints:
        if not isinstance(j.anchor, Port) or not isinstance(j.moving, Port):
            continue
        a, b = child_of(j.anchor.owner), child_of(j.moving.owner)
        if a is None or b is None or a == b:
            continue
        try:
            point = tuple(port_frame(node, j.anchor).origin)
        except Exception:  # builtin-ok: a joint whose frame cannot be read joins nothing here; its own checks say why
            continue
        out[tuple(sorted((a, b)))] = point
    return out


_GRAPHS: ContextVar[dict | None] = ContextVar("aicad_structure_graphs", default=None)


def graph(node: Built) -> Graph:
    """`node`'s `Graph`, made once per `run_checks` (`kernel.measure` sets the store), else fresh."""
    store = _GRAPHS.get()
    if store is None:
        return Graph(node)
    if id(node) not in store:
        store[id(node)] = (node, Graph(node))
    return store[id(node)][1]
```

- [ ] **Step 4: A part as members.** `src/aicad/kernel/members.py`:

```python
"""A part on a load path as frame members (E1 spec §3, Task 4): sliced at stations along one of its own axes (the
one nearest the line between its farthest attach points), each station's regions grouped (a piece a hole splits off
for one station joins its neighbours: `sections.composite`), regions of neighbouring stations that overlap linked,
chains of single links between junctions (a leg, a plate, a tongue) made beams whose compliance is integrated over
the stations they span (1/EI, 1/EA, 1/GJ averaged over the length: "its stiffness is integrated"), nodes at
junctions, chain ends, the stations nearest each attach point and every span/n. A portal's two legs are two chains
meeting at its plate: its sway is the frame's, not a composite section's."""
import math
from dataclasses import dataclass, field

import numpy as np
from OCP.gp import gp_Vec

from aicad.kernel.evaluate import Built
from aicad.kernel.sections import slice_regions, stations
from aicad.structure.data import KAPPA, NU, core_stiffness
from aicad.structure.frame import Beam, Frame, Tie
from aicad.structure.sections import composite, overlaps

SPAN_NODES = 10  # about this many nodes along a chain (spec: about 10 stations)


def own_axes(b: Built) -> list[np.ndarray]:
    """The part's own x, y and z, as placed (world)."""
    out = []
    for v in ((1, 0, 0), (0, 1, 0), (0, 0, 1)):
        w = gp_Vec(*v) if b.placement is None else gp_Vec(*v).Transformed(b.placement)
        out.append(np.array((w.X(), w.Y(), w.Z())))
    return out


def member_axis(b: Built, points) -> np.ndarray:
    """The axis a part is sliced along: of its own three, the one nearest the line between its two farthest attach
    points (its own z for fewer than two)."""
    pts = [np.asarray(p, float) for p in points]
    axes = own_axes(b)
    if len(pts) < 2:
        return axes[2]
    d = max(((q - p) for p in pts for q in pts), key=np.linalg.norm)
    if np.linalg.norm(d) < 1e-6:
        return axes[2]
    axis = max(axes, key=lambda a: abs(float(a @ d)))
    return axis if float(axis @ d) >= 0 else -axis


@dataclass
class Group:
    """One station's group: its position `s` along the axis, the length `w` it stands for, its `section`."""

    s: float
    w: float
    section: object


@dataclass
class MemberBeam:
    """A beam of a member: the frame's `beam`, the station `groups` it spans (in order), from height `h0` to `h1`
    along the member's axis."""

    beam: Beam
    groups: list
    h0: float = 0.0
    h1: float = 0.0


@dataclass
class Member:
    """A path part made frame members: `name`, `built`, `axis`, its `stations` (groups per station), `nodes` (group
    key -> frame node), `beams`, `e` and `g` (MPa), `slices` (how many it cut)."""

    name: str
    built: Built
    axis: np.ndarray
    e: float
    g: float
    groups: list = field(default_factory=list)  # per station: list of Group
    nodes: dict = field(default_factory=dict)
    beams: list = field(default_factory=list)
    slices: int = 0
    chains: list = field(default_factory=list)  # (group keys, node heights, nodes) per chain

    @property
    def length(self) -> float:
        """Its extent along its axis, face to face."""
        if not self.groups:
            return 0.0
        return (self.groups[-1][0].s + self.groups[-1][0].w / 2) - (self.groups[0][0].s - self.groups[0][0].w / 2)

    @property
    def start(self) -> float:
        """Its first face's position along its axis: where "along it" is measured from."""
        return self.groups[0][0].s - self.groups[0][0].w / 2 if self.groups else 0.0

    def nearest(self, frame: Frame, p) -> int:
        """The member node nearest the point `p`."""
        p = np.asarray(p, float)
        return min(self.nodes.values(), key=lambda k: float(np.linalg.norm(np.subtract(frame.nodes[k], p))))

    def attach(self, frame: Frame, p, tag=None) -> int:
        """A frame node at `p`, held to the nearest member node by a rigid arm (the node itself when it is there)."""
        n0 = self.nearest(frame, p)
        if float(np.linalg.norm(np.subtract(frame.nodes[n0], p))) < 1e-6:
            return n0
        k = frame.node(p)
        frame.ties.append(Tie(n0, k, arm=True, tag=tag or ("arm", self.name)))
        return k


def _group(raw: list, axis) -> list:
    """Each station's regions as `Group`s; pieces of one station that overlap one and the same region before it and
    one and the same after it (a member a hole splits for a moment) joined into one composite section. A portal's
    legs overlap different regions below them, so they stay two."""
    out = []
    for k, (s, w, regs) in enumerate(raw):
        if len(regs) > 1 and 0 < k < len(raw) - 1:
            prev, nxt = raw[k - 1][2], raw[k + 1][2]
            keyed: dict = {}
            for r in regs:
                key = (tuple(i for i, q in enumerate(prev) if overlaps(r, q, axis)),
                       tuple(i for i, q in enumerate(nxt) if overlaps(r, q, axis)))
                keyed.setdefault(key, []).append(r)
            merged = []
            for (before, after), rs in keyed.items():
                if len(rs) > 1 and len(before) == 1 and len(after) == 1:
                    merged.append(composite(rs, axis))
                else:
                    merged.extend(rs)
            regs = merged
        out.append([Group(s, w, r) for r in regs])
    return out


def build_member(frame: Frame, b: Built, e: float, attach, *, walls_t: float = 0.0, phi: float = 1.0,
                 axis=None, n: int = SPAN_NODES) -> Member:
    """`b` (a placed child) as frame members in `frame`: slice it (`walls_t` of walls over a core of stiffness share
    `phi`), group, link, chain. Each chain covers its stations' extent (to the part's faces at its ends); its nodes
    lie on its centroid line at its ends, at each attach point's height along it and about every span/n between;
    each beam integrates the compliance of the stations it spans; chains that meet (a leg on its plate) are held
    together by a rigid arm across their shared plane. `e` the modulus (MPa); `attach` the world points joints, loads
    and supports attach at."""
    axis = member_axis(b, attach) if axis is None else np.asarray(axis, float)
    m = Member(b.part.name or b.part.path, b, axis, e, e / (2 * (1 + NU.value)))
    raw = [(s, w, slice_regions(b.shape, axis, s, walls_t, phi)) for s, w in stations(b.shape, axis, n)]
    m.slices = len(raw)
    m.groups = _group(raw, axis)
    links: dict = {}
    for k in range(len(m.groups) - 1):
        for i, ga in enumerate(m.groups[k]):
            for j, gb in enumerate(m.groups[k + 1]):
                if overlaps(ga.section, gb.section, axis):
                    links.setdefault((k, i), []).append((k + 1, j))
                    links.setdefault((k + 1, j), []).append((k, i))

    def side(key, step):
        return [q for q in links.get(key, []) if q[0] - key[0] == step]

    heights = sorted(float(np.asarray(p, float) @ axis) for p in attach)
    span = (m.groups[-1][0].s + m.groups[-1][0].w / 2) - (m.groups[0][0].s - m.groups[0][0].w / 2)
    spacing = span / n
    starts = [(k, i) for k in range(len(m.groups)) for i in range(len(m.groups[k]))
              if len(side((k, i), -1)) != 1 or len(side(side((k, i), -1)[0], +1)) != 1]
    ends = {}
    for start in starts:
        chain, cur = [start], start
        while True:
            fw = side(cur, +1)
            if len(fw) != 1 or len(side(fw[0], -1)) != 1:
                break
            cur = fw[0]
            chain.append(cur)
        first, last = m.groups[chain[0][0]][chain[0][1]], m.groups[chain[-1][0]][chain[-1][1]]
        lo, hi = first.s - first.w / 2, last.s + last.w / 2
        cuts = sorted({lo, hi, *(h for h in heights if lo + 1e-6 < h < hi - 1e-6)})
        cuts = [c for i, c in enumerate(cuts) if i == 0 or c - cuts[i - 1] > 1e-3]  # attach heights 1µm apart: one
        filled = [cuts[0]]
        for c in cuts[1:]:
            gap = c - filled[-1]
            pieces = max(1, math.ceil(gap / spacing - 1e-9))
            filled += [filled[-1] + gap * (i + 1) / pieces for i in range(pieces)]
        groups = [m.groups[k][i] for k, i in chain]
        nodes = [_node_at(frame, m, chain, groups, h) for h in filled]
        for (h0, n0), (h1, n1) in zip(zip(filled, nodes), zip(filled[1:], nodes[1:])):
            _beam(frame, m, groups, h0, h1, n0, n1)
        ends[chain[0]] = nodes[0]
        ends[chain[-1]] = (nodes[0], nodes[-1])[1]
        m.chains.append((chain, filled, nodes))
    for chain, _, nodes in m.chains:  # chains that meet: a rigid arm across their shared plane
        for fwd in side(chain[-1], +1):
            nxt = next(c for c in m.chains if c[0][0] == fwd)
            frame.ties.append(Tie(nodes[-1], nxt[2][0], arm=True, tag=("meet", m.name)))
    return m


def _node_at(frame: Frame, m: Member, chain: list, groups: list, h: float) -> int:
    """A node on a chain's centroid line at height `h` along the axis: the centroid of the station whose interval
    holds it, moved along the axis to `h`."""
    g = min(groups, key=lambda g: 0.0 if abs(h - g.s) <= g.w / 2 + 1e-9 else abs(h - g.s))
    c = np.asarray(g.section.centre, float) + (h - g.s) * m.axis
    k = frame.node(c)
    m.nodes[(chain[0], round(h, 9))] = k
    return k


def _beam(frame: Frame, m: Member, groups: list, h0: float, h1: float, n0: int, n1: int) -> None:
    """A beam from height `h0` to `h1` along a chain, its compliance integrated over the stations it spans."""
    flex = np.zeros(4)
    spanned = []
    for g in groups:
        part = max(0.0, min(h1, g.s + g.w / 2) - max(h0, g.s - g.w / 2))
        if part > 0:
            sec = g.section
            flex += part / np.array((sec.area_eff, sec.i1_eff, sec.i2_eff, sec.j))
            spanned.append(g)
    L = h1 - h0
    A, I1, I2, J = L / flex
    first = spanned[0].section
    beam = Beam(n0, n1, m.e, m.g, A, I1, I2, J, KAPPA.value * A, KAPPA.value * A, first.e1, tag=(m.name, h0, h1))
    frame.beams.append(beam)
    m.beams.append(MemberBeam(beam, spanned, h0, h1))


def member_modulus(data, part, profile, axis, built: Built) -> float:
    """A member's E (MPa): a printed material's in-plane E, times its across-layer share when the member runs within
    45deg of the print direction (a tower printed upright); a metal's E."""
    from aicad.kernel.evaluate import placed_direction
    from aicad.process import print_direction_of
    from aicad.structure.data import Printed

    if not isinstance(data, Printed):
        return data.e.value
    d = np.asarray(placed_direction(built, print_direction_of(part, profile).value), float)
    d /= np.linalg.norm(d)
    across = abs(float(d @ axis)) >= math.cos(math.radians(45))
    return data.e.value * (data.e_ratio.value if across else 1.0)


def section_reduction(part, profile, data) -> tuple[float, float]:
    """`(walls_t, phi)`: a printed part's walls (`[fdm] walls` x the nozzle) and its core's stiffness share
    (`[fdm] infill` on the ASA curve); a metal's (0, 1): solid."""
    from aicad.process import process_of
    from aicad.structure.data import Printed

    if not isinstance(data, Printed) or process_of(part, profile).value != "fdm":
        return 0.0, 1.0
    return profile.walls * profile.nozzle.value, core_stiffness(profile.infill).value
```

- [ ] **Step 5: One graph per run.** `src/aicad/kernel/measure.py`'s `run_checks` becomes (the store set and reset beside `_UNITS`):

```python
def run_checks(built: Built, profile: Profile, on_error: OnError = aicad_errors_only) -> list[CheckResult]:
    """Every part's `checks()`, parent before children, in tree order. The
    checks of one run share their measured units (`_unit`)."""
    from aicad.checks import _MASS
    from aicad.kernel.mass import MassReader  # here: kernel.mass imports nothing of this module, but keeps it light

    from aicad.kernel.connections import _GRAPHS  # E1: one connection graph per assembly per run

    results: list[CheckResult] = []
    token = _UNITS.set({})
    graphs_token = _GRAPHS.set({})
    mass_token = _MASS.set(MassReader(built, profile))  # G2b: mass() and part.mass inside checks()
    try:
        for node in _walk(built):
            _stage("checks", node.part)
            results += _run_part(node, profile, on_error)
    finally:
        _UNITS.reset(token)
        _MASS.reset(mass_token)
        _GRAPHS.reset(graphs_token)
    return results
```

- [ ] **Step 6: Run them to see them pass.**

Run: `uv run pytest tests/structure/test_members.py tests/structure/test_slicing.py tests/test_meta.py tests/test_build.py -q`
Expected: all pass.

- [ ] **Step 7: Commit.**

```bash
git add src/aicad/kernel/connections.py src/aicad/kernel/members.py src/aicad/kernel/measure.py \
  tests/structure/test_members.py
git commit -m "E1 Task 4: a part as a graph of beams (stations at every step, a portal's legs, a hole's split, compliance integrated) and what joins children (screws, contacts, press fits, joint())

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

---
### Task 5: Loads and supports (model: opus)

**Files:**
- Create: `src/aicad/structure/holds.py` (pure: `Load`, `Support`, `Holds`, `holds`, `LoadError`), `src/aicad/kernel/loads.py` (forces from the model, carrying them to the path, supports), `tests/structure/test_loads.py`.
- Modify: `src/aicad/structure/__init__.py` (exports), `src/aicad/kits/mech/belt.py` (`Belt(..., tension=None)`, `.tension`), `src/aicad/diagnostics.py` (`STOPPING` + `"bad-load"`), main spec `docs/superpowers/specs/2026-09-26-aicad-design.md` §4.2 (its line).

**Interfaces:**
- *Consumes:* Task 1 (`data.KINDS`), Task 4 (`Graph`, its `link`, `neighbours`, `kids`); `aicad.checks.Declaration`, `check_part`, `short_name`; `kernel.belts.solve_belt`, `wrap_frame`; `kernel.mass.mass_and_centre`; `kernel.sizing._friction`; `kernel.evaluate.port_frame`, `placed_direction`; `aicad.parts.Foot`.
- *Produces:* the Task 5 rows. `holds()` refuses at the line with `bad-load`; nothing measures a `Holds` until Task 7, and `aicad` exports `holds`, `Load`, `Support` only then. `kernel.loads.held_at` imports `_group` and `_joint` from `kernel.frame_model` (Task 7) inside the function: nothing in this task calls it.

Decisions 16, 17, 18 hold the why.

- [ ] **Step 1: Write the failing test.** `tests/structure/test_loads.py`:

```python
"""Loads and supports (E1 Task 5, spec §2): the declarations refuse at the line naming the fix (bad-load); a belt's
tension, the weight and the agent's Loads become forces where they act; a load off the path reaches it through what
joins the parts; the feet under the path hold it; a belt's own pulls balance."""
import numpy as np
import pytest

from aicad import Assembly, Box, Datum, N, Part, build, mm
from aicad.core.units import UnitError
from aicad.kernel.connections import Graph
from aicad.kernel.loads import (balanced, belt_forces, carry, default_supports, stands, user_force, weight_forces)
from aicad.kernel.mass import MassReader
from aicad.kits import mech
from aicad.kits.mech.belt import BeltError
from aicad.parts import Foot
from aicad.profile import Profile
from aicad.structure import Load, LoadError, Support, holds
from tests.mech.test_belt_motion import Axis

PETG = Profile(process="fdm", material="petg")


class Plate(Part):
    """A 100 x 60 x 5 PETG plate on the origin, a frame port on its top at x 40."""

    process = "fdm"
    material = "petg"

    def build(self):
        self.body = Box(100 * mm, 60 * mm, 5 * mm)
        self.top_frame = Datum.frame(at=(40 * mm, 0 * mm, 5 * mm), normal="+z")
        self.port("top", self.top_frame)


class Block(Part):
    """A 20 x 20 x 10 PETG block, a frame port on its top."""

    process = "fdm"
    material = "petg"

    def build(self):
        self.body = Box(20 * mm, 20 * mm, 10 * mm)
        self.top_frame = Datum.frame(at=(0 * mm, 0 * mm, 10 * mm), normal="+z")
        self.port("top", self.top_frame)


class Stack(Assembly):
    """The block standing on the plate at x 30 (a contact), the plate on four feet."""

    def build(self):
        self.plate = Plate()
        self.block = Block().at(30 * mm, 0 * mm, 5 * mm)
        self.feet = Foot("SJ5003").at_each([(x * mm, y * mm, 0 * mm) for x in (-40, 40) for y in (-20, 20)])


@pytest.fixture(scope="module")
def stack():
    result = build(Stack(), PETG)
    assert result.ok
    return result.built


def test_declarations_refuse_at_the_line(stack):
    plate = stack.part.plate
    for make in (lambda: Load(plate, 2 * N), lambda: Load(plate.top, "2N"), lambda: Load(plate.top, 2 * N, kind="ever"),
                 lambda: Support(plate, "glued"), lambda: Support(5), lambda: Support(plate.top, "feet"),
                 lambda: holds(), lambda: holds(plate, plate), lambda: holds(plate, loads=5),
                 lambda: holds(plate, loads=[]), lambda: holds(plate, deflection=0 * mm)):
        with pytest.raises(LoadError) as err:
            make()
        assert err.value.code == "bad-load"
    with pytest.raises(UnitError):
        Load(plate.top, 2 * mm)


def test_a_belt_takes_a_tension():
    a = Axis()
    a.record()
    assert a.belt.tension is None
    with pytest.raises(BeltError) as err:
        mech.Belt([(a.pulley, "ccw"), (a.idler, "ccw")], ends=(a.carriage.clamp_a, a.carriage.clamp_b),
                  tension=0 * N)
    assert err.value.code == "bad-belt" and "over 0" in err.value.message
    set_to = mech.Belt([(a.pulley, "ccw"), (a.idler, "ccw")], ends=(a.carriage.clamp_a, a.carriage.clamp_b),
                       tension=30 * N)
    assert set_to.tension.value == pytest.approx(30.0)


def test_a_belts_pulls_balance_and_sit_on_its_wraps_and_clamps():
    built = build(Axis()).built
    forces = belt_forces(built, built.part.belt, 44.5, "belt")
    on = {f.part for f in forces}
    assert on == {"pulley", "idler", "carriage"} and balanced(forces)
    [pulley] = [f for f in forces if f.part == "pulley"]
    assert np.linalg.norm(pulley.force) == pytest.approx(2 * 44.5, rel=1e-3)  # both spans parallel: 2T


def test_the_weight_and_a_load(stack):
    reader = MassReader(stack, PETG)
    [w] = weight_forces(stack, reader, ["block"])
    grams = 20 * 20 * 10 / 1000 * 1.27
    assert w.force[2] == pytest.approx(-grams / 1000 * 9.80665) and w.point[2] == pytest.approx(10.0)
    f = user_force(stack, Load(stack.part.block.top, 3 * N), "loads")
    assert f.part == "block" and f.force == pytest.approx((0.0, 0.0, -3.0))  # into its face: -n
    assert tuple(f.point) == pytest.approx((30.0, 0.0, 15.0))


def test_a_load_off_the_path_reaches_it_through_what_joins_them(stack):
    g = Graph(stack)
    f = user_force(stack, Load(stack.part.block.top, 3 * N), "loads")
    [c] = carry(g, f, {"plate"})
    assert c.holder == "plate" and c.via == ("block",) and tuple(c.point) == pytest.approx((30.0, 0.0, 15.0))
    assert carry(g, f, {"block"})[0].via == ()


def test_the_feet_under_the_path_hold_it(stack):
    g = Graph(stack)
    held = default_supports(g, {"plate"})
    assert len(held) == 4 and all(h.foot and h.holder == "plate" for h in held)
    # with only the block on the path, the plate stands on feet: it is ground, and a load on it goes to the floor
    assert stands(g, "plate", {"block"})
    on_plate = user_force(stack, Load(stack.part.plate.top, 3 * N), "loads")
    assert carry(g, on_plate, {"block"}) == []
```

- [ ] **Step 2: Run it to see it fail.**

Run: `uv run pytest tests/structure/test_loads.py -q`
Expected: FAIL, `ModuleNotFoundError: No module named 'aicad.kernel.loads'`.

- [ ] **Step 3: The declarations.** `src/aicad/structure/holds.py`:

```python
"""Loads, supports and `holds()` (E1 spec §2, §3): the declarations a part yields from `checks()`; the kernel
measures them (`aicad.kernel.structure`).

    yield holds(self.x_motor_tower, self.base, self.x_idler_tower,      # the parts on the load path
                loads=self.x_belt, deflection=0.5 * mm)                  # or loads=all (the default)
    yield holds(self.bracket, loads=Load(self.bracket.tip, 20 * N, kind="short"), supports=Support(self.wall))

Loads come from the model: a `mech.Belt`'s tension (its `tension=`, else Gates' general), each part's weight
("weight"), a `mech.drives` check's peak force, and the agent's own `Load`s. A load on a part off the path reaches it
through what joins them (screws, contacts, a press-fit rod, a joint()). Supports: `Support`s, else the feet under the
path and the parts off it that stand on feet. Errors are `bad-load`, at the line.

Pure Python: never imports OCP or `aicad.kernel`."""
from dataclasses import dataclass

from aicad.checks import Declaration, check_part, short_name
from aicad.core.graph import ModelError
from aicad.core.part import Part, PartPattern, Port
from aicad.core.units import Quantity, require, value_text
from aicad.errors import caller_source
from aicad.structure.data import KINDS

SUPPORTS = ("fixed", "pinned", "feet")
WEIGHT = "weight"


class LoadError(ModelError):
    """A load, support or path `holds` cannot take (E1 spec §7): `bad-load`, at the line, naming the fix."""

    code = "bad-load"


def _bad(message: str, source) -> LoadError:
    return LoadError(message, source=source)


class Load:
    """`Load(port, force, *, moment=None, kind="sustained")`: an external load on `port` (a face, datum or frame port
    of a child; the agent's own: a pen pressing, a hand pushing). `force` a force (along the port's `load=`
    direction, else into its face: along -n) or three forces (x, y, z in the assembly's axes); `moment` three
    torques, or None; `kind` "sustained" (it stays: weight, tension) or "short" (an impact, a push)."""

    def __init__(self, port, force, *, moment=None, kind: str = "sustained"):
        source = caller_source()
        if not isinstance(port, Port) or port.kind not in ("face", "datum", "frame"):
            raise _bad(f"Load takes a child's face, datum or frame port (self.pen.tip), got {value_text(port)}: a load "
                       f"on no port; give the part a port where the load acts (self.port('tip', ...))", source)
        if isinstance(force, Quantity):
            require(force, "force", "Load force", source)
        elif isinstance(force, (tuple, list)) and len(force) == 3:
            force = tuple(require(f, "force", "Load force", source) for f in force)
        else:
            raise _bad(f"Load force is a force (2*N, along the port's load direction) or three (x, y, z: "
                       f"(0*N, 0*N, -2*N)), got {value_text(force)}", source)
        if moment is not None:
            if not (isinstance(moment, (tuple, list)) and len(moment) == 3):
                raise _bad(f"Load moment is three torques (x, y, z: (0*N*m, 0*N*m, 0.1*N*m)), got "
                           f"{value_text(moment)}", source)
            moment = tuple(require(t, "torque", "Load moment", source) for t in moment)
        if kind not in KINDS:
            raise _bad(f"Load kind is 'sustained' (it stays: weight, tension) or 'short' (a push, an impact), got "
                       f"{value_text(kind)}", source)
        self.port, self.force, self.moment, self.kind, self.source = port, force, moment, kind, source

    def __repr__(self) -> str:
        return f"Load({self.port}, {value_text(self.force)}, kind={self.kind!r})"


class Support:
    """`Support(target, kind="fixed")`: what holds the path. `target` a port of a part on the path (held there:
    "fixed" all six ways, "pinned" in place but free to turn), or a child off the path that holds it (a wall, a
    desk: the path held where it joins it, "fixed" or "pinned"), or a part on the path with "feet" (held at each
    `aicad.parts.Foot` under it)."""

    def __init__(self, target, kind: str = "fixed"):
        source = caller_source()
        if kind not in SUPPORTS:
            raise _bad(f"Support kind is 'fixed', 'pinned' or 'feet', got {value_text(kind)}", source)
        if isinstance(target, Port):
            if kind == "feet":
                raise _bad(f"Support(..., 'feet') takes a part (the feet under it), got the port {target}", source)
        elif isinstance(target, (Part, PartPattern)):
            check_part(target, "Support target", source)
        else:
            raise _bad(f"Support takes a port of a part on the path (self.base.mount), a child that holds the path "
                       f"(self.wall), or a part with 'feet', got {value_text(target)}: a support on nothing", source)
        self.target, self.kind, self.source = target, kind, source

    def __repr__(self) -> str:
        what = str(self.target) if isinstance(self.target, Port) else short_name(self.target)
        return f"Support({what}, {self.kind!r})"


@dataclass(frozen=True, eq=False)
class Holds(Declaration):
    """`holds(...)`'s declaration (E1 spec §3): the `path` (child parts, a pattern's instances, a split's pieces),
    `loads` (None: all the model's; else belts, `Load`s, drives checks and "weight"), `supports` (`Support`s; () for
    the defaults), `deflection` (a limit, or None)."""

    path: tuple = ()
    loads: tuple | None = None
    supports: tuple = ()
    deflection: Quantity | None = None

    def default_name(self) -> str:
        names = [short_name(p) for p in self.path]
        return f"holds({', '.join(names[:4])}{', ...' if len(names) > 4 else ''})"


def _path(items, source) -> tuple:
    out = []
    for item in items:
        pieces = getattr(item, "pieces", None)  # an fdm.split (Task 9): its pieces
        if pieces is not None:
            out.extend(pieces)
            continue
        if isinstance(item, PartPattern):
            check_part(item, "holds path", source)
            out.extend(item.instances)
            continue
        check_part(item, "holds path", source)
        out.append(item)
    if not out:
        raise _bad("holds takes the parts on the load path, in order: holds(self.tower, self.base, self.idler_tower)",
                   source)
    if len({id(p) for p in out}) != len(out):
        raise _bad("holds' path names a part twice: each part on it once", source)
    return tuple(out)


def _loads(loads, source) -> tuple | None:
    from aicad.kits.mech.belt import Belt

    if loads is None or loads is all:
        return None
    items = list(loads) if isinstance(loads, (list, tuple)) else [loads]
    for item in items:
        ok = (isinstance(item, (Belt, Load)) or item == WEIGHT or type(item).__name__ == "Drives")
        if not ok:
            raise _bad(f"holds loads= takes a child mech.Belt (its tension), a Load, a mech.drives check (its peak "
                       f"force), 'weight', or a list of them (default: all of the model's), got {value_text(item)}",
                       source)
        if isinstance(item, Belt):
            check_part(item, "holds loads", source)
    if not items:
        raise _bad("holds loads= is empty: leave it out for all of the model's loads", source)
    return tuple(items)


def holds(*path, loads=None, supports=None, deflection=None, name: str | None = None) -> Holds:
    """The parts of `path` (in order along the load path: child parts, part patterns, an `fdm.split`) hold their
    `loads` (default all: every belt's tension, the parts' weight, every `drives` check's peak force, every `Load`
    given; a belt, a Load, a drives check or "weight", or a list of them), held by `supports` (default: the feet under
    the path, then the parts off it that stand on feet), each part deflecting at most `deflection` at its loads when
    given. Measured as a frame (spec §3): each part sliced into beams, solved with its joints rigid and pinned (the
    two bounds), each member's stress against its print direction's allowable, each joint against its fasteners'
    capacity, each answer with its validity."""
    source = caller_source()
    parts = _path(path, source)
    items = _loads(loads, source)
    held = () if supports is None else (tuple(supports) if isinstance(supports, (list, tuple)) else (supports,))
    for s in held:
        if not isinstance(s, Support):
            raise _bad(f"holds supports= takes Support(...)s, got {value_text(s)}", source)
    if deflection is not None:
        deflection = require(deflection, "length", "holds deflection", source)
        if not deflection.value > 0:
            raise _bad(f"holds deflection is a limit over 0, got {deflection}", source)
    return Holds(path=parts, loads=items, supports=held, deflection=deflection, name=name, source=source)
```

`src/aicad/structure/__init__.py` gains, after its docstring:

```python
from aicad.structure.holds import Holds, Load, LoadError, Support, holds

__all__ = ["Holds", "Load", "LoadError", "Support", "holds"]
```

- [ ] **Step 4: A belt's tension.** In `src/aicad/kits/mech/belt.py`'s `Belt`:
  - the docstring's last sentence becomes "`tension` (E1) the span tension it is set to (a force), else Gates' general for its width: what `holds` and belt_ok's frame rule load the frame with. Errors are `bad-belt`, at this line.";
  - `__init__` gains `tension=None` after `lockable=True`;
  - before the `for name, value in (...)` that sets the attributes:

```python
        if tension is not None:
            tension = require(tension, "force", "Belt tension", source)
            if not tension.value > 0:
                raise BeltError(f"tension is the belt's span tension, a force over 0 (Gates' general for a 6mm GT2 is "
                                f"{spec.t_general}), got {tension}", source=source)
```

  - the attribute tuple gains `("_tension", tension)`;
  - after the `lockable` property:

```python
    @property
    def tension(self):
        """The span tension it is set to (E1, `tension=`), or None: Gates' general for its width."""
        return self._tension
```

- [ ] **Step 5: The loads in the kernel.** `src/aicad/kernel/loads.py`:

```python
"""The loads `holds` checks (E1 spec §2, Task 5), generated from the model: a belt's span tension at its wraps and
clamps, each part's weight at its centre of mass (gravity the built root's -z), a `drives` check's peak force at the
moved mass's centre, and the agent's own `Load`s; each carried to the path through what joins the parts
(`kernel.connections`), and the supports that hold the path. Working units N, mm, N·mm."""
from collections import deque
from dataclasses import dataclass

import numpy as np

from aicad.kernel.evaluate import Built, placed_direction, port_frame

G_MM = 9806.65  # mm/s², standard gravity (G2b's `drive_data.G`)


@dataclass(eq=False)
class Force:
    """A load on the child `part`: `force` (N) and `moment` (N·mm) at the world `point` (mm), its `kind` ("sustained"
    or "short"), the `case` it belongs to, and `what` it is in words."""

    part: str
    point: np.ndarray
    force: np.ndarray
    moment: np.ndarray
    kind: str
    case: str
    what: str


@dataclass(eq=False)
class Carried:
    """A load where it reaches the path: on `holder` (a path part) at `point`, `force` and `moment`, carried
    through `via` (the children between, in order); `of` the load it came from."""

    holder: str
    point: np.ndarray
    force: np.ndarray
    moment: np.ndarray
    via: tuple
    of: Force


def child_of(node: Built, part) -> str | None:
    """The name of `node`'s direct child that is `part` or holds it."""
    while part is not None and part.__dict__.get("_owner") is not node.part:
        part = part.__dict__.get("_owner")
    return part.name if part is not None and part.name in node.children else None


def belt_forces(node: Built, belt, tension: float, case: str) -> list[Force]:
    """`belt`'s span tension `tension` (N) on each wrap (the two spans' pulls, at the wrap's centre) and each clamp
    (its span's pull, at its exit point): sustained. The pulls of one belt balance."""
    from aicad.kernel.belts import solve_belt, wrap_frame

    solved = solve_belt(node, belt)
    plane, spans = solved.plane, solved.path.spans

    def unit(a, b):
        d = np.asarray(plane.dir3(np.subtract(b, a) / max(np.linalg.norm(np.subtract(b, a)), 1e-12)))
        return d / np.linalg.norm(d)

    out = []
    for k, w in enumerate(belt.wraps):
        inc, outg = (spans[k], spans[k + 1]) if not belt.closed else (spans[k - 1], spans[k])
        pull = tension * (unit(inc.end, inc.start) + unit(outg.start, outg.end))
        origin, _ = wrap_frame(node, w)
        out.append(Force(child_of(node, w.part), np.asarray(origin, float), pull, np.zeros(3), "sustained", case,
                         f"{belt.name}'s {tension:.3g}N spans on {w.spec.label}"))
    for i, end in enumerate(solved.ends):
        span = spans[0] if i == 0 else spans[-1]
        a, b = (span.start, span.end) if i == 0 else (span.end, span.start)
        out.append(Force(child_of(node, end.owner), np.asarray(plane.to3(end.point), float), tension * unit(a, b),
                         np.zeros(3), "sustained", case, f"{belt.name}'s {tension:.3g}N span at {end.port}"))
    return out


def weight_forces(node: Built, reader, names, case: str = "weight") -> list[Force]:
    """Each child's (of `names`) weight at its centre of mass, along the world's -z: sustained."""
    from aicad.kernel.mass import mass_and_centre

    out = []
    for name in names:
        b = node.children[name]
        grams, centre = mass_and_centre([b], reader.profile)
        if centre is None or grams <= 0:
            continue
        out.append(Force(name, np.asarray(centre, float), np.array((0.0, 0.0, -grams / 1000 * G_MM / 1000)),
                         np.zeros(3), "sustained", case, f"{name}'s weight, {grams:.4g}g"))
    return out


def drive_forces(node: Built, decl, reader, case: str) -> list[Force]:
    """A `drives` check's peak force, m·a plus its slide's friction (the check's own figures), at the moved mass's
    centre along the slide: short."""
    from aicad.kernel.mass import mass_and_centre
    from aicad.kernel.sizing import _friction

    slide = decl.slide
    parts = list(slide.moving)
    grams, centre = mass_and_centre([n for p in parts for n in reader.nodes(p)], reader.profile)
    m_kg = grams / 1000
    v = np.asarray(placed_direction(node, slide.vector), float)
    up = float(v[2])
    fric = _friction(decl, m_kg, parts, max(0.0, 1 - up * up) ** 0.5)[0]
    peak = m_kg * decl.accel.value / 1000 + fric
    return [Force(child_of(node, slide.part), np.asarray(centre, float), peak * v, np.zeros(3), "short", case,
                  f"{decl.label}'s peak {peak:.3g}N (m·a + friction)")]


def user_force(node: Built, load, case: str) -> Force:
    """A `Load` as a `Force`: along its port's `load=` direction (else into its face, -n) or as given (x, y, z)."""
    frame = port_frame(node, load.port)
    holder = child_of(node, load.port.owner)
    if isinstance(load.force, tuple):
        f = np.array([q.value for q in load.force], float)
    else:
        if load.port.load is not None:
            owner = node.children[holder]
            d = np.asarray(placed_direction(owner, load.port.load), float)
        else:
            d = -np.asarray(frame.n, float)
        f = load.force.value * d / np.linalg.norm(d)
    moment = np.zeros(3) if load.moment is None else np.array([t.value * 1000 for t in load.moment])  # N·m -> N·mm
    return Force(holder, np.asarray(frame.origin, float), f, moment, load.kind, case, f"the Load on {load.port}")


def _structural(graph, name: str) -> bool:
    """Whether loads may pass through child `name`: not a belt (its band touches its pulleys and clamps)."""
    from aicad.kits.mech.belt import Belt

    return not isinstance(graph.kids[name].part, Belt)


def entry(link) -> np.ndarray:
    """Where a link joins two children: its screws' centroid, else its largest contact's centre, else its touch,
    else its joint's anchor."""
    if link.screws:
        return np.mean([s.point for s in link.screws], axis=0)
    if link.contacts:
        return np.asarray(max(link.contacts, key=lambda c: c.area).centre, float)
    if link.touch is not None:
        return np.asarray(link.touch.point, float)
    return np.asarray(link.jointed.point, float)


def carry(graph, force: Force, path: set) -> list[Carried]:
    """Where `force` reaches the path: on its own part when that is on it; else on the path parts reached in the
    fewest steps through the parts off it that hang on it (belts left out; a part off the path that stands on feet is
    ground: a load reaching it goes to the floor, not the path); one holder, at the load's own point (an arm to it);
    several, the load shared equally, each share at the link that enters its part (a rod across two towers is simply
    supported by them); none: []."""
    if force.part in path:
        return [Carried(force.part, force.point, force.force, force.moment, (), force)]
    if stands(graph, force.part, path):
        return []
    seen, queue, found, depth_found = {force.part: ()}, deque([force.part]), [], None
    while queue:
        cur = queue.popleft()
        chain = seen[cur]
        if depth_found is not None and len(chain) >= depth_found:
            break
        for nb in graph.neighbours(cur):
            if nb in seen or not _structural(graph, nb):
                continue
            if nb in path:
                found.append((nb, chain + (cur,)))
                depth_found = len(chain) + 1
                continue
            if stands(graph, nb, path):
                continue
            seen[nb] = chain + (cur,)
            queue.append(nb)
    if not found:
        return []
    if len(found) == 1:
        holder, chain = found[0]
        return [Carried(holder, force.point, force.force, force.moment, chain, force)]
    share = 1.0 / len(found)
    return [Carried(h, entry(graph.link(chain[-1], h)), force.force * share, np.zeros(3), chain, force)
            for h, chain in found]


@dataclass(eq=False)
class Held:
    """A support: path part `holder` held at `point` by the ground, through a tie in `frame` (rows) holding `dofs` (0-2
    along, 3-5 about its rows) in the rigid bound and `pinned_dofs` in the pinned one (a row of screws is free to
    turn about its line, one screw every way); `what` it is (a foot, a part standing on feet, a Support)."""

    holder: str
    point: np.ndarray
    dofs: tuple
    pinned_dofs: tuple
    what: str
    foot: bool = False
    frame: tuple = ((1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0))


def held_at(graph, p: str, nb: str, what: str) -> list[Held]:
    """The supports where path part `p` joins `nb` (a part off the path that holds it): one per screw group (the
    screws through one contact patch: fixed in the rigid bound; pinned, free to turn about a row's line, or every way
    for one screw), else one at the link (held in place, free to turn in the pinned bound)."""
    from aicad.kernel.frame_model import _group, _joint

    link = graph.link(p, nb)
    out = []
    for screws, contact in _group(link.screws, link.contacts):
        j = _joint(p, nb, screws, contact)
        out.append(Held(p, j.point, (0, 1, 2, 3, 4, 5), j.held("pinned"), what, frame=j.frame))
    if not out:
        out.append(Held(p, entry(link), (0, 1, 2, 3, 4, 5), (0, 1, 2), what))
    return out


def default_supports(graph, path: set) -> list[Held]:
    """The feet under the path (each `aicad.parts.Foot` touching a path part: held in place at its contact), then
    the parts off the path that stand on feet (each held where it joins the path: `held_at`)."""
    from aicad.parts import Foot

    out = []
    for p in sorted(path):
        for nb in graph.neighbours(p):
            if nb in path or not _structural(graph, nb):
                continue
            if isinstance(graph.kids[nb].part, Foot):
                out.append(Held(p, entry(graph.link(p, nb)), (0, 1, 2), (0, 1, 2), f"the foot {nb}", foot=True))
            elif stands(graph, nb, path):
                out += held_at(graph, p, nb, f"{nb} (it stands on feet)")
    return out


def stands(graph, start: str, path: set) -> bool:
    """Whether the child `start`, off the path, stands on feet: a Foot itself, or one reached through parts off the
    path (memoised on the graph for this path)."""
    from aicad.parts import Foot

    memo = graph.__dict__.setdefault("_stands", {})
    key = (start, frozenset(path))
    if key in memo:
        return memo[key]
    seen, queue, found = {start}, deque([start]), False
    while queue and not found:
        cur = queue.popleft()
        if isinstance(graph.kids[cur].part, Foot):
            found = True
            break
        for nb in graph.neighbours(cur):
            if nb not in seen and nb not in path and _structural(graph, nb):
                seen.add(nb)
                queue.append(nb)
    memo[key] = found
    return found


def neighbour_supports(graph, path: set) -> list[Held]:
    """Every part off the path that joins it, held where it joins (`held_at`): the fallback when nothing stands on
    feet."""
    out = []
    for p in sorted(path):
        for nb in graph.neighbours(p):
            if nb not in path and _structural(graph, nb):
                out += held_at(graph, p, nb, nb)
    return out


def balanced(forces) -> bool:
    """Whether loads balance: their resultant force and moment (about the origin) vanish, to 1e-6 of their size."""
    if not forces:
        return True
    F = sum(f.force for f in forces)
    M = sum(f.moment + np.cross(f.point, f.force) for f in forces)
    size = sum(np.linalg.norm(f.force) for f in forces) or 1.0
    reach = max(np.linalg.norm(f.point) for f in forces) or 1.0
    return np.linalg.norm(F) <= 1e-6 * size and np.linalg.norm(M) <= 1e-6 * size * reach
```

- [ ] **Step 6: The code.** `src/aicad/diagnostics.py`, in `STOPPING` after `"bad-belt",`:

```python
    # E1 (aicad.structure): a load on no port, a support on nothing, a path that is not connected
    "bad-load",
```

Main spec §4.2, after the `bad-belt` line:

```markdown
- `bad-load` (error): a load on no port, a support on nothing (or on a part of the path, which is held at a port), a path that is not connected, a `loads=` item that is not a load; at the line, or a failed `holds` with this code when found at measure time (E1)
```

- [ ] **Step 7: Run them to see them pass.**

Run: `uv run pytest tests/structure/test_loads.py tests/test_meta.py tests/mech/test_belt.py tests/mech/test_belt_ok.py -q`
Expected: all pass.

- [ ] **Step 8: Commit.**

```bash
git add src/aicad/structure/holds.py src/aicad/structure/__init__.py src/aicad/kernel/loads.py \
  src/aicad/kits/mech/belt.py src/aicad/diagnostics.py docs/superpowers/specs/2026-09-26-aicad-design.md \
  tests/structure/test_loads.py
git commit -m "E1 Task 5: loads and supports: Load, Support and holds() refused at the line (bad-load); a belt's tension (Belt(tension=)), the weight, drives' peaks and Loads as forces, carried to the path; the feet that hold it

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

---
### Task 6: Joints that carry load, and `screw_fits(load=)` (model: opus)

**Files:**
- Create: `src/aicad/structure/joints.py` (pure), `tests/structure/test_joints.py`.
- Modify: `src/aicad/checks.py` (`ScrewFits.load/shear/kind`; `screw_fits(..., load=None, shear=None, kind="sustained")`), `src/aicad/kernel/hole_checks.py` (`Outcome.warns/inputs`, `GOVERNS_FIX`, `_rated`, both passing returns, `_nut_fits`' `profile`), `src/aicad/kernel/measure.py` (the `ScrewFits` dispatch passes `warns` and `inputs`), `src/aicad/diagnostics.py` (`ALLOWABLE` + `"capacity-unknown"`), main spec §4.2.

**Interfaces:**
- *Consumes:* Task 1 (`data.capacity`, `preload`, `safety`, `K_NUT`, `CREEP_ASSUMED`, `MU_ASSUMED`, `Printed`; `process.mechanical_of`); `aicad.hole.checks.size_name`; `aicad.checks.Input`.
- *Produces:* the Task 6 rows: `shares(points, force, moment, edge=None, lap=False)` (force (Fn, Fu, Fv) and moment (Mn, Mu, Mv) in a joint's rows; Fn pulls the heads' part away when negative), `rate(...)` → `Rating(use, governs, lines, unknown)`, `tab_stress`. Task 7's `holds` rates every joint through them.

Decisions 22, 23, 24 hold the why.

- [ ] **Step 1: Write the failing test.** `tests/structure/test_joints.py`:

```python
"""Joints that carry load (E1 Task 6, spec §4, §9.1): a screw group's shares (even pull, prying about its patch's
edge, a lap's couple, twist), each screw rated against what a printed part holds (pull-out, head bearing, slip or the
shank's bearing), the M3 insert's 1.17kN in PETG, preload T/(K·d), a tab's bending, and screw_fits(load=)."""
import pytest

from aicad import M2, M2_HEATSET, M3_FLAT, M3_HEATSET, Assembly, Box, Holes, N, Part, build, hole, mm, screw_fits
from aicad.core.graph import ModelError
from aicad.core.units import UnitError
from aicad.profile import Profile
from aicad.structure import data as d
from aicad.structure import joints as jt

PETG = Profile(process="fdm", material="petg")
PETG_D = d.PRINTED["petg"]


def test_the_m3_insert_holds_1_17kn_in_petg_and_preload_is_t_over_kd():
    cap = d.capacity("insert", "M3", "petg")
    assert cap.pull == pytest.approx(1170) and cap.source.kind == "typical" and "CNC Kitchen" in cap.source.title
    assert cap.cap == 1.5 and "assumed" in cap.cap_source.note
    assert d.preload(1.0, 3.0) == pytest.approx(1111.1, rel=1e-4)  # 1N·m / (0.3 x 3mm)
    assert d.preload(1.0, 3.0, k=0.2) == pytest.approx(1666.7, rel=1e-4)
    assert d.capacity("insert", "M2", "petg").pull is None  # no data: capacity unknown


def test_shares_pull_evenly_pry_about_the_patch_edge_and_twist():
    square = [(-10.0, -10.0), (10.0, -10.0), (-10.0, 10.0), (10.0, 10.0)]
    even = jt.shares(square, (-400.0, 0.0, 0.0), (0.0, 0.0, 0.0))
    assert [s.tension for s in even] == pytest.approx([100.0] * 4)
    # a moment about u (lever: each screw's v) turns the joint about the patch's edge at v = -20: the far row works
    pried = jt.shares(square, (0.0, 0.0, 0.0), (0.0, 1000.0, 0.0), edge=(-20.0, 20.0, -20.0, 20.0))
    far = 1000.0 * 30 / (2 * 10 ** 2 + 2 * 30 ** 2)
    assert max(s.tension for s in pried) == pytest.approx(far)
    twist = jt.shares(square, (0.0, 0.0, 0.0), (800.0, 0.0, 0.0))  # Mn·r/Σr²
    assert twist[0].shear == pytest.approx(800.0 * 14.142 / (4 * 200), rel=1e-4)
    lap = jt.shares([(-10.0, 0.0), (10.0, 0.0)], (0.0, 0.0, 0.0), (0.0, 1000.0, 0.0), lap=True)
    assert all(s.tension == 0 for s in lap)  # a lap's moment about its row is the couple across its plies, not a pull


def test_a_screw_is_rated_by_what_governs():
    screw = M3_FLAT
    short = jt.rate(jt.Share(300.0, 0.0), kind="insert", screw=screw, into=PETG_D, through=PETG_D, case_kind="short",
                    profile=PETG, t_through=3.0, t_into=5.2)
    assert short.use == pytest.approx(300 / (1170 / 2.5)) and short.governs == "pull-out"
    sustained = jt.rate(jt.Share(300.0, 0.0), kind="insert", screw=screw, into=PETG_D, through=PETG_D,
                        case_kind="sustained", profile=PETG, t_through=3.0, t_into=5.2)
    assert sustained.use == pytest.approx(300 / (1170 * 0.8 / 4)) and any("x0.8 creep" in x for x in sustained.lines)
    held = jt.rate(jt.Share(0.0, 50.0), kind="insert", screw=screw, into=PETG_D, through=PETG_D, case_kind="short",
                   profile=PETG, t_through=3.0, t_into=5.2)
    assert held.use == 0 and "held by friction" in held.lines[0] and "against steel" in held.lines[0]
    slips = jt.rate(jt.Share(0.0, 400.0), kind="insert", screw=screw, into=PETG_D, through=PETG_D, case_kind="short",
                    profile=PETG, t_through=3.0, t_into=5.2)
    assert slips.governs == "shank bearing" and slips.use == pytest.approx(400 / (65.94 * 3 * 3 / 2.5))
    unknown = jt.rate(jt.Share(100.0, 0.0), kind="insert", screw=M2, into=PETG_D, through=PETG_D, case_kind="short",
                      profile=PETG, t_through=3.0, t_into=3.0)
    assert "capacity unknown" in unknown.unknown


def test_a_tabs_bending_stress():
    assert jt.tab_stress(100.0, 12.0, 14.0, 6.0) == pytest.approx(6 * 100 * 12 / (14 * 36))


class Base(Part):
    process = "fdm"
    size = "M3"

    def build(self):
        self.block = Box(40 * mm, 20 * mm, 20 * mm)
        insert = M3_HEATSET if self.size == "M3" else M2_HEATSET
        self.inserts = Holes(hole.insert(insert), at=[(-10 * mm, 0 * mm), (10 * mm, 0 * mm)]).through(self.block.top)


class Lid(Part):
    process = "fdm"
    size = "M3"

    def build(self):
        self.plate = Box(40 * mm, 20 * mm, 3 * mm)
        spec = hole.clearance(M3_FLAT, seat="countersink") if self.size == "M3" else hole.clearance(M2)
        self.screws = Holes(spec, at=[(-10 * mm, 0 * mm), (10 * mm, 0 * mm)]).through(self.plate.top)


def _stack(**kw):
    size = kw.pop("size", "M3")

    class Stack(Assembly):
        def build(self):
            self.base = type("B", (Base,), {"size": size})()
            self.lid = type("L", (Lid,), {"size": size})().at(0 * mm, 0 * mm, 20 * mm)

        def checks(self):
            screw, length = (M3_FLAT, 8 * mm) if size == "M3" else (M2, 6 * mm)
            yield screw_fits(screw, length, through=self.lid.screws, into=self.base.inserts, **kw)

    [c] = [c for c in build(Stack(), PETG).checks if c.name.startswith("screw_fits")]
    return c


def test_screw_fits_rates_its_screws_under_load():
    ok = _stack(load=600 * N, kind="short")
    assert ok.passed and "each of 2 screws carries 300N along it" in ok.message and "pull-out governs" in ok.message
    assert any("pull-out 300N against 1170N" in str(i) for i in ok.inputs)
    over = _stack(load=600 * N)  # sustained: x0.8 creep, / 4
    assert not over.passed and "pull-out is x1.3 of its capacity" in over.message and "nut trap" in over.message
    unchanged = _stack()
    assert unchanged.passed and "carries" not in unchanged.message


def test_screw_fits_warns_when_its_capacity_is_unknown():
    c = _stack(size="M2", load=50 * N, kind="short")
    assert c.passed and c.warns == "capacity-unknown" and "capacity unknown" in c.message


def test_screw_fits_refuses_a_bad_load():
    with pytest.raises(UnitError):  # as its length is: a force like 10*N
        screw_fits(M3_FLAT, 8 * mm, through=Lid().screws, into=Base().inserts, load=5 * mm)
    for kw in ({"shear": -1 * N}, {"kind": "forever"}):
        with pytest.raises(ModelError) as err:
            screw_fits(M3_FLAT, 8 * mm, through=Lid().screws, into=Base().inserts, **kw)
        assert err.value.code == "bad-check-args"
```

- [ ] **Step 2: Run it to see it fail.**

Run: `uv run pytest tests/structure/test_joints.py -q`
Expected: FAIL, `ImportError: cannot import name 'joints' from 'aicad.structure'`.

- [ ] **Step 3: The joint math.** `src/aicad/structure/joints.py`:

```python
"""Joints that carry load (E1 spec §4): a screw group's forces shared among its screws (an elastic bolt group;
prying about its contact's far edge; a lap's moment about its row the couple across its plies), and each screw
checked against what a printed part holds: pull-out (inserts, direct screws, nut traps: `data.capacity`), its head
bearing on the plastic, its shear by friction (preload T/(K·d) at the torque cap, less a week's creep) or else by
the shank bearing on the plies; the torque cap reported. Each capacity ÷ the safety factor. N, mm. Pure."""
import math
from dataclasses import dataclass, field

from aicad.structure import data as d


@dataclass(frozen=True)
class Share:
    """One screw's share of a joint's load: `tension` along it (N, pulling its head toward the part it is driven
    into's far side), `shear` across it (N)."""

    tension: float
    shear: float


def shares(points, force, moment, edge=None, lap: bool = False) -> list[Share]:
    """Each screw's share of a group's `force` (Fn along the screws, from the head's part into the other; Fu, Fv
    across, along the group's rows u and v) and `moment` (Mn about the screws' axis, Mu and Mv about u and v), its
    screws at `points` (u, v) from their centroid. Tension: the pull apart (−Fn) shared evenly, plus prying: a moment
    about an in-plane axis turns the joint about an edge of its contact patch (`edge` (u_min, u_max, v_min, v_max)
    from the centroid: the edge that loads the worst screw most; None: about the screws' own centroid), each screw
    taking |M|·c/Σc² (c its distance from that edge); a lap's moment about its row (Mu) is carried as the couple
    across its plies instead, which the frame puts into shear. Shear: the in-plane force shared evenly plus the twist
    Mn·r/Σr²."""
    n = len(points)
    fn, fu, fv = force
    mn, mu, mv = moment
    tensions = [max(0.0, -fn) / n] * n
    for m, axis in ((mu, 1), (mv, 0)):  # Mu turns about u: its lever is each screw's v (and Mv's its u)
        if abs(m) < 1e-9 or (lap and axis == 1):
            continue
        coord = [p[axis] for p in points]
        options = ([[abs(x - toe) for x in coord] for toe in (edge[2 * axis], edge[2 * axis + 1])] if edge else
                   [[abs(x) for x in coord]])
        options = [c for c in options if sum(x * x for x in c) > 1e-9]
        if not options:
            continue
        c = max(options, key=lambda c: max(c) / sum(x * x for x in c))
        sumc = sum(x * x for x in c)
        tensions = [t + abs(m) * x / sumc for t, x in zip(tensions, c)]
    r2 = sum(u * u + v * v for u, v in points)
    out = []
    for (u, v), t in zip(points, tensions):
        su, sv = fu / n, fv / n
        if r2 > 1e-9:
            su, sv = su - mn * v / r2, sv + mn * u / r2
        out.append(Share(t, math.hypot(su, sv)))
    return out


@dataclass
class Rating:
    """A screw's rating: its utilisation (`use`, the worst of its checks), what governs it, each check's line, and
    whether some capacity is unknown (no data)."""

    use: float
    governs: str
    lines: list = field(default_factory=list)
    unknown: str = ""


def rate(share: Share, *, kind: str, screw, into, through, case_kind: str, profile, t_through: float,
         t_into: float, slot: bool = False, boss: float = 1.0) -> Rating:
    """Rate one screw's `share` (spec §4): `kind` the hole it is driven into (insert, pilot, nut_trap, tapped,
    clearance: a nut beyond), `screw` the catalog Bolt, `into` and `through` the two parts' `Printed` (or `Metal`, or
    None), `t_through` and `t_into` the plies' thickness at the screw (mm), `boss` the share of pull-out its boss keeps
    (SPIROL: linear in infill, 1 for a solid boss)."""
    from aicad.hole.checks import size_name

    sf = d.safety(case_kind, profile)
    size = size_name(screw)
    dia = screw.d.value
    lines, uses, unknown = [], [], ""
    printed_into = into if isinstance(into, d.Printed) else None
    printed_through = through if isinstance(through, d.Printed) else None
    if share.tension > 0:
        if kind == "clearance":  # a nut beyond: bearing under the nut on the into part
            pass
        elif printed_into is None:
            pass  # metal: its thread holds far more than the plastic around the head
        else:
            cap = d.capacity(kind, size, printed_into.name, slot)
            creep = printed_into.creep if printed_into.creep is not None else d.CREEP_ASSUMED
            if cap.pull is None:
                unknown = f"{cap.note}: capacity unknown"
            else:
                allow = cap.pull * boss * (creep.value if case_kind == "sustained" else 1.0) / sf.value
                uses.append((share.tension / allow, "pull-out"))
                lines.append(f"pull-out {share.tension:.3g}N against {cap.pull:g}N ({cap.source.title}"
                             f"{'; ' + cap.note if cap.note else ''}) x{boss:.2g} boss"
                             f"{f' x{creep.value:g} creep' if case_kind == 'sustained' else ''} / {sf.value:g} = "
                             f"{allow:.3g}N")
            if cap.cap is not None:
                lines.append(f"torque cap {cap.cap:g}N·m ({cap.cap_source.note or cap.cap_source.where})")
        if printed_through is not None:
            found = (getattr(screw, "clearances", None) or {}).get("normal")
            hole = found.value if found is not None else dia * 1.1
            area = math.pi / 4 * (screw.head_d.value ** 2 - hole ** 2)
            allow = printed_through.compressive.value * area / sf.value
            uses.append((share.tension / allow, "head bearing"))
            lines.append(f"head bearing {share.tension:.3g}N on {area:.3g}mm² at {printed_through.compressive.value:g}"
                         f"MPa / {sf.value:g} = {allow:.3g}N")
    if share.shear > 0:
        mats = [m for m in (printed_into, printed_through) if m is not None]
        mu = min((m.mu if m.mu is not None else d.MU_ASSUMED).value for m in mats) if mats else d.MU_ASSUMED.value
        creep = min((m.creep if m.creep is not None else d.CREEP_ASSUMED).value for m in mats) if mats else 1.0
        cap = d.capacity(kind if kind != "clearance" else "nut_trap", size, (printed_into or printed_through).name
                         if mats else "petg")
        torque = cap.cap if cap.cap is not None else 0.5
        slip = mu * d.preload(torque, dia) * creep / sf.value
        plies = [(m, t) for m, t in ((printed_through, t_through), (printed_into, t_into)) if m is not None and t > 0]
        bearing = min(m.compressive.value * dia * t for m, t in plies) / sf.value if plies else math.inf
        if share.shear <= slip:
            lines.append(f"shear {share.shear:.3g}N held by friction: μ {mu:g} (against steel: no printed-on-printed "
                         f"figure) x preload {d.preload(torque, dia):.3g}N ({torque:g}N·m, K {d.K_NUT.value:g}) x{creep:g} "
                         f"creep / {sf.value:g} = {slip:.3g}N")
        else:
            uses.append((share.shear / bearing, "shank bearing"))
            lines.append(f"shear {share.shear:.3g}N past friction's {slip:.3g}N: the shank bears on the plies, "
                         f"{bearing:.3g}N (σ_c x d x t / {sf.value:g})")
    use, governs = max(uses, default=(0.0, ""))
    return Rating(use, governs, lines, unknown)


def tab_stress(tension: float, lever: float, width: float, thickness: float) -> float:
    """The bending stress (MPa) in a tab `thickness` thick and `width` wide whose screw pulls `tension` (N) at `lever`
    (mm) from where it leaves its member: 6·T·e / (w·t²)."""
    return 6 * tension * lever / (width * thickness ** 2)
```

- [ ] **Step 4: The declaration.** `src/aicad/checks.py`'s `ScrewFits` gains, after `into`:

```python
    # E1 (spec §4): the pull along the screws and the force across them, each in total (shared evenly), and whether it
    # is "sustained" or "short" (its safety factor and creep); None checks the fit alone
    load: Quantity | None = None
    shear: Quantity | None = None
    kind: str = "sustained"
```

`screw_fits`' signature becomes `screw_fits(screw, length: Quantity, *, through, into, load=None, shear=None, kind: str = "sustained", name: str | None = None) -> ScrewFits`; its docstring ends "... (the nut is pulled toward the head). `load` (E1, spec §4) the pull along the screws and `shear` the force across them, each a force in total, shared evenly, `kind` "sustained" (the default) or "short": when the fit passes, each screw is rated against what the printed parts hold (pull-out, its head's bearing, slip or the shank's bearing; `aicad help structure`) and the check fails on a rating over 1; a fastener with no data warns `capacity-unknown`."; and its `return` becomes:

```python
    forces = []
    for what, value in (("load", load), ("shear", shear)):
        if value is None:
            forces.append(None)
            continue
        value = require(value, "force", f"screw_fits {what}", source)
        if value.value < 0:
            raise ModelError(f"screw_fits {what}= is a force of 0 or more in total, shared by the screws (load is the "
                             f"pull along them), got {value}", code="bad-check-args", source=source)
        forces.append(value)
    if kind not in ("sustained", "short"):
        raise ModelError(f"screw_fits kind= is \"sustained\" (a belt's tension, a weight: creep and a safety factor "
                         f"of 4) or \"short\" (a push, a drive's peak: 2.5), got {value_text(kind)}",
                         code="bad-check-args", source=source)
    return ScrewFits(screw, length, through, into, *forces, kind, name=name, source=source)
```

- [ ] **Step 5: Rating in the kernel.** `src/aicad/kernel/hole_checks.py`'s `Outcome` gains, after `turn`:

```python
    warns: str | None = None  # E1: a passing screw_fits(load=)'s warning (capacity-unknown)
    inputs: tuple = ()  # E1: its ratings' lines
```

Before `def _nut_fits(`:

```python
GOVERNS_FIX = {  # what a screw_fits(load=) failure suggests, by what governs it
    "pull-out": "more screws, a larger size, or a nut trap (1.63kN in PETG, loaded into solid plastic)",
    "head bearing": "a washer or a larger head (its area under the head), or more screws",
    "shank bearing": "thicker plies, more screws, or a tighter clamp (a larger size's preload)",
}


def _rated(decl, profile, o: Outcome, t_built: Built, i_built: Built, n: int, t_through: float,
           t_into: float) -> Outcome:
    """E1 (spec §4): a passing fit under `decl.load` (along the screws) and `decl.shear` (across them), each shared
    evenly by its `n` screws, rated per screw (`aicad.structure.joints.rate`): a failure on a rating over 1 naming
    what governs and its fix; `capacity-unknown` when a capacity has no data; the ratings' lines in the record.
    `t_through` and `t_into` the plies the shank bears on (the grip; the engagement or the nut's height)."""
    from aicad.checks import Input
    from aicad.process import mechanical_of
    from aicad.structure import joints as jt

    if decl.load is None and decl.shear is None:
        return o
    pull = decl.load.value / n if decl.load is not None else 0.0
    across = decl.shear.value / n if decl.shear is not None else 0.0
    _, through = mechanical_of(t_built.part, profile)
    _, into = mechanical_of(i_built.part, profile)
    spec = decl.into.spec
    rating = jt.rate(jt.Share(pull, across), kind=spec.purpose, screw=decl.screw, into=into, through=through,
                     case_kind=decl.kind, profile=profile, t_through=max(t_through, 0.0), t_into=max(t_into, 0.0),
                     slot=spec.purpose == "nut_trap" and getattr(spec, "slot", None) is not None)
    inputs = tuple(Input(f"each screw ({decl.kind})", line, "derived") for line in rating.lines)
    each = f"each of {n} screws carries {pull:.3g}N along it and {across:.3g}N across ({decl.kind})"
    if rating.use > 1:
        return Outcome(FAIL, f"{o.message}, but {each}: its {rating.governs} is x{rating.use:.2g} of its capacity: "
                             f"{GOVERNS_FIX.get(rating.governs, 'more screws or a larger size')}", o.measured,
                       o.expected, o.location, inputs=inputs)
    if rating.unknown:
        return Outcome(PASS, f"{o.message}; {each}: {rating.unknown}", o.measured, o.expected, o.location,
                       warns="capacity-unknown", inputs=inputs)
    governs = f", {rating.governs} governs" if rating.governs else ""
    return Outcome(PASS, f"{o.message}; {each}: x{rating.use:.2g} of its capacity{governs}", o.measured, o.expected,
                   o.location, inputs=inputs)
```

In `measure_screw_fits`, the nut-trap branch passes the profile, `return _nut_fits(node, decl, t_holes, i_holes, t_built, i_built, profile)`, and the passing return becomes:

```python
    if margin >= -1e-6:
        return _rated(decl, profile, Outcome(PASS, f"{size}x{length:g} engages {engaged:.1f}mm in {hole_text} (needs "
                                                  f"{lo:g}mm), coaxial within {widest:.2f}mm", measured, expected,
                                             where), t_built, i_built, len(grips), min(g for g, _ in grips), engaged)
```

`_nut_fits` takes `profile=None` last, and its passing return becomes:

```python
    if margin >= -1e-6:
        return _rated(decl, profile, Outcome(PASS, f"{size}x{length:g} reaches {past:.1f}mm past the nut in {into.path}"
                                                  f" (needs one pitch, {pitch:g}mm){worst_pair}", round(past, 6) * mm,
                                             expected, where), t_built, i_built, len(pairs),
                      min(g for g, _ in pairs) - nut_h, nut_h)
```

In `src/aicad/kernel/measure.py`'s `_run_one`, the `ScrewFits` branch returns `_result(node, decl, o.status, o.message, o.measured, o.expected, location=o.location, warns=o.warns, inputs=o.inputs)`.

- [ ] **Step 6: The code.** `src/aicad/diagnostics.py`'s `ALLOWABLE` ends:

```python
             "inertia-ratio", "servo-preload", "rod-sag",
             # E1: a passing screw_fits(load=) or holds that warns: a joint carrying load with no capacity data
             "capacity-unknown")
```

Main spec §4.2, after the `rod-sag` line:

```markdown
- `capacity-unknown` (warning, allowable: a passing `screw_fits(load=)` or `holds` (E1)): a fastener carrying load with no capacity data in aicad (an M2 insert, a press fit, a bare `joint()`, glue): its share is reported, not rated
```

- [ ] **Step 7: Run them to see them pass.**

Run: `uv run pytest tests/structure/test_joints.py tests/holes/test_screw_fits.py tests/holes/test_nut_trap.py tests/threads/test_screw_fits.py tests/test_meta.py -q`
Expected: all pass (a `screw_fits` without `load` or `shear` is unchanged).

- [ ] **Step 8: Commit.**

```bash
git add src/aicad/structure/joints.py src/aicad/checks.py src/aicad/kernel/hole_checks.py src/aicad/kernel/measure.py \
  src/aicad/diagnostics.py docs/superpowers/specs/2026-09-26-aicad-design.md tests/structure/test_joints.py
git commit -m "E1 Task 6: joints that carry load: a screw group's shares (pull, prying about its patch, a lap's couple, twist), each screw rated (pull-out, head bearing, slip or shank bearing, the torque cap), a tab's bending; screw_fits(load=, shear=, kind=)

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

---
### Task 7: `holds()`: the frame model, cases, stresses, validity and the verdict (model: opus)

**Files:**
- Create: `src/aicad/kernel/frame_model.py`, `src/aicad/kernel/structure.py` (everything before `frame_path`, which is Task 8's), `tests/structure/test_holds.py`, `tests/structure/test_probe_frame.py`, `tests/fixtures/plotter_probe/project.toml`, `tests/fixtures/plotter_probe/parts/plotter.py`, `tests/fixtures/plotter_probe/parts/frames.py`.
- Modify: `src/aicad/kernel/measure.py` (`declared` handed down to `_run_one`; the `Holds` dispatch), `src/aicad/__init__.py` (exports `holds`, `Load`, `Support`), `src/aicad/help_pages.py` (`_AREAS` + `aicad.structure`), `src/aicad/diagnostics.py` (`STOPPING` + `"structure-unsolved"`; `ALLOWABLE` + `"fixity-decides"`, `"needs-fea"`, `"printed-near-heat"`), main spec §4.2.

**Interfaces:**
- *Consumes:* Tasks 1 to 6: `data` (allowables, validity limits, `strut_load`, `safety`), `sections`, `frame.solve`/`Unsolved`/`_axes`, `connections.graph`/`on_face`, `members.build_member`/`member_axis`/`member_modulus`/`section_reduction`, `loads` (all of it), `joints.shares`/`rate`/`tab_stress`; `process.mechanical_of`, `print_direction_of`, `service_temp_of`; `kernel.measure._child`, `_result`; `kernel.hole_checks.Rays`.
- *Produces:* the Task 7 rows. `measure_holds(node, decl, profile, declared, reader)` → `CheckResult`; `_cases`, `_readings`, `_supports`, `Path`, `_service_temp`, `_disconnected`, `build_model`, `BOUNDS` (Task 8's frame rule calls them). A `holds` check's name is `holds(<the first four parts>, ...)`; `measured` is the rigid bound's largest deflection or belt closing (mm); `inputs` its record.

Decisions 11, 14, 15, 17 to 21 hold the why; Measured 1 and 10 what it gives on the probe.

- [ ] **Step 1: The probe fixture.** Copy `docs/superpowers/practice/plotter-probe-after/project/project.toml` and `.../parts/plotter.py` to `tests/fixtures/plotter_probe/` (the same names), then make these edits to the copy of `plotter.py` (each old text occurs once):

  - `MotorBridge`'s class attributes:

```python
    print_direction = (0, 1, 0)
    drop: Length = 0 * mm
```

    becomes

```python
    print_direction = (0, 1, 0)
    drop: Length = 0 * mm
    foot_h = 6  # E1 fixture: the feet's height (20 on the strutted frame: blocks, not tabs)
```

  - its feet:

```python
        self.feet = Box(14 * mm, 48 * mm, 6 * mm).at_each
```

    becomes

```python
        self.feet = Box(14 * mm, 48 * mm, self.foot_h * mm).at_each
```

  - its feet's datum:

```python
        self.feet_top = Datum.offset(self.origin, 6 * mm - drop)
```

    becomes

```python
        self.feet_top = Datum.offset(self.origin, self.foot_h * mm - drop)
```

  - `IdlerMount`:

```python
    process = "fdm"
    drop: Length = 0 * mm

    def build(self):
        drop = self.drop
        self.base = Box(58 * mm, 66 * mm, 6 * mm).at(3 * mm, 0 * mm, -drop)
        self.pedestal = Box(58 * mm, 30 * mm, SLIDER_Z + drop).at(3 * mm, 0 * mm, -drop)
```

    becomes

```python
    process = "fdm"
    drop: Length = 0 * mm
    wide = False  # E1 fixture: the pedestal 50mm wide, so the X rods' ends bear on it

    def build(self):
        drop = self.drop
        self.base = Box(58 * mm, 66 * mm, 6 * mm).at(3 * mm, 0 * mm, -drop)
        self.pedestal = Box(58 * mm, 50 * mm if self.wide else 30 * mm, SLIDER_Z + drop).at(3 * mm, 0 * mm, -drop)
```

  - `Plotter`'s class attributes:

```python
    ypulley_turn: Angle = 135 * deg  # the Y pulley on its shaft: where its grub screws face
```

    becomes

```python
    ypulley_turn: Angle = 135 * deg  # the Y pulley on its shaft: where its grub screws face
    strut = False  # E1 fixture: the X rods bear on both towers, the bridge stands on 20mm foot blocks
```

  - the X rods in `Plotter.build`:

```python
        self.xrods = Rod(8 * mm, length=2 * X_END + 40 * mm).at(0 * mm, 0 * mm, 0 * mm, axis="+x").at_each(
            [Pose(GX - X_END - 20 * mm, GY + y, PZ + X_ROD_Z) for y in (-X_ROD_Y, X_ROD_Y)])
```

    becomes

```python
        if self.strut:  # from the motor bridge's inner leg to the idler mount's pedestal
            self.xrods = Rod(8 * mm, length=332 * mm).at(0 * mm, 0 * mm, 0 * mm, axis="+x").at_each(
                [Pose(-182 * mm, GY + y, PZ + X_ROD_Z) for y in (-X_ROD_Y, X_ROD_Y)])
        else:
            self.xrods = Rod(8 * mm, length=2 * X_END + 40 * mm).at(0 * mm, 0 * mm, 0 * mm, axis="+x").at_each(
                [Pose(GX - X_END - 20 * mm, GY + y, PZ + X_ROD_Z) for y in (-X_ROD_Y, X_ROD_Y)])
```

  - the X motor bridge:

```python
        self.xbridge = MotorBridge(drop=PZ).at(GX + X_MOTOR, GY, PZ)
```

    becomes

```python
        self.xbridge = type("XBridge", (MotorBridge,), {"foot_h": 20 if self.strut else 6})(drop=PZ).at(
            GX + X_MOTOR, GY, PZ)
```

  - the X idler mount:

```python
        self.xmount = IdlerMount(drop=PZ).at(GX + X_IDLER, GY, PZ)
```

    becomes

```python
        self.xmount = type("XMount", (IdlerMount,), {"wide": self.strut})(drop=PZ).at(GX + X_IDLER, GY, PZ)
```

`tests/fixtures/plotter_probe/parts/frames.py`:

```python
"""The probe's plotter (G2b after-probe, `parts/plotter.py`, with E1's `strut` flag) under the checks E1's tests read:
holds on the X belt loop, and belt_ok's frame rule, as built and strutted."""
from aicad import holds
from aicad.kits import mech
from parts.plotter import Plotter


class HoldsX(Plotter):
    """holds on the X belt loop as the probe built it: the motor tower, the base's three tiles, the idler mount."""

    def checks(self):
        yield holds(self.xbridge, self.arm_l, self.tile_c, self.arm_r, self.xmount, loads=self.xbelt)


class HoldsStrut(HoldsX):
    """The same loop with the X rods bearing on both towers (the rods on the path too)."""

    strut = True

    def checks(self):
        yield holds(self.xbridge, self.arm_l, self.tile_c, self.arm_r, self.xmount, self.xrods, loads=self.xbelt)


class BeltX(Plotter):
    """belt_ok on the X belt, with its frame rule."""

    def checks(self):
        yield from mech.belt_ok(self.xbelt, slide=self.xslide())


class BeltStrut(BeltX):
    strut = True


__main_part__ = HoldsX
```

- [ ] **Step 2: Write the failing tests.** `tests/structure/test_holds.py`:

```python
"""holds() on small models (E1 Task 7, spec §3, §9.1, §9.2): a cantilever's tip within 1% of PL³/3EI + PL/κGA, a
stubby block outside the beam model, a tab across its layers failing where the same tab in them passes, a
mechanism named, the deflection limit, the bounds."""
import pytest

from aicad import Assembly, Box, Datum, N, Part, build, mm
from aicad.profile import Profile
from aicad.structure import Load, Support, holds

SOLID = Profile(process="fdm", material="petg", infill=1.0)  # no infill reduction: the textbook section
E, G = 1500.0, 1500.0 / 2.6


class Bar(Part):
    """A PETG bar along x (100 x 10 x 10 unless a subclass says), printed flat; ports at its ends."""

    process = "fdm"
    material = "petg"
    length, width, thickness = 100, 10, 10

    def build(self):
        self.body = Box(self.length * mm, self.width * mm, self.thickness * mm)
        mid = self.thickness / 2 * mm
        self.root_frame = Datum.frame(at=(-self.length / 2 * mm, 0 * mm, mid), normal="-x")
        self.tip_frame = Datum.frame(at=(self.length / 2 * mm, 0 * mm, mid), normal="+x")
        self.port("root", self.root_frame)
        self.port("tip", self.tip_frame)


def _check(assembly, profile=SOLID):
    result = build(assembly, profile)
    [found] = [c for c in result.checks if c.name.startswith("holds")]
    return found


class Cantilever(Assembly):
    load = 2.0

    def build(self):
        self.bar = Bar()

    def checks(self):
        yield holds(self.bar, loads=Load(self.bar.tip, (0 * N, 0 * N, -self.load * N), kind="short"),
                    supports=Support(self.bar.root, "fixed"))


def test_a_cantilevers_tip_is_pl3_over_3ei_plus_shear_within_1_percent():
    c = _check(Cantilever())
    I, A = 10 * 10 ** 3 / 12, 100.0
    expected = 2 * 100 ** 3 / (3 * E * I) + 2 * 100 / (5 / 6 * G * A)
    assert c.passed and c.measured.value == pytest.approx(expected, rel=0.01)
    assert "moves its loads" in c.message


class Stubby(Assembly):
    def build(self):
        self.block = type("Block", (Bar,), {"length": 15})()

    def checks(self):
        yield holds(self.block, loads=Load(self.block.tip, (0 * N, 0 * N, -10 * N), kind="short"),
                    supports=Support(self.block.root, "fixed"))


def test_a_stubby_block_is_not_a_beam():
    c = _check(Stubby())
    assert c.passed and c.warns == "needs-fea"
    assert "not a beam" in c.message and "needs FEA" in c.message and "block" in c.message


def _tab(across):
    class Tab(Bar):
        length, width, thickness = 40, 14, 6
        print_direction = across

    class Holder(Assembly):
        def build(self):
            self.tab = type("Tab14", (Tab,), {})()

        def checks(self):
            yield holds(self.tab, loads=Load(self.tab.tip, (0 * N, 0 * N, -30 * N), kind="short"),
                        supports=Support(self.tab.root, "fixed"))

    return Holder()


def test_a_tab_across_its_layers_fails_where_the_same_tab_in_them_passes():
    flat = _check(_tab((0, 0, 1)))  # printed flat: its bending stress runs along the layers
    upright = _check(_tab((1, 0, 0)))  # printed on its end: across them
    assert flat.passed, flat.message
    assert not upright.passed and "across the layers" in upright.message and "tab" in upright.message


class Loose(Assembly):
    """Two bars end to end, only touching: the second held by nothing across."""

    def build(self):
        self.a = Bar()
        self.b = Bar().at(100 * mm, 0 * mm, 0 * mm)

    def checks(self):
        yield holds(self.a, self.b, loads=Load(self.b.tip, (0 * N, 5 * N, 0 * N), kind="short"),
                    supports=Support(self.a.root, "fixed"))


def test_a_mechanism_is_named():
    c = _check(Loose())
    assert not c.passed and c.code == "structure-unsolved"
    assert "b is free to move along y" in c.message


def test_the_deflection_limit():
    class Limited(Cantilever):
        def checks(self):
            yield holds(self.bar, loads=Load(self.bar.tip, (0 * N, 0 * N, -2 * N), kind="short"),
                        supports=Support(self.bar.root, "fixed"), deflection=0.1 * mm)

    c = _check(Limited())
    assert not c.passed and "over 0.1mm" in c.message


class Column(Assembly):
    """The bar pushed endwise at its tip, held fixed at its root: a fixed-free strut (K 2.1)."""

    push = 150.0

    def build(self):
        self.bar = Bar()

    def checks(self):
        yield holds(self.bar, loads=Load(self.bar.tip, (-self.push * N, 0 * N, 0 * N), kind="short"),
                    supports=Support(self.bar.root, "fixed"))


def test_a_strut_buckles_by_euler():
    # π²·1500·833/(2.1·100)² = 280N; / 2.5 (short) = 112N
    c = _check(Column())
    assert not c.passed and "bar buckles" in c.message and "K 2.1" in c.message and "MechaniCalc" in c.message
    light = _check(type("Light", (Column,), {"push": 50.0})())
    assert light.passed, light.message


class Stepped(Bar):
    """A bar 10mm thick for 50mm, then 4mm thick for 50mm: a step in its section at the middle."""

    def build(self):
        self.thick = Box(50 * mm, 10 * mm, 10 * mm).at(-25 * mm, 0 * mm, 0 * mm)
        self.thin = Box(50 * mm, 10 * mm, 4 * mm).at(25 * mm, 0 * mm, 0 * mm)
        self.root_frame = Datum.frame(at=(-50 * mm, 0 * mm, 5 * mm), normal="-x")
        self.tip_frame = Datum.frame(at=(50 * mm, 0 * mm, 2 * mm), normal="+x")
        self.port("root", self.root_frame)
        self.port("tip", self.tip_frame)


def test_a_step_is_an_unrecognised_notch():
    class Holder(Assembly):
        def build(self):
            self.bar = Stepped()

        def checks(self):
            yield holds(self.bar, loads=Load(self.bar.tip, (0 * N, 0 * N, -0.2 * N), kind="short"),
                        supports=Support(self.bar.root, "fixed"))

    c = _check(Holder())
    assert c.passed and c.warns == "needs-fea" and "steps x" in c.message and "fillet" in c.message
```

`tests/structure/test_probe_frame.py`:

```python
"""The probe's plotter (E1 Task 7, spec §9.2): holds on its X belt loop fails "folds", naming the base's tiles and
its seam; with the X rods bearing on both towers (and the motor bridge on foot blocks, not tabs) it passes. The
fixture is the G2b after-probe's model with one class flag (`tests/fixtures/plotter_probe`)."""
from pathlib import Path

import pytest

from aicad.project import build_file

ROOT = Path(__file__).parents[1] / "fixtures" / "plotter_probe"


def _holds(cls):
    result = build_file(f"{ROOT / 'parts' / 'frames.py'}:{cls}", root=str(ROOT))
    [c] = [c for c in result.checks if c.name.startswith("holds")]
    return c


@pytest.fixture(scope="module")
def as_built():
    return _holds("HoldsX")


def test_the_probes_base_folds_under_its_x_belt(as_built):
    c = as_built
    assert not c.passed and c.message.startswith("folds under xbelt's tension")
    assert "tile_c" in c.message and "the joint tile_c–arm_r (3 M3)" in c.message
    assert "a lap: the couple across this seam" in c.message  # the half-lap seams, judged
    assert "bends across its layers" in c.message  # the motor bridge's 6mm tabs
    assert c.measured.value > 50  # the wraps close tens of mm in linear theory: far outside it


def test_with_the_rods_bearing_on_both_towers_it_holds():
    c = _holds("HoldsStrut")
    assert c.passed and c.warns == "printed-near-heat", c.message
    assert "xbelt's tension closes its wraps" in c.message and c.measured.value < 0.5
```

- [ ] **Step 3: Run them to see them fail.**

Run: `uv run pytest tests/structure/test_holds.py tests/structure/test_probe_frame.py -q`
Expected: FAIL: nothing measures a `Holds` yet (`test_holds` finds no passing `holds` result), and `frames.py` cannot import `holds` from `aicad`.

- [ ] **Step 4: The frame model.** `src/aicad/kernel/frame_model.py`:

```python
"""A load path as one frame (E1 spec §3, Task 7): each path part's members (`kernel.members`), the ties between them
(a screw group a joint: rigid in the rigid bound, in the pinned bound free to turn about its screws' line (a row) or
every way (one screw); a planar contact one-way along its normal; a rod pressed in a bore held across its axis; a
bare `joint()` rigid, or a ball), the loads where they reach the path, the supports. Built once (the slicing is the
cost), tied once per bound."""
from dataclasses import dataclass, field

import numpy as np

from aicad.kernel.connections import on_face
from aicad.kernel.loads import entry
from aicad.kernel.members import build_member, member_modulus, section_reduction
from aicad.structure.frame import Frame, Tie

BOUNDS = ("rigid", "pinned")
LINE = 0.5  # mm: screws within this of one line are a row (a hinge in the pinned bound)


@dataclass
class Joint:
    """A screw group joining path parts `a` and `b` (the screws through one contact patch, or one screw alone): its
    `screws`, `point` (their centroid), `frame` (rows: the screws' axis n, the row's line (or any), n x line), its
    `pattern` ("single", "line", "spread"), the `contact` its screws pass through (or None), and `lap` (both parts'
    members cross the screw axis: a lap, whose moment about the line is a couple across the plies) with `lever` (mm,
    the plies' mid-planes apart)."""

    a: str
    b: str
    screws: list
    point: np.ndarray
    frame: tuple
    pattern: str
    contact: object = None
    lap: bool = False
    lever: float = 0.0
    nodes: tuple = (0, 0)
    edge: tuple | None = None  # its contact patch's extent (u_min, u_max, v_min, v_max) from its centroid
    plies: tuple = (0.0, 0.0)  # the material along the screws in a and in b at the first screw (mm)

    def held(self, bound: str) -> tuple:
        if bound == "rigid" or self.pattern == "spread":
            return (0, 1, 2, 3, 4, 5)
        return (0, 1, 2, 3, 5) if self.pattern == "line" else (0, 1, 2)

    @property
    def name(self) -> str:
        from aicad.hole.checks import size_name

        size = size_name(self.screws[0].screw) if self.screws else ""
        return f"{self.a}–{self.b} ({len(self.screws)} {size})"


@dataclass
class Model:
    """The frame of a path: `frame` (members, arms), `members` by name, `joints`, `bonds` (ties other than joints:
    `(kind, a, b, tie, what)` for contacts, touches and bare joint()s), `loads` (node -> carried loads), `supports`
    (`(Held, node)`), `anchor` (the node a balanced case is held at)."""

    frame: Frame
    members: dict
    joints: list = field(default_factory=list)
    bonds: list = field(default_factory=list)
    load_nodes: dict = field(default_factory=dict)
    supports: list = field(default_factory=list)  # (Held, its path node, its ground node)
    spares: list = field(default_factory=list)  # supports held back: a part off the path that holds a free part
    anchor: int = 0
    base_ties: int = 0

    def tied(self, bound: str, supports: bool = True, extra: tuple = ()) -> Frame:
        """The frame with its joints, bonds and (when `supports`) supports and the `extra` spares tied for `bound` (a
        support ties its path node to its ground node)."""
        ties = list(self.frame.ties[:self.base_ties])
        for h, on, ground in ((*self.supports, *extra) if supports else ()):
            ties.append(Tie(ground, on, h.frame, h.dofs if bound == "rigid" else h.pinned_dofs, tag=("support", h)))
        for j in self.joints:
            ties.append(Tie(j.nodes[0], j.nodes[1], j.frame, j.held(bound), tag=("joint", j)))
        for kind, a, b, tie, what in self.bonds:
            if kind == "jointed" and bound == "pinned":
                tie = Tie(tie.i, tie.j, tie.frame, (0, 1, 2), tag=tie.tag)
            ties.append(tie)
        return Frame(self.frame.nodes, self.frame.beams, ties)


def _frame_of(n) -> tuple:
    n = np.asarray(n, float) / np.linalg.norm(n)
    a = np.cross(n, (1.0, 0.0, 0.0) if abs(n[0]) < 0.9 else (0.0, 1.0, 0.0))
    a /= np.linalg.norm(a)
    return tuple(map(tuple, (n, a, np.cross(n, a))))


def _group(screws, contacts) -> list[tuple[list, object]]:
    """The screws of one link grouped by the contact patch they pass through (one screw alone when none)."""
    groups: dict = {}
    for s in screws:
        k = next((i for i, c in enumerate(contacts) if on_face(c, s.point, s.axis)), None)
        key = ("patch", k) if k is not None else ("alone", s.point)
        groups.setdefault(key, []).append(s)
    return [(ss, contacts[key[1]] if key[0] == "patch" else None) for key, ss in groups.items()]


def _joint(a: str, b: str, screws, contact) -> Joint:
    """The joint of a screw group: `a` the heads' part and `b` the part they are driven into (the screws' own, whatever
    order the link names them), its rows, its pattern."""
    a, b = screws[0].a, screws[0].b
    pts = np.array([s.point for s in screws], float)
    point = pts.mean(axis=0)
    n = np.mean([s.axis for s in screws], axis=0)
    n /= np.linalg.norm(n)
    if contact is not None:  # the screws carry the joint where its parts meet: on the contact's plane
        point = point - n * float((point - np.asarray(contact.centre, float)) @ n)
    if len(screws) == 1:
        return Joint(a, b, screws, point, _frame_of(n), "single", contact)
    d = pts - point
    d -= np.outer(d @ n, n)
    w, V = np.linalg.eigh(d.T @ d)
    line = V[:, -1] - n * float(V[:, -1] @ n)
    line /= np.linalg.norm(line)
    off = np.linalg.norm(d - np.outer(d @ line, line), axis=1).max()
    frame = tuple(map(tuple, (n, line, np.cross(n, line))))
    return Joint(a, b, screws, point, frame, "line" if off <= LINE else "spread", contact)


def _edge(j: Joint) -> tuple | None:
    """The joint's contact patch's extent in its rows (u along the line, v across), from the screws' centroid."""
    if j.contact is None:
        return None
    from OCP.BRep import BRep_Tool

    from aicad.kernel.faces import vertices_of

    u, v = np.asarray(j.frame[1]), np.asarray(j.frame[2])
    pts = [np.array((p.X(), p.Y(), p.Z())) - j.point for f in j.contact.faces
           for p in (BRep_Tool.Pnt_s(x) for x in vertices_of(f))]
    us, vs = [float(p @ u) for p in pts], [float(p @ v) for p in pts]
    return (min(us), max(us), min(vs), max(vs))


def _ply(shape, j: Joint, way: int) -> float:
    """How much material a part has along its screws beside the first one (a ray 1.5 x d off the axis, clear of a
    nut's pocket), from the joint's contact plane (else the into hole's mouth): `way` -1 back toward the heads (the
    through part), +1 on into the other."""
    from aicad.kernel.hole_checks import Rays

    s = j.screws[0]
    n = np.asarray(j.frame[0], float)
    point = np.asarray(s.point, float)
    if j.contact is not None:  # the plies meet at the contact's plane
        point = point - n * float((point - np.asarray(j.contact.centre)) @ n)
    side = np.asarray(j.frame[2], float) * 1.5 * s.screw.d.value
    start = point + side + way * n * 1e-3
    run = Rays(shape).run(tuple(start), tuple(way * n))
    return float(run) if run is not None else 0.0


def build_model(node, graph, path: list, profile, links: dict, carried: list, held: list, spare: list = ()) -> Model:
    """The path's frame: members sliced along their own axes (the attach points of their links, loads and supports
    decide which), the joints and bonds between path parts, the loads' and supports' nodes."""
    from aicad.process import mechanical_of

    attach = {p: [] for p in path}
    joins = {p: [] for p in path}  # where each part joins the rest of the path: what decides its axis
    groups = {}
    for (a, b), link in links.items():

        joins[a].append(entry(link))
        joins[b].append(entry(link))
        groups[(a, b)] = _group(link.screws, link.contacts)
        for ss, _ in groups[(a, b)]:
            for s in ss:
                attach[a].append(s.point)
                attach[b].append(s.point)
        for c in link.contacts:
            attach[a].append(c.centre)
            attach[b].append(c.centre)
        if link.touch is not None:
            attach[a].append(link.touch.point)
            attach[b].append(link.touch.point)
        if link.jointed is not None:
            attach[a].append(link.jointed.point)
            attach[b].append(link.jointed.point)
    for c in carried:
        attach[c.holder].append(c.point)
    for h in (*held, *spare):
        attach[h.holder].append(h.point)
    frame = Frame()
    members = {}
    for p in path:
        b = node.children[p]
        name, data = mechanical_of(b.part, profile)
        walls_t, phi = section_reduction(b.part, profile, data)
        from aicad.kernel.members import member_axis

        # its axis runs where its load travels: from a load on it to the farthest place it leaves (a join, a
        # support); without a load on it, between its farthest joins; else between any two attach points
        ends = [*joins[p], *(h.point for h in held if h.holder == p)]
        loaded = [c.point for c in carried if c.holder == p]
        if loaded and ends:
            decide = max(((q, e) for q in loaded for e in ends), key=lambda qe: float(np.linalg.norm(
                np.subtract(qe[0], qe[1]))))
        elif len({tuple(np.round(x, 3)) for x in joins[p]}) >= 2:
            decide = joins[p]
        else:
            decide = attach[p]
        axis = member_axis(b, decide)
        members[p] = build_member(frame, b, member_modulus(data, b.part, profile, axis, b), attach[p],
                                  walls_t=walls_t, phi=phi, axis=axis)
    model = Model(frame, members)
    for (a, b), link in links.items():
        for ss, contact in groups[(a, b)]:
            j = _joint(a, b, ss, contact)
            ma, mb = members[j.a], members[j.b]  # the heads' part first, whichever order the link names them
            j.nodes = (ma.attach(frame, j.point), mb.attach(frame, j.point))
            j.lap = abs(float(ma.axis @ np.asarray(j.frame[0]))) < 0.5 and abs(float(mb.axis @ np.asarray(j.frame[0]))) < 0.5
            if j.lap:
                ca, cb = frame.nodes[ma.nearest(frame, j.point)], frame.nodes[mb.nearest(frame, j.point)]
                j.lever = abs(float(np.subtract(cb, ca) @ np.asarray(j.frame[0])))
            j.edge = _edge(j)
            j.plies = (_ply(node.children[j.a].shape, j, -1), _ply(node.children[j.b].shape, j, +1))
            model.joints.append(j)
        for c in link.contacts:
            i, k = members[c.a].attach(frame, c.centre), members[c.b].attach(frame, c.centre)
            model.bonds.append(("contact", c.a, c.b, Tie(i, k, _frame_of(c.normal), (0,), one_way=True,
                                                         tag=("contact", c)), c))
        if link.touch is not None:
            t = link.touch
            i, k = members[t.a].attach(frame, t.point), members[t.b].attach(frame, t.point)
            tie = (Tie(i, k, _frame_of(t.axis), (1, 2), tag=("touch", t)) if t.axis is not None else
                   Tie(i, k, _frame_of((0, 0, 1)), (0, 1, 2), tag=("touch", t)))
            model.bonds.append(("touch", t.a, t.b, tie, t))
        if link.jointed is not None and not (link.screws or link.contacts or link.touch):
            jd = link.jointed
            i, k = members[jd.a].attach(frame, jd.point), members[jd.b].attach(frame, jd.point)
            model.bonds.append(("jointed", jd.a, jd.b, Tie(i, k, _frame_of((0, 0, 1)), tag=("jointed", jd)), jd))
    for c in carried:
        k = members[c.holder].attach(frame, c.point)
        model.load_nodes.setdefault(k, []).append(c)
    for h in held:
        on = members[h.holder].attach(frame, h.point)
        model.supports.append((h, on, frame.node(h.point)))
    for h in spare:
        on = members[h.holder].attach(frame, h.point)
        model.spares.append((h, on, frame.node(h.point)))
    first = members[path[0]]
    model.anchor = next(iter(first.nodes.values()))
    model.base_ties = len(frame.ties)
    return model
```

- [ ] **Step 5: Cases, readings and the verdict.** `src/aicad/kernel/structure.py` (Task 8 appends `frame_path` and `belt_frame`):

```python
"""`holds` measured (E1 spec §3, Task 7): the path's loads in cases (each belt alone; the weight; each drive's peak;
the agent's loads by kind), each solved on the path's frame with its joints rigid and pinned (the two bounds); the
deflections and the belts' slack; each member's stress at its stations against its print direction's allowable,
outside its joints' Saint-Venant zones, a hole's Kt applied; each member's validity (L/d, steps, large deflection);
the verdict and its record. Working units N, mm, MPa."""
import math
from dataclasses import dataclass, field
from itertools import combinations

import numpy as np

from aicad.checks import FAIL, PASS, Input
from aicad.core.units import Quantity, mm, record_text
from aicad.kernel.connections import graph
from aicad.kernel.frame_model import BOUNDS, build_model
from aicad.kernel.loads import (balanced, belt_forces, carry, default_supports, drive_forces, neighbour_supports,
                                user_force, weight_forces)
from aicad.structure import data as d
from aicad.structure.frame import Unsolved, _axes, solve


@dataclass(eq=False)
class Case:
    """A load case: its `name`, `kind` (sustained or short), the loads `carried` to the path, whether they
    `balance` (held against rigid motion only), the loads `left` off the path (`(Force, why)`), the belt it is (or
    None) and its tension."""

    name: str
    kind: str
    carried: list
    balance: bool
    left: list = field(default_factory=list)
    belt: object = None
    tension: float = 0.0


@dataclass(eq=False)
class Station:
    """A member's reading at one station: the part, its position, the stress (MPa, Kt applied), the allowable, the
    utilisation, the forces there, and why it is not a beam stress (a joint's zone) when skipped."""

    part: str
    s: float
    sigma: float
    allow: object
    use: float
    forces: tuple
    kt: float = 1.0
    zone: str = ""
    depth: float = 0.0  # the section's depth in its bending plane (L/d's d)


@dataclass(eq=False)
class Reading:
    """One case in one bound: the solution (or the free motion), the worst stations by part, the largest rotation,
    each member's sag and L/d, the loads' deflection, a belt's slack and its wraps' closing."""

    case: Case
    bound: str
    sol: object = None
    free: str = ""
    worst: dict = field(default_factory=dict)
    rotation: float = 0.0
    sag: dict = field(default_factory=dict)
    deflection: float = 0.0
    slack: float = 0.0
    closing: float = 0.0
    turned: list = field(default_factory=list)
    held_by: list = field(default_factory=list)
    joints: list = field(default_factory=list)  # JointReading per joint
    bonds: list = field(default_factory=list)  # (kind, what, its force) per contact, touch, bare joint()
    depth: dict = field(default_factory=dict)  # by part: the bending depth at its most stressed station (zones too)
    compression: dict = field(default_factory=dict)  # by part: its axial compression averaged over its length (N)


@dataclass(eq=False)
class JointReading:
    """A joint's reading in one case and bound: its `force` and `moment` in its rows (n, u, v), its worst screw's
    `rating`, its `tab` (σ, allowable) or None, and for a lap its `couple` (N, the in-plane force across the plies)."""

    joint: object
    force: np.ndarray
    moment: np.ndarray
    rating: object
    tab: tuple | None = None
    couple: float = 0.0

    @property
    def use(self) -> float:
        tab = self.tab[0] / self.tab[1].value.value if self.tab else 0.0
        return max(self.rating.use, tab)


def _mm(x: float) -> str:
    return record_text(Quantity(x, "length"))


def _n(x: float) -> str:
    return record_text(Quantity(x, "force"))


def _service_temp(part, g, name: str, profile) -> tuple[float, str]:
    """A path part's service temperature: its own `service_temp`, else 50°C when it touches a stepper (assumed: the
    middle of 40–60°C), else 25°C."""
    from aicad.parts.motors import Nema
    from aicad.process import service_temp_of

    got = service_temp_of(part, profile)
    if got.origin != "project":
        return got.value, "declared"
    if any(isinstance(g.kids[nb].part, Nema) for nb in g.neighbours(name)):
        return d.STEPPER_TEMP, "touches a stepper (40-60°C, assumed 50)"
    return got.value, "room"


def _cases(node, decl, declared, g, path: list, reader, profile) -> list[Case]:
    """The load cases `decl` checks: each belt alone (its tension), the weight, each drive's peak, the agent's loads
    by kind; `loads=` narrows them."""
    from aicad.kits.mech.belt import Belt
    from aicad.structure.holds import WEIGHT, Load

    on = set(path)
    chosen = decl.loads
    belts = [c.part for c in node.children.values() if isinstance(c.part, Belt)]
    drives = [x for x in declared if type(x).__name__ == "Drives"]
    loads = [x for x in (chosen or ()) if isinstance(x, Load)]
    if chosen is None:
        want_belts, want_weight, want_drives = belts, True, drives
    else:
        want_belts = [x for x in chosen if isinstance(x, Belt)]
        want_weight = any(x == WEIGHT for x in chosen)
        want_drives = [x for x in chosen if type(x).__name__ == "Drives"]
    cases = []

    def case(name, kind, forces, belt=None, tension=0.0):
        carried, left = [], []
        for f in forces:
            got = carry(g, f, on)
            if got:
                carried += got
            else:
                from aicad.kernel.loads import stands

                left.append((f, "it stands on feet off the path" if stands(g, f.part, on) else
                             "off the path, joined to nothing on it"))
        if carried:
            cases.append(Case(name, kind, carried, balanced(carried), left, belt, tension))

    for belt in want_belts:
        tension = (belt.tension if getattr(belt, "tension", None) is not None else belt.spec.t_general).value
        case(f"{belt.name}'s tension", "sustained", belt_forces(node, belt, tension, belt.name), belt, tension)
    if want_weight:
        names = [n for n, c in g.kids.items() if not isinstance(c.part, Belt)]
        case("the weight", "sustained", weight_forces(node, reader, names))
    for x in want_drives:
        case(f"{x.label}'s peak", "short", drive_forces(node, x, reader, x.label))
    for kind in d.KINDS:
        mine = [ld for ld in loads if ld.kind == kind]
        if mine:
            case(f"the {kind} loads", kind, [user_force(node, ld, "loads") for ld in mine])
    return cases


def _supports(node, decl, g, path: list) -> list:
    """The supports a case that does not balance is held by: `decl.supports`, else the feet under the path and the
    parts off it standing on feet, else every part off it that joins it."""
    from aicad.core.part import Port
    from aicad.kernel.loads import Held, child_of, entry
    from aicad.kernel.evaluate import port_frame
    from aicad.parts import Foot
    from aicad.structure.holds import LoadError

    on = set(path)
    if not decl.supports:
        return default_supports(g, on) or neighbour_supports(g, on)
    out = []
    for s in decl.supports:
        if isinstance(s.target, Port):
            holder = child_of(node, s.target.owner)
            if holder not in on:
                raise LoadError(f"Support({s.target}): its part {holder} is not on the path: support a part on it, or "
                                f"put {holder} on the path", source=s.source)
            dofs = (0, 1, 2, 3, 4, 5) if s.kind == "fixed" else (0, 1, 2)
            out.append(Held(holder, np.asarray(port_frame(node, s.target).origin, float), dofs, dofs,
                            f"Support({s.target}, {s.kind!r})"))
            continue
        names = [i.name for i in s.target.instances] if hasattr(s.target, "instances") else [s.target.name]
        for name in names:
            if s.kind == "feet":
                feet = [nb for nb in g.neighbours(name) if isinstance(g.kids[nb].part, Foot)]
                if name not in on or not feet:
                    raise LoadError(f"Support({name}, 'feet'): {'no Foot touches it' if name in on else 'it is not on the path'}"
                                    f": give the feet under a part on the path", source=s.source)
                out += [Held(name, entry(g.link(name, f)), (0, 1, 2), (0, 1, 2), f"the foot {f}", foot=True)
                        for f in feet]
                continue
            if name in on:
                raise LoadError(f"Support({name}, {s.kind!r}): {name} is on the path; hold it at a port "
                                f"(Support(self.{name}.<port>, ...)) or name the part off the path that holds it",
                                source=s.source)
            joins = [p for p in path if g.link(p, name)]
            if not joins:
                raise LoadError(f"Support({name}): {name} joins nothing on the path: a support on nothing",
                                source=s.source)
            dofs = (0, 1, 2, 3, 4, 5) if s.kind == "fixed" else (0, 1, 2)
            out += [Held(p, entry(g.link(p, name)), dofs, (0, 1, 2) if s.kind == "fixed" else dofs,
                         f"Support({name}, {s.kind!r})") for p in joins]
    return out


def _forces_at(fe: np.ndarray, t: float) -> tuple:
    """Internal forces at `t` (0..1) along a beam from its end forces: N, Vy, Vz, T, My, Mz (N, N·mm)."""
    return (-fe[0], -fe[1], -fe[2], -fe[3], -fe[4] * (1 - t) + fe[10] * t, -fe[5] * (1 - t) + fe[11] * t)


def _stress(sec, axes, forces, kt: float = 1.0) -> tuple[float, float, float]:
    """`(σ_eq, gradient depth, the Kt it took)`: the largest von Mises stress over the section's boundary (normal from
    N and the two moments on the effective section, `kt` times it on a hole's edge; shear 1.5V/A + T·t/J), and the
    section's extent along the bending gradient."""
    N, Vy, Vz, T, My, Mz = forces
    _, y, z = axes
    e1, e2 = np.asarray(sec.e1), np.asarray(sec.e2)

    def sigma(p, q):
        r = p * e1 + q * e2
        return abs(N / sec.area_eff + My * float(r @ z) / sec.i1_eff - Mz * float(r @ y) / sec.i2_eff)

    best = max((sigma(p, q) for p, q in sec.edge), default=0.0)
    at_hole = kt * max((sigma(p, q) for p, q in sec.hole_edge), default=0.0)
    took = kt if at_hole > best else 1.0
    best = max(best, at_hole)
    thin = min(sec.extent(e1), sec.extent(e2))
    tau = 1.5 * math.hypot(Vy, Vz) / sec.area_eff + abs(T) * thin / sec.j
    grad = My * z / sec.i1_eff - Mz * y / sec.i2_eff
    depth = sec.extent(grad / np.linalg.norm(grad)) if np.linalg.norm(grad) > 1e-12 else thin
    return math.sqrt(best * best + 3 * tau * tau), depth, took


@dataclass
class Path:
    """The path's parts, their data and allowables' inputs: by name, (data, along, temp, why); the profile's walls'
    thickness and infill (a boss's share of pull-out)."""

    names: list
    info: dict
    walls_t: float = 0.0
    infill: float = 1.0


def _readings(model, case: Case, bound: str, path: Path, profile, decl) -> Reading:
    """Solve `case` in `bound` and read it."""
    r = Reading(case, bound)
    frame = model.tied(bound)
    loads = {}
    for k, cs in model.load_nodes.items():
        mine = [c for c in cs if c in case.carried]
        if mine:
            loads[k] = np.r_[sum(c.force for c in mine), sum(c.moment for c in mine)]
    grounds = {ground: range(6) for _, _, ground in (*model.supports, *model.spares)}
    if case.balance and not decl.supports:
        # held against rigid motion only (a machine on feet does not pull its feet down); the grounds tie nothing.
        # Supports the agent gives hold every case: a tower standing on a board it is screwed to
        fixed = {model.anchor: range(6), **grounds}
        frame = model.tied(bound, supports=False)
    else:
        fixed = grounds
    extra: list = []
    while True:
        try:
            sol = solve(frame, fixed, loads)
            break
        except Unsolved as un:
            part = _free_part(model, un.mode)
            more = [sp for sp in model.spares if sp[0].holder == part and sp not in extra] if not case.balance else []
            if not more:
                r.free = _free_motion(model, frame, un.mode, bound)
                return r
            extra += more  # a part free under these loads: held where the parts off the path hold it
            frame = model.tied(bound, extra=tuple(extra))
    r.held_by = [sp[0].what for sp in extra]
    r.sol = sol
    r.rotation = float(np.abs(sol.u[:, 3:]).max())
    r.deflection = max((float(np.linalg.norm(sol.u[k][:3])) for k in loads), default=0.0)
    if case.belt is not None:
        r.slack = sum(float(c.force @ sol.u[k][:3]) for k, cs in model.load_nodes.items() for c in cs
                      if c in case.carried) / case.tension
        wraps = [(k, c) for k, cs in model.load_nodes.items() for c in cs if c in case.carried]
        if len(wraps) >= 2:
            (ka, ca), (kb, cb) = max(((a, b) for a in wraps for b in wraps),
                                     key=lambda ab: float(np.linalg.norm(ab[0][1].point - ab[1][1].point)))
            e = (cb.point - ca.point) / max(np.linalg.norm(cb.point - ca.point), 1e-12)
            r.closing = float((sol.u[ka][:3] - sol.u[kb][:3]) @ e)
    index = {id(b): i for i, b in enumerate(frame.beams)}
    for name, m in model.members.items():
        data, along, temp, _ = path.info[name]
        allow = (d.allowable(data, along, case.kind, temp=temp, profile=profile) if isinstance(data, d.Printed) else
                 _metal_allowable(data, case.kind, profile))
        zones = getattr(m, "zones", [])
        worst, peak = None, None
        along: dict = {}  # station -> (its length, the largest compression there)
        for mb in m.beams:
            fe = sol.beam_ends[index[id(mb.beam)]]
            axes = _axes(frame.nodes[mb.beam.i], frame.nodes[mb.beam.j], mb.beam.y)[1]
            s0, s1 = mb.h0, mb.h1
            for g in mb.groups:
                t = min(1.0, max(0.0, (g.s - s0) / (s1 - s0)))
                forces = _forces_at(fe, t)
                sigma, depth, kt = _stress(g.section, axes, forces, d.KT_HOLE.value)
                along[g.s] = (g.w, max(along.get(g.s, (0.0, 0.0))[1], -forces[0]))
                zone = next((why for h, why in zones if abs(h - g.s) < max(depth, 1e-6)), "")
                st = Station(name, g.s, sigma, allow, sigma / allow.value.value, forces, kt, zone, depth)
                if not zone and (worst is None or st.use > worst.use):
                    worst = st
                if peak is None or st.use > peak.use:
                    peak = st
        if along:  # a strut is compressed along its length: a ply's local compression in a lap is not one
            total = sum(w for w, _ in along.values())
            r.compression[name] = sum(w * max(c, 0.0) for w, c in along.values()) / total if total > 0 else 0.0
        if worst is not None:
            r.worst[name] = worst
        if peak is not None:
            r.depth[name] = peak.depth
        r.sag[name] = _sag(model, m, sol)
    r.turned = _turned(model, frame, sol)
    for i, tie in enumerate(frame.ties):
        if not tie.tag:
            continue
        tf = sol.tie_forces[i]
        if tie.tag[0] == "joint":
            r.joints.append(_rate_joint(model, tie.tag[1], tf, case, path, profile))
        elif tie.tag[0] in ("contact", "touch", "jointed"):
            r.bonds.append((tie.tag[0], tie.tag[1], tf))
    return r


def _rate_joint(model, j, tf, case: Case, path: "Path", profile) -> JointReading:
    """A joint's screws rated (spec §4) under the tie's force `tf` (on b from a, in the joint's rows), its tab
    checked when one part runs along the screws and they stand outside its section."""
    from aicad.structure import joints as jt

    n, u, v = (np.asarray(r, float) for r in j.frame)
    points = [(float((np.asarray(s.point) - j.point) @ u), float((np.asarray(s.point) - j.point) @ v))
              for s in j.screws]
    force, moment = tf[:3], tf[3:]
    shares = jt.shares(points, force, moment, j.edge, j.lap)
    data_a, _, _, _ = path.info[j.a]
    data_b, along_b, temp_b, _ = path.info[j.b]
    screw = j.screws[0]
    boss = 1.0 if path.walls_t >= 0.25 * 1.33 * screw.screw.d.value else path.infill
    worst = max((jt.rate(sh, kind=screw.kind, screw=screw.screw, into=data_b, through=data_a, case_kind=case.kind,
                         profile=profile, t_through=j.plies[0], t_into=j.plies[1], slot=screw.slot, boss=boss)
                 for sh in shares), key=lambda r: r.use)
    out = JointReading(j, force, moment, worst)
    if j.lap:
        out.couple = float(np.hypot(force[1], force[2]))
    else:
        out.tab = _tab(model, j, points, shares, path, case, profile)
    return out


def _tab(model, j, points, shares, path, case, profile):
    """A screw standing outside the section of the part that runs along the screws (a foot's tab under a leg): the
    tab bends, 6·T·e/(w·t²), along e; else None."""
    from aicad.structure import joints as jt

    n = np.asarray(j.frame[0], float)
    for name, way, t in ((j.a, -1, j.plies[0]), (j.b, +1, j.plies[1])):
        m = model.members[name]
        if abs(float(m.axis @ n)) < 0.5 or t <= 0:
            continue
        h = float((j.point + way * n * (t + 0.5)) @ m.axis)
        station = min(m.groups, key=lambda st: 0.0 if abs(st[0].s - h) <= st[0].w / 2 else abs(st[0].s - h))
        sec = min((g.section for g in station), key=lambda sc: float(np.linalg.norm(np.subtract(sc.centre, j.point)
                                                                                   - n * float(np.subtract(sc.centre, j.point) @ n))))
        u, v = np.asarray(j.frame[1]), np.asarray(j.frame[2])
        c = np.asarray(sec.centre) - j.point
        pts = [c + p * np.asarray(sec.e1) + q * np.asarray(sec.e2) for p, q in sec.edge]
        box = (min(float(x @ u) for x in pts), max(float(x @ u) for x in pts),
               min(float(x @ v) for x in pts), max(float(x @ v) for x in pts))
        worst = None
        sides: dict = {}
        for (pu, pv), sh in zip(points, shares):
            eu = max(box[0] - pu, pu - box[1], 0.0)
            ev = max(box[2] - pv, pv - box[3], 0.0)
            if max(eu, ev) <= 0 or sh.tension <= 0:
                continue
            key = ("u", pu > box[1]) if eu >= ev else ("v", pv > box[3])
            e, width, along_dir = (eu, box[3] - box[2], u) if eu >= ev else (ev, box[1] - box[0], v)
            pull, near, *_ = sides.get(key, (0.0, math.inf, width, along_dir))
            sides[key] = (pull + sh.tension, min(near, e), width, along_dir)
        for pull, e, width, along_dir in sides.values():
            # the tab carries its screws' pull from the nearest screw out (the research's reading: the near screw
            # holds the tab down; one farther out adds its pull there)
            sigma = jt.tab_stress(pull, e, width, t)
            data, _, temp, _ = path.info[name]
            from aicad.kernel.evaluate import placed_direction
            from aicad.process import print_direction_of

            pd = np.asarray(placed_direction(model.members[name].built, print_direction_of(
                model.members[name].built.part, profile).value), float)
            along = abs(float(pd @ along_dir)) / np.linalg.norm(pd) < math.cos(math.radians(45))
            allow = d.allowable(data, along, case.kind, temp=temp, profile=profile) if isinstance(data, d.Printed) \
                else _metal_allowable(data, case.kind, profile)
            if worst is None or sigma / allow.value.value > worst[0] / worst[1].value.value:
                worst = (sigma, allow, name, e, width, t)
        if worst is not None:
            return worst
    return None


def _metal_allowable(data, kind: str, profile):
    """A metal's allowable: its typical yield / the safety factor."""
    sf = d.safety(kind, profile)
    return d.Allowable(data.yield_ / sf.value, data.yield_, d.Factor(1.0, d.METALS), d.Factor(1.0, d.METALS),
                       d.Factor(1.0, d.METALS), sf, True)


def _sag(model, m, sol) -> float:
    """A member's deflection across its axis from the chord of its two end nodes, as displaced (mm)."""
    nodes = list(m.nodes.values())
    if len(nodes) < 3:
        return 0.0
    pts = np.array([model.frame.nodes[k] for k in nodes])
    h = pts @ m.axis
    a, b = nodes[int(np.argmin(h))], nodes[int(np.argmax(h))]
    out = 0.0
    for k, hk in zip(nodes, h):
        t = (hk - h.min()) / max(h.max() - h.min(), 1e-9)
        dv = sol.u[k][:3] - (sol.u[a][:3] * (1 - t) + sol.u[b][:3] * t)
        out = max(out, float(np.linalg.norm(dv - (dv @ m.axis) * m.axis)))
    return out


def _turned(model, frame, sol) -> list:
    """The members and joints the frame turns most across: `(radians, what)`, largest first."""
    out = []
    for name, m in model.members.items():
        rots = [sol.u[k][3:] for k in m.nodes.values()]
        if len(rots) > 1:
            out.append((max(float(np.linalg.norm(a - b)) for a in rots for b in rots), name))
    for j in model.joints:
        out.append((float(np.linalg.norm(sol.u[j.nodes[0]][3:] - sol.u[j.nodes[1]][3:])), f"the joint {j.name}"))
    return sorted(out, key=lambda t: -t[0])


def _free_part(model, mode) -> str:
    """The path part that moves most in a free motion."""
    best, found = -1.0, ""
    for name, m in model.members.items():
        amp = max(float(np.linalg.norm(mode[k][:3])) for k in m.nodes.values())
        if amp > best:
            best, found = amp, name
    return found


def _free_motion(model, frame, mode, bound: str) -> str:
    """The free motion in words: in the pinned bound the joint that turns most in it (when it turns there), else the
    part that moves most and along which axis."""
    peak = float(np.abs(mode[:, 3:]).max()) or 1.0
    if bound == "pinned":
        best, what = 0.0, ""
        for j in model.joints:
            rel = float(np.linalg.norm(mode[j.nodes[0]][3:] - mode[j.nodes[1]][3:]))
            if rel > max(best, 0.2 * peak):
                best, what = rel, (f"it turns about the joint {j.name}'s "
                                   f"{'screws' if j.pattern != 'single' else 'screw'}")
        if what:
            return what
    part = _free_part(model, mode)
    m = model.members[part]
    v = max((mode[k][:3] for k in m.nodes.values()), key=np.linalg.norm)
    axis = "xyz"[int(np.argmax(np.abs(v)))]
    return f"{part} is free to move along {axis}: nothing on the path holds it that way"


def measure_holds(node, decl, profile, declared=(), reader=None):
    """`decl` (a `Holds`) on `node`'s placed children."""
    from aicad.kernel.measure import _child, _result
    from aicad.process import mechanical_of, print_direction_of
    from aicad.structure.holds import LoadError

    path = [_child(node, p, decl).part.name for p in decl.path]
    g = graph(node)
    info = {}
    for name in path:
        b = node.children[name]
        mat, data = mechanical_of(b.part, profile)
        if data is None:
            known = ", ".join([*d.PRINTED, *d.METAL])
            return _result(node, decl, FAIL, f"{name} is {mat}, which has no stiffness or strength data in aicad "
                           f"({known}): leave it off the path, or make it of one of these")
        temp, why = _service_temp(b.part, g, name, profile)
        info[name] = (data, None, temp, why)
    links = {(a, b): g.link(a, b) for a, b in combinations(path, 2) if g.link(a, b)}
    lonely = _disconnected(path, links)
    if lonely:
        return _result(node, decl, FAIL, f"the path is not connected: {', '.join(lonely)} joins none of "
                       f"{', '.join(p for p in path if p not in lonely)} (no screw, contact, press fit or joint() "
                       f"between them): list the parts between, or join them", code="bad-load")
    cases = _cases(node, decl, declared, g, path, reader, profile)
    if not cases:
        return _result(node, decl, PASS, "no load reaches the path: nothing to hold")
    try:
        held = _supports(node, decl, g, path) if decl.supports or any(not c.balance for c in cases) else []
    except LoadError as err:
        return _result(node, decl, FAIL, err.message, code="bad-load")
    if any(not c.balance for c in cases) and not held:
        return _result(node, decl, FAIL, f"nothing holds this path against {next(c.name for c in cases if not c.balance)}"
                       f": no Foot under it and no part off it that joins it; give supports=[Support(...)]",
                       code="bad-load")
    from aicad.kernel.loads import held_at, _structural

    spare = [] if decl.supports else [h for p in path for nb in g.neighbours(p) if nb not in path
                                      and _structural(g, nb) for h in held_at(g, p, nb, f"{nb} (off the path)")
                                      if all(h.point.tolist() != x.point.tolist() for x in held)]
    model = build_model(node, g, path, profile, links, [c for case in cases for c in case.carried], held, spare)
    for name, m in model.members.items():
        data, _, temp, why = info[name]
        pd = np.asarray(_placed(node.children[name], print_direction_of(node.children[name].part, profile).value))
        along = abs(float(pd @ m.axis)) < math.cos(math.radians(45))
        info[name] = (data, along, temp, why)
        m.zones = _zones(model, name, m)
    p = Path(path, info, profile.walls * profile.nozzle.value, profile.infill)
    readings = [_readings(model, case, bound, p, profile, decl) for case in cases for bound in BOUNDS]
    return verdict(node, decl, model, p, readings, profile)


def _placed(b, v) -> np.ndarray:
    from aicad.kernel.evaluate import placed_direction

    out = np.asarray(placed_direction(b, v), float)
    return out / np.linalg.norm(out)


def _zones(model, name: str, m) -> list:
    """The positions along member `name` within which stresses are a joint's, a load's or a support's (Saint-Venant):
    `(height, why)`."""
    out = []
    for j in model.joints:
        if name in (j.a, j.b):
            out.append((float(np.asarray(j.point) @ m.axis), f"the joint {j.name}"))
    for kind, a, b, tie, what in model.bonds:
        if name in (a, b):
            out.append((float(np.asarray(model.frame.nodes[tie.i]) @ m.axis), f"its {kind} with {b if a == name else a}"))
    for k, cs in model.load_nodes.items():
        if any(c.holder == name for c in cs):
            out.append((float(np.asarray(model.frame.nodes[k]) @ m.axis), "a load"))
    for held, k, _ in (*model.supports, *model.spares):
        if held.holder == name:
            out.append((float(np.asarray(model.frame.nodes[k]) @ m.axis), "a support"))
    return out


def _disconnected(path: list, links: dict) -> list:
    """The path parts not connected to the first through the links."""
    seen, todo = {path[0]}, [path[0]]
    while todo:
        cur = todo.pop()
        for a, b in links:
            nxt = b if a == cur else a if b == cur else None
            if nxt is not None and nxt not in seen:
                seen.add(nxt)
                todo.append(nxt)
    return [p for p in path if p not in seen]


def verdict(node, decl, model, path: Path, readings: list, profile):
    """The check's result from its readings (spec §3): fail on a member over its allowable, a large deflection (it
    folds), a mechanism with the joints rigid, a deflection over `deflection=` with them rigid; warn when only the
    pinned bound fails (`fixity-decides`), a member is not a beam (`needs-fea`), a printed part runs near its HDT
    (`printed-near-heat`); info the margins."""
    from aicad.kernel.measure import _result

    fails, warns, notes, inputs = [], [], [], []
    for r in readings:
        if r.free:
            if r.bound == "rigid":
                return _result(node, decl, FAIL, f"under {r.case.name} the frame is a mechanism, not a structure: "
                               f"{r.free}; join it more stiffly, or hold it (supports=)", code="structure-unsolved")
            warns.append(("fixity-decides", f"with its joints pinned the frame folds under {r.case.name}: "
                                            f"{r.free}; their fixity decides it"))
    solved = [r for r in readings if r.sol is not None]
    for r in solved:
        big = r.rotation > d.LARGE_ROTATION.value
        bent = [(name, s) for name, s in r.sag.items() if s > d.LARGE_DEFLECTION.value * model.members[name].length]
        if big or bent:
            parts = [w for _, w in r.turned if not w.startswith("the joint")][:3]
            joint = next((w for _, w in r.turned if w.startswith("the joint")), "")
            where = ", ".join(parts) + (f", and at {joint}" if joint else "")
            closes = f" and closes {r.case.belt.name}'s wraps {_mm(r.closing)}" if r.case.belt is not None else ""
            fails.append((0, f"folds under {r.case.name} ({r.bound} joints): linear theory turns it "
                             f"{r.rotation:.2g} rad{closes}, outside small-deflection theory (over "
                             f"{d.LARGE_ROTATION.value:g} rad, or a member bent past 10% of its length): most across "
                             f"{where}"))
            break
    over = {}
    for r in solved:
        for name, st in r.worst.items():
            if st.use > 1 and (name not in over or st.use > over[name][0].use):
                over[name] = (st, r)
    for name, (st, r) in over.items():
        where = "along" if st.allow.along else "across"
        fails.append((1, f"{name} at {_mm(st.s - model.members[name].start)} along it: {st.sigma:.3g}MPa{' (Kt 3, a hole)' if st.kt > 1 else ''}"
                         f" over its {st.allow.value.value:.3g}MPa {where} the layers ({r.case.name}, {r.bound} "
                         f"joints): x{st.use:.2g}"))
    seen_joints = {}
    for r in solved:
        for jr in r.joints:
            key = id(jr.joint)
            if key not in seen_joints or jr.use > seen_joints[key][0].use:
                seen_joints[key] = (jr, r)
    for jr, r in seen_joints.values():
        j = jr.joint
        what = f"the joint {j.name}"
        if jr.couple:
            per = jr.couple / len(j.screws)
            what += (f", a lap: the couple across this seam {_n(jr.couple)} ({jr.couple * j.lever / 1000:.3g}N·m over "
                     f"its plies' {_mm(j.lever)}), {_n(per)} a screw")
        if jr.rating.unknown:
            warns.append(("capacity-unknown", f"{what}: {jr.rating.unknown}"))
        if jr.use > 1:
            reasons = []
            if jr.rating.use > 1:
                reasons.append(f"{jr.rating.governs} x{jr.rating.use:.2g} of its capacity")
            if jr.tab and jr.tab[0] > jr.tab[1].value.value:
                sigma, allow, name, e, width, t = jr.tab
                where = "along" if allow.along else "across"
                reasons.append(f"its tab on {name} ({_mm(width)} wide, {_mm(t)} thick, the screw {_mm(e)} out) bends "
                               f"{where} its layers at {sigma:.3g}MPa over {allow.value.value:.3g}MPa")
            fails.append((1, f"{what} ({r.case.name}, {r.bound} joints): " + "; ".join(reasons)))
        for line in jr.rating.lines:
            inputs.append(Input(f"{j.name} ({r.case.name}, {r.bound})", line, "derived",
                                d.SEAM.note if j.lap else ""))
    for r in solved:
        for kind, what, tf in r.bonds:
            if kind == "contact" and tf[0] > 0:
                data = path.info[what.a][0]
                if isinstance(data, d.Printed):
                    allow = data.compressive.value * what.area / d.safety(r.case.kind, profile).value
                    if tf[0] > allow:
                        fails.append((1, f"the contact {what.a}–{what.b} bears {_n(tf[0])} on {what.area:.3g}mm², over "
                                         f"{_n(allow)} ({r.case.name})"))
            elif kind in ("touch", "jointed") and np.linalg.norm(tf[:3]) > 1e-6:
                warns.append(("capacity-unknown", f"{what.a}–{what.b} carries {_n(float(np.linalg.norm(tf[:3])))} by "
                                                  f"{'a press fit' if kind == 'touch' else 'a joint() alone'} "
                                                  f"({r.case.name}): capacity unknown (no data for a press fit or glue)"))
                break
    if decl.deflection is not None:
        limit = decl.deflection.value
        for r in solved:
            value = abs(r.closing) if r.case.belt is not None else r.deflection
            if value > limit:
                text = f"deflects {_mm(value)} under {r.case.name}, over {decl.deflection}"
                if r.bound == "rigid":
                    fails.append((2, text + " even with its joints rigid"))
                else:
                    warns.append(("fixity-decides", text + " with its joints pinned (rigid, it holds): their fixity "
                                                           "decides it"))
    for name, m in model.members.items():
        L = m.length
        governing = max((r.depth[name] for r in solved if name in r.depth), default=0.0)
        ratio = L / governing if governing else math.inf
        if ratio < d.STUBBY.value:
            warns.append(("needs-fea", f"{name} is not a beam (L/d {ratio:.2g}, under 2): outside the beam model, "
                                       f"needs FEA"))
        elif ratio < d.SLENDER.value:
            notes.append(f"{name} L/d {ratio:.2g}: approximate (Timoshenko)")
        step = _step(m)
        if step:
            warns.append(("needs-fea", f"{name} {step}: a step whose peak stress the beam model does not know, "
                                       f"needs FEA (or a fillet or taper there)"))
        # struts and plates in the readings linear theory still describes (a folded frame already fails)
        valid = [r for r in solved if r.rotation <= d.LARGE_ROTATION.value]
        fails += _strut(model, name, m, valid, path, profile)
        fails += _plate(name, m, valid)
    for name, (data, along, temp, why) in path.info.items():
        if isinstance(data, d.Printed) and temp >= data.hdt.value - d.NEAR_HEAT:
            warns.append(("printed-near-heat", f"{name} is {data.name} at {temp:g}°C ({why}), within "
                                               f"{d.NEAR_HEAT:g}°C of its {data.hdt.value:g}°C HDT: its allowable "
                                               f"falls to x{d.temperature_factor(data, temp).value:.2g} (PLA next to "
                                               f"a motor is a known failure): ABS or ASA, or keep it off the motor"))
    for r in readings:
        if r.sol is None:
            continue
        for name, st in r.worst.items():
            inputs.append(Input(f"{name} ({r.case.name}, {r.bound})", Quantity(st.sigma, "stress"), "derived",
                                f"{st.allow.text()}"))
        if r.case.belt is not None:
            inputs.append(Input(f"{r.case.belt.name} slack ({r.bound})", r.slack * mm, "derived",
                                "Σ F·δ / T: the belt length the frame's give takes up"))
    worst = max((st.use for r in solved for st in r.worst.values()), default=0.0)
    moves = []
    for case in dict.fromkeys(r.case for r in readings):
        pair = {r.bound: r for r in readings if r.case is case and r.sol is not None}
        if len(pair) == 2:
            if case.belt is not None and case.balance:
                moves.append(f"{case.name} closes its wraps {_mm(pair['rigid'].closing)} (joints rigid) to "
                             f"{_mm(pair['pinned'].closing)} (pinned)")
            else:
                moves.append(f"{case.name} moves its loads {_mm(pair['rigid'].deflection)} to "
                             f"{_mm(pair['pinned'].deflection)}")
    head = (f"{len(model.members)} parts, {len(model.joints)} joints, {len(readings) // 2} cases, both bounds; "
            f"the worst member at x{worst:.2g} of its allowable; " + "; ".join(moves))
    measured = None
    for r in solved:
        value = abs(r.closing) if (r.case.belt is not None and r.case.balance) else r.deflection
        if r.bound == "rigid" and (measured is None or value > measured):
            measured = value
    measured = None if measured is None else measured * mm
    if fails:
        fails.sort(key=lambda t: t[0])
        message = "; ".join(t for _, t in fails)
        tail = "; ".join(t for _, t in warns)
        return _result(node, decl, FAIL, message + (f"; also {tail}" if tail else "") + f" ({head})", measured,
                       decl.deflection, inputs=inputs)
    if warns:
        code = warns[0][0]
        return _result(node, decl, PASS, "; ".join(t for _, t in warns) + f" ({head})", measured, decl.deflection,
                       warns=code, inputs=inputs)
    return _result(node, decl, PASS, head + (f"; {'; '.join(notes)}" if notes else ""), measured, decl.deflection,
                   inputs=inputs)


def _step(m) -> str:
    """Where a member's section changes by more than `STEP_RATIO` between neighbouring stations of one chain outside
    every zone (an unrecognised notch), as text; "" when nowhere."""
    zones = getattr(m, "zones", [])
    for keys, _, _ in m.chains:
        groups = [m.groups[i][j] for i, j in keys]
        for a, b in zip(groups, groups[1:]):
            if any(abs(h - x.s) < max(x.section.depth, 1e-6) for h, _ in zones for x in (a, b)):
                continue
            ratio = max(a.section.i1_eff, b.section.i1_eff) / max(min(a.section.i1_eff, b.section.i1_eff), 1e-12)
            if ratio > d.STEP_RATIO:
                return f"steps x{ratio:.2g} in its section at {_mm((a.s + b.s) / 2 - m.start)} along it"
    return ""


def _strut(model, name: str, m, solved: list, path: Path, profile) -> list:
    """A member in compression checked as a strut (MechaniCalc): Euler's or Johnson's load over the safety factor, K
    1.0 when it is held near both ends (a joint, contact, load or support within a tenth of its length), else 2.1."""
    worst = max(((r.compression.get(name, 0.0), r) for r in solved), key=lambda t: t[0], default=(0.0, None))
    if worst[0] <= 0 or worst[1] is None or not m.groups:
        return []
    data = path.info[name][0]
    s_y = (data.s_xy if isinstance(data, d.Printed) else data.yield_).value
    # its weaker bending stiffness and its area integrated over its length, as its beams' compliance is (the largest
    # region at each station: a strut is its main section, not a sliver a pocket leaves)
    mains = [(st[0].w, max((g.section for g in st), key=lambda sc: sc.area)) for st in m.groups]
    total = sum(w for w, _ in mains)
    i_min = total / sum(w / max(min(sc.i1_eff, sc.i2_eff), 1e-12) for w, sc in mains)
    area = total / sum(w / max(sc.area_eff, 1e-12) for w, sc in mains)
    lo = m.groups[0][0].s - m.groups[0][0].w / 2
    hi = m.groups[-1][0].s + m.groups[-1][0].w / 2
    near = 0.1 * m.length
    held = [any(abs(h - end) <= near for h, why in getattr(m, "zones", []) if why != "a load") for end in (lo, hi)]
    k = d.K_PINNED if all(held) else d.K_FIXED_FREE
    p_cr = d.strut_load(m.e, i_min, area, m.length, k.value, s_y)
    allow = p_cr / d.safety(worst[1].case.kind, profile).value
    if worst[0] <= allow:
        return []
    return [(1, f"{name} buckles: {_n(worst[0])} in compression ({worst[1].case.name}, {worst[1].bound} joints) over "
                f"{_n(allow)}, a strut's {_n(p_cr)} (K {k.value:g}, {k.source.title}) / the safety factor: "
                f"a stiffer section, or hold it nearer its middle")]


def _plate(name: str, m, solved: list) -> list:
    """A plate (a section `PLATE_RATIO` times wider than deep) bent past half its thickness: outside small-deflection
    theory (Roark's plates), so it folds."""
    if not m.groups:
        return []
    mid = m.groups[len(m.groups) // 2]
    sec = max((g.section for g in mid), key=lambda sc: sc.area)
    e1, e2 = np.asarray(sec.e1), np.asarray(sec.e2)
    thin, wide = sorted((sec.extent(e1), sec.extent(e2)))
    if thin <= 0 or wide < d.PLATE_RATIO * thin:
        return []
    for r in solved:
        if r.sag.get(name, 0.0) > d.PLATE_DEFLECTION.value * thin:
            return [(0, f"folds: {name}, a {_mm(thin)} plate, bends {_mm(r.sag[name])} under {r.case.name} "
                        f"({r.bound} joints), past half its thickness: outside small-deflection theory "
                        f"({d.PLATES.title})")]
    return []
```

- [ ] **Step 6: Dispatch.** `src/aicad/kernel/measure.py`:
  - `_run_part` passes its declarations down: `results = [_run_declared(node, decl, profile, on_error, narrow, mates, declared) for decl in declared]`;
  - `_run_declared(node, decl, profile, on_error, narrow=None, mates=None, declared=None)` calls `_run_one(node, decl, profile, narrow or [], mates, declared or [])`;
  - `_run_one(node, decl, profile, narrow=None, mates=None, declared=None)`, and before its `BeltRule` branch:

```python
        if type(decl).__name__ == "Holds":  # E1: a load path as a frame
            from aicad.checks import _MASS
            from aicad.kernel.mass import MassReader
            from aicad.kernel.structure import measure_holds

            return measure_holds(node, decl, profile, declared or [], _MASS.get() or MassReader(node, profile))
```

`src/aicad/__init__.py`: `_LAZY` gains `**dict.fromkeys(("Load", "Support", "holds"), "aicad.structure"),` and `__all__` gains `"Load"`, `"Support"` and `"holds"` (in its sorted places). `src/aicad/help_pages.py`'s `_AREAS` gains `"aicad.structure": "structure (aicad.structure: loads, supports, holds)",`.

- [ ] **Step 7: The codes.** `src/aicad/diagnostics.py`: in `STOPPING`, after `"bad-load",`:

```python
    # E1: a holds frame that is a mechanism under its loads, its joints rigid (a singular frame)
    "structure-unsolved",
```

and `ALLOWABLE` ends:

```python
             # E1: a passing screw_fits(load=) or holds that warns: a joint carrying load with no capacity data
             "capacity-unknown",
             # E1: a passing holds (or belt_ok frame rule) that warns: only its pinned bound fails (joint fixity
             # decides it), a member outside the beam model, a printed part near its HDT
             "fixity-decides", "needs-fea", "printed-near-heat")
```

Main spec §4.2: after the `bad-load` line,

```markdown
- `structure-unsolved` (error): a `holds` frame that is a mechanism under its loads with its joints rigid (a singular frame), naming the free motion ("b is free to move along y"): join it more stiffly, or hold it (`supports=`) (E1)
```

and after the `capacity-unknown` line,

```markdown
- `fixity-decides` (warning, allowable: a passing `holds` or `belt_ok` frame rule (E1)): it passes with its joints rigid and fails with them pinned (printed joints' stiffness is unpublished): their fixity decides it; stiffen the joint (more screws, a wider pattern, a rib) or the frame
- `needs-fea` (warning, allowable: a passing `holds` (E1)): a member outside the beam model, so its stresses are not a beam's: L/d under 2 ("not a beam"), or a section stepping over 1.5x between stations (an unrecognised notch: a fillet or taper there)
- `printed-near-heat` (warning, allowable: a passing `holds` (E1)): a printed path part at a service temperature within 20°C of its HDT (`service_temp`, else 50°C touching a stepper, assumed): its allowable falls (PLA beside a motor is a known failure); ABS or ASA, or keep it off the motor
```

- [ ] **Step 8: Run them to see them pass.**

Run: `uv run pytest tests/structure/test_holds.py tests/structure/test_probe_frame.py tests/structure/test_loads.py tests/structure/test_joints.py tests/test_meta.py tests/test_d1_discovery.py tests/test_build.py -q`
Expected: all pass. The probe's two builds take about 4s each.

- [ ] **Step 9: Commit.**

```bash
git add src/aicad/kernel/frame_model.py src/aicad/kernel/structure.py src/aicad/kernel/measure.py src/aicad/__init__.py \
  src/aicad/help_pages.py src/aicad/diagnostics.py docs/superpowers/specs/2026-09-26-aicad-design.md \
  tests/structure/test_holds.py tests/structure/test_probe_frame.py tests/fixtures/plotter_probe
git commit -m "E1 Task 7: holds(): the path as a frame of members and joints, each case solved rigid and pinned, stresses along or across the layers, joints and tabs rated, validity (needs FEA, folds, struts, plates); the probe's base folds, strutted it holds

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

---
### Task 8: `belt_ok`'s frame rule (model: opus)

**Files:**
- Modify: `src/aicad/kernel/structure.py` (appends `frame_path`, `belt_frame`), `src/aicad/kits/mech/belt_checks.py` (`RULES` + `"frame"`), `src/aicad/kernel/belt_checks.py` (`_frame`; `measure_belt_rule(node, decl, profile=None, declared=(), reader=None)`), `src/aicad/kernel/measure.py` (the `BeltRule` dispatch), `src/aicad/kits/mech/help.py` (the rule in `belts_text`), `src/aicad/kits/mech/__init__.py` (its docstring's rule list).
- Create: `tests/structure/test_belt_frame.py`.
- Modify (tests): `tests/test_g2b_discovery.py` line 70, `== 10` becomes `== 11` (`belt_ok` yields one check per rule, and RULES gains one: pre-ratified).

**Interfaces:**
- *Consumes:* Task 7 (`_cases`, `_readings`, `_supports`, `_service_temp`, `_disconnected`, `Path`, `build_model`, `BOUNDS`, `graph`), Task 5 (`_structural`, `child_of`), `kernel.belt_checks._range_lengths`.
- *Produces:* `frame_path(node, belt, profile, declared) -> (path, why, holds or None)`, `belt_frame(node, belt, profile, declared, reader) -> (path, readings, why)`; the rule's result: `measured` the belt's slack with the joints rigid (mm), `inputs` T, the slack, the take-up.

Decision 25 holds the why.

- [ ] **Step 1: Write the failing test.** `tests/structure/test_belt_frame.py`:

```python
"""belt_ok's frame rule (E1 Task 8, spec §3, §9.2): the belt's tension alone on the frame that closes its loop, both
bounds; the slack the frame's give takes up against the tensioner's take-up, and the tension it can reach."""
from pathlib import Path

import pytest

from aicad.kits.mech.belt_checks import RULES
from aicad.project import build_file

ROOT = Path(__file__).parents[1] / "fixtures" / "plotter_probe"


def _frame(cls):
    result = build_file(f"{ROOT / 'parts' / 'frames.py'}:{cls}", root=str(ROOT))
    [c] = [c for c in result.checks if c.name.endswith("frame")]
    return c


def test_the_rule_is_listed():
    assert RULES[-1] == "frame" and len(RULES) == 11


def test_the_probes_frame_lets_the_tensioner_reach_only_a_few_newtons():
    c = _frame("BeltX")
    assert not c.passed and "the tensioner's range takes up only 24mm, so it reaches only" in c.message
    reached = float(c.message.split("reaches only ")[1].split("N a span")[0])
    assert 2.0 < reached < 10.0 and "not 44.5N" in c.message  # the research: near 10N, from its 54mm closing
    assert "the rods bearing on both towers" in c.message
    assert any(i.name == "take-up" and i.value.value == pytest.approx(24.0) for i in c.inputs)


def test_the_strutted_frame_keeps_its_tension():
    c = _frame("BeltStrut")
    assert c.passed and c.warns is None and "within the tensioner's 24mm take-up" in c.message
    assert "xrods[0]" in c.message and c.measured.value < 1.0  # the belt's slack, mm


def test_a_frame_it_cannot_model_passes_with_the_reason():
    from aicad import build
    from aicad.kits import mech
    from tests.mech.test_belt_motion import Axis

    class Loose(Axis):  # the pulley and the idler stand on nothing that joins them
        def checks(self):
            yield from mech.belt_ok(self.belt, slide=self.slide())

    [c] = [c for c in build(Loose()).checks if c.name.endswith("frame")]
    assert c.passed and c.message == ("the frame between its wraps is not checked: nothing joins pulley to idler: "
                                      "holds(...) on the parts between them checks it")
```

- [ ] **Step 2: Run it to see it fail.**

Run: `uv run pytest tests/structure/test_belt_frame.py -q`
Expected: FAIL: `RULES[-1]` is `"tension"`, and the probe's `belt_ok` has no `frame` check.

- [ ] **Step 3: The frame of a belt's loop.** Append to `src/aicad/kernel/structure.py`:

```python
def frame_path(node, belt, profile, declared=()) -> tuple[list, str, object]:
    """The parts that close `belt`'s loop (E1 spec §3, belt_ok's frame rule): a `holds` in the same checks() whose
    loads take the belt (or all), else the shortest chain of parts joining the parts that hold its wraps (through the
    connection graph, not its slides' moving parts, feet or belts), less the parts with no stiffness data (bought-in
    parts carry their load rigidly to the frame). `(path, "", the holds or None)`, or `([], why, None)` when it cannot
    be modelled."""
    from aicad.kernel.loads import _structural, child_of
    from aicad.parts import Foot
    from aicad.process import mechanical_of

    for x in declared:
        if type(x).__name__ == "Holds" and (x.loads is None or any(i is belt for i in x.loads)):
            return [p.name for p in x.path], "", x
    import heapq

    g = graph(node)
    ends = [child_of(node, w.part) for w in belt.wraps]
    start, goal = ends[0], ends[-1] if belt.tensioner is None else child_of(node, belt.tensioner.part)

    def cost(link) -> float:  # screws and joint()s join firmly, contacts bear one way, a press fit least
        return 1.0 if (link.screws or link.jointed) else 2.0 if link.contacts else 3.0

    def reach(source) -> dict:
        best, heap = {source: 0.0}, [(0.0, source)]
        while heap:
            c, cur = heapq.heappop(heap)
            if c > best.get(cur, math.inf):
                continue
            for nb in g.neighbours(cur):
                if not _structural(g, nb) or isinstance(g.kids[nb].part, Foot):
                    continue
                nc = c + cost(g.link(cur, nb))
                if nc < best.get(nb, math.inf):
                    best[nb] = nc
                    heapq.heappush(heap, (nc, nb))
        return best

    from_start, from_goal = reach(start), reach(goal)
    if goal not in from_start:
        return [], f"nothing joins {start} to {goal}", None
    shortest = from_start[goal]
    # every part on a route between the wraps' parts within one screwed hop of the cheapest (a dead end off the route
    # costs two: left out): the base under two towers and the rods bearing on both are both in the loop
    chain = sorted((p for p in from_start if p in from_goal and from_start[p] + from_goal[p] < shortest + 2.0 - 1e-9),
                   key=lambda p: from_start[p])
    path = [p for p in chain if mechanical_of(node.children[p].part, profile)[1] is not None and p not in ends]
    if not path:
        return [], "no part between its wraps has stiffness data", None
    return path, "", None


def belt_frame(node, belt, profile, declared, reader) -> tuple[list, list, str]:
    """`(path, readings, why)`: `belt`'s tension alone on the frame that closes its loop, both bounds."""
    from aicad.structure.holds import Holds

    path, why, given = frame_path(node, belt, profile, declared)
    if not path:
        return [], [], why
    # a holds of this loop gives its supports too (a tower screwed to a board that holds it down)
    decl = Holds(path=tuple(node.children[p].part for p in path), loads=(belt,),
                 supports=given.supports if given is not None else ())
    g = graph(node)
    info = {}
    from aicad.process import mechanical_of

    for name in path:
        b = node.children[name]
        _, data = mechanical_of(b.part, profile)
        temp, _ = _service_temp(b.part, g, name, profile)
        info[name] = (data, True, temp, "")
    links = {(a, b): g.link(a, b) for a, b in combinations(path, 2) if g.link(a, b)}
    if _disconnected(path, links):
        return path, [], f"{', '.join(_disconnected(path, links))} joins none of the rest"
    cases = _cases(node, decl, declared, g, path, reader, profile)
    if not cases or not cases[0].balance:
        return path, [], "the belt's pulls do not both reach the frame"
    from aicad.structure.holds import LoadError

    try:
        held = _supports(node, decl, g, path) if decl.supports else []
    except LoadError as err:
        return path, [], err.message
    model = build_model(node, g, path, profile, links, cases[0].carried, held)
    p = Path(path, info, profile.walls * profile.nozzle.value, profile.infill)
    return path, [_readings(model, cases[0], bound, p, profile, decl) for bound in BOUNDS], ""
```

- [ ] **Step 4: The rule.** `src/aicad/kits/mech/belt_checks.py`: `RULES = ("teeth", "wrap", "smallest", "idlers", "faces", "clamps", "spans", "length", "tensioner", "tension", "frame")`. `src/aicad/kernel/belt_checks.py`, before `def measure_belt_rule(`:

```python
def _frame(solved, belt, node, profile, declared, reader) -> tuple:
    """The frame rule (E1 spec §3): the belt's tension alone on the parts that close its loop (`kernel.structure`),
    both bounds: the belt slackens by Σ F·δ / T as the frame gives; the tensioner must take that up, else the tension
    it reaches is T x its take-up / the slack (linear: the give scales with the tension). A failure when even rigid
    joints slacken it past the take-up; a warning (`fixity-decides`) when only pinned ones do."""
    from aicad.kernel.structure import belt_frame

    T = (belt.tension if getattr(belt, "tension", None) is not None else belt.spec.t_general).value
    path, readings, why = belt_frame(node, belt, profile, declared, reader)
    if why:
        return PASS, (f"the frame between its wraps is not checked: {why}: holds(...) on the parts between them "
                      f"checks it"), None, None, ()
    rigid, pinned = readings
    if rigid.sol is None:
        return FAIL, (f"the frame between its wraps ({', '.join(path)}) is a mechanism under its {T:.3g}N: "
                      f"{rigid.free}: it cannot hold the tension"), None, None, ()
    given = abs(_range_lengths(node, belt)[1] - _range_lengths(node, belt)[0]) if belt.tensioner is not None else 0.0
    slack = {r.bound: r.slack for r in readings if r.sol is not None}
    closes = f"the frame ({', '.join(path)}) closes {rigid.closing:.3g}mm (joints rigid)"
    if pinned.sol is not None:
        closes += f" to {pinned.closing:.3g}mm (pinned)"
    closes += f" under {T:.3g}N a span, slackening the belt {slack['rigid']:.3g}mm"
    if "pinned" in slack:
        closes += f" to {slack['pinned']:.3g}mm"
    inputs = (Input("T", Quantity(T, "force"), "datasheet",
                    "Gates Table 8 (general)" if getattr(belt, "tension", None) is None else "declared"),
              Input("slack (rigid)", slack["rigid"] * mm, "derived", "Σ F·δ / T over the frame's give"),
              Input("take-up", given * mm, "measured", "the tensioner's range"))
    folds = rigid.rotation > 0.1
    if belt.tensioner is None:
        return PASS, f"{closes}; no tensioner takes it up (the clamps move whole teeth, 2mm)", "fixity-decides" \
            if slack["rigid"] > 2.0 else None, slack["rigid"] * mm, inputs
    reach_rigid = T * given / slack["rigid"] if slack["rigid"] > 1e-9 else math.inf
    reach_pinned = T * given / slack["pinned"] if slack.get("pinned", 0) > 1e-9 else (0.0 if "pinned" not in slack
                                                                                       else math.inf)
    if slack["rigid"] > given:
        more = f" ({reach_pinned:.3g}N with its joints pinned)" if "pinned" in slack else ""
        why_fold = " (outside small-deflection theory at that tension: it folds)" if folds else ""
        return FAIL, (f"{closes}{why_fold}: the tensioner's range takes up only {given:.3g}mm, so it reaches only "
                      f"{reach_rigid:.3g}N a span{more}, not {T:.3g}N: stiffen the frame between the wraps (a path at "
                      f"the belt's height: the rods bearing on both towers, ribs), or holds(...) to see where it "
                      f"gives"), None, slack["rigid"] * mm, inputs
    if "pinned" not in slack or slack["pinned"] > given:
        return PASS, (f"{closes}: the tensioner's {given:.3g}mm takes it up with its joints rigid, not pinned "
                      f"({reach_pinned:.3g}N): their fixity decides it"), "fixity-decides", slack["rigid"] * mm, inputs
    return PASS, f"{closes}, within the tensioner's {given:.3g}mm take-up", None, slack["rigid"] * mm, inputs
```

`measure_belt_rule` becomes `def measure_belt_rule(node: Built, decl, profile=None, declared=(), reader=None):`, and after `inputs, code = (), None`:

```python
    if rule == "frame":
        status, message, warns, measured, inputs = _frame(solved, belt, node, profile, declared, reader)
        return _result(node, decl, status, message, measured, None, warns=warns, inputs=inputs)
```

In `src/aicad/kernel/measure.py`'s `_run_one`, the `BeltRule` branch becomes:

```python
        if isinstance(decl, BeltRule):  # G2b
            from aicad.checks import _MASS
            from aicad.kernel.belt_checks import measure_belt_rule
            from aicad.kernel.mass import MassReader

            _child(node, decl.belt, decl)
            return measure_belt_rule(node, decl, profile, declared or [], _MASS.get() or MassReader(node, profile))
```

- [ ] **Step 5: The help.** In `src/aicad/kits/mech/help.py`'s `belts_text`, after the `tension` rule's two lines:

```python
    "  frame      the belt's tension alone on the parts that close its loop (a holds(...) of it, else the parts",
    "             between its wraps; E1): an error when the slack its frame's give takes up (sum F·delta / T) passes",
    "             the tensioner's take-up, naming the tension it can reach; fixity-decides when only pinned joints do;",
    "             a frame it cannot model passes, saying why (aicad help structure)",
```

and `src/aicad/kits/mech/__init__.py`'s docstring lists "tensioner, tension, frame".

- [ ] **Step 6: The pin.** `tests/test_g2b_discovery.py` line 70: `== 10` becomes `== 11`.

- [ ] **Step 7: Run them to see them pass.**

Run: `uv run pytest tests/structure/test_belt_frame.py tests/test_g2b_discovery.py tests/mech/test_belt_ok.py tests/mech/test_discovery.py tests/test_plotter_axis.py tests/structure/test_holds.py -q`
Expected: all pass (the example's frame rule passes "not checked: ... joins none of the rest" until Task 11 closes its loop).

- [ ] **Step 8: Commit.**

```bash
git add src/aicad/kernel/structure.py src/aicad/kits/mech/belt_checks.py src/aicad/kernel/belt_checks.py \
  src/aicad/kernel/measure.py src/aicad/kits/mech/help.py src/aicad/kits/mech/__init__.py \
  tests/structure/test_belt_frame.py tests/test_g2b_discovery.py
git commit -m "E1 Task 8: belt_ok's frame rule: the belt's tension alone on the frame that closes its loop, both bounds; the slack its give takes up against the tensioner's take-up, and the tension it can reach

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

---
### Task 9: `fdm.split` and `aicad help fdm` (model: opus)

**Files:**
- Create: `src/aicad/kits/fdm.py` (pure), `tests/structure/test_split.py`.
- Modify: `src/aicad/core/part.py` (`_check_all_assigned` skips a part a kit consumed), `src/aicad/tree.py` (`_node_code` takes a kit's unplaced part), `src/aicad/kernel/measure.py` (`_run_part` appends `seam_checks`), `src/aicad/cli.py` and `src/aicad/mcp_server.py` (`help fdm`, `aicad://reference/fdm`), `src/aicad/help_pages.py` (`_SUBPACKAGES` + `"aicad.kits.fdm"`).

**Interfaces:**
- *Consumes:* `aicad.kits.KitJoint` (a kit call's nodes registered as `self.<name>_<role>`), `aicad.core.part.Part`, `_recording`; `aicad.core.features.Box`, `Cylinder`, `Extrude`, `Holes`; `aicad.core.sketch.Sketch` (`rect`, `polygon(points=)`); `aicad.core.datums.Datum.frame`; `aicad.hole` (`clearance(seat=)`, `nut_trap`, `insert`, `bore(fit="press")`); `aicad.hole.checks.STOCK_MM`; `aicad.checks.ScrewFits`; Task 7's `holds` (the test's seam).
- *Produces:* the Task 9 row. A piece is `self.<name>_<i>`, a subclass of the template's class named `<Class>Piece<i>`, carrying `_split = (i, its seams)`; a lap's holes are `seam_screws_<k>` (upper ply) and `seam_nuts_<k>` (lower ply), pins `seam_pins_<k>`, keys `seam_key_<k>_<j>`. `seam_checks(assembly)` yields a `ScrewFits` per seam named `"<name> seam <k>: screw_fits"`.

Decisions 26 and 27 hold the why; Measured 7 what it gives.

- [ ] **Step 1: Write the failing test.** `tests/structure/test_split.py`:

```python
"""fdm.split (E1 Task 9, spec §5, §9.2): a plate larger than the bed cut into pieces that each fit it, joined by a
half-lap (pins, dovetail keys) whose screws the kit sizes and checks; holds() takes the seam as a joint and names its
couple; refusals name the fix; aicad help fdm."""
import pytest

from aicad import M3, M3_FLAT, Assembly, Box, Datum, Extrude, N, Part, Sketch, build, mm, xyz
from aicad.kits import fdm
from aicad.profile import Profile
from aicad.structure import Load, Support, holds

PETG = Profile(process="fdm", material="petg")


class BasePlate(Part):
    """A 400 x 200 x 10mm PETG plate: too long for a 220mm bed."""

    process = "fdm"
    material = "petg"

    def build(self):
        self.plate = Box(400 * mm, 200 * mm, 10 * mm)
        self.left_frame = Datum.frame(at=(-200 * mm, 0 * mm, 5 * mm), normal="-x")
        self.right_frame = Datum.frame(at=(200 * mm, 0 * mm, 5 * mm), normal="+x")
        self.port("left_end", self.left_frame)
        self.port("right_end", self.right_frame)


def _machine(seam="lap", screws=M3_FLAT, push=0.0):
    class Machine(Assembly):
        def build(self):
            self.base = fdm.split(BasePlate(), at=[xyz(x=0 * mm)], seam=seam, screws=screws, pitch=30 * mm)

        def checks(self):
            if push:
                yield holds(self.base, loads=Load(self.base[1].right_end, (0 * N, 0 * N, -push * N), kind="short"),
                            supports=Support(self.base[0].left_end, "fixed"))

    return Machine()


@pytest.fixture(scope="module")
def lap():
    return build(_machine(), PETG)


def test_the_pieces_fit_the_bed_and_the_seam_screws_fit(lap):
    from aicad.kernel.faces import bounds

    assert lap.ok and not [d for d in lap.diagnostics if d.code == "exceeds-build-volume"]
    spans = {name: bounds(b.shape)[3] - bounds(b.shape)[0] for name, b in lap.built.children.items()}
    assert spans == {"base_0": pytest.approx(215.0), "base_1": pytest.approx(215.0)}  # 400/2 + 15 (3 x 10 / 2)
    [seam] = [c for c in lap.checks if c.name == "base seam 0: screw_fits"]
    assert seam.passed and "past the nut" in seam.message
    piece = lap.built.children["base_1"].part
    assert piece.print_direction == (0, 0, -1) and lap.built.children["base_0"].part.print_direction is None


class Strip(BasePlate):
    """A 400 x 40 x 10mm strip, a port on its top at its middle: two seam screws."""

    def build(self):
        self.plate = Box(400 * mm, 40 * mm, 10 * mm)
        self.left_frame = Datum.frame(at=(-200 * mm, 0 * mm, 5 * mm), normal="-x")
        self.right_frame = Datum.frame(at=(200 * mm, 0 * mm, 5 * mm), normal="+x")
        self.middle_frame = Datum.frame(at=(0 * mm, 0 * mm, 10 * mm), normal="+z")
        self.port("left_end", self.left_frame)
        self.port("right_end", self.right_frame)
        self.port("middle", self.middle_frame)


def _bridged(push):
    """The strip split at its middle, held fixed at both ends, pushed down on the seam: the seam's moment (about
    FL/8) is the couple across its plies."""

    class Bridge(Assembly):
        def build(self):
            self.strip = fdm.split(Strip(), at=[xyz(x=0 * mm)])

        def checks(self):
            yield holds(self.strip, loads=Load(self.strip[1].middle, (0 * N, 0 * N, -push * N), kind="short"),
                        supports=[Support(self.strip[0].left_end, "fixed"), Support(self.strip[1].right_end, "fixed")])

    [c] = [c for c in build(Bridge(), PETG).checks if c.name.startswith("holds")]
    return c


def test_holds_takes_the_seam_as_a_joint_and_names_its_couple():
    light = _bridged(20.0)
    assert light.passed, light.message
    heavy = _bridged(120.0)
    # the heads' piece first: the upper ply's screws (strip_1) into the lower ply's nuts (strip_0)
    assert not heavy.passed and "the joint strip_1–strip_0 (2 M3), a lap: the couple across this seam" in heavy.message
    assert any("no seam test data" in i.source for i in heavy.inputs if i.name.startswith("strip_1–strip_0"))


def _names(result, piece):
    return {f.name for f in result.built.children[piece].part.features}


def test_pins_and_dovetail_keys():
    from aicad.kernel.faces import bounds

    pins = build(_machine("pins"), PETG)
    assert pins.ok and "seam_pins_0" in _names(pins, "base_0") and "seam_pins_0" in _names(pins, "base_1")
    keyed = build(_machine("dovetail"), PETG)
    assert keyed.ok, [d.message for d in keyed.diagnostics if d.level == "error"]
    assert any(name.startswith("seam_key_0_") for name in _names(keyed, "base_1"))
    # the keys stand 6mm (2 x d) past the upper ply's end at x -15, into base_0's sockets
    assert bounds(keyed.built.children["base_1"].shape)[0] == pytest.approx(-21.0)


def test_socket_heads_get_counterbores():
    built = build(_machine(screws=M3), PETG)
    assert built.built.children["base_1"].part.seam_screws_0.spec.seat == "counterbore"


class Curved(Part):
    process = "fdm"

    def build(self):
        self.body = Extrude(Sketch.circle(150 * mm), 8 * mm)


@pytest.mark.parametrize("kw, words", [
    ({"seam": "glue"}, "seam is 'lap', 'dovetail' or 'pins'"),
    ({"at": [xyz(z=5 * mm)]}, "planes as xyz(x=...) or xyz(y=...)"),
    ({"at": [xyz(x=0 * mm), xyz(y=0 * mm)]}, "one axis per call"),
    ({"at": [xyz(x=300 * mm)]}, "each plane must cut the part"),
    ({"extent": ((0, 0), (1, 1))}, "extent is ((x0, y0, z0), (x1, y1, z1))"),
])
def test_refusals_name_the_fix(kw, words):
    args = {"at": [xyz(x=0 * mm)], **kw}

    class Bad(Assembly):
        def build(self):
            self.base = fdm.split(BasePlate(), **args)

    result = build(Bad(), PETG)
    assert not result.ok and any(words in d.message and d.code == "bad-feature-args" for d in result.diagnostics)


def test_a_part_without_boxes_takes_extent():
    class NoBoxes(Assembly):
        def build(self):
            self.disc = fdm.split(Curved(), at=[xyz(x=0 * mm)])

    refused = build(NoBoxes(), PETG)
    assert any("give extent=" in d.message for d in refused.diagnostics)

    class Given(Assembly):
        def build(self):
            self.disc = fdm.split(Curved(), at=[xyz(x=0 * mm)], extent=((-150, -150, 0), (150, 150, 8)))

    assert build(Given(), PETG).ok


def test_help_fdm():
    from aicad.cli import main

    text = fdm.fdm_text()
    assert "fdm.split" in text and "across its layers" in text and "the couple across" in text
    assert main(["help", "fdm"]) == 0

    import anyio

    from aicad.mcp_server import FDM_URI, INSTRUCTIONS, create_server

    [served] = list(anyio.run(create_server().read_resource, FDM_URI))
    assert served.content == text and FDM_URI in INSTRUCTIONS
```

- [ ] **Step 2: Run it to see it fail.**

Run: `uv run pytest tests/structure/test_split.py -q`
Expected: FAIL, `ImportError: cannot import name 'fdm' from 'aicad.kits'`.

- [ ] **Step 3: The kit.** `src/aicad/kits/fdm.py`:

```python
"""The FDM kit (E1 spec §5): `fdm.split`, a printed part too large for the bed cut into pieces, each its own printed
part, joined by seams the frame model checks (`holds`). Assign it in an Assembly's `build()`:

    self.base = fdm.split(BasePlate(), at=[xyz(x=0 * mm)], seam="lap", screws=M3_FLAT, pitch=30 * mm)

registers `self.base_0`, `self.base_1`, ... (`self.base[i]`, `self.base.pieces`); a lap's screws and their nuts (or
inserts) are in each piece (`seam_screws_<k>`, `seam_nuts_<k>`), checked by `screw_fits` automatically
(`seam_checks`). `aicad help fdm` (`fdm_text`) explains print direction, splitting and the across-layer rule.

Pure Python: never imports OCP or `aicad.kernel`."""
import math
from dataclasses import dataclass

from aicad.core.graph import ModelError
from aicad.core.part import Assembly, Part
from aicad.core.units import mm, require, value_text
from aicad.errors import caller_source
from aicad.kits import KitJoint

__all__ = ["Seam", "Split", "fdm_text", "plate_extent", "seam_checks", "split"]

SEAMS = ("lap", "dovetail", "pins")
FASTENERS = ("nut_trap", "insert")
PIN = 3 * mm  # a steel dowel pin's diameter (typical: 3mm dowels are stock)
# a dovetail key (assumed: a 1:4 flank, the woodworker's softwood slope): its neck and tail widths and its length, in
# screw diameters (an M3's key 6mm at the neck, 9mm at the tail, 6mm long)
KEY_NECK, KEY_TAIL, KEY_LENGTH = 2.0, 3.0, 2.0


def _bad(message: str, source) -> ModelError:
    return ModelError(message, code="bad-feature-args", source=source)


def plate_extent(part: Part, source=None) -> tuple:
    """`(lo, hi)` (x, y, z mm in its own axes) of a part made of `Box`es and `Cylinder`s placed on its origin
    (`.at()`, `.at_each()`), read from its recorded features: the size `fdm.split` cuts. Anything else is
    `bad-feature-args`, asking for `extent=`."""
    from aicad.core.features import Box, Cylinder

    part.record()
    lo, hi = [math.inf] * 3, [-math.inf] * 3
    found = False
    for f in part._features:
        if not isinstance(f, (Box, Cylinder)) or getattr(f, "cut", False):
            continue
        p = f.placement
        if p is not None and p.ref is not None:
            raise _bad(f"fdm.split reads {type(part).__name__}'s size from its Boxes and Cylinders placed with .at(); "
                       f"{f.path} is placed on {p.ref}: give extent=((x0, y0, z0), (x1, y1, z1)) in its own axes",
                       source)
        if isinstance(f, Box):
            hx, hy, h = f.size[0] / 2, f.size[1] / 2, f.size[2]
        else:
            r = f.sketch.dims["r"] if hasattr(f.sketch, "dims") else f.size[0] / 2
            hx, hy, h = r, r, f.depth
        poses = [(0.0, 0.0, 0.0, 0.0)] if p is None else [(pl.offset[0], pl.offset[1], pl.lift, pl.turn)
                                                          for _, pl in p.instances()]
        for x, y, z, turn in poses:
            c, s = math.cos(math.radians(turn)), math.sin(math.radians(turn))
            for dx in (-hx, hx):
                for dy in (-hy, hy):
                    px, py = x + c * dx - s * dy, y + s * dx + c * dy
                    for i, v in enumerate((px, py)):
                        lo[i], hi[i] = min(lo[i], v), max(hi[i], v)
            lo[2], hi[2] = min(lo[2], z), max(hi[2], z + h)
            found = True
    if not found:
        raise _bad(f"fdm.split found no Box or Cylinder in {type(part).__name__} to read its size from: give "
                   f"extent=((x0, y0, z0), (x1, y1, z1)) in its own axes", source)
    return tuple(lo), tuple(hi)


@dataclass(frozen=True)
class Seam:
    """One seam: `index`, its cut `axis` (0 x, 1 y) at `at` (mm), the plate's stacking axis z from `z0` to `z1`, its
    `overlap`, its `kind`, the screws' `positions` along the seam (mm) and `screw`, the `fastener` under the lower
    ply, the `length` of screw that fits."""

    index: int
    axis: int
    at: float
    z0: float
    z1: float
    overlap: float
    kind: str
    positions: tuple
    screw: object
    fastener: str
    length: float

    @property
    def mid(self) -> float:
        return (self.z0 + self.z1) / 2


@dataclass(eq=False)
class Split(KitJoint):
    """`fdm.split`'s result (a kit call): its pieces (`self.base[i]`, `.pieces`) and `seams`."""

    seams: tuple = ()

    @property
    def pieces(self) -> tuple:
        return tuple(self.nodes[str(i)] for i in range(len(self.nodes)))

    def __getitem__(self, i: int):
        return self.pieces[i]

    def __len__(self) -> int:
        return len(self.nodes)


def _screw_length(screw, ply: float, fastener: str) -> float:
    """The shortest stock length through the upper ply into the lower: a nut trap's nut one pitch past, its tip short
    of the lower ply's face; an insert's engagement (its length less 1mm) within it."""
    from aicad.hole.checks import STOCK_MM

    grip = 2 * ply
    for length in STOCK_MM:
        if fastener == "nut_trap" and grip - 0.5 + 0.5 <= length <= grip + 0.5 - 1e-9 + 0.5:
            return float(length)
    best = [L for L in STOCK_MM if L <= grip + 1e-9]
    return float(best[-1]) if best else float(STOCK_MM[0])


def split(part, at, *, seam: str = "lap", screws=None, pitch=30 * mm, overlap=None, fastener: str = "nut_trap",
          extent=None, reason: str | None = None) -> Split:
    """Cut `part` (a printed part too large for the bed) along the planes `at` (`xyz(x=...)`, all on one axis, x or
    y, square to the part's print direction) into pieces, each its own printed part, joined by a `seam`: "lap" a
    half-lap `overlap` long (default 3 x the plate's thickness) with a row of `screws` every `pitch` (at least two,
    2·d from the ends) through the upper ply into nut traps (or `fastener="insert"`) in the lower; "pins" the same
    with a 3mm steel dowel pin's press bore between each pair of screws (they locate the pieces; the frame model does
    not count them); "dovetail" the lap with a dovetail key between each pair of screws, from the upper ply's end
    into the next piece's (the keys hold the pieces together across the seam). Even pieces keep their seams' lower
    plies, odd ones the upper and print upside down, so every tongue lies on the bed. Its size comes from the part's
    Boxes and Cylinders (`plate_extent`), else `extent=((x0, y0, z0), (x1, y1, z1))` in its own axes, mm."""
    from aicad.catalog import M3_FLAT, Bolt
    from aicad.core.xyz import PartPoint

    source = caller_source()
    if not isinstance(part, Part) or isinstance(part, Assembly):
        raise _bad(f"fdm.split cuts a printed part (BasePlate()), got {value_text(part)}", source)
    if seam not in SEAMS:
        raise _bad(f"fdm.split seam is 'lap', 'dovetail' or 'pins', got {value_text(seam)}", source)
    if fastener not in FASTENERS:
        raise _bad(f"fdm.split fastener is 'nut_trap' or 'insert', got {value_text(fastener)}", source)
    screw = M3_FLAT if screws is None else screws
    if not isinstance(screw, Bolt):
        raise _bad(f"fdm.split screws is a screw like M3_FLAT (a flat head lies flush), got {value_text(screws)}",
                   source)
    pitch = require(pitch, "length", "fdm.split pitch", source).value
    cuts = [at] if isinstance(at, PartPoint) else list(at)
    axes, values = set(), []
    for c in cuts:
        given = {k: v for k, v in (("x", c.x), ("y", c.y), ("z", c.z)) if v is not None} if isinstance(c, PartPoint) \
            else {}
        if len(given) != 1 or "z" in given:
            raise _bad(f"fdm.split at takes planes as xyz(x=...) or xyz(y=...) (one coordinate, square to the plate), "
                       f"got {value_text(c)}", source)
        (axis, value), = given.items()
        axes.add(axis)
        values.append(float(value))  # an xyz holds mm
    if len(axes) != 1:
        raise _bad("fdm.split cuts along one axis per call (xyz(x=...)s or xyz(y=...)s): split a piece again for the "
                   "other", source)
    axis = 0 if axes == {"x"} else 1
    if extent is None:
        lo, hi = plate_extent(part, source)
    else:
        try:
            lo, hi = (tuple(float(v) for v in extent[0]), tuple(float(v) for v in extent[1]))
        except (TypeError, ValueError, IndexError):
            raise _bad(f"fdm.split extent is ((x0, y0, z0), (x1, y1, z1)) in the part's own axes, mm, got "
                       f"{value_text(extent)}", source) from None
        if len(lo) != 3 or len(hi) != 3 or not all(a < b for a, b in zip(lo, hi)):
            raise _bad(f"fdm.split extent is ((x0, y0, z0), (x1, y1, z1)), each low below its high, got "
                       f"{value_text(extent)}", source)
    values.sort()
    if not all(lo[axis] < v < hi[axis] for v in values):
        raise _bad(f"fdm.split at {'xy'[axis]}={', '.join(f'{v:g}' for v in values)}mm: each plane must cut the part, "
                   f"which runs {lo[axis]:g} to {hi[axis]:g}mm along {'xy'[axis]}", source)
    thick = hi[2] - lo[2]
    o = 3 * thick if overlap is None else require(overlap, "length", "fdm.split overlap", source).value
    d = screw.d.value
    a0, a1 = lo[1 - axis], hi[1 - axis]
    room = (a1 - a0) - 4 * d
    count = max(2, int(room // pitch) + 1)
    step = room / (count - 1)
    positions = tuple(a0 + 2 * d + step * i for i in range(count))
    seams = tuple(Seam(k, axis, v, lo[2], hi[2], o, seam, positions, screw, fastener,
                       _screw_length(screw, thick / 2, fastener)) for k, v in enumerate(values))
    big = 2 * max(h - l for l, h in zip(lo, hi)) + 100
    object.__setattr__(part, "_consumed_by", "fdm.split")  # its pieces are assigned; it is not
    pieces = {}
    for i in range(len(values) + 1):
        pieces[str(i)] = _piece(part, i, seams, big, source)
    return Split("fdm.split", reason, pieces, source, {"at": values, "seam": seam, "pitch": pitch}, seams=seams)


def _key(s: Seam, centres: list, toward: int) -> list:
    """Each dovetail key's outline (x, y) at the seam `s`, one at each of `centres` along it: its neck on the upper
    ply's end (the overlap's edge toward the lower ply's piece, `toward` -1 or +1 along the cut axis), its tail
    `KEY_LENGTH` x d beyond, counterclockwise."""
    d = s.screw.d.value
    neck, tail, length = KEY_NECK * d / 2, KEY_TAIL * d / 2, KEY_LENGTH * d
    start = s.at + toward * s.overlap / 2
    end = start + toward * length
    out = []
    for c in centres:
        pts = [(start, c - neck), (end, c - tail), (end, c + tail), (start, c + neck)]
        if s.axis == 1:
            pts = [(v, u) for u, v in pts]
        area = sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(pts, pts[1:] + pts[:1]))
        out.append(pts if area > 0 else pts[::-1])
    return out


def _piece(part: Part, i: int, seams: tuple, big: float, source) -> Part:
    """Piece `i`: `part`'s class made again, cut to its slab between seams i-1 and i, its laps and seam holes."""
    from aicad import hole
    from aicad.catalog import M3_HEATSET
    from aicad.core.datums import Datum
    from aicad.core.features import Extrude, Holes
    from aicad.core.sketch import Sketch
    from aicad.core.xyz import xyz

    base = type(part)
    lower = i % 2 == 0  # even pieces keep the lower plies, odd the upper (and print upside down)
    mine = [(s, -1) for s in seams if s.index == i - 1] + [(s, +1) for s in seams if s.index == i]

    def build(self):
        base.build(self)
        for s, side in mine:
            k, o = s.index, s.overlap
            n = ("+x", "-x") if s.axis == 0 else ("+y", "-y")
            def at(along, z):
                return (along * mm, 0 * mm, z * mm) if s.axis == 0 else (0 * mm, along * mm, z * mm)
            # beyond the overlap's far edge: gone
            edge = s.at + side * o / 2
            frame = Datum.frame(at=at(edge, s.mid), normal=n[1] if side > 0 else n[0])
            setattr(self, f"seam_edge_{k}", frame)
            setattr(self, f"seam_cut_{k}", Extrude(Sketch.rect(big * mm, big * mm).on(frame), big * mm, cut=True))
            # the other ply over the overlap: gone
            top = s.z1 + 1 if lower else s.mid
            bottom = s.mid if lower else s.z0 - 1
            start = Datum.frame(at=at(s.at - o / 2, (top + bottom) / 2), normal=n[1])
            setattr(self, f"seam_lap_frame_{k}", start)
            setattr(self, f"seam_lap_{k}", Extrude(Sketch.rect(big * mm, (top - bottom) * mm).on(start), o * mm,
                                                   cut=True))
            points = [xyz(x=s.at * mm, y=p * mm) if s.axis == 0 else xyz(x=p * mm, y=s.at * mm) for p in s.positions]
            between = [(a + b) / 2 for a, b in zip(s.positions, s.positions[1:])]
            if s.kind == "pins":  # a dowel's press bore between each pair of screws, through this piece's ply
                pins = [xyz(x=s.at * mm, y=p * mm) if s.axis == 0 else xyz(x=p * mm, y=s.at * mm) for p in between]
                face = Datum.frame(at=(0 * mm, 0 * mm, (s.z0 if lower else s.z1) * mm), normal="-z" if lower else "+z")
                setattr(self, f"seam_pin_face_{k}", face)
                setattr(self, f"seam_pins_{k}", Holes(hole.bore(PIN, fit="press"), at=pins).through(face))
            if s.kind == "dovetail":  # a key from the upper ply's end into the next piece's upper ply
                toward = side if not lower else -side  # from the upper ply's piece toward the lower ply's
                key = _key(s, between, toward)
                mid = Datum.frame(at=(0 * mm, 0 * mm, s.mid * mm), normal="+z")
                setattr(self, f"seam_key_face_{k}", mid)
                for j, outline in enumerate(key):
                    sketch = Sketch.polygon(points=[(u * mm, v * mm) for u, v in outline]).on(mid)
                    setattr(self, f"seam_key_{k}_{j}", Extrude(sketch, (s.z1 - s.mid + (1 if lower else 0)) * mm,
                                                                cut=lower))
            if lower:
                face = Datum.frame(at=(0 * mm, 0 * mm, s.z0 * mm), normal="-z")
                setattr(self, f"seam_under_{k}", face)
                spec = hole.nut_trap(s.screw) if s.fastener == "nut_trap" else hole.insert(M3_HEATSET)
                setattr(self, f"seam_nuts_{k}", Holes(spec, at=points).through(face))
            else:
                face = Datum.frame(at=(0 * mm, 0 * mm, s.z1 * mm), normal="+z")
                setattr(self, f"seam_over_{k}", face)
                seat = "countersink" if s.screw.head == "flat" else "counterbore"
                setattr(self, f"seam_screws_{k}", Holes(hole.clearance(s.screw, seat=seat), at=points).through(face))

    attrs = {"build": build, "__doc__": f"{base.__name__}, piece {i} of an fdm.split", "__module__": base.__module__,
             "_split": (i, tuple(s for s, _ in mine))}
    if not lower:
        attrs["print_direction"] = (0, 0, -1)
    cls = type(f"{base.__name__}Piece{i}", (base,), attrs)
    piece = cls(**part.params())
    if part.__dict__.get("_placement") is not None:  # where the template was placed, the piece is
        object.__setattr__(piece, "_placement", part.__dict__["_placement"])
    return piece


def seam_checks(part) -> list:
    """The `screw_fits` of each seam of each `fdm.split` an Assembly's build() assigned (`kernel.measure` appends them
    to its own checks(), as a Holes' spec checks are): the upper ply's screws into the lower ply's nuts or inserts,
    sourced at the split's line."""
    from aicad.checks import ScrewFits
    from aicad.core.units import mm as _mm

    out = []
    for name, value in list(vars(part).items()):
        if not isinstance(value, Split):
            continue
        pieces = value.pieces
        for s in value.seams:
            lower, upper = (pieces[s.index], pieces[s.index + 1]) if s.index % 2 == 0 else \
                (pieces[s.index + 1], pieces[s.index])
            through = getattr(upper, f"seam_screws_{s.index}")
            into = getattr(lower, f"seam_nuts_{s.index}")
            out.append(ScrewFits(s.screw, s.length * _mm, through, into, name=f"{name} seam {s.index}: screw_fits",
                                 source=value.source))
    return out


def fdm_text() -> str:
    """`aicad help fdm` (MCP aicad://reference/fdm): print direction, splitting a part larger than the bed and its
    seams, and the across-layer rule."""
    return "\n".join([
        "FDM printing in aicad: the print direction, splitting a part larger than the bed, and the across-layer rule.",
        "",
        "Print direction",
        "  [fdm] print_direction (the profile) or a part's own print_direction = (0, 0, 1) says which way its layers",
        "  stack; max_overhang, the bed-face lints and holds() read it. A part printed upside down: (0, 0, -1).",
        "",
        "The across-layer rule",
        "  A printed part is weak across its layers: 0.3 to 0.55 of its in-plane strength in bond tests; aicad takes",
        "  0.5, or the datasheet's Z share when lower (0.3 for ABS/ASA printed without an enclosure). A tab or lug that",
        "  bends across its layers is the classic printed failure: orient the print so loads run in the layers.",
        "  holds() checks each member and tab along or across its part's print direction (aicad help structure).",
        "",
        "Splitting a part larger than the bed: fdm.split",
        "  self.base = fdm.split(BasePlate(), at=[xyz(x=0*mm)], seam=\"lap\", screws=M3_FLAT, pitch=30*mm)",
        "  cuts a flat printed part (exceeds-build-volume names it) along planes square to x or y (one axis per call:",
        "  split a piece again for the other) into pieces self.base_0, self.base_1, ... (self.base[i], .pieces,",
        "  .seams), each its own printed part, placed where the part was. Its size comes from its Boxes and Cylinders",
        "  placed with .at(); else give extent=((x0, y0, z0), (x1, y1, z1)) in its own axes, mm.",
        "  seam=\"lap\": a half-lap overlap= long (default 3 x the thickness) with one row of screws along its middle",
        "    (at least two, 2·d in from the ends, about pitch apart) through a countersink (a flat head) or a",
        "    counterbore (a socket head) in the upper ply into nut traps from below (fastener=\"insert\": M3 inserts).",
        "  seam=\"pins\": the lap and a 3mm steel dowel pin's press bore between each pair of screws (they locate; the",
        "    frame model does not count them).",
        "  seam=\"dovetail\": the lap and a dovetail key between each pair of screws, from the upper ply's end into the",
        "    next piece's upper ply (1:4 flanks, assumed), printed, glued and screwed.",
        "  Even pieces keep their seams' lower plies; odd pieces keep the upper plies and print upside down",
        "  (print_direction (0, 0, -1)), so every tongue lies on the bed. The kit chooses the screws' stock length;",
        "  each seam's screw_fits is checked automatically ('<name> seam <k>: screw_fits').",
        "",
        "Seams carry load",
        "  holds() takes each seam as a joint: its screws' pull-out, head bearing and slip or shank bearing (aicad help",
        "  structure), the shoulders' bearing, and its lap's moment as the couple across its plies (the lever is the",
        "  plies' spacing, about half the thickness: a 10mm plate's lap turns 12N·m into about 2.4kN across three M3).",
        "  No seam test data exists: its capacity is the screws' and the bearing's only (labelled so). A seam is where",
        "  a split base's load path breaks: split it away from the belt loop's highest moment, or bridge it with ribs.",
    ])
```

- [ ] **Step 4: The template is consumed; a piece has no placement of its own.** `src/aicad/core/part.py`'s `_check_all_assigned`:

```python
        prototypes = {id(n.prototype) for n in made if isinstance(n, PartPattern)}
        # E1: a part a kit consumed (fdm.split's template: its pieces are assigned instead)
        lost = [n for n in made if n._owner is None and id(n) not in prototypes
                and n.__dict__.get("_consumed_by") is None]
```

`src/aicad/tree.py`'s `_node_code`, for a `Part`:

```python
        placement = node.__dict__["_placement"]
        if placement is None:  # E1: an fdm.split piece, where its template was built
            return f"self.{node.name} = {type(node).__name__}({params})"
        ref = placement.ref
```

(replacing `ref = node.__dict__["_placement"].ref`).

- [ ] **Step 5: Its seams' checks.** `src/aicad/kernel/measure.py`'s `_run_part`, after `declared += auto_checks(part)`:

```python
    from aicad.kits.fdm import seam_checks  # E1: an fdm.split's seams bring their screw_fits

    declared += seam_checks(part)
```

- [ ] **Step 6: `aicad help fdm`.** `src/aicad/cli.py`'s `cmd_help` imports `from aicad.kits.fdm import fdm_text` and its `texts` gains `"fdm": fdm_text`; the help topic's description ends "...; 'materials' the materials, their densities and printed strengths; 'fdm' print direction, splitting a part larger than the bed (fdm.split) and its seams, the across-layer rule"; its `choices` gain `"fdm"`. `src/aicad/mcp_server.py`: `from aicad.kits.fdm import fdm_text` beside the other help imports; `FDM_URI = "aicad://reference/fdm"  # aicad help fdm (E1)` after `BELTS_URI`; before the `SKILLS_URI` resource:

```python
    server.resource(FDM_URI, name="fdm", mime_type="text/plain",
                    description="FDM printing: print direction, fdm.split and its seams, the across-layer rule (the "
                                "text of aicad help fdm)")(fdm_text)
```

and `INSTRUCTIONS` gains, after the threads line: "For a printed part larger than the bed, or one that bends across its layers, aicad://reference/fdm: fdm.split, its seams, the across-layer rule." `src/aicad/help_pages.py`: `_SUBPACKAGES = ("aicad.parts", "aicad.hole", "aicad.thread", "aicad.kits.mech", "aicad.kits.fdm", "aicad.cards")`.

- [ ] **Step 7: Run them to see them pass.**

Run: `uv run pytest tests/structure/test_split.py tests/test_tree.py tests/core/test_assembly.py tests/test_d1_discovery.py tests/test_reference.py tests/test_cli.py tests/test_mcp.py tests/test_meta.py -q`
Expected: all pass.

- [ ] **Step 8: Commit.**

```bash
git add src/aicad/kits/fdm.py src/aicad/core/part.py src/aicad/tree.py src/aicad/kernel/measure.py src/aicad/cli.py \
  src/aicad/mcp_server.py src/aicad/help_pages.py tests/structure/test_split.py
git commit -m "E1 Task 9: fdm.split: a part larger than the bed cut into half-lapped pieces (pins, dovetail keys), its seams' screws sized and checked, odd pieces upside down; aicad help fdm

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

---
### Task 10: `reach(without=)`, `at=any_of(...)`, and a cold `turns` without splitting bands (model: sonnet)

**Files:**
- Modify: `src/aicad/access.py` (`AnyOf`, `any_of`, `reach(..., without=None)`, `_without`, the module docstring's examples), `src/aicad/checks.py` (`Reach.without`, its default name), `src/aicad/kernel/access.py` (`_bodies(..., without=)`; `measure_reach` dispatching to `_any_of` and `_reach`), `src/aicad/__init__.py` (exports `any_of`), `src/aicad/kernel/measure.py` (`_Unit(built, divide=True)`; `_Bands.placed` makes its bands with `divide=False`).
- Create: `tests/reach/test_e1_reach.py`, `tests/mech/test_band_faces.py`.

**Interfaces:**
- *Consumes:* `aicad.checks.Moved`, `combine`, `Reach`; `kernel.measure._child`, `_result`, `_Bands`; `tests/reach/test_g2b_reach.py`'s `Block` and `Roof`; `tests/mech/test_belt_motion.py`'s `Axis` and `LowPost`.
- *Produces:* the Task 10 row. `reach(...)`'s check is named `reach(<targets>)[ at <label>][ without <parts>]`; `AnyOf.label` is "any of <labels>".

Decisions 28 to 30 and Measured 8 hold the why.

- [ ] **Step 1: Write the failing tests.** `tests/reach/test_e1_reach.py`:

```python
"""reach in E1 (spec §6, §9.2): without= leaves a part out of the tool's way (the cover off); at=any_of([...]) passes
a screw reachable in one position at least, and fails one blocked in every position."""
import pytest

from aicad import Assembly, any_of, build, mm, reach
from aicad.core.graph import ModelError
from aicad.kits import mech
from tests.reach.test_g2b_reach import Block, Roof


class Covered(Assembly):
    """The block's M3 pilot under a roof 10mm over it, the roof on a slide along x."""

    def build(self):
        self.block = Block()
        self.cover = Roof()

    def slide(self):
        return mech.Slide(self.cover, along="+x", range=(0 * mm, 60 * mm), at=0 * mm)


def _check(declare):
    class A(Covered):
        def checks(self):
            yield declare(self)

    [c] = [c for c in build(A()).checks if c.name.startswith("reach")]
    return c


def test_the_cover_blocks_and_without_it_passes():
    blocked = _check(lambda a: reach(a.block.holes))
    assert not blocked.passed and "cover" in blocked.message
    off = _check(lambda a: reach(a.block.holes, without=[a.cover]))
    assert off.passed and off.name == "reach(block.holes) without cover" and "without cover" in off.message


def test_any_of_passes_when_one_position_clears_each_screw():
    c = _check(lambda a: reach(a.block.holes, at=any_of([a.slide().to(0 * mm), a.slide().to(60 * mm)])))
    assert c.passed and "each in one position at least" in c.message and "cover at 60mm" in c.message


def test_any_of_fails_a_screw_blocked_in_every_position():
    c = _check(lambda a: reach(a.block.holes, at=any_of([a.slide().to(0 * mm), a.slide().to(5 * mm)])))
    assert not c.passed and c.code == "tool-blocked" and "blocked in every position" in c.message


def test_refusals():
    a = Covered()
    a.record()
    with pytest.raises(ModelError, match="whose own screws it reaches"):
        reach(a.block.holes, without=[a.block])
    with pytest.raises(ModelError, match="takes a part"):
        reach(a.block.holes, without="cover")
    with pytest.raises(ModelError, match="two positions or more"):
        any_of([a.slide().to(0 * mm)])
    with pytest.raises(ModelError, match="takes positions"):
        any_of([1, 2])
```

`tests/mech/test_band_faces.py`:

```python
"""A cold turns (E1 Task 10, spec §6): a belt's band, re-solved at every step, is measured on its whole faces; the
rigid units' faces are still divided once per run. The messages are unchanged (tests/mech/test_belt_motion.py)."""
from aicad import build
from aicad.kernel import measure
from tests.mech.test_belt_motion import Axis, LowPost


def test_a_band_keeps_its_faces_whole(monkeypatch):
    made = []
    real = measure._Unit.__init__

    def spy(self, built, divide=True):
        made.append((type(built.part).__name__, divide))
        real(self, built, divide)

    monkeypatch.setattr(measure._Unit, "__init__", spy)
    [check] = [c for c in build(type("A", (Axis,), {"post": LowPost})()).checks if c.name.startswith("turns")]
    assert check.status == "pass" and "closest a.belt and a.stop, 0.3mm" in check.message
    bands = [divide for name, divide in made if name == "Belt"]
    rigid = [divide for name, divide in made if name != "Belt"]
    assert bands and not any(bands) and rigid and all(rigid)
```

- [ ] **Step 2: Run them to see them fail.**

Run: `uv run pytest tests/reach/test_e1_reach.py tests/mech/test_band_faces.py -q`
Expected: FAIL: `ImportError: cannot import name 'any_of' from 'aicad'`; `_Unit.__init__` takes no `divide`.

- [ ] **Step 3: The declarations.** `src/aicad/access.py`: the module docstring's examples gain

```python
    yield reach(self.tray.board_screws, without=[self.cover])    # with the cover off (E1)
    yield reach(self.bed.screws, at=any_of([y.to(-145 * mm), y.to(145 * mm)]))  # each in one position at least
```

Before `def reach(`:

```python
@dataclass(frozen=True)
class AnyOf:
    """`any_of([...])` (E1): positions of which each screw must be reachable in one at least; each a `Moved`
    (`slide.to(70*mm)`), several together being one (`combine`)."""

    moveds: tuple

    @property
    def label(self) -> str:
        return "any of " + ", ".join(m.label for m in self.moveds)


def any_of(positions) -> AnyOf:
    """`reach(..., at=any_of([y.to(-145*mm), y.to(145*mm)]))` (E1 spec §6): each screw reachable in at least one of
    the positions (a screw at the front with the bed pushed back, one at the back with it pushed forward); each
    position a `slide.to(...)` or a list of them together. A screw blocked in every position fails, naming its first
    block."""
    from aicad.checks import Moved, combine

    source = caller_source()
    items = list(positions) if isinstance(positions, (list, tuple)) else [positions]
    out = []
    for item in items:
        if isinstance(item, (list, tuple)) and item and all(isinstance(m, Moved) for m in item):
            item = combine(list(item)) if len(item) > 1 else item[0]
        if not isinstance(item, Moved):
            raise _bad(f"any_of takes positions, slide.to(70*mm) (a Moved) or a list of them together, got "
                       f"{value_text(item)}", source)
        out.append(item)
    if len(out) < 2:
        raise _bad(f"any_of takes two positions or more (one is at=slide.to(...)), got {len(out)}", source)
    return AnyOf(tuple(out))
```

`reach`'s signature becomes `def reach(holes, tool=None, room=None, *, at=None, without=None, name: str | None = None):`; its docstring ends "... and a belt whose clamps or wraps they move is re-solved there. `at=any_of([...])` (E1): each screw reachable in one of the positions at least. `without` (E1) a direct child or a list of them left out of the tool's way (a cover off): not the part whose screws it reaches."; its last lines become:

```python
    if at is not None and not isinstance(at, (Moved, AnyOf)):
        raise _bad(f"reach at= takes a position, slide.to(70*mm) (a Moved), a list of them, or any_of([...]), got "
                   f"{value_text(at)}", source)
    return Reach(tuple(targets), tool, _room(room, source), at, _without(without, targets, source), name=name,
                 source=source)


def _without(without, targets, source) -> tuple:
    """`reach(without=)`'s parts: a direct child (or a part pattern) or a list of them, none of them a part whose
    screws the check reaches."""
    from aicad.core.features import Holes
    from aicad.core.part import Part, PartPattern, Port

    if without is None:
        return ()
    items = list(without) if isinstance(without, (list, tuple)) else [without]
    if not items or not all(isinstance(p, (Part, PartPattern)) for p in items):
        raise _bad(f"reach without= takes a part, self.cover, or a list of them (left out of the tool's way), got "
                   f"{value_text(without)}", source)
    owners = {id(t.owner) for t in targets if isinstance(t, (Holes, Port)) and t.owner is not None}
    for p in items:
        if id(p) in owners:
            raise _bad(f"reach without= leaves out {p.name}, whose own screws it reaches: leave out only the parts in "
                       f"the tool's way", source)
    return tuple(items)
```

(`_without` is the module's last function, after `reach`.) `src/aicad/checks.py`'s `Reach` gains `without: tuple = ()  # E1: the parts left out of the tool's way (a cover off)` after `at`, and its `default_name` returns:

```python
        off = f" without {', '.join(short_name(p) for p in self.without)}" if self.without else ""
        return f"reach({names})" + (f" at {self.at.label}" if self.at is not None else "") + off
```

`src/aicad/__init__.py`: `"any_of"` joins the `aicad.access` names in `_LAZY` and `__all__`.

- [ ] **Step 4: The kernel.** `src/aicad/kernel/access.py`'s `_bodies` becomes:

```python
def _bodies(node, moves, bands=None, without=frozenset()) -> list:
    """`(unit, shape, box, move)` of every direct child with a body but a `Tool`: its shape and box as built, and
    where `at=` moved it (`move`, or None); `_first_hit` moves the tool back by the inverse. A belt's band that
    `moves` carries a wrap or a clamp of is the band re-solved there (G2b, `bands`: `kernel.measure._Bands`, its
    memo by the owners' translations), in the world or moved from one solved before. `without` the children's names
    left out (E1: `reach(without=)`, a cover off)."""
    out = []
    for unit in node.children.values():
        if unit.part.kind == "tool" or not unit.solids() or unit.part.name in without:
            continue
        if bands is not None and unit.part.name in bands:
            fresh, t = bands.placed(unit.part.name, moves, ("step", 0))
            out.append((fresh.built, fresh.shape, _box(fresh.shape), t))
            continue
        t = moves.get(unit.part.name)
        out.append((unit, unit.shape, _box(unit.shape), t))
    return out
```

and everything from `def measure_reach(` to the end of the file becomes:

```python
def measure_reach(node, decl, profile):
    """`decl` (a `Reach`) on `node`'s placed children (D1 spec §3); at `any_of` positions (E1), each screw in one."""
    from aicad.access import AnyOf

    if isinstance(decl.at, AnyOf):
        return _any_of(node, decl, profile)
    return _reach(node, decl, profile)[0]


def _left_out(node, decl) -> frozenset:
    """The children's names `reach(without=)` leaves out (a part pattern's instances)."""
    from aicad.kernel.measure import _child

    names = set()
    for p in decl.without:
        if hasattr(p, "instances"):
            names.update(i.name for i in p.instances)
        else:
            names.add(_child(node, p, decl).part.name)
    return frozenset(names)


def _any_of(node, decl, profile):
    """Each screw reachable in one of `decl.at`'s positions at least (E1 spec §6): a pass names the screws each
    position clears; a screw blocked in every position fails with its block at the first."""
    from dataclasses import replace

    common, clears = None, {}
    for at in decl.at.moveds:
        result, blocked, heads = _reach(node, replace(decl, at=at), profile)
        if blocked is None:  # the band cannot be solved there: that position's failure stands
            return replace(result, name=decl.label)
        clears[at.label] = [h for h in heads if h.label not in blocked]
        common = set(blocked) if common is None else common & set(blocked)
    if common:
        first = decl.at.moveds[0]
        result, _, _ = _reach(node, replace(decl, at=first), profile, only=common)
        noun = "screw" if len(common) == 1 else "screws"
        return replace(result, name=decl.label, message=f"{len(common)} {noun} blocked in every position "
                       f"({', '.join(m.label for m in decl.at.moveds)}): {result.message}")
    total = len({h.label for hs in clears.values() for h in hs})
    parts = [f"at {label}: {', '.join(dict.fromkeys(h.group for h in hs))} ({len(hs)})"
             for label, hs in clears.items() if hs]
    return _result(node, decl, PASS, f"{total} screws reachable, each in one position at least: " + "; ".join(parts),
                   Quantity(0.0, "volume"), Quantity(0.0, "volume"))


def _reach(node, decl, profile, only=None):
    """`(result, blocked labels or None when the band broke, heads)` of `decl` at its one position (`decl.at` a
    `Moved` or None); `only` the screws' labels to check (`_any_of`'s screws blocked everywhere)."""
    moves = _step_moves(node, decl, decl.at.moves) if decl.at is not None else {}
    from types import SimpleNamespace

    from aicad.kernel.measure import _Bands, _BandBroken

    belts = _moved_belts(node, moves)
    bands = None
    if belts:  # G2b: the band as the clamps and wraps stand at this position, not as built
        # `_Bands` reads a RigidSweep's `belts`, `steps` (for a step's label) and `between`: a pose is one step with
        # no motions of its own, so a stand-in with those three serves; `hold=False` says it is a pose, not a stroke
        pose = SimpleNamespace(belts=belts, steps=[(decl.at.label, ())], between=None)
        bands = _Bands(node, pose, hold=False)
    try:
        bodies = _bodies(node, moves, bands, _left_out(node, decl))
    except _BandBroken as broke:
        return _result(node, decl, FAIL, f"reach: {broke.message}", code=broke.code), None, []
    heads = [h for h in _heads(node, decl, moves) if only is None or h.label in only]
    tilted, blocked = [], []
    for head in heads:
        tool = decl.tool if decl.tool is not None else tool_for(head.screw)
        pieces = envelope(tool, head.screw, decl.room)
        hit = _first_hit(head.point, head.out, pieces, bodies)
        if hit is None:
            continue
        if isinstance(tool, KeyTool) and tool.tilt:
            found = _tilted(node, head, pieces, bodies, tool.tilt)
            if found is not None:
                tilted.append((head, found))
                continue
        blocked.append((head, tool, hit))
    where = "" if decl.at is None else f" at {decl.at.label}"
    if not blocked:
        texts = {}  # each distinct tool's words: the targets that take it
        for h in heads:
            text = tool_text(decl.tool if decl.tool is not None else tool_for(h.screw), h.screw, decl.room)
            texts.setdefault(text, {})[h.group] = None
        what = (f"{next(iter(texts))}, clear of every part" if len(texts) == 1 else
                "; ".join(f"{', '.join(groups)}: {text}" for text, groups in texts.items())
                + "; each clear of every part")
        seats = {}
        for h in heads:
            if h.seat:
                seats.setdefault(h.seat, None)
        on = f"; head on {', '.join(seats)}" if seats else ""
        tilts = "".join(f"; {h.label} tilted {t:g}deg toward {_direction_text(s)}" for h, (t, s) in tilted)
        noun = "screw" if len(heads) == 1 else "screws"
        off = f" without {', '.join(sorted(_left_out(node, decl)))}" if decl.without else ""
        return _result(node, decl, PASS, f"{len(heads)} {noun} reachable{where}{off}: {what}{on}{tilts}",
                       Quantity(0.0, "volume"), Quantity(0.0, "volume")), set(), heads
    head, tool, hit = blocked[0]
    name = _name(hit.unit)
    p = hit.piece
    more = f" ({len(blocked) - 1} more blocked)" if len(blocked) > 1 else ""
    hint = ""
    if decl.at is not None and hit.move is None and (bands is None or hit.unit.part.name not in bands):
        # in the way where it stayed: a part left out of carried= (P2)
        hint = rides_hint(hit.unit, [u for u in node.children.values() if u.part.name in moves], decl.at.label)
    sat = f" (its head on {head.seat})" if head.seat else ""
    message = (f"{head.label}'s {head.screw}{sat} is blocked{where} by {name}: {tool_text(tool, head.screw, decl.room)}; "
               f"the {p.what} ({p.d:g}mm across, {p.start:g} to {p.start + p.length:g}mm out from the head) overlaps "
               f"{name} by {round(hit.volume, 3):g}mm³ at {_local_text(node, hit.centre)}, bounded by "
               f"{_faces_text(hit.names)}{more}; fix: {_fix(node, head, tool, hit, bodies, decl.room, name)}{hint}")
    return (_result(node, decl, FAIL, message, Quantity(hit.volume, "volume"), Quantity(0.0, "volume"),
                    code="tool-blocked", location=hit.centre, marks=hit.marks), {h.label for h, _, _ in blocked}, heads)
```

- [ ] **Step 5: A band's faces whole.** `src/aicad/kernel/measure.py`'s `_Unit`:

```python
class _Unit:
    """A unit's solids as placed, ready to be measured again and again,
    moved rigidly: each face with its bounding box, and one point on each
    solid. Measured once per check, never per step. `divide` False keeps its
    faces whole (E1: a belt's band, re-solved at each step, whose faces are
    many and local already; dividing them was most of a cold `turns`)."""

    def __init__(self, built: Built, divide: bool = True):
        self.built, self.shape = built, _shape(built)
        self.faces = []
        for face in faces_of(_divided(self.shape) if divide else self.shape):
```

and in `_Bands.placed` both bands are made whole: `_Unit(band_built(self.belts[name], band_shape(solved)), divide=False)` and `_Unit(band_built(self.belts[name], band_shape(entry[1])), divide=False)`.

- [ ] **Step 6: Run them to see them pass.**

Run: `uv run pytest tests/reach/test_e1_reach.py tests/mech/test_band_faces.py tests/reach/test_reach.py tests/reach/test_g2b_reach.py tests/reach/test_probe.py tests/reach/test_tools.py tests/mech/test_belt_motion.py tests/mech/test_turns.py tests/test_d1_discovery.py -q`
Expected: all pass (every existing reach and turns message unchanged).

- [ ] **Step 7: Commit.**

```bash
git add src/aicad/access.py src/aicad/checks.py src/aicad/kernel/access.py src/aicad/__init__.py \
  src/aicad/kernel/measure.py tests/reach/test_e1_reach.py tests/mech/test_band_faces.py
git commit -m "E1 Task 10: reach(without=) leaves a cover off; at=any_of([...]) passes a screw reachable in one position; a belt's band measured on its whole faces (a cold turns 50s to 33s on the probe)

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

---
### Task 11: `aicad help structure`, the skills, a stiff belt loop, the example and the README (model: opus)

**Files:**
- Create: `src/aicad/structure/help.py` (`structure_text`, `STRUCTURE_EXAMPLE`), `tests/test_e1_discovery.py`, `tests/skills/test_e1_recipes.py`.
- Modify: `src/aicad/structure/__init__.py` (exports `structure_text`), `src/aicad/cli.py` and `src/aicad/mcp_server.py` (`help structure`, `aicad://reference/structure`), `tests/skills/recipes.py` (the E1 recipe), `examples/plotter_axis/parts/axis.py` (Decision 33), `README.md` (a "Frame strength" section, the example's line, the two changed Check lines), the skills: `src/aicad/skills/building-mechanisms/SKILL.md`, `.../resources/decisions.md`, `.../resources/numbers.md`, `src/aicad/skills/designing-for-fdm/SKILL.md`, `.../resources/decisions.md`, `.../resources/numbers.md`.
- Modify (tests): `tests/test_plotter_axis.py`, `test_it_passes_each_kind_of_check`'s prefixes gain `"holds("` (a check kind the example now declares: pre-ratified).

**Interfaces:**
- *Consumes:* everything before; `aicad.skills.skill_text`, `resource_text`; the `building-mechanisms` recipe test's conventions (`tests/skills/test_g2b_recipes.py`: each 4-space-indented code line of a recipe's section is in `tests/skills/recipes.py`).
- *Produces:* `structure_text()`, `STRUCTURE_EXAMPLE` (a tower on a base, pushed at its top: its test builds it), `STRUCTURE_URI = "aicad://reference/structure"`; the recipe `StiffLoop` (`LoopFrame`, `LoopSlider`, `LoopCarriage`).

Decisions 31 to 33 hold the why. Both skills stay at 12 Check items (folded, not added), `building-mechanisms/SKILL.md` grows to 88 lines and `designing-for-fdm/SKILL.md` stays at 117 (the cap is 130).

- [ ] **Step 1: Write the failing tests.** `tests/test_e1_discovery.py`:

```python
"""E1 discovery (spec §7, §9.3): aicad help structure and its MCP resource, its worked example builds and holds,
help materials' strength table, the skills' items, the API's areas."""
import sys
import types

import anyio
import pytest

from aicad import build, skills
from aicad.cli import main
from aicad.help_pages import api_text, materials_text
from aicad.profile import Profile
from aicad.structure import structure_text
from aicad.structure.help import STRUCTURE_EXAMPLE


def test_help_structure_covers_the_spec():
    text = structure_text()
    for words in ("holds(*path", "Load(port", "Support(", "The bounds", "fixity-decides", "needs FEA",
                  "Saint-Venant", "folds", "k_orient", "SF 2.5 short, 4 sustained", "Joints", "pull-out", "Seams",
                  "frame rule", "Limits", "Example: a tower on a base"):
        assert words in text, words
    assert main(["help", "structure"]) == 0


def test_the_mcp_serves_it():
    from aicad.mcp_server import INSTRUCTIONS, STRUCTURE_URI, create_server

    [served] = list(anyio.run(create_server().read_resource, STRUCTURE_URI))
    assert served.content == structure_text() and STRUCTURE_URI in INSTRUCTIONS


def test_the_worked_example_builds_and_holds():
    module = types.ModuleType("structure_example")
    exec(compile(STRUCTURE_EXAMPLE, "structure_example.py", "exec"), module.__dict__)
    sys.modules["structure_example"] = module
    try:
        result = build(module.Stand(), Profile(process="fdm", material="petg"))
    finally:
        del sys.modules["structure_example"]
    assert result.ok and all(c.passed for c in result.checks), [c.message for c in result.checks]
    [held] = [c for c in result.checks if c.name.startswith("holds")]
    assert "2 parts, 1 joints" in held.message


def test_help_materials_has_the_strength_table():
    text = materials_text()
    assert "petg" in text and "Prusament PETG" in text and "11.8MPa along the layers, 5.88MPa across" in text


def test_the_api_lists_the_structure_area():
    text = api_text()
    assert "structure (aicad.structure: loads, supports, holds): holds, Load, Support" in text
    assert any(line.startswith("aicad.kits.fdm: ") and "split" in line for line in text.splitlines())


@pytest.mark.parametrize("skill, item, words", [
    ("building-mechanisms", "load-path", "holds("),
    ("building-mechanisms", "load-path", "frame rule"),
    ("designing-for-fdm", "layers", "across its layers"),
    ("designing-for-fdm", "bed-face", "fdm.split"),
])
def test_the_skills_fold_the_new_rules_in(skill, item, words):
    text = skills.skill_text(skill)
    [line] = [x for x in text.splitlines() if x.startswith(f"- [ ] {item}:")]
    assert words in line
```

`tests/skills/test_e1_recipes.py`:

```python
"""The E1 recipe (spec §7): a stiff belt loop is in building-mechanisms' resources, builds clean (holds and belt_ok's
frame rule passing) and each of its code lines is in tests/skills/recipes.py."""
import inspect
import re

from aicad import build, skills
from aicad.profile import Profile
from tests.skills import recipes

HEADING = "## A stiff belt loop"


def test_the_recipe_is_in_the_skill():
    text = skills.resource_text("building-mechanisms", "decisions.md")
    assert HEADING in text and "yield holds(self.frame, loads=self.belt)" in text


def test_it_builds_clean():
    result = build(recipes.StiffLoop(), Profile(process="fdm"))
    assert result.ok, [d.message for d in result.diagnostics if d.level == "error"]
    assert not [d for d in result.diagnostics if d.level == "warning" and d.suppressed_reason is None], [
        d.message for d in result.diagnostics]
    assert all(c.status == "pass" for c in result.checks), [c.message for c in result.checks if c.status != "pass"]
    [frame] = [c for c in result.checks if c.name.endswith("frame")]
    assert "within the tensioner's 24mm take-up" in frame.message


def test_each_code_line_is_a_recipe_line():
    text = skills.resource_text("building-mechanisms", "decisions.md")
    text = text[text.index(HEADING):]
    text = text[:text.index("\n## ", 1)] if "\n## " in text[1:] else text
    lines = [line.strip() for line in text.splitlines() if re.match(r"\s{4,}\S", line) and not line.strip().startswith("-")]
    source = inspect.getsource(recipes)
    missing = [line for line in lines if line not in source]
    assert lines and not missing, missing
```

and the pin in `tests/test_plotter_axis.py`: `@pytest.mark.parametrize("prefix", ["belt_ok(", "drives(", "sag(", "lifts(", "turns(", "screw_fits(", "reach(", "holds("])`.

- [ ] **Step 2: Run them to see them fail.**

Run: `uv run pytest tests/test_e1_discovery.py tests/skills/test_e1_recipes.py tests/test_plotter_axis.py -q`
Expected: FAIL: `ImportError: cannot import name 'structure_text' from 'aicad.structure'`; `recipes` has no `StiffLoop`; the example has no `holds(` check.

- [ ] **Step 3: The help page.** `src/aicad/structure/help.py`:

```python
"""`aicad help structure` (E1 spec §7; MCP aicad://reference/structure): loads, supports, paths and members, the
bounds, validity and "needs FEA", allowables and their factors, joints, seams, the limits, and a worked tower-and-base
example (`STRUCTURE_EXAMPLE`, built by tests/test_e1_discovery.py). Pure Python."""

STRUCTURE_EXAMPLE = '''from aicad import M3, M3_HEATSET, Assembly, Box, Datum, Holes, Load, N, Part, Support, hole, holds, mm, screw_fits, xyz


class Base(Part):
    """A 160 x 60 x 10mm PETG base, printed flat: two M3 inserts for the tower's foot; held at its left end."""

    process = "fdm"
    material = "petg"

    def build(self):
        self.plate = Box(160 * mm, 60 * mm, 10 * mm)
        self.inserts = Holes(hole.insert(M3_HEATSET), at=[xyz(x=x, y=0 * mm) for x in (20 * mm, 60 * mm)]
                             ).through(self.plate.top)
        self.end_frame = Datum.frame(at=(-80 * mm, 0 * mm, 5 * mm), normal="-x")
        self.port("end", self.end_frame)


class Tower(Part):
    """A 20 x 20mm PETG column 80mm tall on a 60 x 20 x 6mm foot, printed on its side (print_direction +y) so it
    bends in its layers; the foot's two M3 20mm either side of the column; a port at its top."""

    process = "fdm"
    material = "petg"
    print_direction = (0, 1, 0)

    def build(self):
        self.foot = Box(60 * mm, 20 * mm, 6 * mm)
        self.column = Box(20 * mm, 20 * mm, 80 * mm).at(0 * mm, 0 * mm, 6 * mm)
        self.foot_top = Datum.offset(self.origin, 6 * mm)
        self.screws = Holes(hole.clearance(M3), at=[xyz(x=x, y=0 * mm) for x in (-20 * mm, 20 * mm)]
                            ).through(self.foot_top)
        self.top_frame = Datum.frame(at=(10 * mm, 0 * mm, 80 * mm), normal="+x")
        self.port("top", self.top_frame)


class Stand(Assembly):
    """The tower on the base's right half, pushed sideways at its top (a hand: 10N, short)."""

    def build(self):
        self.base = Base()
        self.tower = Tower().at(40 * mm, 0 * mm, 10 * mm)

    def checks(self):
        yield screw_fits(M3, 12 * mm, through=self.tower.screws, into=self.base.inserts, load=20 * N, kind="short")
        yield holds(self.tower, self.base, loads=Load(self.tower.top, (-10 * N, 0 * N, 0 * N), kind="short"),
                    supports=Support(self.base.end, "fixed"), deflection=3 * mm)'''


def structure_text() -> str:
    """The page."""
    from aicad.structure import data as d

    petg = d.PRINTED["petg"]
    along = d.allowable(petg, True, "sustained").value.value
    across = d.allowable(petg, False, "sustained").value.value
    return "\n".join([
        "Frame strength for printed machines: holds() checks that the parts on a load path hold their loads, as a",
        "frame of beams, not FEA. Every number it uses is sourced or labelled (aicad help materials has the table).",
        "",
        "holds(*path, loads=None, supports=None, deflection=None)",
        "  path: the parts the load runs through, in order (child parts, a part pattern, an fdm.split): a motor's",
        "  tower, the base, the idler's tower. A part off the path that a load acts on (a motor, a pulley) carries",
        "  it to the path through what joins them.",
        "  loads (default: all the model's): each mech.Belt's span tension (Belt(..., tension=), else Gates'",
        "  general, 44.5N for a 6mm GT2), \"weight\" (each part's mass at its centre of mass), each mech.drives",
        "  check's peak force (m·a + friction), and your own Load(port, force, moment=, kind=\"sustained\" or",
        "  \"short\"): a pen pressing, a hand pushing. Type no force the model already has.",
        "  supports (default: the Foot parts under the path, then the parts off it standing on feet, else every part",
        "  off it that joins it): Support(self.base.end, \"fixed\" or \"pinned\"), Support(self.desk) (a part off",
        "  the path that holds it), Support(self.base, \"feet\"). Each belt alone balances: no support is needed.",
        "  deflection: a limit on how far the loads move (a belt case: how far its wraps close), judged rigid.",
        "",
        "What it builds",
        "  Each path part is sliced along its own axis (the one nearest the line between where it joins the rest)",
        "  at every step of its shape; each slice's area, second moments and torsion constant are computed from the",
        "  real solid, less the infill: shell plus core, [fdm] walls x nozzle round an infill core at [fdm] infill",
        "  (its modulus share, Krawulski). A part becomes beams: a portal's legs are two members meeting at its",
        "  plate. Screws through one contact patch are a joint; a contact bears one way; a press fit holds across",
        "  its rod; a bare joint() is rigid. Each case is solved twice (Timoshenko beams, direct stiffness).",
        "",
        "The bounds",
        "  Printed joints' stiffness is unpublished, so each case is solved with the joints rigid and with them",
        "  pinned (a row of screws free to turn about its line, one screw every way). It passes when both pass;",
        "  when only the pinned bound fails it passes with fixity-decides: stiffen the joint (more screws, a wider",
        "  pattern, a rib) or the frame. A mechanism with rigid joints fails structure-unsolved, naming the free",
        "  motion; a deflection limit is judged rigid.",
        "",
        "Validity: where the beam model stops",
        "  L/d over 5 is a beam; 2 to 5 approximate (Timoshenko); under 2 \"not a beam: needs FEA\" (needs-fea).",
        "  Within one section depth of a joint, a load or a support (Saint-Venant) a stress is not a beam's: the",
        "  joint check covers it. A section stepping over 1.5x is an unrecognised notch (needs-fea). A rotation over",
        "  0.1 rad or a member bent past 10% of its length, or a plate past half its thickness, is outside",
        "  small-deflection theory: it fails \"folds\", with no number, naming where the frame turns most.",
        "  A member in compression is a strut: Euler's or Johnson's load (MechaniCalc; K 2.1 held at one end,",
        "  1.0 at both) over the safety factor.",
        "",
        "Allowables",
        "  sigma_allow = sigma_XY x k_orient x k_infill x k_temp / SF (the research's composed allowable):",
        "  k_orient 1 along the layers; across them the lower of 0.5 (bond tests 0.3-0.55) and the datasheet's",
        "  Z share; 0.3 for ABS/ASA unenclosed. k_infill 1 (holds reads stresses at the walls of the shell-plus-",
        "  core section). k_temp 1 to HDT - 30C, 0 at HDT - 5C (service_temp = 50 on a part's class, else 50C",
        "  touching a stepper, else 25C; printed-near-heat within 20C of HDT). SF 2.5 short, 4 sustained: design",
        "  choices, [fdm] safety overrides. Each member's stress is von Mises over its section's edge, Kt 3 at a",
        "  hole's edge, judged along or across its part's print_direction.",
        f"  PETG, sustained: {along:.3g}MPa along the layers, {across:.3g}MPa across.",
        "",
        "Joints",
        "  Each screw group's force is shared: the pull evenly, a moment prying about its patch's far edge, a lap's",
        "  moment as the couple across its plies (its shear), the twist about the centroid. Each screw is rated",
        "  (each / SF): pull-out (M3 insert 1.17kN in PETG, 1.4kN in PLA; direct screw 1.16-1.39kN; nut trap",
        "  1.63kN, 0.84kN side-loaded: CNC Kitchen; PEM's moulded x0.7 for ABS/ASA; x0.8 a week's creep when",
        "  sustained), the head's bearing (sigma_c x its area), slip (mu against steel x preload T/(K·d) at the",
        "  torque cap, K 0.3) else the shank's bearing on the thinner ply; the torque cap is reported. A tab whose",
        "  screws stand outside the part's section bends 6·T·e/(w·t²), along or across its layers: the classic",
        "  printed failure. screw_fits(..., load=, shear=, kind=) rates a screw group the same way. A press fit,",
        "  glue or an M2 insert has no data: capacity-unknown.",
        "",
        "Seams (fdm.split)",
        "  A half-lap seam is a joint whose lever is its plies' spacing: a 10mm base split into 5mm plies turns",
        "  12N·m into about 2.4kN across three M3. Its capacity is the screws' and the shoulders' bearing only: no",
        "  seam test data exists (aicad help fdm).",
        "",
        "belt_ok's frame rule",
        "  The belt's tension alone on the parts that close its loop (a holds of it in the same checks(), else the",
        "  parts between its wraps): the belt slackens by the frame's give (sum F·delta / T); the tensioner must take",
        "  that up, else it reaches only T x take-up / slack. Stiffen the frame between the wraps: a path at the",
        "  belt's height (the rods bearing on both towers), ribs.",
        "",
        "Limits",
        "  No FEA, plates beyond Roark's, buckling beyond Euler/Johnson struts, dynamics, resonance or fatigue; creep",
        "  only as a week's clamp loss. One slicing axis per part: an L's other leg is carried rigidly. Cases are",
        "  solved separately, not summed (contacts make them non-additive). Wood, sheet metal and CNC frames have no",
        "  allowables here: a part with no strength data is left off the path.",
        "",
        "Example: a tower on a base, pushed at its top",
        *("  " + line if line else "" for line in STRUCTURE_EXAMPLE.strip().splitlines()),
    ])
```

`src/aicad/structure/__init__.py`:

```python
from aicad.structure.help import structure_text
from aicad.structure.holds import Holds, Load, LoadError, Support, holds

__all__ = ["Holds", "Load", "LoadError", "Support", "holds", "structure_text"]
```

`src/aicad/cli.py`'s `cmd_help` imports `from aicad.structure import structure_text`, its `texts` gain `"structure": structure_text`, the help topic's description ends "...; 'structure' holds(): loads, supports, the frame model, its bounds and validity, allowables, joints and seams", and its `choices` gain `"structure"`. `src/aicad/mcp_server.py`: `from aicad.structure import structure_text`; `STRUCTURE_URI = "aicad://reference/structure"  # aicad help structure (E1)` after `FDM_URI`; before the `SKILLS_URI` resource:

```python
    server.resource(STRUCTURE_URI, name="structure", mime_type="text/plain",
                    description="frame strength: holds(), loads and supports, the frame model's bounds and validity, "
                                "printed allowables, joints and seams (the text of aicad help structure)")(structure_text)
```

and `INSTRUCTIONS` gains, after the fdm line: "For a frame that must hold its loads (a belt loop's towers and base, a bracket, a tab), aicad://reference/structure: holds(), Load, Support, the bounds, allowables and joints; type no force the model already has."

- [ ] **Step 4: The recipe.** `tests/skills/recipes.py`: its import from `aicad` gains `holds`; its docstring ends "...; the E1 recipe last (E1 spec §7), built by tests/skills/test_e1_recipes.py."; append:

```python
# --- E1 (spec §7): a stiff belt loop, built by tests/skills/test_e1_recipes.py -------------------------------------
class LoopCarriage(Part):
    """A carriage over the top run, a toothed clamp at each end; the belt's plane at z 13."""

    process = "fdm"

    def build(self):
        self.block = Box(80 * mm, 14 * mm, 11 * mm).at(0 * mm, R, 5.5 * mm)
        self.clamp_a = Holes(hole.belt_clamp(), at=[xyz(x=-30 * mm, y=R - OFF)]).through(self.block.top)
        self.clamp_b = Holes(hole.belt_clamp(), at=[xyz(x=30 * mm, y=R - OFF)]).through(self.block.top)
        self.port("a", self.clamp_a)
        self.port("b", self.clamp_b)


class LoopSlider(Part):
    """The idler's slider, 36 x 20 x 10mm under the idler: an M3 nut captive in it for the pull screw."""

    process = "fdm"

    def build(self):
        self.body = Box(36 * mm, 20 * mm, 10 * mm).at(0 * mm, 0 * mm, -1.25 * mm)
        self.nut = Holes(hole.nut_trap(M3, slot="+v", inset=3 * mm), 20 * mm,
                         at=[xyz(y=0 * mm, z=3.75 * mm)]).through(self.body.right)


class LoopFrame(Part):
    """The motor's plate, a deck to the idler's mount and two ribs beside the belt, one ASA piece."""

    process = "fdm"
    material = "asa"

    def build(self):
        self.plate = Box(50 * mm, 50 * mm, 5 * mm).at(-75 * mm, 0 * mm, -4.25 * mm)
        self.pilot = Holes(MOTOR.pilot_hole(), at=[xyz(x=-75 * mm, y=0 * mm)]).through(self.plate.top)
        self.screws = Holes(hole.clearance(M3), at=[xyz(x=-75 * mm + u, y=v) for u, v in MOTOR.pattern()]
                            ).through(self.plate.top)
        self.seat = Datum.frame(at=(-75 * mm, 0 * mm, -4.25 * mm), normal="-z")
        self.port("motor", self.seat)
        self.deck = Box(101 * mm, 50 * mm, 7 * mm).at(-0.5 * mm, 0 * mm, -4.25 * mm)
        self.ribs = Box(200 * mm, 6 * mm, 18 * mm).at_each([Pose(2 * mm, y, -4.25 * mm) for y in (-22 * mm, 22 * mm)])
        self.floor = Box(58 * mm, 50 * mm, 3 * mm).at(78 * mm, 0 * mm, -4.25 * mm)
        self.rails = Box(52 * mm, 4.6 * mm, 10 * mm).at_each([Pose(75 * mm, y, -1.25 * mm) for y in (-12.5 * mm,
                                                                                                       12.5 * mm)])
        self.lug = Box(6 * mm, 30 * mm, 13 * mm).at(103 * mm, 0 * mm, -1.25 * mm)
        self.pull = Holes(hole.clearance(M3), at=[xyz(y=0 * mm, z=3.75 * mm)]).through(self.lug.right)


class StiffLoop(Assembly):
    """A belt loop whose frame holds its tension: the pulley's motor and the idler's mount joined by ribs at the
    belt's height (the belt's plane at z 13); holds(...) on the loop and belt_ok's frame rule pass."""

    def build(self):
        self.frame = LoopFrame()
        self.motor = Nema(17, 40 * mm)
        joint(self.frame.motor, self.motor.face)
        self.pulley = Pulley(20)
        joint(self.motor.shaft, self.pulley.bore, offset=(0 * mm, 0 * mm, 5.25 * mm))
        self.slider = LoopSlider().at(75 * mm, 0 * mm, 0 * mm)
        self.idler = Idler(20).at(75 * mm, 0 * mm, 8.75 * mm)
        self.carriage = LoopCarriage()
        self.tension = mech.Slide(self.slider, along="+x", range=(-6 * mm, 6 * mm), at=0 * mm, carried=[self.idler])
        self.belt = mech.Belt([(self.pulley, "ccw"), (self.idler, "ccw")], ends=(self.carriage.a, self.carriage.b),
                              tensioner=self.tension)

    def checks(self):
        travel = mech.Slide(self.carriage, along="+x", range=(-20 * mm, 20 * mm), at=0 * mm)
        yield from mech.belt_ok(self.belt, slide=travel)
        yield holds(self.frame, loads=self.belt)
        yield screw_fits(M3, 8 * mm, through=self.frame.screws, into=self.motor.screw_holes)
        yield screw_fits(M3, 25 * mm, through=self.frame.pull, into=self.slider.nut)
```

- [ ] **Step 5: The skills and the README.** Apply this diff (`git apply`): the two skills' folded items, `building-mechanisms`' "The load path" and "A stiff belt loop" (each code line of the recipe's section is in `recipes.py`, as `test_e1_recipes` checks), `designing-for-fdm`'s "Strength across the layers" and "Larger than the bed: fdm.split", the numbers (each cited: `tests/test_skills.py`), and the README's section, its example's line and the two Check lines it quotes (`test_the_readmes_check_lines_quote_the_skills_as_they_are`):

```diff
--- a/README.md
+++ b/README.md
@@ -137,7 +137,7 @@
 - [examples/gearbox/](examples/gearbox/): a planetary gearbox printed in PETG (G1). `mech.Planetary.options` picks the tooth counts; `mech.SpurGear`s and a `mech.RingGear` sit at the gearbox's poses for an `Angle` param, `crank`, so `-o crank=3deg` turns the whole train; the carrier is an ordinary part. `GB.checks()`, `mech.meshes` and `mech.turns` prove it meshes and turns (the Gears section below). Follows `building-mechanisms`, `designing-for-fdm` and `working-to-a-standard`. [iso](docs/images/g1/gearbox-iso.png), [top](docs/images/g1/gearbox-top.png)
 - [examples/slide/](examples/slide/): a linear slide's drive, carriage and clamp printed in PETG (G2a). A 30:1 `mech.WormPair` (a worm on a stepper's D-shaft, a helical wheel), a 24-tooth pinion on the wheel's shaft and a `mech.Rack`, chained in a `mech.Train`, so one `travel` param (`-o travel=20mm`) places every member; a carriage jointed to the rack's back and carried with it past a fixed rail, locked by an M10 thumb screw (`Thread`) in its tapped hole (`hole.tapped`). `mech.meshes`, `mech.turns(self, train)` over a period and over the whole stroke, and `threads_mate` prove the drive turns, the carriage clears the rail end to end and the clamp's threads mate (the Gears and Threads sections below). Follows `building-mechanisms`, `designing-for-fdm` and `working-to-a-standard`.
 - [examples/stage/](examples/stage/): a motorised focus stage for a USB microscope, printed in PETG (D1). Every bought-in part is an `aicad.parts` part: a NEMA 17 on a plate made to the `nema_motor` card, a helical coupler, a Tr8x2 lead screw fixed at the coupler only, its T8 nut's flange under the carriage, two 8mm rods (one pressed, one sliding) and four LM8UU pressed against lips (`hole.bore(LM8UU, fit="press", shoulder=True)`); the frame screws down to a base plate's nut traps (`hole.nut_trap(M3)`). `mech.turns(self, train)`, the screw driving a `mech.Slide`, proves the 70mm stroke, `screw_fits` every screw's length and `reach` the key of every screw driven in place (the frame's, the plate's, the coupler's set screws and the motor's, these with the carriage lowered, `at=slide.to(0*mm)`: raised, the carriage blocks them); the T8 nut's four M3 are driven at the bench, before the lead screw goes through it. Follows `building-mechanisms`, `designing-for-fdm`, `fitting-parts` and `working-to-a-standard`.
-- [examples/plotter_axis/](examples/plotter_axis/): one X axis of a pen plotter, printed in PETG (G2b). A NEMA 17 under a bridge made to the `nema_motor` card drives an open GT2 belt (`mech.Belt`) over a 20T pulley and a 20T idler, its two ends pressed into printed tooth clamps (`hole.belt_clamp()`) on a carriage that runs on two 8mm rods and four LM8UU; the idler rides a slider locked by an M3 pull screw into a captive nut, the belt's tensioner. An SG90 on the carriage lifts the pen: a `mech.Swing` on its horn and a `mech.Follower` on the pen's sleeve, gravity lowering it. `mech.belt_ok`, `mech.drives`, `mech.sag`, `mech.lifts` and `mech.turns` (the band re-solved at every step) pass, and every screw's length and reach. `-o travel=60mm` moves the carriage (-60 to 60mm), `-o lift=30deg` lifts the pen. Follows `building-mechanisms`, `designing-for-fdm`, `fitting-parts` and `working-to-a-standard`.
+- [examples/plotter_axis/](examples/plotter_axis/): one X axis of a pen plotter, printed in PETG (G2b). A NEMA 17 under a bridge made to the `nema_motor` card drives an open GT2 belt (`mech.Belt`) over a 20T pulley and a 20T idler, its two ends pressed into printed tooth clamps (`hole.belt_clamp()`) on a carriage that runs on two 8mm rods and four LM8UU; the idler rides a slider locked by an M3 pull screw into a captive nut, the belt's tensioner. An SG90 on the carriage lifts the pen: a `mech.Swing` on its horn and a `mech.Follower` on the pen's sleeve, gravity lowering it. `mech.belt_ok` (its frame rule too), `mech.drives`, `mech.sag`, `mech.lifts` and `mech.turns` (the band re-solved at every step) pass, `holds` on its belt loop (the rods bearing on the motor's bridge and the idler's mount, both screwed down to the board), and every screw's length and reach. `-o travel=60mm` moves the carriage (-60 to 60mm), `-o lift=30deg` lifts the pen. Follows `building-mechanisms`, `designing-for-fdm`, `fitting-parts` and `working-to-a-standard`.
 
 Each skill's example builds a piece of its own, none of them one of these (`aicad skill NAME --example`): a lead-screw stand (`building-mechanisms`), a printed wall hook (`designing-an-object`), a pine drawer (`making-joints`), a headphone hanger (`mounting-and-bracing`), a flange block for a 608 bearing (`fitting-parts`), a sensor box with a USB-C socket (`housing-electronics`), a phone stand printed on its side (`designing-for-fdm`), an aluminium adapter plate (`machining-parts`) and a plate for a NEMA 17 stepper (`working-to-a-standard`). [renders](docs/images/m2d/skills/)
 
@@ -238,8 +238,8 @@
   [ ] explained: The answer says where the design departs from a skill's convention, and why.
 check designing-for-fdm (process fdm):
   [ ] orientation: The docstring says which face lies on the bed and why (the load along the layers, a flat face down, no support); the part is modelled that way up, or its class's print_direction (else the project's [fdm] print_direction) says how it prints.
-  [ ] layers: A part that bends, hooks, clamps or flexes has the bend in the layers' plane (a hook, a clip or a bracket prints on its side), and the build has no load-across-layers warning; the lint reads a load's direction, not the bending it causes, so the docstring's orientation is the evidence for a bend.
-  [ ] bed-face: The face on the bed is flat and large enough to hold the part down, and no other feature reaches below it (a render along the print direction shows it).
+  [ ] layers: A part that bends, hooks, clamps or flexes has the bend in the layers' plane (a hook, a clip or a bracket prints on its side), and the build has no load-across-layers warning; the lint reads a load's direction, not the bending it causes, so the docstring's orientation is the evidence for a bend; a tab or lug that bends across its layers is the classic printed failure: holds() checks it (about half the strength in them, aicad help structure).
+  [ ] bed-face: The face on the bed is flat and large enough to hold the part down, and no other feature reaches below it (a render along the print direction shows it); a part larger than the bed is cut with fdm.split (half-lap seams, aicad help fdm), not shrunk.
   [ ] overhangs: No face faces down more than 45deg from vertical (no potential-overhang warning): a ledge gets a 45deg chamfer or cone under it, or the part is turned; no allow() for it.
   [ ] round-tops: A hole or round underside in a wall that stands upright in the print is round only up to [fdm] max_round_top (5mm, typical) across; a wider one has a teardrop or pointed top, 45deg sides pointing up the print direction (a connector's opening too).
   [ ] bridges: A flat roof (a bridge) spans about 10mm or less (typical) and is the only overhang allowed, by allow("potential-overhang", on=<its feature>) with its span in the reason, never a whole-part allow; a pointed top or a cone replaces it where the shape allows. Not applicable without a flat roof.
@@ -617,6 +617,15 @@
 
 [examples/plotter_axis/](examples/plotter_axis/) is one X axis of a pen plotter: this belt on a NEMA 17, the carriage on two rods and four LM8UU, an idler tensioner locked by a pull screw, and an SG90 pen lift on the carriage, with `belt_ok`, `drives`, `sag`, `lifts` and `turns` passing.
 
+## Frame strength
+
+A printed machine holds its loads or folds; `holds(*path, loads=..., supports=..., deflection=...)` checks which, as a frame of beams (not FEA). The path is the parts the load runs through (a motor's tower, the base, the idler's mount; a part pattern; an `fdm.split`); the loads come from the model (each `mech.Belt`'s tension, the parts' weight, each `mech.drives` check's peak) plus your own `Load(port, force, kind="short")`; the supports are the feet under the path, or `Support(...)`. Each part is sliced into beams from its real solid (walls and infill counted), the joints found (screws through a contact patch, contacts, press fits), and each case solved twice, its joints rigid and pinned. Each member's stress is judged against its material's allowable along or across its print direction (`aicad help materials` has the printed strengths and their sources), each screw against its pull-out, bearing and slip, and each answer says where the beam model stops ("not a beam: needs FEA", "folds"). `screw_fits(..., load=)` rates a screw group the same way; `mech.belt_ok`'s frame rule says what tension a belt's tensioner can reach on its frame. `fdm.split(part, at=[xyz(x=0*mm)])` cuts a part larger than the bed into half-lapped pieces whose seams `holds` checks. `aicad help structure` and `aicad help fdm` have the rules and a worked example.
+
+```python
+    def checks(self):
+        yield holds(self.bridge, self.rods, self.mount, loads=self.belt, supports=Support(self.base))
+```
+
 ## Holes
 
 Name the screw, the insert, the shaft or the panel part and what the hole is for; aicad resolves every number for the part's process, and the hole checks itself (`aicad help holes`). `from aicad import hole`: `hole.clearance(screw, fit=, seat=)` (a counterbore for a socket head, a countersink at a flat head's own angle), `hole.tapped`, `hole.pilot(screw, kind=)`, `hole.insert`, `hole.bore(shaft, fit=)` and `hole.panel`. On FDM each printed hole gains `[fits] hole` (0.2mm; a bore its fit's own allowance instead, a pilot nothing), and a plain round hole whose axis lies across the print becomes a teardrop (a D, `hole.panel(PANEL_M8)` in an upright wall, turns its flat up the print and rises in the teardrop's sides to it: no `allow()`); a drilled or machined part gets the standard's nominal size. A spec hole with no depth goes through the material it starts in and stops where it first comes out: a panel hole in a box's front wall leaves the back wall whole (`Holes(3.4*mm)` still goes through every wall). To go through several walls (a fork, a clevis, a housing's two bearing walls), give `depth=` the full span or drill each wall's face; a hole that stops short of more material on its axis says so (info `hole-stops-at-wall`, with the span). `spec.explain()` prints each number's derivation and its sources.
--- a/src/aicad/skills/building-mechanisms/SKILL.md
+++ b/src/aicad/skills/building-mechanisms/SKILL.md
@@ -21,7 +21,7 @@
 - [ ] stroke: The stroke is proved over its whole range: mech.turns(self, slide), or mech.turns(self, train) with the lead screw driving the Slide (over=stroke when it drives the nut), the carried parts with it: everything that rides on the carriage (bearings, the nut, a clamped tool) is in carried=, since only the Slide's part and carried= move; range= and at= are on one scale you choose, at= where the part is built on it (not offsets from its placement); no parameter-sweep builds.
 - [ ] reach: Every screw passes reach() (at the carriage's position it is driven from: at=slide.to(...)), or the docstring says why the conservative check is wrong there.
 - [ ] nut-traps: A nut is held in hole.nut_trap (screw_fits into it), its print orientation stated: a top-loaded pocket opens away from the bed, a captive one has its slot.
-- [ ] load-path: A load hangs from no screw in tension: a flange nut's flange under the carriage (no load-path note).
+- [ ] load-path: holds(...) passes on each belt loop (its towers and what joins them) and on the heaviest load path, and belt_ok's frame rule passes, with no force typed that the model has (aicad help structure); a load hangs from no screw in tension: a flange nut's flange under the carriage.
 - [ ] belt: An open belt clamped at the carriage (mech.Belt(..., ends=(clamp_a, clamp_b)), hole.belt_clamp()), its wraps from aicad.parts (Pulley, Idler, or a stack of F695s on its back), belt_ok(belt, slide=...) passing; its tensioner a Slide on its idler (tensioner=), locked by a screw (never a free spring on an axis that reverses), its range at least belt_ok's travel (2mm + stretch + installation slack); a closed loop only between shafts, its stock length reached.
 - [ ] drive-sizing: Each motor passes mech.drives(motor, train, accel=, speed=) with no inertia-ratio warning, or the docstring says why (a closed-loop driver); each guide rod passes mech.sag; no mass typed as a constant (mass(part) reads it).
 - [ ] pen-lift: A servo lifts the pen and gravity lowers it: mech.Swing on the horn plus mech.Follower on the sleeve, turns over the swing (the lift's travel in its message), mech.lifts passing with no servo-preload warning.
@@ -36,7 +36,8 @@
 3. Print the parts that hold them: rod seats, bearing pockets with shoulders, nut traps, the motor plate (the
    nema_motor card), each part's print direction chosen so its holes print upright (designing-for-fdm).
 4. Prove it: mech.Slide or a lead-screw mech.Train with turns over the stroke; screw_fits for every screw;
-   reach for every screw at the position it is driven from; no_interference where parts meet at rest.
+   reach for every screw at the position it is driven from; no_interference where parts meet at rest; holds(...)
+   on each belt loop (aicad help structure).
 5. Answer each Check item in the docstring; resources/decisions.md has the recipes, numbers.md the sizes.
 
 ## Decide first
@@ -71,11 +72,14 @@
 - A belt is flat in one plane: CoreXY and crossed belts are not modelled; its band overlaps its pulleys' teeth by
   design.
 - drives, sag and lifts are statics: belt dynamics and resonance are unchecked (drives says so).
+- holds() is a frame of beams, not FEA: a solid block says "not a beam: needs FEA"; the joints' stiffness is
+  bounded (rigid, pinned), not known (aicad help structure).
 
 ## Resources
 
 - `resources/decisions.md`: the recipes: guide rods, LM8UU retention, lead screws, motor mounts, the stroke, tool
-  reach, the load path; a belt axis, a printed tooth clamp, an idler tensioner, a servo pen lift, a rod along an axis.
+  reach, the load path; a belt axis, a printed tooth clamp, an idler tensioner, a servo pen lift, a rod along an axis;
+  a stiff belt loop.
 - `resources/numbers.md`: the bought-in parts' sizes, each with its source.
 - `resources/sounds-like.md`: a user's words, and what to apply.
 - `example/`: a lead-screw stand (base, top, two rods, LM8UU, Tr8x2, a T8 nut under the carriage).
--- a/src/aicad/skills/building-mechanisms/resources/decisions.md
+++ b/src/aicad/skills/building-mechanisms/resources/decisions.md
@@ -96,6 +96,14 @@
 A flange nut's flange goes under the carriage, its body up through it: the carriage's weight bears on the flange.
 Hung from the flange's screws, it pulls them out of the print (the load-path note).
 
+`holds(*path, loads=..., supports=...)` checks a load path as a frame (aicad help structure): yield it on each belt
+loop (the motor's tower, what joins it to the idler's mount, the mount) and on the heaviest load (a bed on its
+blocks). The loads come from the model: each belt's tension, the weight, each drives check's peak; add a `Load` only
+for what the model cannot know (a pen pressing, a hand). belt_ok's frame rule then says what tension the tensioner
+can reach. A belt pulls its two wraps together with twice its span tension (89N for a 6mm GT2 at Gates' general):
+round a base below the belt that moment folds a printed frame (the G2b probe's base closed tens of mm in linear
+theory); along a path at the belt's height it barely moves.
+
 ## A belt axis
 An open belt clamped at the carriage is the default for a carriage that runs back and forth (Prusa, Ender, Voron,
 EleksDraw: Gates' "reciprocating carriage drives"): a pulley on the motor, an idler at the far end, the belt's two
@@ -266,3 +274,32 @@
     self.rod = Rod(8 * mm, length=100 * mm).at(0 * mm, 0 * mm, 20 * mm, axis="+y")
     self.motor = Nema(17).at(60 * mm, 0 * mm, 30 * mm, axis="+y")
     self.servo = Servo("SG90").at(-60 * mm, 0 * mm, 30 * mm, axis="+y", turn=90 * deg)
+
+## A stiff belt loop
+Carry the belt's pull at the belt's height: the X rods bearing on both towers' faces (their ends butting the motor's
+bridge and the idler's mount, the rods then in compression), or ribs from the motor's plate to the idler's mount
+beside the belt; never only round a base below it. Each tower is held down to what it stands on (screws into
+inserts), and a printed part beside the motor is ABS or ASA (50C there halves PETG's allowable). Check it with
+holds(...) on the loop and belt_ok's frame rule:
+
+    class LoopFrame(Part):
+        """The motor's plate, a deck to the idler's mount and two ribs beside the belt, one ASA piece."""
+
+        process = "fdm"
+        material = "asa"
+
+        def build(self):
+            self.plate = Box(50 * mm, 50 * mm, 5 * mm).at(-75 * mm, 0 * mm, -4.25 * mm)
+            self.deck = Box(101 * mm, 50 * mm, 7 * mm).at(-0.5 * mm, 0 * mm, -4.25 * mm)
+            self.ribs = Box(200 * mm, 6 * mm, 18 * mm).at_each([Pose(2 * mm, y, -4.25 * mm) for y in (-22 * mm, 22 * mm)])
+            self.floor = Box(58 * mm, 50 * mm, 3 * mm).at(78 * mm, 0 * mm, -4.25 * mm)
+
+
+    class StiffLoop(Assembly):
+        def checks(self):
+            travel = mech.Slide(self.carriage, along="+x", range=(-20 * mm, 20 * mm), at=0 * mm)
+            yield from mech.belt_ok(self.belt, slide=travel)
+            yield holds(self.frame, loads=self.belt)
+
+With the probe's towers on a split base, holds names the folding tiles and the seams' couple; with the rods bearing on
+both towers (and the motor's bridge on foot blocks, not 6mm tabs bending across their layers) it passes.
--- a/src/aicad/skills/building-mechanisms/resources/numbers.md
+++ b/src/aicad/skills/building-mechanisms/resources/numbers.md
@@ -31,3 +31,5 @@
 | NEMA 17-40 torque | 0.48N·m holding, rotor 57g·cm², pull-out 0.69 of holding at 300rpm (24V) | MOONS MS17 catalogue 2013, https://devel.lulzbot.com/retail_parts/Moons_Motor_KT-MT0003/MS17-series.pdf |
 | a stepper's inertia ratio | at most 10 open loop (30 closed loop) | Oriental Motor Technical Reference F-3 to F-5, https://www.orientalmotor.com/products/pdfs/F_TecRef/TecRefAll.pdf |
 | a pen and its holder | at most 45g on a servo pen lift; no rubber bands | Evil Mad Scientist, https://www.evilmadscientist.com/?p=28109 |
+| an M3 heat-set insert's pull-out | 1.17kN in PETG, 1.4kN in PLA, as printed (divided by the safety factor, x0.8 a week's creep) | CNC Kitchen's pull-out tests, typical (aicad help structure) |
+| a GT2 belt's pull on its wraps | twice its span tension: 89N for a 6mm belt at Gates' general 44.5N | Gates Light Power & Precision Drive Design Manual, Table 8, https://www.gates.com/content/dam/documents-library/catalogs/light-power-and-precision-manual.pdf |
--- a/src/aicad/skills/designing-for-fdm/SKILL.md
+++ b/src/aicad/skills/designing-for-fdm/SKILL.md
@@ -14,8 +14,8 @@
 ## Check
 
 - [ ] orientation: The docstring says which face lies on the bed and why (the load along the layers, a flat face down, no support); the part is modelled that way up, or its class's print_direction (else the project's [fdm] print_direction) says how it prints.
-- [ ] layers: A part that bends, hooks, clamps or flexes has the bend in the layers' plane (a hook, a clip or a bracket prints on its side), and the build has no load-across-layers warning; the lint reads a load's direction, not the bending it causes, so the docstring's orientation is the evidence for a bend.
-- [ ] bed-face: The face on the bed is flat and large enough to hold the part down, and no other feature reaches below it (a render along the print direction shows it).
+- [ ] layers: A part that bends, hooks, clamps or flexes has the bend in the layers' plane (a hook, a clip or a bracket prints on its side), and the build has no load-across-layers warning; the lint reads a load's direction, not the bending it causes, so the docstring's orientation is the evidence for a bend; a tab or lug that bends across its layers is the classic printed failure: holds() checks it (about half the strength in them, aicad help structure).
+- [ ] bed-face: The face on the bed is flat and large enough to hold the part down, and no other feature reaches below it (a render along the print direction shows it); a part larger than the bed is cut with fdm.split (half-lap seams, aicad help fdm), not shrunk.
 - [ ] overhangs: No face faces down more than 45deg from vertical (no potential-overhang warning): a ledge gets a 45deg chamfer or cone under it, or the part is turned; no allow() for it.
 - [ ] round-tops: A hole or round underside in a wall that stands upright in the print is round only up to [fdm] max_round_top (5mm, typical) across; a wider one has a teardrop or pointed top, 45deg sides pointing up the print direction (a connector's opening too).
 - [ ] bridges: A flat roof (a bridge) spans about 10mm or less (typical) and is the only overhang allowed, by allow("potential-overhang", on=<its feature>) with its span in the reason, never a whole-part allow; a pointed top or a cone replaces it where the shape allows. Not applicable without a flat roof.
@@ -110,7 +110,7 @@
 
 ## Resources
 
-- `resources/decisions.md`: orientation, overhangs, holes, bridges, walls and ribs, hollows, snaps, materials, and the fdm settings in aicad.
+- `resources/decisions.md`: orientation, overhangs, holes, bridges, walls and ribs, hollows, snaps, materials, strength across the layers, splitting a part larger than the bed, and the fdm settings in aicad.
 - `resources/numbers.md`: the rules of thumb, with sources.
 - `resources/sounds-like.md`: a user's words about a print, and the rule they point to.
 - `example/`: a phone stand printed on its side, with a teardrop cable hole.
--- a/src/aicad/skills/designing-for-fdm/resources/decisions.md
+++ b/src/aicad/skills/designing-for-fdm/resources/decisions.md
@@ -169,6 +169,23 @@
 - **PETG**: tougher, for snaps, clips, hooks, warm or outdoor use.
 - **Nylon (PA)**: for snaps used many times.
 
+## Strength across the layers
+A printed part holds about half its in-plane strength across its layers (bond tests 0.3 to 0.55; ABS and ASA without
+an enclosure 0.3). Orient a part so its bending runs in the layers: a tower that bends under a belt prints on its
+side, a tab that a screw pulls lies in the bed's plane. holds() reads each member and tab along or across its part's
+print direction; a part touching a motor runs near 50C, where PETG keeps about half and PLA nothing (ABS or ASA
+there). `aicad help structure` has the allowables and their sources.
+
+## Larger than the bed: fdm.split
+A plate longer than the bed is cut into pieces joined by half-laps, each piece its own printed part:
+
+    self.base = fdm.split(BasePlate(), at=[xyz(x=0 * mm)], seam="lap", screws=M3_FLAT, pitch=30 * mm)
+
+The overlap is three times the plate's thickness; the screws run through the upper ply into nut traps in the lower;
+odd pieces print upside down so every tongue lies on the bed. A seam is a weak joint: its lever is half the plate's
+thickness, so put it where the moment is small (away from a belt loop's towers), or bridge it with a rib; holds()
+names "the couple across this seam" (aicad help fdm).
+
 ## In aicad
 
 - `process = "fdm"` in `[project]` (or on a part's class) turns on the fdm
--- a/src/aicad/skills/designing-for-fdm/resources/numbers.md
+++ b/src/aicad/skills/designing-for-fdm/resources/numbers.md
@@ -35,6 +35,9 @@
 | helical gear's helix angle | up to 30deg, 45deg as a herringbone, typical | aicad's rule (the G2a research: JLC3DP's 25deg and 20 to 30deg are blog claims) |
 | worm lead angle | 3deg or more printed axis-vertical, typical | aicad's rule (G2a) |
 | worm module | 1mm or more | https://wormgear.studio/ |
+| PETG's allowable, sustained | 11.8MPa along the layers, 5.9MPa across (47MPa x 0.5 / 4); at 50C beside a motor x0.52 | Prusament PETG's datasheet, https://www.3dprintergear.com.au/assets/files/technical-data-sheet%20(1).pdf; the composed allowable and its safety factors are typical (a design choice; aicad help structure) |
+| PLA beside a motor | about nothing at 50C (its HDT is 55C): ABS or ASA there | Prusament PLA's HDT, 55C (typical: its 0.45MPa HDT, aicad help materials) |
+| a split's half-lap | an overlap 3 x the plate's thickness, screws about 30mm apart | typical: the E1 research's rule (aicad help fdm) |
 
 Sources:
 - https://www.printables.com/model/567068-wall-hook-strong-print-orientation
```

- [ ] **Step 6: The example's belt loop.** Apply this diff to `examples/plotter_axis/parts/axis.py` (Decision 33: the rods bear on both towers, the towers are screwed down to the board, the bridge is ASA on its side, the mount's `needs-fea` and insert roofs allowed):

```diff
--- a/examples/plotter_axis/parts/axis.py
+++ b/examples/plotter_axis/parts/axis.py
@@ -1,26 +1,31 @@
-"""One X axis of a pen plotter, printed in PETG (G2b's reference example): a NEMA 17 drives a GT2 belt over a 20T
-pulley and a 20T idler; the belt's two ends are clamped in the carriage, which runs on two 8mm rods and four LM8UU
-over 120mm; an SG90 on the carriage lifts the pen, and gravity lowers it. Every bought-in part is an aicad.parts part.
+"""One X axis of a pen plotter, printed in PETG and ASA (G2b's reference example): a NEMA 17 drives a GT2 belt over
+a 20T pulley and a 20T idler; the belt's two ends are clamped in the carriage, which runs on two 8mm rods and four
+LM8UU over 120mm; an SG90 on the carriage lifts the pen, and gravity lowers it. Every bought-in part is an
+aicad.parts part.
 `aicad build parts/axis.py -o travel=60mm` moves the carriage (-60 to 60mm); `-o lift=30deg` lifts the pen (the
 horn turned 30deg up, the sleeve and pen raised by what it lifts: 4.82mm).
 
 Intake (assumed: this is an example): one axis of an A4 pen plotter (a second, crossing it, is the same again), a
 pen and its sleeve (17g) on a carriage; 200mm/s and 2000mm/s² (typical of hobby plotters); a NEMA 17-40
-stepper, a GT2 6mm belt, two 8mm rods and four LM8UU; an SG90 servo; PETG on a 0.4mm nozzle (the motor runs warm);
-M3 and M2 screws.
+stepper, a GT2 6mm belt, two 8mm rods and four LM8UU; an SG90 servo; PETG on a 0.4mm nozzle, ASA for the part on the
+motor (it runs at about 50C, where PETG keeps half its strength); M3 and M2 screws, M3 heat-set inserts.
 Options: a belt (chosen: fast, quiet, and the axis is horizontal, so it need not hold up a load unpowered) or a lead
 screw (slower, it holds a vertical axis: examples/stage); the belt open, its ends clamped in the carriage (chosen:
 Gates' "reciprocating carriage drives") or a closed loop (for shaft-to-shaft drives); the motor and the idler
 outboard of the rods' end blocks (chosen: the rods then pass no motor, and the belt runs above the end blocks) or
 between them (the motor's body then sits in the rods' way); a servo pen lift (chosen: gravity lowers the pen, so the
 servo only lifts) or a solenoid.
-Printing: the end blocks, the idler's mount and slider upright, their horizontal bores teardrops; the motor bridge on
-its plate (its legs upright); the carriage on its -x end, so the LM8UU pockets, the servo's pocket and its pilots
-print upright (the lower pockets' lips, 1.7mm rings, and the clamp slots' far ends and ridges, under 2mm, are short
-bridges, allowed on those features), its sleeve bore a teardrop; the sleeve on its top.
+Printing: the end blocks, the idler's mount and slider upright, their horizontal bores teardrops (the mount's insert
+holes' 4.2mm roofs short bridges, allowed); the motor bridge on its side (print_direction +y: its legs bend in their
+layers under the belt's pull; its pilot a slide bore, a teardrop); the carriage on its -x end, so the LM8UU pockets,
+the servo's pocket and its pilots print upright (the lower pockets' lips, 1.7mm rings, and the clamp slots' far ends
+and ridges, under 2mm, are short bridges, allowed on those features), its sleeve bore a teardrop; the sleeve on its
+top.
 Layout: x along the axis, z up, the base's top at z 0; the rods at y ±20, z 25, free over 200mm between the end
-blocks (x ±100 to ±120); the motor at x -155 under a bridge, the idler at x 150; the belt's plane at z 57 (the
-pulley 3mm up its shaft, so its hub's grub screws clear the bridge's plate).
+blocks (x ±100 to ±120), running on to bear on the motor bridge's inner leg (x -120) and the idler mount's
+pedestal (x 124); the motor at x -155 under a bridge, the idler at x 150, both screwed down to the board from below
+(four M3 each into inserts); the belt's plane at z 57 (the pulley 3mm up its shaft, so its hub's grub screws clear
+the bridge's plate).
 
 building-mechanisms: bought-in (aicad.parts throughout: Nema, Pulley, Idler, Rod, LinearBearing, Servo, ServoHorn,
 Foot; the horn's sizes and the pen are assumed, labelled so; the servo's pocket takes the tabs' 15.9 to 17mm
@@ -28,13 +33,16 @@
 collar); guide-rods (the front rod pressed in the left end block, the rest in slide bores: one fixed, one floating);
 bearing-retention (shouldered press pockets, two from either end of each rod's bore; under seat 12mm); lead-screw
 (none: a belt axis); motor-mount (the nema_motor card: the pilot through the bridge's 5mm plate, four M3x8 through
-it, 3mm into the motor's 4.5mm threads; PETG); stroke (mech.Slide over -60 to 60mm, the bearings, the servo, the
+it, 3mm into the motor's 4.5mm threads; ASA); stroke (mech.Slide over -60 to 60mm, the bearings, the servo, the
 horn, the sleeve and the pen carried, the rods riding: turns re-solves the belt at every step); reach (the motor's
 screws, the pull screw, the servo's tab screws and the sleeve's grub screws, the last two with the carriage at
 travel 0, at=x.to(0 * mm): at 60mm the right end block is in the hand's way; the pulley's grub screws, the pulley
 turned 180deg on its shaft so they face away from the belt's runs); nut-traps (the slider's M3 nut, captive, dropped
-in from the top before the idler goes on); load-path (the carriage rides on its bearings; the motor hangs on its four
-M3, their heads bearing down on the plate: the print is in compression, the threads in the motor's metal); belt (an
+in from the top before the idler goes on); load-path (holds on the belt loop passes: the rods carry the belt's pull
+between the towers at their own height, the board holds the towers down, the loop closes 0.16mm, the worst member at
+x0.17 of its allowable; the mount is a solid block, L/d about 1, its needs-fea allowed; belt_ok's frame rule passes
+with 0.32mm of slack against 24mm of take-up; the carriage rides on its bearings; the motor hangs on its four M3,
+their heads bearing down on the plate: the print is in compression, the threads in the motor's metal); belt (an
 open GT2 belt in two printed tooth clamps on the carriage's tower, 8 teeth each, no screw: the belt is pressed into
 the slots; belt_ok passes: 10 teeth in mesh, 642mm to cut; its tensioner the idler's slider, a Slide locked by the
 M3x25 pull screw, its 12mm of range taking up 24mm of belt against belt_ok's 7.69mm); drive-sizing (drives: 29.4mN·m
@@ -45,7 +53,7 @@
 import math
 
 from aicad import (M2, M3, Angle, Assembly, Box, Cylinder, Datum, Extrude, Holes, Length, Part, Pose, Sketch, deg,
-                   hole, joint, min_wall, mm, no_interference, reach, s, screw_fits, xyz)
+                   M3_HEATSET, Support, hole, holds, joint, min_wall, mm, no_interference, reach, s, screw_fits, xyz)
 from aicad.cards import nema_motor
 from aicad.hole import clamp_pitch_offset
 from aicad.kits import mech
@@ -64,13 +72,19 @@
 
 
 class Base(Part):
-    """A 400 x 100 x 6mm plywood board under z 0 (bought, cut to size): the paper lies on it under the pen."""
+    """A 400 x 100 x 6mm plywood board under z 0 (bought, cut to size): the paper lies on it under the pen; four M3
+    clearance holes under each tower, screwed up from below into the towers' inserts."""
 
     process = "none"
     material = "plywood"
 
     def build(self):
         self.board = Box(400 * mm, 100 * mm, 6 * mm).at(0 * mm, 0 * mm, -6 * mm)
+        self.under = Datum.frame(at=(0 * mm, 0 * mm, -6 * mm), normal="-z")
+        self.bridge_holes = Holes(hole.clearance(M3), at=[xyz(x=MOTOR_X + x, y=y) for x in (-29 * mm, 29 * mm)
+                                                          for y in (-15 * mm, 15 * mm)]).through(self.under)
+        self.mount_holes = Holes(hole.clearance(M3), at=[xyz(x=IDLER_X + 3 * mm + x, y=y) for x in (-20 * mm, 20 * mm)
+                                                         for y in (-15 * mm, 15 * mm)]).through(self.under)
 
 
 class EndBlock(Part):
@@ -136,38 +150,48 @@
 
 
 class MotorBridge(Part):
-    """The motor's bridge (printed upside down, on its plate): a 5mm plate at z 42 to 47 on two legs at x ±29, made to
-    the nema_motor card (the pilot through, four M3 in plain clearance holes from the top into the motor's threads,
-    their heads on the plate); its origin on the motor's axis."""
+    """The motor's bridge (ASA beside the motor, printed on its side so its legs bend in their layers): a 5mm plate at
+    z 42 to 47 on two 12mm legs at x ±29, made to the nema_motor card (the pilot through, a slide bore; four M3 in
+    plain clearance holes from the top into the motor's threads, their heads on the plate); two M3 inserts in each
+    foot for the board's screws; its inner leg bears on the rods' ends. Its origin on the motor's axis."""
 
     process = "fdm"
-    print_direction = (0, 0, -1)
+    material = "asa"
+    print_direction = (0, 1, 0)
 
     def build(self):
-        self.plate = Box(66 * mm, 50 * mm, 5 * mm).at(0 * mm, 0 * mm, 42 * mm)
-        self.legs = Box(8 * mm, 50 * mm, 42 * mm).at_each([Pose(x, 0 * mm, 0 * mm) for x in (-29 * mm, 29 * mm)])
-        self.pilot = Holes(MOTOR.pilot_hole(), at=[xyz(x=0 * mm, y=0 * mm)]).through(self.plate.top)
+        self.plate = Box(70 * mm, 50 * mm, 5 * mm).at(0 * mm, 0 * mm, 42 * mm)
+        self.legs = Box(12 * mm, 50 * mm, 42 * mm).at_each([Pose(x, 0 * mm, 0 * mm) for x in (-29 * mm, 29 * mm)])
+        self.pilot = Holes(hole.bore(22 * mm, fit="slide"), at=[xyz(x=0 * mm, y=0 * mm)]).through(self.plate.top)
         self.screws = Holes(hole.clearance(M3), at=[xyz(x=u, y=v) for u, v in MOTOR.pattern()]).through(self.plate.top)
         self.seat = Datum.frame(at=(0 * mm, 0 * mm, 42 * mm), normal="-z")
         self.port("motor", self.seat)
         self.follows(MOTOR, pilot=self.pilot, holes=self.screws)
+        self.feet = Datum.frame(at=(0 * mm, 0 * mm, 0 * mm), normal="-z")
+        self.inserts = Holes(hole.insert(M3_HEATSET), at=[xyz(x=x, y=y) for x in (-29 * mm, 29 * mm)
+                                                          for y in (-15 * mm, 15 * mm)]).through(self.feet)
 
     def checks(self):
         yield min_wall()
 
 
 class IdlerMount(Part):
-    """The idler's mount: a pedestal up to the slider, two rails the slider runs between (0.2mm a side) and a 6mm lug
-    7mm past the slider's end, the M3 pull screw through it; its origin under the idler's axis."""
+    """The idler's mount: a pedestal up to the slider (50mm wide, so the rods' ends bear on it), two rails the slider
+    runs between (0.2mm a side) and a 6mm lug 7mm past the slider's end, the M3 pull screw through it; four M3 inserts
+    in its base for the board's screws; its origin under the idler's axis."""
 
     process = "fdm"
 
     def build(self):
-        self.pedestal = Box(58 * mm, 30 * mm, SLIDER_Z).at(3 * mm, 0 * mm, 0 * mm)
+        self.pedestal = Box(58 * mm, 50 * mm, SLIDER_Z).at(3 * mm, 0 * mm, 0 * mm)
         self.rails = Box(52 * mm, 4.6 * mm, 10 * mm).at_each([Pose(0 * mm, y, SLIDER_Z) for y in (-12.5 * mm,
                                                                                                 12.5 * mm)])
         self.lug = Box(6 * mm, 30 * mm, 13 * mm).at(28 * mm, 0 * mm, SLIDER_Z)
         self.pull = Holes(hole.clearance(M3), at=[xyz(y=0 * mm, z=SLIDER_Z + 5 * mm)]).through(self.lug.right)
+        self.feet = Datum.frame(at=(0 * mm, 0 * mm, 0 * mm), normal="-z")
+        self.inserts = Holes(hole.insert(M3_HEATSET), at=[xyz(x=3 * mm + x, y=y) for x in (-20 * mm, 20 * mm)
+                                                          for y in (-15 * mm, 15 * mm)]).through(self.feet)
+        self.allow("potential-overhang", on=self.inserts, reason="the insert holes' 4.2mm roofs: short bridges")
 
     def checks(self):
         yield min_wall()
@@ -235,7 +259,7 @@
                                             for y in (-40 * mm, 40 * mm)])
         self.left_end = FixedEnd().at(-END_X - 10 * mm, 0 * mm, 0 * mm)
         self.right_end = EndBlock().at(END_X + 10 * mm, 0 * mm, 0 * mm)
-        self.rods = Rod(8 * mm, length=2 * END_X + 40 * mm).at(0 * mm, 0 * mm, 0 * mm, axis="+x").at_each(
+        self.rods = Rod(8 * mm, length=244 * mm).at(0 * mm, 0 * mm, 0 * mm, axis="+x").at_each(
             [Pose(-END_X - 20 * mm, y, ROD_Z) for y in (-ROD_Y, ROD_Y)])
         self.bridge = MotorBridge().at(MOTOR_X, 0 * mm, 0 * mm)
         self.motor = Nema(17, 40 * mm)
@@ -258,6 +282,8 @@
         joint(self.servo.shaft, self.horn.hub, turn=self.lift)
         self.sleeve = PenSleeve().at(t, 0 * mm, self.raised())
         self.pen = Pen().at(t, 0 * mm, self.raised())
+        self.allow("needs-fea", reason="the idler's mount is a solid block (L/d about 1): no beam to read, and the "
+                                       "frame round it holds")
 
     def raised(self) -> Length:
         """How far the horn's arm, at `lift`, has raised the sleeve: its far top corner (12mm out, 2.1mm up) past the
@@ -290,6 +316,11 @@
         yield reach(self.servo.tab_holes, at=x.to(0 * mm))
         yield reach([self.sleeve.grub_a, self.sleeve.grub_b], at=x.to(0 * mm))
         yield reach([self.pulley.grub_a, self.pulley.grub_b])
+        yield holds(self.bridge, self.rods, self.mount, loads=self.belt, supports=Support(self.base))
+        yield screw_fits(M3, 12 * mm, through=self.base.bridge_holes, into=self.bridge.inserts)
+        yield screw_fits(M3, 12 * mm, through=self.base.mount_holes, into=self.mount.inserts)
+        yield reach(self.base.bridge_holes)
+        yield reach(self.base.mount_holes)
         yield no_interference(self.motor, self.bridge)
         yield no_interference(self.slider, self.mount)
         yield no_interference(self.servo, self.carriage)
```

If the build disagrees with a number here (a stress, the slack), adjust that number so every check passes, and say so in the docstring and the commit.

- [ ] **Step 7: Run them to see them pass.**

Run: `uv run pytest tests/test_e1_discovery.py tests/skills/test_e1_recipes.py tests/test_plotter_axis.py tests/test_skills.py tests/skills/test_g2b_recipes.py tests/skills/test_d1_recipes.py tests/test_reference.py tests/test_d1_discovery.py tests/test_cli.py tests/test_mcp.py tests/test_mcp_skills.py -q`
Expected: all pass.

- [ ] **Step 8: Commit.**

```bash
git add src/aicad/structure/help.py src/aicad/structure/__init__.py src/aicad/cli.py src/aicad/mcp_server.py \
  src/aicad/skills/building-mechanisms src/aicad/skills/designing-for-fdm examples/plotter_axis/parts/axis.py README.md \
  tests/test_e1_discovery.py tests/skills/test_e1_recipes.py tests/skills/recipes.py tests/test_plotter_axis.py
git commit -m "E1 Task 11: aicad help structure (a worked tower and base), the skills' load-path, layers and bed-face items, a stiff belt loop recipe, holds on plotter_axis' belt loop, the README

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

---
### Task 12: The after-probe, the comparison, the review, the suite and the close (controller-run)

**Files:**
- Create: `docs/superpowers/practice/plotter-probe-after2/BRIEF.md`, `docs/superpowers/practice/plotter-probe-after2/project/` (the session's work), `docs/superpowers/practice/plotter-probe-after2/project/REPORT.md` (the session's report, then the controller's comparison).
- Modify: the E1 spec (`docs/superpowers/specs/2026-10-11-aicad-e1-frame-strength-design.md`: its status and an `## Outcome` section), `docs/superpowers/roadmap-backcast-cnc-router.md` (an E1 row after G2b's done row, :909), main spec `docs/superpowers/specs/2026-09-26-aicad-design.md` §10 (an E1 row after G2b's :1282; "**Milestone E1: done**" and "**Milestone E1 carry-overs:**" after G2b's carry-overs, :1611).

- [ ] **Step 1: The brief.** `BRIEF.md`: the G2b after-probe's brief (`docs/superpowers/practice/plotter-probe-after/BRIEF.md`) word for word, its working directory changed to `docs/superpowers/practice/plotter-probe-after2/project/`. Create `project/project.toml` with `[project]` `process = "fdm"` and `material = "petg"` only, and an empty `project/parts/`.
- [ ] **Step 2: One session.** Dispatch one fresh agent (the G2b after-probe's model) with only the brief and the checkout at the E1 head: nothing about the spec, this plan or what changed. Its working directory is the project; it may use the CLI, `aicad help`, the skills, the catalog and the README. Tell it: if writing `REPORT.md` is refused, return the report as text in its final message (the controller saves it). Keep its tool-call count, its commands and its build times (cold, warm) for the report. If it ends without a plotter that builds, record that; do not rescue it.
- [ ] **Step 3: Compare.** Append to `REPORT.md` a section "Against the G2b after-probe":
  - a table of the G2b after-probe's 16 stuck points (`docs/superpowers/practice/plotter-probe-after/project/REPORT.md` §2), each marked gone, reduced or remaining, with the evidence (its code, its commands); those spec §8 left out (a parameter-range check, kinematic option comparison, wiring) marked "out of scope";
  - the new stuck points;
  - spec §9 criterion 4, item by item: does it check its frame with `holds` and type no force the model has (its code: any `Load` with a belt's or a weight's number in it); does its frame hold its belt tension (no "folds", `belt_ok`'s frame rule passing); does it split its base with `fdm.split`; its tool calls against about 75; its stuck points against 16;
  - its checks and build time against the G2b after-probe's 167 and 55s (cold `turns`: Task 10's 50.5s to 33.4s on the same model);
  - the G2b after-probe's failed commands (§3) that recur.

  No scoring.
- [ ] **Step 4: Review and the suite.**
  - The final whole-branch review (opus) against the spec and this plan; each fix committed with its tests.
  - Then one full suite, the only one in this milestone: `uv run pytest -q` (about 20 minutes, a little more for this milestone's tests); expect all to pass. Run nothing else meanwhile; sweep stray python processes of your own afterwards (`pgrep -fl python`).
  - Before the suite, if `master` has moved since `e1` branched, merge `master` into `e1` first and run the suite on that.
- [ ] **Step 5: Close.**
  - The E1 spec: `**Status:** done (<date>, branch e1)` and an `## Outcome` section in G2b's form: how it was built (tasks, reviews, the after-probe); the changes made during the build and review, grouped (data, sections and members, loads and supports, joints, the frame rule, splitting, reach and turns, help and skills), including this plan's Decisions that changed the spec: 1 materials' data in a table of its own, 4 the lower across-layer share, 5 infill as an effective section, 11 the member axis along the load's travel, 18 given supports hold balanced cases, 21 three more warning codes, 25 the slack Σ F·δ / T for "2 × closing", 26 `fdm.split` on one axis or both in one call (a piece not split again; Fix C2) and pins uncounted, 30 bands' faces whole instead of cached rigid faces, 32 the skills folded, 33 the example screwed down; the criteria (the table below, with the after-probe's numbers); the research's hand numbers against the model's (Measured 1); the carry-overs.
  - The roadmap: after G2b's row, `| **E1** Frame strength for printed machines (done <date>) | **done.** printed materials' stiffness and strength by orientation and their composed allowables ([fdm] walls/infill/safety, service_temp); holds(): a load path as a frame of members sliced from the real solids, loads from the model (belt tension, weight, drives' peaks, Load), joints rigid and pinned, stresses along or across the layers, joints' and tabs' capacity, validity (needs FEA, folds, struts); screw_fits(load=); belt_ok's frame rule; fdm.split; reach(without=, at=any_of); a cold turns faster; aicad help structure and fdm | the **pen plotter** again: <calls> tool calls against about 75, <n> stuck points against 16, its frame checked with no force typed | G2b | M | new (2026-10-11) |`.
  - Main spec §10: a row after G2b's: `| **E1 Frame strength for printed machines** | docs/superpowers/specs/2026-10-11-aicad-e1-frame-strength-design.md: printed allowables, holds() as a frame model with bounds and validity, loads from the model, joint capacity, screw_fits(load=), belt_ok's frame rule, fdm.split, reach(without=), aicad help structure | an agent designs a printed machine whose frame holds its belts, and is told where it folds. **Done** (<date>; "Milestone E1: done", below) |`; "**Milestone E1: done**" after G2b's carry-overs, in G2b's form (what shipped as bullets, then the after-probe in one paragraph); and "**Milestone E1 carry-overs:**" (what the review and the after-probe left: at least plates beyond Roark's, a part's second slicing axis (an L's other leg), seam test data, printed joints' measured stiffness).
- [ ] **Step 6: Commit and merge:**

```bash
git add docs/superpowers/practice/plotter-probe-after2/ docs/superpowers/specs/2026-10-11-aicad-e1-frame-strength-design.md \
  docs/superpowers/roadmap-backcast-cnc-router.md docs/superpowers/specs/2026-09-26-aicad-design.md
git commit -m "E1 close: the plotter after-probe (report against the G2b after-probe), the spec's Outcome, the roadmap and Milestone E1: done

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
git checkout master && git merge --no-ff e1 -m "Merge E1: frame strength for printed machines

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

  Never push.

## Success criteria → their tests or evidence

| Spec §9 | Where |
|---|---|
| 1. PETG E, in-plane and across-layer strength from the datasheet table | Task 1 `tests/structure/test_materials.py::test_petg_from_the_datasheet_table` |
| 1. The PETG sustained allowable, about 12MPa along and 6 across | Task 1 `test_materials.py::test_the_petg_sustained_allowable_is_about_12_along_and_6_across` (11.75, 5.875) |
| 1. A rectangle's J (Roark) | Task 2 `tests/structure/test_sections.py::test_a_rectangles_j_by_roark` |
| 1. A cantilever's tip against PL³/3EI + shear within 1% | Task 3 `tests/structure/test_frame.py` (the solver); Task 7 `tests/structure/test_holds.py::test_a_cantilevers_tip_is_pl3_over_3ei_plus_shear_within_1_percent` (the whole check, sliced from a real Box) |
| 1. The M3 insert's pull-out, 1.17kN in PETG; preload T/(K·d) at 1N·m | Task 6 `tests/structure/test_joints.py::test_the_m3_insert_holds_1_17kn_in_petg_and_preload_is_t_over_kd` |
| 2. The probe's base: `holds` on the X belt loop fails "folds", naming the base and the seam; with the X rods bearing on both towers it passes | Task 7 `tests/structure/test_probe_frame.py::test_the_probes_base_folds_under_its_x_belt`, `::test_with_the_rods_bearing_on_both_towers_it_holds` (the strutted fixture also stands the motor bridge on foot blocks: Measured 1) |
| 2. A stubby block says "not a beam: needs FEA" | Task 7 `test_holds.py::test_a_stubby_block_is_not_a_beam` |
| 2. A tab bending across its layers fails where the same tab in its layers passes | Task 7 `test_holds.py::test_a_tab_across_its_layers_fails_where_the_same_tab_in_them_passes` |
| 2. `belt_ok`'s frame rule reports the reachable tension | Task 8 `tests/structure/test_belt_frame.py::test_the_probes_frame_lets_the_tensioner_reach_only_a_few_newtons`, `::test_the_strutted_frame_keeps_its_tension` |
| 2. `fdm.split` makes pieces that each fit the bed, and a seam's couple is checked | Task 9 `tests/structure/test_split.py::test_the_pieces_fit_the_bed_and_the_seam_screws_fit`, `::test_holds_takes_the_seam_as_a_joint_and_names_its_couple` |
| 2. `reach(without=)` passes with the cover off | Task 10 `tests/reach/test_e1_reach.py::test_the_cover_blocks_and_without_it_passes` |
| 3. `aicad help structure`, the skills' items, `help materials` with the strength table | Task 11 `tests/test_e1_discovery.py` (all of it); Task 1 `test_materials.py::test_help_materials_has_the_strength_table` |
| 4. The after-probe | Task 12 `plotter-probe-after2/project/REPORT.md` |

## Self-review

- **Spec coverage.**
  - §1 materials: E, σ along and across with the lower share governing, compressive strength, HDT/Tg, creep, μ; `[fdm] walls`, `infill`, `safety`; `service_temp` and `printed-near-heat`; `help materials`' table: Task 1 (Decisions 1 to 7), the warning in Task 7.
  - §2 loads and supports: generated loads (belts with `tension=`, weight, drives' peaks), `Load` by kind, `Support`s and the defaults, carrying through what joins: Task 5 (Decisions 16 to 18); joints from the assembly (screws, contacts, press fits, `joint()`): Task 4 (Decision 13).
  - §3 the frame model: slicing the real solid, members as beams, the direct stiffness method, both bounds, the verdict, validity (L/d, Saint-Venant, plates past t/2, large deflection), the record: Tasks 2, 3, 4, 7 (Decisions 8 to 21); the belt's frame rule: Task 8 (Decision 25).
  - §4 joints: pull-out, prying, the torque cap, bearing, slip, capacity unknown; `screw_fits(load=)`: Task 6 (Decisions 22 to 24); `holds` hands each joint its forces: Task 7.
  - §5 `fdm.split`: lap, dovetail, pins; each piece against the build volume (an ordinary part's lint); the seam a joint whose lever is its plies' spacing, "the couple across this seam", "no seam test data: screws and bearing only"; `aicad help fdm`'s seam section: Task 9 (Decisions 26, 27), its couple read in Task 7.
  - §6 `reach(without=)`, `at=any_of`, the cold `turns` cost: Task 10 (Decisions 28 to 30).
  - §7 `aicad help structure` and its MCP resource, the skills, the codes (`bad-load` Task 5, `structure-unsolved` Task 7, `printed-near-heat` Task 7, and Decision 34's three more), the example: Tasks 5, 6, 7, 11.
  - §8 out of scope: nothing here meshes, analyses plates beyond Roark's deflection limit, buckles beyond Euler/Johnson, runs dynamics or fatigue, or sources wood, sheet or CNC allowables.
  - §9: the table above.
- **Placeholders.** None: every task's code and tests ran green together while planning (Measured, preamble), and the existing test files each task names passed with them. What only a build can settle is named with its rule: Task 11's example ("if the build disagrees with a number here, adjust it so every check passes, and say so"), and Task 12's after-probe.
- **Type consistency.** The same in every task: `Printed(name, e, e_ratio, s_xy, z_ratio, bond, k_across, s_c, hdt, tg, creep, mu)`, `Allowable(value, strength, k_orient, k_infill, k_temp, sf, along)`, `Capacity(pull, source, strip, cap, cap_source, note)`; `Section(area, centre, normal, i1, i2, e1, e2, j, kind, area_eff, i1_eff, i2_eff, edge, holes, S, S_eff, hole_edge)`; `Beam`, `Tie(i, j, frame, held, one_way, arm, tag)`, `Frame`, `Solution(u, beam_ends, tie_forces, reactions, released)`, `Unsolved(mode)`; `Screw`, `Contact`, `Touch`, `Jointed`, `Link`, `Graph`; `Group`, `MemberBeam`, `Member` (`.length .start .nearest .attach`); `Load(port, force, *, moment, kind)`, `Support(target, kind)`, `Holds(path, loads, supports, deflection)`; `Force`, `Carried`, `Held`; `Joint(a, b, screws, point, frame, pattern, contact, lap, lever, nodes, edge, plies)` (`.held .name`), `Model` (`.tied`); `Case`, `Station`, `Reading`, `JointReading`, `Path`; `Share`, `Rating`; `Seam`, `Split`; `AnyOf`; the codes `bad-load`, `structure-unsolved`, `fixity-decides`, `needs-fea`, `capacity-unknown`, `printed-near-heat`.
