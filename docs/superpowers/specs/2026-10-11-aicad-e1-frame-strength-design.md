# E1: Frame strength for printed machines

**Status:** done (2026-10-11, branch e1). Approved 2026-10-11. Claude chose this milestone under the user's standing instruction to own the product ("i want you to own the product more"), toward the plotter north star (agreed 2026-10-10). The decisions below rest on:
- **The probe:** `docs/superpowers/practice/plotter-probe-after/project/REPORT.md`, the G2b after-probe. It is a moving-bed pen plotter with 167 checks, and its top stuck points are frame stiffness, insert pull-out, splitting a large printed piece, and reaching a screw "with the cover off".
- **The research:** `docs/superpowers/research/reports/Frame strength for printed machines.md` and its notes:
  - `printed_material_properties.md`;
  - `joints_in_printed_parts.md`;
  - `stiffness_without_fea.md`.

**Roadmap:** a new slice, E1, after G2b. It is the first of the roadmap's engineering checks (M8b, "loads, sections, first checks"), sized for printed machines.

## Why

The probe's plotter passed every check aicad has, and it would not work. The research worked its frame by hand, from the probe's own geometry:
- **The X belt's 89N pull** (2 × Gates' 44.5N) loops from the motor tower, through the base tiles and both half-lap seams, to the idler tower.
- **The towers are fine**, with 0.3–1.4mm of sway.
- **The base folds.** It carries 89N × 136mm ≈ 12 N·m. Linear theory closes the tower tops by about 54mm, beyond its own validity. So the tensioner can't take the belt above about 10N per span.
- **The half-lap seams' 5mm lever** turns that moment into about 800N per M3 screw, near its bearing limit and far over its slip limit.
- **The motor bridge's tabs bend across their print layers** at 8–29 MPa, against about 6 MPa allowable for a sustained load.
- **The probe's own estimate of M3 insert strength was 4–8x too low.** It recalled 150–300N; the measured figure is about 1.2kN in PETG.

None of this is exotic engineering. It is beams, sections, joints and allowables, and the agent did the arithmetic by hand, wrongly. aicad already knows:
- the geometry;
- each part's material and print direction;
- the joints between parts;
- the belt's tension;
- the moving masses.

What it lacks is material strength, a way to turn parts into a load path, and checks that read stress against what a print can carry.

## Principles

- **Loads come from the model.** A belt's tension, a motor's drive force and the parts' weight are generated from `mech.Belt`, `drives` and `mass`. The agent declares only external loads, such as a pen pressing or a hand pushing.
- **A frame model, not FEA.** Parts on a load path become beam members. Their section properties are computed by slicing the real solid. The frame is solved by the direct stiffness method. Every answer reports its validity: where a member is too stubby, a point lies within a joint's Saint-Venant zone, or a plate deflects past half its thickness, the check says "outside the beam model: needs FEA" rather than a number it can't stand behind.
- **Bounds, not false precision.** Support and joint fixity are uncertain, so stiffness is reported as fixed and pinned bounds, and a verdict holds only when both bounds pass, or it names which assumption decides it.
- **Printed parts are weak across layers.** Each member's stress is resolved against the part's `print_direction`. Across-layer stress is judged against the across-layer allowable, which is roughly 0.3–0.55 of in-plane strength from bond tests.
- **Sourced or labelled,** as before. Safety factors are design choices, labelled as such and overridable, never presented as standards.

## 1. Printed materials (`aicad.process`)

`MATERIALS` entries gain mechanical data for printed specimens, from maker datasheets and labelled, for PLA, PETG, ABS, ASA and PA (dry and wet):
- **stiffness:** E (in-plane, and the across-layer ratio);
- **strength:** tensile strength in-plane, across layers (both the datasheet value and the bond-test value, with the lower governing by default), and compressive;
- **temperatures:** HDT and Tg;
- **creep:** 7-day clamp loss (PLA 3.3%, PETG 11.5%; Amza 2021).

Then:
- **The allowable** = in-plane strength × orientation factor × infill factor × temperature factor ÷ safety factor. The factors come from the research's table. The safety factor defaults to 2.5 for short loads and 4 for sustained ones (belt tension, weight), labelled "design choice"; `[fdm] safety = ` overrides it.
- **Infill and walls.** `[fdm] walls = 3` (count) and `infill = 0.4` are new keys, with the research's shell-plus-core estimate of effective section properties: walls carry bending; infill scales core stiffness by the ASA infill curve, labelled.
- **Temperature.** `Part.service_temp` (default 25°C; a part touching a stepper's body warns at 40–60°C) applies the temperature factor. Above HDT minus a margin it warns `printed-near-heat` (allowable, with the research's caveat: PLA next to a motor is a known failure).
- **Help.** `help materials` gains the table, with each value's source and specimen recipe.

## 2. Loads and supports (`aicad.structure`)

A new pure package, `aicad.structure`.

**Loads** (`Load(port, force, *, moment=None, kind="sustained"|"short")`) come from:
- **belts:** each `mech.Belt` gives its spans' tension (Gates' general by default, or `tension=`) at its wraps' and clamps' ports, as sustained loads;
- **drives:** each `drives` check's peak force at the carriage, short: the thrust rule's peak, m·a + friction + the weight along an off-level slide less any counterbalance (either way) + its `force=` along the slide *(R1 batch 4: it was m·a + friction)*;
- **gravity:** every part's weight at its centre of mass, sustained (gravity is the built root's −z);
- **the agent's own:** `Load(self.pen.tip, 2*N, kind="short")` for anything external.

**Supports:** `Support(port_or_part, "fixed"|"pinned"|"feet")`. A part on `Foot`s (G2b) is supported at each foot by default.

**Joints** come from the assembly. Every `joint()`, `screw_fits` pair and `Holes` stack between two parts on a path is a connection. Its fixity is "rigid" or "pinned" for the bounds, and its capacity comes from §4.

## 3. The frame model and `holds()`

```python
yield holds(self.x_motor_tower, self.base, self.x_idler_tower,   # the load path, in order
            loads=self.x_belt, deflection=0.5*mm)                  # or loads=all (default)
```

**Members.** Each part on the path becomes one or more beam members between its connection points: its joints to the next part and its load points. Along each member the solid is sliced at about 10 stations. Each slice gives:
- A, centroid, I_yy, I_zz (`BRepGProp`, exact for the slice);
- J (Roark's rectangle, thin-walled open Σbt³/3, or Bredt closed; the slice is classified solid, open or closed);
- the wall/infill reduction from §1.

A member's properties vary along it, and its stiffness is integrated.

**Solve.** A 3D direct-stiffness frame solve (numpy, Timoshenko members), run twice: joints rigid (the upper bound on stiffness) and joints pinned where physically possible (the lower bound).

**Results**, per load case:
- the deflection at each load port and the relative closing of each belt's wraps;
- each member's peak normal and shear stress, resolved against its part's print direction, and its utilisation against the allowable;
- each joint's forces (axial, shear, moment), handed to the joint checks of §4.

**Validity, per member and reported:**
- **L/d.** Plain above 5; between 2 and 5 with Timoshenko shear and "approximate"; below 2, "not a beam: needs FEA" for that member, and the verdict says which member.
- **The Saint-Venant zone.** Stresses within one section depth of a joint or load are not reported as beam stresses; the joint check covers them.
- **Notches.** Holes and sharp re-entrant corners in a member apply Peterson's Kt, with the research's caveat (underpredicts by about 24% at shoulder fillets), or flag "unrecognised notch".
- **Large deflection.** Deflection over 10% of a member's length, or a plate past half its thickness, gives "outside small-deflection theory". The verdict is then a failure ("folds") without a number, as with the probe's base.

**Verdicts:**
- **Fail:** any member over its allowable (in either bound), any joint over capacity (§4), deflection over `deflection=` when given, or the large-deflection breakdown.
- **Warn:** the bounds straddle a limit (the verdict depends on joint fixity, and the check names the joint), or a member falls outside the beam model.
- **Info:** the margins.
- **The record** gives each member's section, the formula used, the stress, the allowable and its factors, with sources.

**Belt tension reachability.** `belt_ok` (G2b) gains a `frame` rule. When its belt's wraps sit on parts that `holds` can model, it solves the closing under the target tension. It fails if 2 × closing exceeds the tensioner's take-up ("the frame closes Xmm under 44.5N: the tensioner reaches only YN"). This is the probe's failure mode.

## 4. Joints that carry load

`screw_fits(..., load=)` and the joint forces from `holds` check each fastener:
- **Pull-out:**
  - inserts: M3 ≈ 1.2kN in PETG and 1.4–1.8kN in PLA (CNC Kitchen), with PEM moulded values for M4–M6 labelled "moulded, ×0.7–0.8 for prints" (SPIROL);
  - direct screws: M3 1.16–1.39kN;
  - nut traps: 1.63kN bottom-loaded, 0.84kN side-loaded (PETG);
  - each ÷ the safety factor.
- **Prying:** at a tab, from the joint moment.
- **Torque cap,** reported for the user: inserts about 1.5 N·m (M3, PLA/PETG); direct screws about 0.5 N·m (they strip at about 1); nut traps about 1 N·m. These are labelled as the research's proposals.
- **Bearing:** the head or nut against compressive strength (78 MPa PLA, 66 MPa PETG) over its area.
- **Slip:**
  - preload is T/(K·d), reduced by the 7-day creep loss;
  - friction is labelled "typical, against steel"; no printed-on-printed figure exists;
  - shear beyond slip must be carried by bearing on the bolt, which is then the bearing check.

`holds` hands each joint its forces. A joint that `screw_fits` doesn't cover, such as a press fit or glue, is reported "capacity unknown" (a warning).

## 5. Splitting a part: `fdm.split`

```python
self.base = fdm.split(BasePlate(), at=[xyz(x=0*mm)], seam="lap", screws=M3, pitch=30*mm)
```

**What it does.** It cuts a part too large for the bed (`exceeds-build-volume` names it) along the given planes into pieces, each its own printed part:
- `seam="lap"` gives a half-lap of `overlap=` (default 3 × thickness) with a row of screws into nut traps or inserts;
- `"dovetail"` gives keyed tongues (printed, glued and screwed);
- `"pins"` gives dowel holes plus screws.

**Checks.**
- Each piece is checked against the build volume.
- `holds` treats each seam as a joint with the seam's own compliance and capacity. Its lever arm is the overlap's thickness. This is the probe's failure: a 5mm lever under 12 N·m.
- The seam is reported as "the couple across this seam".
- Seam strength has almost no test data, so its capacity is the fasteners' (§4) plus bearing, labelled "no seam test data: screws and bearing only".

**Help.** `aicad help fdm` gains a seam section.

## 6. Smaller items folded in

- **`reach(..., without=[self.cover])`** checks with parts removed (the probe's "cover off"), and **`at=any_of([...])`** checks reachable in at least one pose.
- **Cold `turns` time.** The probe's 55s was 51s of `turns` (distance queries 27s, face splitting 20s). Find the face-splitting cost and cut it: cache split faces per unit across steps, since a rigid unit's faces don't change.

## 7. Messages, help and skills

- **`aicad help structure`** (MCP `aicad://reference/structure`) covers:
  - loads, supports, paths and members;
  - the bounds;
  - validity and "needs FEA";
  - allowables and their factors;
  - joints;
  - a worked tower-and-base example.
- **`building-mechanisms`'** frame item becomes `holds` on each belt loop and on the heaviest load path, with the belt's `frame` rule. A recipe covers a stiff belt loop: the load path at belt height, the rods bearing on both towers, and ribs.
- **`designing-for-fdm`** gains `split` and the across-layer rule. A tab or lug that bends across its layers is the classic printed failure, so the skill says to orient the print so loads run in the layers.
- **Error codes:**
  - `bad-load` (error, at the line): a load on no port, a path that isn't connected, a support on nothing.
  - `structure-unsolved` (error): a mechanism, not a structure (a singular frame), naming the free motion.
  - `printed-near-heat` (warning, allowable).
- **The example.** `examples/plotter_axis` (G2b) gets `holds` on its belt loop.

## 8. Out of scope

- **Analysis beyond the frame model:**
  - FEA (meshing, solid elements): the model says "needs FEA" instead;
  - plate and shell analysis beyond Roark's plate formulas for flat printed panels;
  - buckling beyond Euler/Johnson struts and the local wall formula, reported as checks inside `holds`;
  - dynamics, resonance and fatigue (fatigue is noted from the research's 10% PLA endurance figure, not checked).
- **Long-term behaviour:** creep beyond the 7-day clamp-loss data; long-term creep is labelled unknown.
- **Other processes:** CNC, sheet metal and wood structures. The frame model is process-agnostic, but only printed allowables are sourced here; steel rods and extrusions use E and yield from their parts.
- **Other probe gaps:** a parameter-range check, kinematic option comparison, wiring.

## 9. Success criteria

1. **Unit tests pin the sourced numbers and formulas:**
   - PETG E, in-plane and across-layer strength from the datasheet table;
   - the allowable for PETG sustained (about 12 MPa along layers, about 6 across);
   - a rectangle's J (Roark);
   - a cantilever's tip deflection against PL³/3EI + shear within 1%;
   - the M3 insert pull-out (1.17kN PETG);
   - preload T/(K·d) at 1 N·m.
2. **Real models:**
   - the probe's plotter base: `holds` on the X belt loop fails "folds" and names the base and the seam; with the X rods bearing on both towers, it passes;
   - a stubby block says "not a beam: needs FEA";
   - a tab bending across its layers fails where the same tab in its layers passes;
   - `belt_ok`'s `frame` rule reports the reachable tension;
   - `fdm.split` makes pieces that each fit the bed, and a seam's couple is checked;
   - `reach(without=)` passes with the cover off.
3. **Discovery:** `aicad help structure`, the skills' items, `help materials` with the strength table.
4. **The after-probe** (the plotter brief again, a fresh agent):
   - checks its frame with `holds` and types no force by hand;
   - designs a frame that holds its belt tension (no folding base);
   - splits its base with `fdm.split`;
   - needs no more calls than the G2b after-probe (about 75);
   - has fewer stuck points than its 16.

## Decisions

- **A frame model, not FEA.** At this scale, members slender enough for beam theory are the norm: towers, rods, rails, tabs. The research shows hand formulas are within a few percent for slender beams. FEA would add meshing, a solver dependency and much slower checks, for parts that are mostly beams. The model reports where it stops being valid, which is what an agent needs to decide what to change.
- **Bounds from joint fixity,** because printed joints' compliance is unpublished (the research's biggest gap). Reporting both bounds is honest; picking one would hide the uncertainty.
- **Loads are generated, not typed.** The probe typed nothing and guessed the frame was fine. Generating belt tension and weight from the model makes the check run on what is actually built.
- **The across-layer allowable is the bond-test value by default** (lower than datasheets' "Z" figures, which test on-edge specimens), because the probe's real geometry (CNC Kitchen's hooks) fails at 0.3–0.55 of in-plane.
- **Safety factors are labelled design choices,** defaulting to 2.5 short and 4 sustained (the research found no published convention for printed parts). They can be overridden per project.
- **`fdm.split` is in scope** because the probe's base, the part that fails, is a split part. Its seams are where the load path breaks, so splitting and checking belong together.

## Outcome

E1 was built in 11 planned tasks from master `683a00d`, each reviewed. Review findings were fixed in batched rounds:
- **A:** geometry, graph and solver;
- **B:** frame model, joints, loads and labels;
- **C1 and C2:** structure and joints; split and reach.

Then came an after-probe on the plotter brief, a final whole-branch review, and one final fix round. Two follow-up sessions the user ran from fixers' suggestions were merged into the branch: open-section J read round the wall, and a screw tip running into a part. The ledger is `.superpowers/sdd/progress.md`.

**How the frame model ended up** (changes from §3, made during review):
- **Contacts and laps:**
  - a contact is tied at its patch's corners;
  - a screwed lap is one composite section when joints are rigid;
  - with joints pinned, a lap's own patch bears at its centre, and a screwed non-lap patch bears at two points on its screw line.
- **Lap couples are lower bounds.** The corner-bearing lever is the longest possible, so a lap's printed couple is a lower bound, and a lap's twist is read from the whole seam. Both assumptions are stated in the code.
- **Solver:**
  - an active-set loop re-engages one-way contacts;
  - constraint rank is counted against the constraint rows;
  - a 1e-6 rounding cutoff stops contact cycling;
  - a run that never converges is reported.
- **Sections:**
  - Bredt's J reads ∮ds/t round the wall;
  - an open wall's J is read round its outline (within 2–10% of a Prandtl finite-difference reference);
  - an annulus's core is analytic, because OCCT-048 means `MakeOffset` refuses concentric and square-tube slices.
- **Members and joints:**
  - screws pair by axis, overlapping span and head side;
  - press fits are kept beside planar contacts;
  - hole splits rejoin across stations;
  - station inertia turns into the member's frame;
  - screws in nested sub-assemblies count;
  - a screw counterbored down a tall part is a joint.
- **Joint ratings:**
  - preload is capped at pull-out and bearing, with a week's creep;
  - torque caps are per size where sourced, and otherwise `capacity-unknown`;
  - pull and shear are checked together, by an interaction labelled as derived;
  - head bearing creeps under sustained load;
  - a tab is rated on its net pull, pried only where the moment lifts its side. That is a deliberate deviation from the final review's 157N figure, which the fixer showed double-counted the patch's bearing;
  - a new `screw-protrudes` warning, and a tip running into another part fails.
- **Supports.** `Support(<part off the path>)` holds the path at its screw groups and rates them. Default supports (parts on feet) don't rate their screws yet.
- **Verdict policy against §3.** A member, joint or fold that fails in either bound fails, naming the bound. `fixity-decides` warns only when the pinned bound alone is a mechanism or misses `deflection=`. This is stricter than §3's "warn when the bounds straddle a limit". A mechanism message lists the members, joints and supports found, and names the fix.
- **Messages and labels.** Every allowable names its terms' sources; metals have their own text. Records give each member's section and formula. Labels were corrected for:
  - metals (assumed, not from the research);
  - ABS/ASA "HDT" (CNC Kitchen's hook-test temperature);
  - clamp-left factors (derived from Amza 2021).
- **`belt_ok`'s frame rule.** The reachable tension is labelled a linear estimate, with the belt's stretch counted, and fold is checked on either bound.
- **`fdm.split`:**
  - both axes in one call (pieces `name_i_j`), and re-splitting is refused, because some piece would print a tongue in the air;
  - a plate too thin for a screw that stays inside it is refused, naming the thickness;
  - seams too close together or too near an end are refused;
  - dovetail sockets are cut into the right piece;
  - inserts go in from the lapped face;
  - the cache is keyed per piece.
- **`reach`:**
  - `without=` cannot remove a target's holder;
  - `at=any_of(...)` names each pose's blocker;
  - belt bands keep whole faces, so a cold build of the G2b plotter drops from 55s to 38s.
- **`aicad test`.** `__main_part__ = None` marks a helper module to skip.

**The probe's frame against the research's hand calculation** (tests/structure/test_probe_frame.py):

| quantity | research | `holds` |
|---|---|---|
| seam moment | 12.1 N·m | 12.1 N·m |
| seam couple / per screw | 2.4kN / 807N | 2.34kN / 780N (pinned; a lower bound) |
| bridge tabs | 8–29 MPa | 28.8 MPa pinned, 14.2 rigid |
| closing | ~54mm (plates alone) | 102mm rigid, 164mm pinned (adds the seams' and feet's give) |
| tensioner reach | "near 10N" | 5.19N a span (3.24N pinned), a linear estimate |
| with the strut | passes | passes, closes 0.076–0.151mm; `printed-near-heat` on the PETG bridge |

**Criteria**
1. **Sourced numbers and formulas.** Pinned by `tests/structure`: test_materials, test_sections, test_frame, test_joints.
2. **Real models.** Pinned by `tests/structure`: test_probe_frame, test_holds, test_tabs, test_belt_frame, test_split, test_supports, test_laps; and by `tests/reach/test_e1_reach.py`.
3. **Discovery.** `tests/test_e1_discovery.py` covers `aicad help structure`, `help fdm`, `help materials` and the skills.
4. **After-probe.** The report is `docs/superpowers/practice/plotter-probe-after2/project/REPORT.md`:
   - **The frame holds:** a fresh agent's plotter passes `holds` and `belt_ok`'s frame rule on both axes (worst member x0.50, wraps close 0.11–0.15mm). The G2b after-probe's frame had folded.
   - **Loads:** no force was typed by hand.
   - **Splitting:** `fdm.split` was not exercised, because the base was bought.
   - **Stuck points:** 14, against 16.
   - **Tool calls: not met.** About 140 against about 75. About a third went to `holds()` reporting mechanisms without saying what it had found, which was fixed before merge.

**Carry-overs**
- **Checks name only direct children,** so two axes have to be built flat (the probe's stuck point 1).
- **Structure model:**
  - a sliding-bearing joint (a rod in a slide bore, LM8UU on a rod) for `holds`;
  - default supports' screws are not rated;
  - modal, racking and plate-on-supports checks.
- **Reach:** a desk or floor plane.
- **Parts and fits:**
  - a tee-nut part and plywood pull-out;
  - `screw_fits` through a bought part's bore;
  - a pen-range holder and a tip-position check;
  - cables and limit switches.
- **Design support:** comparing kinematic options.
- **Housekeeping:**
  - an assembly-wide `needs-fea` allow in `examples/plotter_axis`;
  - the StiffLoop recipe's noisy "left off the path".
- **Joint and tab model:**
  - the nut-trap wall over the nut is named, not rated (no sourced punch-through);
  - tab records of about 2e-7 MPa;
  - a template with `print_direction` (0,0,−1) under `fdm.split`.
- **The rest** are in `.superpowers/sdd/e1-final-review.md` (Minor: carry over).

