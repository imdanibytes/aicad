# R1: Router drive parts and the tool tip

**Status:** done 2026-10-13 (see "Outcome" at the end). Approved 2026-10-12. Claude chose this milestone under the user's standing instruction to own the product, after the user adopted the CNC router as the next north star ("yeah agree next north star is the cnc", 2026-10-12). It rests on:
- **The probe:** `docs/superpowers/practice/router-probe/project/REPORT.md`, the router's baseline. It used about 105 calls and passed 120 checks, but every drive part's size was "assumed" and it had 11 stuck points.
- **The research:** `docs/superpowers/research/reports/Router drive parts and tool tip.md`, sourced data and formulas for every part below, with a defaults table for conflicts and gaps.
- **The user's answer on the spindle** (2026-10-12): the spindle is a bought part that slots in, not a modelled drill. It carries a clamping band, a tool axis and a tip, and the cutting force acts at the tip.

## Why

The probe built a moving-table router with SFU1204 ball screws on MGN12H rails, NEMA 23 motors and a 52mm spindle. Its top stuck points, in order:
1. **No bought router parts.** No ball screws or nuts, BK/BF supports, spindle, extrusion, MGN15, drag chain or rated feet. It wrote its own specs, and every size was "assumed".
2. **Bought parts' screw holes can't be checked.** `screw_fits` and `reach` refuse a bare `Holes(d)`, so the BK/BF screws and the 12 motor screws went unchecked. The flange nut is always drawn as M3, whatever its own data says.
3. **`turns` takes exactly two slides, and contact counts as collision.** There was no three-axis sweep, and the tool couldn't touch the spoilboard.
4. **(R2)** `holds` can't model the machine's stiffness path.
5. **(R2)** `reach` can't check with a part removed.
6. **Ball screws are modelled as lead screws.** aicad uses an efficiency of 0.44 where a ball screw's is about 0.9. Nothing models play, the speed limits, or a vertical axis that falls when unpowered.

The research then corrected the probe in three places:
- **The cutter dominates the tip's deflection,** not the drives.
- **The probe's Y rapid fails on 24V** against a measured NEMA 23 curve. aicad passed it only because it borrowed a NEMA 17's curve shape.
- **Cutting forces** are 2–15N in aluminium and 5–50N in wood, MDF and plastics, which a simple model reproduces.

R1 gives the router what G2b gave the plotter: its drive parts as sourced catalog entries with checkable holes, its drives sized against real data, and the tool tip as a first-class port with a force.

**R2** will follow with the tip's deflection through the whole machine (springs in series, carriage and screw stiffness in `holds`, beam torsion), `reach` with a part removed, and CNC lints. It uses the stiffness data R1 puts into the catalog.

## Principles

- **Bought parts are envelopes with sourced data.** A spindle, a router, a ball screw or a rail is drawn as its outside, with its ports, mass and ratings. Its insides are not modelled.
  - Every number names its source.
  - Where makers disagree, the conservative value is the default and the other is noted.
  - Where nothing is published (a trim router's nose length, a spindle's stiffness), the value is a **parameter** the agent must give, or a labelled typical value. It is never a silent guess.
- **Every mounting hole is checkable.** A bought part's holes carry a hole spec naming their screw. An off-ISO hole (the NEMA 23's Ø5.0) says its own diameter. `screw_fits` and `reach` read them as they read a printed part's.
- **The agent states the cut.** aicad estimates the cutting force from the material, the cutter and the cut, and prints the coefficient's source and spread. The agent states which force it designs to. There is no hidden default.

## 1. Hole specs for bought holes

- **`hole.clearance(screw, d=<diameter>)`** gives a clearance hole of a stated diameter: the maker's drawing, such as the NEMA 23's Ø5.0 for M4 or #10. `screw_fits` accepts it when the screw's major diameter fits through, and `reach` reads it like any clearance hole. Counterbores take a stated diameter and depth as well (BK10: Ø6.6, counterbored Ø10.8 × 5 for M6).
- **Spec `screw` fields.** Spec classes whose holes are bare or hard-coded today gain a sourced `screw` field and draw their holes from it: `PillowBlockSpec`, `FlangeNutSpec` (fixing the M3 bug), NEMA 23 (Ø5.0), `BearingBlockSpec`, `ShaftSupportSpec`, `BoardSpec` and `FootSpec`.
- **A custom spec** (the user's own BK block) declares its `screw` the same way. A refusal names the field to add.

## 2. Router parts in `aicad.parts`

Each part comes with sourced data and the research's defaults; each table below is in the research report.

- **Ball screws** (`BallScrewSpec`, `BallScrew`): SFU1204, SFU1605, SFU1610 and SFU2005 (TBI), with Hiwin pitch and root diameters.
  - Ratings: Ca and C0a, where the default for an unbranded nut is the lower published value (5.8kN for a 1204).
  - Accuracy: axial play (0.05mm on a 12mm rolled nut) and the C7 lead error (±50µm per 300mm).
  - Stiffness: the nut's, for R2.
  - **Journal ends are modelled**: the BK/BF and FK/FF ends from THK's J/K/H shapes, with the BK10 end length a parameter (39 by default, 36 on some clones). The screw is no longer one cylinder (probe stuck point 8).
- **Ball nuts** (`BallNutSpec`): the DIN 69051 form B flange. That is 6 holes (Ø4.5 on a Ø32 bolt circle for a 1204) and the flats, with the screw named.
- **End supports:** BK/BF and FK/FF 10/12/15 (THK). Each has:
  - its envelope and centre height;
  - counterbored holes with their screw;
  - the bearing pair's rating and permissible axial load;
  - its stiffness (BK10: 3.1kN, 65N/µm).
- **Couplers:** Misumi slit, Oldham and jaw couplers sized for NEMA 23 to a screw end, with rated torque and torsional stiffness.
- **Linear guides:**
  - MGN9/12/15 and HGR15/20 rails and carriages (Hiwin): dimensions, C and C0, MR, MP and MY, preload class and radial stiffness (MGN12H: 63N/µm at Z0).
  - The rail screw's thread comes from the catalog and its length from its engagement, which settles the M3×8 versus M3×10 conflict.
  - MGN15 and HGR are new; MGN9/12 gain their ratings.
- **Spindles and routers as tools.** A spindle or router (`ToolSpec`, `Spindle`) carries:
  - a **clamp** band (diameter and length) as a port;
  - a **tool axis** and a **tip** port;
  - its mass, power and rpm range.
  - **Models:** the 52/65/80mm DC and VFD spindles with ER11/16/20, the Makita RT0701C (65mm), the DeWalt DWP611 (69mm) and the Kress 800 FME (43mm, the only one with a drawing).
  - **Where a maker publishes no nose length, it is a parameter.**
  - **Collet and cutter:** an ER collet and nut (REGO-FIX) and a cutter (`EndMill`: shank, diameter, flutes, flute length, overall length) set the tip from the stickout.
  - **Refusals:** a shank outside the collet's range (an 8mm shank in ER11) is refused.
- **Aluminium T-slot extrusion** (`Extrusion(profile, length)`): Misumi HFS5 2020–4080 and HFS6 3030/3060, each with:
  - its slot width;
  - A, Ix and Iy;
  - J (item's and Bosch's open-section values, labelled);
  - mass per metre;
  - the end tap.
  - **Fasteners:** T-nuts per slot, and corner brackets with Misumi's allowable loads.
  - **In `holds`, an extrusion member uses its catalog section,** not a slice. A slice would read its centre bore as a closed section and overstate its torsion stiffness by orders of magnitude.
- **NEMA 23:**
  - its interface (Novanta);
  - holding torque and rotor inertia for the listed models;
  - **pull-out curves at 24, 45 and 75V** (Novanta, read to about ±10%, labelled as such).
  - A motor with a **brake** is a variant with its holding torque (typical).
- **Drag chains** (igus series 08, and a generic 10×15 R18):
  - inner and outer section, pitch, bend radius, and bend height and clearance;
  - **length from the stroke**, L = S/2 + K, with the fixed point at the stroke's centre;
  - a `DragChain` placed on a slide, whose loop moves at half the slide's travel in `turns` (like G2b's per-step belt).
    Batch 7: drawn whole (its lower run on its tray, `tray=`, the bend, its upper run to its moving end) and re-solved at
    every step of `turns`, one slide, several or a Train, as the belt is.
- **Rated feet:**
  - Sorbothane feet and M6/M8 rubber mounts, each with a load window.
  - A foot without one (3M Bumpon) says so.
  - `feet_ok(self)` divides the machine's weight over its feet and checks each foot against its window.

## 3. The ball-screw drive

- **`mech.BallScrewPair(screw, nut)`** works wherever `LeadScrewPair` does: in `Train`, in `turns` and as a `Slide`'s drive. Its efficiency comes from the lead angle and the ball friction (Hiwin): about 0.9 forward, with its own reverse value.
- **`drives` on a ball or lead screw now reports and checks:**
  - **Speed:**
    - the **critical speed** from the supports' end fixity (BK fixed with BF supported, and so on), at 80%;
    - the **DN limit** for a rolled screw (50k by default);
    - the drive fails above either, naming the limit.
  - **Thrust:**
    - **buckling** under the peak thrust, with the same end fixity;
    - the **stall thrust**, the motor's holding torque turned into force, against the support's permissible axial load and the coupler's rated torque. This is the crash case: a NEMA 23 at 2.26N·m pushes about 3.2kN into a BK10 rated 3.1kN.
  - **Back-driving** on a vertical or inclined axis:
    - The load's back-driving torque at the motor is compared with what holds it unpowered: a brake, a counterbalance (`counter=`), or a self-locking lead screw.
    - If nothing holds it, the warning is **`backdrives`**: "the Z carriage falls when unpowered: 20mN·m back-drives the screw; add a brake or a counterbalance".
    - A self-locking lead screw passes, with its condition shown.
  - **Accuracy** is reported, not checked: the play and the lead error.
  - **The supply:** `drives(..., supply=48*V)` reads the motor's pull-out curve at that voltage. A curve the motor doesn't have is refused. The NEMA 17 curves stay at 24V.
  - **An external force:** `drives(..., load=<Load or force>)` adds a cutting force's component along the axis to the drive force.

## 4. The tool tip and the cut

- **`cutting_force(material, cutter, fz=, ap=, ae=)`** returns the mean tangential force and its components: along the feed, across the feed, and axial (the slot averages in the research). It also returns the coefficient used, with its source and spread.
  - Coefficients: Kienzle's for 6061 (kc1.1 350N/mm², mc 0.25), and unit power for hardwood and plastics (270) and softwood and MDF (90).
  - HDPE (150) and the plastics' grouping are labelled assumed.
  - It is capped by the spindle's power at the tip: F ≤ ηP/vc.
- **The cutting load** is an ordinary `Load` on the tool's tip port. It feeds `drives` now and R2's stiffness check later.
- **Three-axis travel.** `turns(self, [x, y, z])` sweeps N slides: each alone, and their box, with line spacing per pair as G2b's rectangle has. *(Batch 5, overriding plan Decision 29's product lattice with the last slide continuous, which missed what a sweep of some of the slides found and changed with the list's order: a pair several slides move is swept along each of them in turn, on the product of the others' lines with where each is built among them.)* *(Batch 6 and 7: two slides are swept the same way, each in turn, not by G2b's rectangle of lines, which was unsound; the slides of a box are square to each other; two carriages on one rail, slides along one axis, are swept along their motion relative to each other, not refused.)*
  - **`allow=[(cutter, spoilboard, depth)]`** lets a cutter enter a sacrificial part up to a depth, so the tool can touch and plunge into the spoilboard.
  - Every other contact is still a collision.
- **`covers(tip, area, by=[slides])`** checks that a tip reaches a rectangle (a face, or two xyz corners) over its slides' ranges, naming the shortfall on each side. The router's working area and the plotter's sheet are both this check, which was a hand-written `check()` in both probes.

## 5. Showcase and help

- **`examples/router`** is a desktop router with a moving table:
  - one ball-screw `Stage` class placed three times, Z nested in X;
  - 6061 `cnc` plates;
  - MGN12H carriages, SFU1204 screws on BK10/BF10, and NEMA 23 motors at 48V;
  - a 52mm ER11 spindle with a 6mm cutter;
  - a spoilboard, a drag chain on X, and rated feet.

  It passes:
  - `turns` over the three axes with the cutter allowed into the spoilboard;
  - `covers` on the 300 × 300 area;
  - `drives` on each axis with a stated cutting force, and Z held by a brake or a counterbalance;
  - `screw_fits` and `reach` on every bought part's screws;
  - `feet_ok`;
  - and it builds clean.
- **Help:**
  - `aicad help cutting`: the tool tip, `cutting_force`, its coefficients and design points (10, 25–30 and 50N), and `covers`;
  - the ball-screw section in the drives help;
  - the catalog's new kinds.
- **The `building-mechanisms` skill** gains a router section: ball screws versus belts, rails, a Z that back-drives, the stated cut, and a pointer to the example.
- **The `machining-parts` skill** points to `out/machine/` STEP.

## 6. Out of scope (R2 and later)

- **R2:** the tool-tip deflection through the machine.
  - springs in series, rail carriage and screw stiffness in `holds`, extrusion torsion, and plates;
  - `reach` with a part removed;
  - CNC lints (inside-corner radii, cutter reach, stock size);
  - chatter as a first-mode estimate.
- **Not planned:** a modelled spindle (bearings, motor), G-code and CAM, closed-loop motors, and rack and pinion.

## 7. Success criteria

1. **Units:**
   - **Data:** each new spec's values match the research's tables, pinned.
   - **Holes:** every bought part's mounting holes pass `screw_fits` with their named screw and are read by `reach`. The flange nut's holes follow its data.
   - **The ball-screw drive** reproduces the research's worked numbers:
     - critical speed 7,302rpm for a 12mm screw at 450mm, fixed and supported (Batch 7, audit m2: the 7,302rpm is on Hiwin's 9.792 root; R1 uses the research defaults table's 9.7 typical root for the clone, which gives 7,233rpm and 4.37kN over 450mm.);
     - a DN ceiling of about 4,082rpm for a rolled 1204;
     - buckling of about 4.5kN;
     - back-drive torque of about 20mN·m for a 3.5kg Z on a 1204;
     - the stall thrust of 3.2kN against the BK10's 3.1kN.
   - **`cutting_force`** reproduces the research's table (2.4, 9, 13, 17, 26 and 35N) and the Sienci maple slot (F̄t ≈ 36N).
   - **Supply voltage:** the probe's Y rapid (110mN·m at 1,500rpm) fails on a NEMA 23 at 24V and passes at 48V.
2. **Real models:**
   - `examples/router` builds clean with the checks above.
   - `turns` over three slides matches the three pairwise sweeps where they overlap.
   - `covers` names a shortfall.
   - An extrusion in `holds` reads its catalog J.
3. **Discovery:** `aicad catalog` finds every new kind; the help covers the cut, the tip and ball screws; a refusal names what to add.
4. **The after-probe:** a fresh agent on the router brief:
   - uses catalog parts for every bought drive part (no "assumed" sizes for screws, supports, rails, the spindle or extrusion);
   - checks every bought part's screws;
   - sizes its drives with a stated cutting force and handles Z back-driving;
   - sweeps all three axes;
   - needs fewer than about 105 tool calls and has fewer than 11 stuck points.

## Decisions

- **Parts before stiffness.** The stiffness check (R2) needs the rails', screws' and supports' stiffness, and the cutter's geometry, from sourced data. Building the parts first means R2 reads data instead of guessing it. This is the G2b-then-E1 order the plotter took.
- **A stated hole diameter, not a new hole kind.** `hole.clearance(screw, d=)` keeps one clearance concept: the hole is for that screw, at the maker's size. A separate "bought hole" kind would split `screw_fits` and `reach` for no gain.
- **Extrusions use catalog sections in `holds`.** Slicing the profile would read its centre bore as closed (Bredt), and the research shows torsion governs an extrusion gantry. A wrong J there is a false pass on the one thing that matters.
- **No default cutting force.** The research's spread is large: wood coefficients miss by 40–100%. An estimator that prints its band, plus a force the agent states, is honest; a hidden default is not.
- **Nose lengths are parameters.** No maker publishes where a trim router's or a hobby spindle's collet nut sits. A wrong default would move the tip, and with it every Z check.

## Outcome

R1 was built from master `f69e0d34`: 12 planned tasks (each reviewed) and 10 review-fix batches, 166 commits. Review findings were fixed in batches as the tasks landed (1-6). Then an exhaustive audit (31 agents; 1 critical, 13 important), a fact-check of the research against its sources (224 of 226 numbers confirmed), a final whole-branch review (18 agents; 13 important), three independent after-probes, and a fuzz backfill each fed a batch (7-10). The user ran one task session that merged into the branch (render and export `--part`/`--highlight` paths). The ledger is `.superpowers/sdd/progress.md`; the batches' lists and reviews are `.superpowers/sdd/r1-*`.

**What shipped** (spec §1-5), with the changes made during review:
- **Stated holes** (`hole.clearance(screw, d=, cbore=)`), and a `screw` field on every bought spec, so every bought part's mounting holes are checked by `screw_fits` and `reach`. Shared helpers draw them (`_maker_holes`, `_screw_hardware`). A head must be at least 1mm wider than a maker's hole and must bear on its counterbore. `screw_fits` screws into groups of holes and T-nuts, pairing by position.
- **Router parts with sourced data:**
  - SFU ball screws with THK's journal ends, DIN 69051 nuts, THK BK/BF/FK/FF units and Misumi couplers;
  - HIWIN rails and blocks with ratings and rigidity by preload class (MGN15 and HGR15/20 new);
  - spindles and trim routers as tools with a clamp, a nut and a tip, ER collets matched to the spindle's nut, and end mills that set the tip from their stickout;
  - Misumi T-slot extrusions, read as their catalog section in `holds`, with T-nuts and brackets (holes on the slot centre);
  - NEMA 23 by model, with pull-out curves by supply and a brake;
  - drag chains, drawn whole (lower run on its tray, bend, upper run) and re-solved at every position;
  - rated feet.
- **`mech.BallScrewPair` and `drives` on a screw drive:**
  - four results: torque, speed (critical speed, DN), thrust (buckling, stall thrust against the support and the coupler) and holding (`backdrives`);
  - `supply=`, `force=` (a force or a Load), `counter=`.
- **Holding:** a counterbalance holds within the guides' friction band of the weight. `counter=` is refused on a level slide, and with no guide friction the warning names a brake.
- **`cutting_force`:** Kienzle for 6061, unit power for wood and plastics. It prints its coefficient's source and spread; no force is ever assumed.
- **`turns` over N slides:**
  - each slide that moves a pair is swept continuously in turn on the others' grid lines, built positions included. This overrides plan Decision 29's lattice, which missed collisions and depended on order. Two slides take the same scheme, which makes G2b's rectangle sound too.
  - `allow=` lets a cutter into a sacrificial part, pattern or sub-assembly up to a depth.
  - Two carriages on one rail are swept along their relative motion.
- **`covers`:** a tip that never reaches the area's plane fails.
- **`feet_ok`.**
- **Help, skills and README:**
  - `aicad help screws` and `aicad help cutting`;
  - the building-mechanisms skill's router step and ball-screw recipe;
  - `examples/router`: one ball-screw stage placed three times, building clean with 156 checks.

**Older behaviour fixed on the way** (found by reviews, the audit or the fuzzers):
- **Sweeps:**
  - G2b's two-slide rectangle was order-dependent and could pass what one slide fails.
  - A ride or `also=` pair could be skipped.
  - A slide moving a sub-assembly didn't move each of its units.
  - A belt keyed a forwarded port by the wrong part.
  - A port owned by an assembly didn't move in sweeps.
  - A belt mounted flipped solved a mirrored path.
- **`holds` (E1):**
  - It skipped stress at supports, load points and beam ends: a false pass. A 60mm 2020 with 1000N read x0.97, truly about x1.55.
  - Fold detection depended on the frame's rotation.
  - It passed vacuously when no load reached its path.
- **`drives`:**
  - It accepted negative or NaN speeds and forces.
  - Friction fell back to a placeholder inside a moved sub-assembly.
- **Other areas:**
  - An exported part lost ports named like the Port's own fields.
  - One refused check stopped every check after it.
  - The default build timeout is now 600s.
  - OCCT-045 turned out to be an aicad bug and is guarded.

**Testing practice:**
- **Fuzz tests are now committed for every area since the kernel** (G2b, E1, A1, R1). They are Hypothesis properties under the repo's `ci` and `fuzz` profiles: 242 tests, about 100s under `ci`.
- **Every OpenCascade catalog entry has a standalone pure-OCP repro test in `tests/occt/`.** It asserts the current wrong behaviour, so it fails when OCCT fixes the bug. There are 46 tests; OCCT-006 has no recorded input, and OCCT-038/039 don't reproduce in raw OCP at 8.0.1.
- **New entry:** OCCT-050, absurd sizes segfault the kernel.

**§7 success criteria:**
1. **Units:** met. The research's worked numbers are pinned:
   - critical speed 7,233rpm on the 9.7mm clone root;
   - DN limit 4,082rpm;
   - buckling 4.37kN;
   - back-drive torque 19.7mN·m;
   - stall thrust 3.24kN against the BK10's 3.1kN;
   - the six cutting forces and the Sienci slot;
   - the Y rapid failing at 24V and passing at 48V.
2. **Real models:** met. `examples/router` builds clean. Three slides match their subsets, `covers` names a shortfall, and an extrusion reads its catalog J.
3. **Discovery:** met.
4. **The after-probe:** partly met. `docs/superpowers/practice/router-probe-after/` holds three independent agents' reports and `COMPARISON.md`.
   - All three took every drive part from the catalog, checked every bought screw, sized drives with a stated cutting force, held Z, and swept all three axes.
   - They used 57, 68 and 62 calls, against about 105.
   - They had 9 to 15 stuck points against 11. The gaps moved up a layer, to stiffness, T-slot frame joints, two-motor gantries and T-slot hardware.

**Carry-overs:**
- **Next milestones:**
  - W1, cable runs (spec drafted: `docs/superpowers/specs/2026-10-13-aicad-w1-cable-runs-design.md`; research and feasibility done);
  - R2, router stiffness (spec drafted: `docs/superpowers/specs/2026-10-13-aicad-r2-router-stiffness-design.md`). It covers the tip's deflection, T-slot joint stiffness, plates and joints, CNC lints, and `reach` with a part removed.
- **A milestone candidate not yet scheduled:** two-motor gantry axes (racking, two screws in step). Both moving-gantry probes hit it.
- **Smaller items:**
  - the T-nut cavity and its slip load;
  - `joint_ok` against a bracket's allowable;
  - maker brake torques;
  - `feet_ok` over the slides' ranges and under a cut;
  - unbranded rails at HIWIN's ratings with no derating;
  - twin NEMA 23 curves scaled by holding torque (optimistic, labelled);
  - `covers` as a rectangle of square slides only;
  - a work-clearance check;
  - spindle clamp grip;
  - the catalog's cutters (no metric end mills) and work-holding.
- **Every review's remaining minors** are in `.superpowers/sdd/r1-minors.md` and the reviews' carry-over sections.
