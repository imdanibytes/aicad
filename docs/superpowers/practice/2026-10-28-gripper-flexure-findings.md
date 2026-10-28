# Printed flexure gripper: status and findings

A generality test after the router and the ten earlier objects: a parallel-jaw gripper for a hobby robot arm whose fingers, guides and drive shuttle are one PETG print with no joint in it (`examples/gripper`). It moves by its leaves bending. Daniel asked for five new objects that touch ground none of the others had; this one aims at a part that moves by bending: flexure stiffness and stress, deflected poses, and the print orientation of the flexures.

It builds with all 14 checks passing at rest, fully open and fully closed:
- the six flex checks on the print;
- six `no_interference` checks between the print, the MG90S servo, its horn, the pin and the servo's printed bracket;
- the bracket's two pilot-wall checks.

The jaws open from 28mm (as printed) to 36mm and close to 19.3mm. A 20mm and a 30mm object are each gripped with the servo stalling on them, at 1.65 and 2.83N a jaw.

![The fingers open, as printed, and closed](/mnt/project-files/renders/gripper/gripper-fingers-poses.png)

## What aicad gained for it

- **A planar compliant-mechanism solver: `aicad.structure.flexure`.**
  - Each leaf is a chain of 12 co-rotational Euler-Bernoulli beams (Crisfield §7.3). So a leaf bends as an elastica: large deflection, its own stretch, and its bodies' turns.
  - Rigid bodies are three dofs each, and a leaf's end nodes ride on them.
  - The drive is a held travel at a body's point. Its Lagrange multiplier is the actuator's force.
  - A `Stop` holds a body's point at a travel (a jaw on an object), and its multiplier is the grip force.
  - Newton's method, load-stepped from the rest pose, step-halving on a miss.
  - A cantilever reads 3EI/L³ at small travel, and the elastica (Bisshopp and Drucker: PL²/EI = 1 and 2) to 0.2%. A parallel guide reads 24EI/L³ and keeps its jaw square.
  - Pure numpy, no new dependency; a solve of the gripper (279 dofs) takes about 0.3s.
- **The flex kit: `aicad.kits.flex`.**
  - The declaration has five parts:
    - `flex.Mechanism(depth=)`;
    - `m.body(name, *sketches, ground=, cuts=)`;
    - `m.leaf(name, a, b, start=, end=, t=, root=)`;
    - `m.drive(body, at=, along=, travel=(lo, hi), force=)`;
    - `m.jaw(name, body, at=, closing=)`.
  - `flex.make(self, m, travel=self.travel)` solves the mechanism at that travel and builds it there:
    - each body is moved and turned;
    - each leaf is drawn as its bent centreline offset either side (B-spline sides), with its root fillets turned with their bodies.
  - So a `Length` param is the pose, and `aicad render -o travel=2.4mm` shows the gripper closed. The print is the rest pose.
  - The features join outward from the ground by leaf, a body's sketches nearest its arriving leaf first. Otherwise the kernel refuses a body not yet touching the part.
  - The kit allows `thin-wall` on each straight leaf (thin by design). A bent leaf's sides are B-splines, which the lint does not read.
- **Six checks: `flex.checks(self, cycles=, grip=, safety=)`** (`aicad.kernel.flexures`). Each reads the travel's two ends and each grip:
  - `flex stress`: each leaf's peak surface stress, its roots' Kt from Pilkey's stepped-flat-bar fit (`flex_rules.kt_root`), under the printed material's short-load allowable along the layers (across them for a leaf whose length runs along the print direction). A sharp root warns `flex-root`.
  - `flex fatigue`: at every surface point, the stress range between the travel's ends and from open to each grip. It is turned to a fully reversed amplitude by Goodman's line and checked under the S-N strength at `cycles`, over 2.
    - Printed PETG's S-N points are Kim and Huang 2021 (tension-tension at R 0.4, 5,400 to 186,000 cycles, turned by Goodman).
    - Another material, or a life past the data, warns `flex-fatigue`.
  - `flex buckling`: each leaf's compression under half its Euler load (held square at both ends).
  - `flex print`:
    - each leaf's depth runs along the print direction (its length along it fails; lying flat warns `flex-layers`);
    - it is at least two whole extrusion lines thick at `[fdm] nozzle` (a part-line warns);
    - every two pieces not joined stand at least 0.4mm (or a nozzle) apart at rest, or they fuse on the bed.
  - `flex clearance`: no two pieces touch at eight poses along the travel or in a grip (OCCT distances between the pieces' faces).
  - `flex drive`: the force the actuator must give along the travel, under its `force=`, and the jaws' gap and each grip. A grip is force-limited: the jaws stop on the object and the drive goes on until it gives its force (it stalls) or reaches its end.
- **`aicad help flex`**, and the warning codes `flex-fatigue`, `flex-layers` and `flex-root` in `diagnostics.ALLOWABLE`.
- **Tests:**
  - `tests/structure/test_flexure.py`: the solver against beam theory, the elastica, a guide, the stop and the refusals;
  - `tests/structure/test_flex_rules.py`;
  - `tests/kernel/test_flexures.py`: the kit and each check passing a sound guide and failing a broken one;
  - `tests/structure/test_fuzz_flexure.py`: odd and growing force, a square guide, mirror symmetry, one solid in any pose;
  - `tests/test_gripper.py` (slow).
- **No OCCT issues.** The block 310–319 is unused.

## How the design got there (the checks earned their keep)

The first layout failed four checks:
- **Fatigue**: the links' hinges at 10MPa against 7.4.
- **Buckling**: the outer guide leaf pressed 9.4N, over half its 15.6N Euler load, while gripping a 30mm object. That is a real way such guides fail.
- **Clearance**: the shuttle's lugs ran into the base at +2mm.
- **Drive**: the grip asked the servo for more than its derated force.

The fixes:
- longer guides (60mm) spread 16mm apart, so the link's pull makes less couple on them;
- longer links and hinges (22mm);
- the shuttle moved forward;
- a ±2.4mm travel.

The design also prints in the middle of its stroke. That halves every leaf's peak stress against printing it open, and was the largest single gain.

## Where aicad fell short (findings)

1. **Fatigue data is one paper, for one material.**
   - Kim and Huang tested printed PETG coupons in tension at R 0.4, with print settings that are not a flexure's two perimeters. The data ends at 186,000 cycles.
   - Goodman's line is assumed for a printed polymer.
   - PLA, nylon and TPU have no S-N data in aicad, so their life is not checked (it warns).
   - The safety factor of 2 is a design choice.
   - A flexure coupon test, printed as the leaves are, would replace all of this.
2. **Pilkey's fit reads Kt 1.0 for the gripper's roots.** A 1mm fillet on a 0.9mm leaf, read as a step to D = 3d, gives 1.0. Peterson's charts suggest about 1.05 to 1.1 there. The fit is read outside its intent (a leaf meeting a large body is not a stepped bar), and `D = 3d` is an assumption. A sharp root reads 2.4.
3. **No notch hinges and no tapered leaves.** A leaf is uniform. Circular and elliptical notch hinges (Paros-Weisbord, Tian) would need varying-section elements and their own stress concentration. A leaf that tapers toward its middle, which spreads the strain, can't be declared.
4. **Planar only.** The mechanism lies in the part's xy and bends about z. There are no out-of-plane loads, twist, spatial flexures (a cross-axis pivot, a wire flexure) or rolling contact (a CORE joint).
5. **The drive's body has no guide of its own.** The shuttle is held along y by the pin and sideways only by symmetry. An off-centre grip would push it sideways, and the solve would let it. A real design adds a guide (a parallel leaf pair along x, which the stroke makes long) or a slot.
6. **Contact is the jaws' only.** Bodies that touch along the travel are found (`flex clearance` fails) but not solved as a contact: a hard stop that limits travel, or a body resting on another, can't be modelled. Friction at the jaws is not counted. The grip force is a normal force.
7. **The drive is a point moved along a line.** The servo's Scotch yoke (pin in a slot) is modelled outside the kit:
   - the horn's angle is the example's own `asin(travel / r)`;
   - the servo's force is the example's stall torque over the lever, halved.

   A rotary drive (a crank on a body), or a force-controlled drive in place of a travel, would make the servo part of the solve.
8. **No creep or stress relaxation.** A gripper held closed for minutes relaxes its PETG leaves and loses grip. Neither the material data nor the solve has time.
9. **Fab pack gaps** (the pack writes; four gaps are named):
   - the pin has no source (no dowel-pin part in `aicad.parts`, so the example makes its own);
   - the bracket's M3 and M2 screws find no clearance-hole axis, because the screws go up through the base into pilot holes, which `fab_screws` doesn't follow;
   - the drawing can't dimension the shuttle's slot: a cut placed by the kit on the owner's origin with a lift has no face for `measure` to read it from.
10. **The render shows the pose but not the stress.** A leaf coloured by its stress, or the pose's deflection, would let one see which leaf governs. Pose animation (X1's carry-over) would show the gripper closing.
11. **Build time.** The print builds in about 4s cold. The flex checks take about 15s on the 4-CPU cloud box, mostly the clearance check's pairwise OCCT face distances at 10 poses and the grips' secant solves. Each check re-solves in its own process where the checks run in parallel.

## Not modelled (what the gripper still lacks)

- the servo's cable, a controller and its supply (the W3 electrics could add them);
- the wrist plate the base mounts to;
- jaw pads (a rubber or TPU face, a two-material print);
- the screws themselves: the pilot and clearance holes are sized for M2 thread-forming and M3 screws, but none is placed;
- a cover over the leaves.

## Renders

`/mnt/project-files/renders/gripper/`:
- `gripper-iso.png`, `gripper-top.png`, `gripper-front.png` and `gripper-from-x-y+z.png`: as printed;
- `gripper-open-iso.png` and `gripper-closed-iso.png`;
- `gripper-fingers-poses.png`: the print alone open, at rest and closed.

## Follow-up: dowel pins and screws up through a base (hardware spec §3, 2026-10-28)

This closes the first two gaps of finding 9 and the "screws themselves" line of "Not modelled".
- **The pin** is now an `aicad.parts.DowelPin("ISO 8734 2", length=12*mm)`: a hardened m6 pin, its source the standard's preview. It is pressed into the horn's arm, which the example's `Horn` drills and reams H7 with `hole.dowel(PIN, fit="press")`. Its head sits flush with the arm's top and its foot 0.6mm over the print's underside, so it runs the slot's whole depth, which is unchanged. The connection graph reads it as a rod pressed into the horn. The BOM row is `ISO 8734 2 m6 x 12, type A, hardened steel`, and the "no source" gap is gone.
- **The bracket's M3 screws** come up through the fingers' base into blind 10mm pilots in the post's foot, which the bracket now drills from below. The base's clearance holes are drilled down from its top, against the screw. `fab_screws` used to read the head at the hole's mouth and so found no axis. It now counts the head from the hole's far end (`head_side`). Each screw is an M3x16 by rule C: a 10mm grip and 6mm (2·d) into the PETG.
- **The servo's M2 screws** were the same case, upside down: the servo hangs flipped, so its tab holes point up while the screws go down. They are now M2x8 (a 2.5mm tab and 5.5mm into the 4mm plate, the tip 1.5mm through it under the plate).

Still open: the BOM names the screws ISO 4762 socket heads, as every graph screw is. A thread-forming screw for plastics (a PT-style screw) is section 5's. The slot's drawing gap (finding 9's third item) is untouched.

## Follow-up: mechanisms, round two (plan rev 2 item 7, 2026-10-28)

Spec `docs/superpowers/specs/2026-10-28-aicad-mechanisms-round-two-design.md`.

- Finding 3 (closed): `m.leaf(t=(ends, middle))` tapers a leaf, and `m.notch` makes circular and elliptical notch hinges with their Kt (`flex_rules.kt_notch`).
- Finding 4 (written up, not built): `docs/superpowers/research/2026-10-28-spatial-linkages-and-out-of-plane-flexures.md`.
- Finding 5 (closed): `m.guide` adds a ground pin in a slot. Two pins now guide the shuttle; unguided, the 30mm grip found no equilibrium.
- Finding 6 (closed): `m.stop` makes hard stops, solved as contact. The guide slots' ends are stops 3mm out.
- Finding 7 (closed): `m.crank` is a rotary drive with its torque solved, and `m.drive(load=)` is a force drive. The servo is now a crank (±14deg, 0.0885 N·m limit), and the grip stalls at 1.64 N a jaw on the 20mm object and 2.76 N on the 30mm.
