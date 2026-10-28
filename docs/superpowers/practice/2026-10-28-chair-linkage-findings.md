# Folding camp chair: status and findings

One of the five test objects Daniel asked for on 2026-10-27 ("i would do all of them again"): a folding camp chair (`examples/chair`), picked to stress parts that move together as a linkage that changes shape. That means solving a closed loop at any pose, checking the fold's clearances over its whole travel, animating it (the roadmap's open X1 carry-over), and loading the open chair.

The chair is a four-bar in welded steel tube. The front legs and back are one bent tube a side, and they are the ground link. The rear legs pivot where they cross the front legs. The seat turns on a tab in front of the back. A strut joins a tab on the rear legs to the seat rail. It has a sewn canvas seat and back, and M8 bolts at the pivots. It folds 86.6deg, until the rear legs lie along the front legs and the seat lies along the back.

The chair builds with all 49 checks passing and no warning:
- **Fold sweep:** every pair of links stays clear over the whole fold, the closest pair 12.3mm apart (the front legs and the rear legs' stretcher, folded).
- **Load cases:** three, each held by the stop under the seat.
- **Welds:** 10.
- **Bolts:** each of the 16 sits in its holes.
- **Mass:** 7.0kg.

The full build with checks takes about 3.5 minutes on the 4-CPU cloud box, and the fold sweep is 194s of it.

## What aicad gained for it

- **`mech.Linkage`, a planar linkage** (`kits/mech/linkage.py`).
  - **Links and pins.** Links are child parts or sub-assemblies, each built at drive 0 in its own frame. They are joined by `mech.Pin(name, a, pa, b, pb, d=, bolt=)` into closed loops.
  - **The drive.** One pin is the drive. The range must run through 0, and `at=` is the pose the chair is built in.
  - **Solving.** It solves every link's (u, v, turn) at any drive angle by Newton's method on the loops' closure. The turn columns are scaled by the linkage's size so the conditioning reads a toggle, not units. It follows the solve from 0 in steps of at most 2deg, halving a step that jumps or fails, so it keeps to the branch it was built on.
  - **Refusals.** It refuses, as `bad-linkage` at the line and naming the fix:
    - the wrong degrees of freedom (3(links - 1) = 2 pins + 1);
    - pins that don't meet at drive 0;
    - a range that leaves out 0;
    - a pose where the loops lock (a toggle) or don't close.
  - **`lk.place()`** places every link at its pose.
  - **Queries.** `pose`, `point`, `pin_point`, `world` and `to(angle)` (for `reach(at=)`).
  - **Moving with a link.** Bolts and `carried=` parts move with their link. `rides=` pairs touch by design (a stop and what it bears on).
- **`mech.turns(self, lk)`.**
  - **What it sweeps.** It sweeps every pair of parts on two different links, and each moving part against the still ones, continuously from one end of the range to the other.
  - **Skipped pairs.** A pin's bolt is not swept against the link it turns in, since that motion is a turn about the bolt's own axis.
  - **A new motion kind for the kernel**, `checks.Planar`: a turn about the plane's normal, then a shift.
  - **Bisecting between steps.** The kernel bisects between steps using a bound from `Linkage.rates()`: each link's fastest turn and the speed of its frame's origin, with a 1.25 margin.
  - **Quick proof for side-by-side pairs.** Two parts whose boxes, seen along the normal, are apart by more than the clearance are proved apart at once: a linkage's layers never meet, whatever the pose. That is how the chair's 279 pairs come down to 36 swept.
- **`mech.stands(lk, loads=, feet=, stops=)`**, the statics of one pose (`kits/mech/stands.py`).
  - **The model.**
    - Every link is a rigid body in the plane, and each pin is two unknowns.
    - A stop (`mech.Stop`) is one unknown, and it only pushes.
    - The floor under each foot is a push and a grip.
  - **The one spare unknown.** A chair on two feet has one unknown more than the equations: how the feet share the grip. The solve takes each foot's grip in proportion to its push, which is the least grip ratio that holds it. It works from a null-space solve (Gauss-Jordan elimination, then a weighted least-squares fit along the null space). The first version, a KKT system with tiny weights on the pins, gave the wrong share: its pin weights were not negligible beside the grip's.
  - **Checks:**
    - held (or "not held", naming the way the drive turns);
    - each stop pushing;
    - on its feet;
    - grip against `friction` (default 0.3). `friction=None` means the feet are blocked against floor stops, as EN 1728's rig blocks a chair's feet for its back test: then each foot's grip is reported, not checked;
    - members: each link's in-plane `weld.tube`s as beams between the forces on them, the left and right sharing, the most M/Z + N/A against yield / 1.1;
    - pins in shear (an 8.8 bolt's 0.6 f_ub / 1.25) and in bearing on each tube wall (1.5 f_y), from EN 1993-1-8.
- **Pose animation, `aicad render --animate MOTION [--frames N]`** (`kernel/animate.py`, also the MCP render tool's `animate=` and `frames=`). This closes X1's carry-over.
  - **What it writes.** It writes one animated GIF a view, `<part>-animate-<view>.gif`, moving the build through a motion port's range and back.
  - **Which motions.** It takes a `Slide`, a `Swing` or a `Linkage` exported with `self.port("folding", lk)`. Several, separated by commas, move together.
  - **Cost.** Each frame moves the built solids rigidly, as a sweep's step does. No part is rebuilt and no check runs. Each body is meshed once and the mesh placed per frame, and the camera fits the box all the frames fill, so it holds still. The chair's two 46-frame GIFs take 11s.
- **`bad-linkage`** joins the diagnostic codes, and the gears guide, the mech kit's reference, `aicad render`'s help and the CLI guide document it all.
- **Tests:**
  - `tests/mech/test_linkage.py` (23 tests): the solve, the branch, `planar` against the solve, `rates` as a bound, the refusals, a built four-bar swept clear and one whose crank hits a post, a built pose measured, the GIF, the CLI, and `stands` with and without a stop, blocked feet, the grip shared by push, a stop that would pull, and bad arguments.
  - Hypothesis fuzz in `tests/mech/test_fuzz_linkage.py`, with `ci` and `fuzz` profiles:
    - Random Grashof crank-rockers against the analytic circle intersection.
    - `planar` landing a link's points on its solved pose.
    - A pose the same however it is reached, and whatever the plane's origin and normal.
    - `stands` linear and in equilibrium.
  - `tests/test_chair.py` (slow).

## Choices made for the chair (no question to Daniel)

- **A four-bar ("director's") side fold.** I picked it over an X-frame "quad" camp chair, whose links move in two planes. `Linkage` is planar, so the quad chair is a spatial linkage and a later step.
- **Linkage synthesis was done outside aicad.** I wrote a script, not anything in the model. It ran a constrained random search for the strut's pins `c` and `d`:
  - **Constraint:** the strut keeps its length folded and open, so the seat lies along the back when the rear legs lie along the front legs.
  - **Ranking:** by the strut's least transmission angle over the fold, which is 30.5deg.
  - **Kept clearance:** `d` stays 50mm clear of the back when folded.
- **Tube sizes came from `stands`.**
  - **First pick:** 7/8 x .049in throughout.
  - **What failed:** the first full build failed members:
    - the front frame at its bend: 257MPa against 227MPa under the seat load;
    - the rear legs at the crossing pin: 313MPa under the seat and back load;
    - then the seat rail at `d`: 257MPa.
  - **What it has now:**
    - the front frame and rear legs: 1 x .065in;
    - the seat rails: 7/8 x .065in;
    - the cross rails and struts: 3/4 x .049in.
- **The open chair is held by a stop.** The rear legs' tops bear under pads welded to the seat rails' fronts. Without it, the seat load needs a grip of 5.5 times the feet's push (the chair slides apart), as the first statics showed. With it, the stop bears 1.22kN.
- **The three load cases are recalled from EN 581-2, EN 12520 and EN 1728, not read from them:**
  - **Seat:** 1300N on the seat.
  - **Seat and back:** 1300N on the seat with 450N back on the back, the feet blocked.
  - **Front edge:** 600N, 60mm in from the front edge (since 2026-10-28 EN 12520's 1300N, 100mm in: `2026-10-28-standards-check-round-two.md`).

## Where aicad fell short (findings)

1. **No spatial linkages.** `Linkage` solves links in one plane. An X-frame camp chair, a scissor lift that also racks, or a car's suspension would need 3D joints (spherical, cylindrical) and a 6-DOF solve per link.
2. **No linkage synthesis.** The chair's geometry came from a script outside the model. aicad can check a linkage but not design one: there is no "make the seat lie along the back when folded" constraint, and no ranking by transmission angle or clearance. A `Linkage.synthesise(...)` for four-bars (two and three positions, Burmester) would have done the chair's hardest step in the model.
3. **No folded-size measure.** Nothing reads how flat it folds. Folded, the chair's box is 468 x 644 x 903mm (open: 508 x 644 x 862mm), because the front frame is bent 28deg at the seat and the folded bundle follows it. A "folds to" check on the folded pose (its thickness across the frame) would have to be written by hand from `measure ... -o fold=86.6deg`.
4. **Nothing holds the fold at either end.**
   - **Open:** a stop holds it under load (statics only). The sweep skips the stop pads against the rear legs as a `rides` pair over the whole range, so a pad that hit a rear leg partway through the fold would go unseen. A `rides` pair should be swept everywhere except near the pose where it bears.
   - **Folded:** no latch or strap holds it; the range just ends where the rear legs line up with the front legs.
5. **The statics leave things out.**
   - **Self-weight.** `stands` takes no self-weight, so on the front edge case the rear foot keeps only 12.8N (it is close to tipping), but the chair's own 7kg isn't counted.
   - **The canvas.** The canvas's pull between the rails isn't modelled. A real sling bends the rails inward, a large load on a camp chair.
   - **Off-centre loads.** A load off the middle isn't modelled either, and both sides always share equally.
   - **Failure modes.** Buckling, fatigue and a tube's local crushing at a pin are not checked.
   - **The cross rails.** They are not loaded at all.
6. **The pivot tabs are outside the weld kit and every check.**
   - **No joint for them.** The weld kit has no joint for a plate tab welded to a tube's side. The tabs are fitted with `Cut(tab, by=tube)` (a fishmouth), and `weld.checks` neither sees their welds nor says whether they touch.
   - **No strength check.** `stands`' bearing check reads tube walls, not tabs. The seat's tab had to shrink to 16mm wide to clear its rail, leaving 3.8mm round an 8.4mm hole. Nothing checked that edge distance: the hole-edge lint reads `Holes` features, and a tab's hole is cut by a `Tool`.
   - **The wrong process.** Like the bike's dropouts, a laser-cut tab reads as `cnc`, and its `cnc-stock` info names aluminium plate.
7. **The pivot bolts are hand-modelled.** The pivots are plain cylinders (shank, head, nut and a spacer sleeve), not catalogue hardware.
   - **No catalogue parts.** aicad's catalogue has bolts for tapped and clearance holes, but no pivot fastener (a shoulder bolt, a Chicago screw, a rivet), washers in a stack, or a spacer sleeve.
   - **No grip-length check.** The 3mm gaps between the layers are washers' room, not modelled washers. Nothing checks a bolt's length against its grip.
8. **The canvas is a flat panel.** No textile process, no sling hanging between rails, no hems wrapped round them. The panels stop short of the bolts' heads. A sewn part's cut pattern would be its fab output, the way a flat pattern is a sheet part's.
9. **The sweep is the build's cost.** `turns` takes 194s of the 3.5-minute build, for 36 swept pairs over 13 steps and their bisection. Every pair of tubes on two links is a pair, and all of them move. The sweep's pass message also counts the pairs proved apart along the normal under "their moved boxes more than 1mm apart", which is right in effect but names the wrong reason.
10. **Animation is rigid and a GIF only.**
    - **Not re-solved per frame:** cables and belts, or a follower.
    - **Missing camera features:** no MP4 or WebM, no camera path, no labels or a pose readout in the frame.
    - **A large file:** the chair's 46-frame 800x600 GIF is about 1MB.
11. **A parameter and a port can't share a name.** I couldn't call the port `fold` alongside the `fold` parameter: they share one namespace, so the port is `folding`.
12. **What the chair still lacks:** foot caps or glides (the legs' ends are open tube), the washers, a strap or latch to hold it folded, armrests, the canvas's sewing pattern, and a fab pack run. Its welds would go into `welds.md` and its tabs onto drawings, but neither was run here.

## OpenCascade

No new OCCT issue. Block 280-289 is unused.

## Renders

In `/mnt/project-files/renders/chair/`:
- **Open views:** iso, side (`front`: looking along +y), front (`right`) and top, at 1600x1200.
- **Folded views (`-o fold=86.6deg`):** iso and side.
- **The fold animated:** a side GIF and an iso GIF, 24 poses each way.

## Follow-up: assemblies and build order (plan rev 2 item 2, 2026-10-28)

Finding 4 (open): a `rides` pair is now swept over the whole fold except the run of samples at the range end where it bears (`RigidSweep.bears`), so a stop pad that hit a rear leg partway through would fail. The chair's fold passes so.

## Follow-up: pivot hardware and the grip (hardware spec §2, 2026-10-28)

This closes findings 7 and part of 12. The chair's four pivots are now catalogue hardware:
- **Bolts:** each pivot is an `aicad.parts.Pivot`, an ISO 4014 M8 bolt at 80, 60, 65 and 125mm for pins a, b, c and d.
- **Nuts:** ISO 7040 nylocs.
- **Washers:** ISO 7089 washers fill the 3mm gaps.
- **Sleeves:** cut from 12 x 1.5 tube, on pins b, c and d where a gap is wider than a washer.

`grips(self)` checks all eight from the built geometry, and they pass. ISO 4014's thread window forced the nut washers. A part-threaded bolt's thread has to start inside the nut, yet run two pitches past it, and its plain shank has to clear the last turning layer. No stock length met all three on pins b and c with one washer under the nut, so `nut_washers` packs 2, 3, 3 and 1 on pins a to d.

The sweep found a fault the old stand-in hid. Pin b's bolt, its head inside, put its nut and thread tail into the rear legs' layer, and the legs meet it at 73deg of the fold. Pin b's bolt now goes in from outside: the head is out and the nut in, on the seat's side. `no_interference` and the fold sweep pass with the bolts moving on link a. The BOM now lists:
- the four bolt lengths (2 each, Westfield's M8 stock);
- 8 nylocs;
- 40 washers;
- three sleeve cuts.

`PinRoom` is no longer a bought row, and no bolt is inferred twice.

## Follow-up: mechanisms, round two (plan rev 2 item 7, 2026-10-28)

Spec `docs/superpowers/specs/2026-10-28-aicad-mechanisms-round-two-design.md`.

- Finding 1 (written up, not built): `docs/superpowers/research/2026-10-28-spatial-linkages-and-out-of-plane-flexures.md`.
- Finding 2 (closed): `mech.Linkage.synthesise` finds the strut's pins at import. The seat now folds exactly along the back (98.8deg), and the least transmission angle is 34.6deg against the hand script's 30.5.
- Finding 3 (closed): `mech.folds` reads 174 x 1003 x 644mm folded, against an intake limit of 180mm. The front frame's 28deg bend sets the thickness, not the "about 120mm" the intake assumed.
- Finding 4 (closed): the open stop is a `mech.Catch`, and a bought tube clip on each front leg (`FoldClip`) latches the fold. `mech.holds` checks each catch seats, is swept clear but where it engages, and holds its way.

## Follow-up: more processes (plan rev 2 item 10, 2026-10-28)

Finding 6, its first and third points (fixed): the tabs and stop pads are `process = "cut"` (laser-cut plate, `cut-stock` naming steel plate) and are fitted by `weld.tab(tab, onto=tube)`, a weld-kit joint `weld.checks` checks (touches, one piece, weld length down both sides, dihedral) and `welds.md` lists. The fit is a profile, the tube's outside seen square to the plate, so a laser cuts it: a radial tab meets its tube at 101-103deg each side.
- The front frame's tabs are now 20mm wide, not 24: at 24 their feet reached onto the bend (its tangent 14.8mm up the back), whose curve a profile can't follow.
- The stop pads are 10mm plates square across the seat rails (they were 32mm blocks). Fitting them showed that each pad's top cut only the edge of its rail: it began 3mm outside the rail's middle and its top lay 10.5mm under the axis, so only a 0.7mm sliver of the 7.3mm chord was in it, about 1.5mm of weld. They now begin 6mm inside the rail's middle with their tops 10mm under its axis, which gives 20mm of weld a pad.
- Still open: the tabs' strength (edge distance round the pin hole, bearing), which no check reads.

Finding 8 (fixed, the textile process): the seat and back are `sewn.panel`s (`process = "sewn"`, polyester canvas, a new material at a typical 0.40 g/cm³), each end sewn by `sewn.sleeve` into a sleeve that wraps 270deg round its tube, 1mm clear of it, so `parts-overlap` and the fold sweep stay clean. The seat's sleeves go round its front and back rails; the back's round the two uprights, behind them, as a director's chair's are (the front frame has no lower back rail to sleeve round, and the uprights hold it across the sitter's push). `sewn-stock` gives each panel's fabric, finished and cut size and mass, `sewn-width` a piece wider than the roll (`[sewn] roll_width`, 60in), and the fab pack writes `sewn.md` (sizes, length of roll, how each sleeve and hem is sewn, the fabric to buy) and a 1:1 SVG cut pattern per panel (cut, fold and sewing lines).
- Still open: the canvas still hangs flat (no sag under a sitter, no pull on its tubes in `stands`). The build order does not know that a sleeve round a closed welded frame has to go on before the weld, or be sewn in place round it.
