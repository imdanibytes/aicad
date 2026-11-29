# Grown bodies: a part's body generated from what it must do (step A)

**Date:** 2026-11-28. **Status:** draft. **OCCT IDs:** 780-789. **Thread:** "Make designs look organic, not boxy".
**Doc:** https://claude.ai/artifact/JFH8MTvra43RKAuKv6kTAM (the "Revised plan" section). **Issues:** #61, #77, #78, #79.

## 1. The problem

Daniel (2026-11-28): the engine's castings look like "victorian era castings in rectangles"; a style pass "seems to be
addressing the symptoms and not the cause".

The cause: in aicad a part's body is whatever its author draws (boxes and extrusions placed on numbers), and its checks
only grade it afterwards. Nothing in the model says what the body is for, so nothing can derive its shape. A real
casting is designed the other way round: from its interfaces (bores, bolt faces, mounts), the loads that pass between
them, the space it may fill and how it is made. Its body is the material that carries those loads, no more, in a form
the process can make and the designer chose. Ribs follow load paths because that is where the load goes.

Measured on master 45a8b47: the engine's 12 cast parts are all extruded straight-line sections or boxes; the five
biggest carry 9 blanket `allow("cast-inside-corner")` lines. A probe (`/mnt/project-files/renders/organic-castings/
main-cap-probe.png`) laid out the main bearing cap from its loads: the solver found the compression arch from the bore
to the two bolts that real caps have, and the section took 21% less material than today's box, in 9s.

## 2. What step A adds

A part may declare its body as **grown**: from a brief of requirements, aicad lays out where material goes and sizes
it, then draws it in a chosen form language. Two halves, kept apart:

- **Layout** (physics and material): which interfaces connect, along which paths, and how thick each member is.
- **Form** (looks, Daniel's "what if I want it boxy? or only compound curves?"): how that material is drawn.

Step A is **planar** (2.5D): the layout lives in a plane and the body is its region extruded through a thickness,
drafted along the pull. That covers the bulk of a casting's structural pieces: bearing caps, bulkheads, brackets,
engine mounts, gussets, and (A2) rib layouts on a flat wall. Members in 3D, and solids checked by FEA, are steps B and C
(the doc's table).

## 3. The brief

```python
from aicad import Grow, N, mm

class MainCap(Part):
    process = "cast"
    material = "grey_iron"
    width: Length = 20 * mm

    def build(self):
        self.plane = Datum.frame(at=(0 * mm, 0 * mm, 0 * mm), normal="+x")
        self.body = Grow(
            self.plane, thickness=self.width,
            space=Sketch.rect(96 * mm, 40 * mm).at(0 * mm, -20 * mm),         # the envelope: hard
            keep=[Grow.boss(( 38 * mm, -20 * mm), Sketch.rect(18 * mm, 40 * mm)),  # interfaces kept solid
                  Grow.boss((-38 * mm, -20 * mm), Sketch.rect(18 * mm, 40 * mm)),
                  Grow.ring((0 * mm, 0 * mm), inner=27 * mm, wall=5 * mm, span=(180 * deg, 360 * deg))],
            avoid=[Sketch.circle(27 * mm)],                                       # voids: the bore, clearances
            loads=[Grow.bearing((0 * mm, 0 * mm), 27 * mm, 20.3 * kN, toward=(0, -1))],
            supports=[Grow.fixed(( 38 * mm, -2 * mm)), Grow.fixed((-38 * mm, -2 * mm)),
                      Grow.guided(( 48 * mm, -20 * mm), "y"), Grow.guided((-48 * mm, -20 * mm), "y")],
            form="soft", margin=3)
```

- **`space`** (required, hard): the region the body may fill, a closed `Sketch` in the plane. Daniel's engine bay is
  this: a box, any outline, or (A2) the section the assembly leaves free, `Grow.space_left(assembly, around=part)`.
  Nothing is ever placed outside it; a brief whose loads can't be carried inside it is refused, naming the load.
- **`keep`**: interface regions kept solid as drawn (a bolt's column, a bore's ring, a mount pad). Mount points the
  user fixes are `keep` plus a `support`: the generator never moves them.
- **`avoid`**: regions kept empty inside the space (the bore, a tool's way in, a neighbour's swing).
- **`loads`**: forces with magnitudes. `Grow.force(at, (fy, fz))` a point load; `Grow.bearing(centre, r, total,
  toward=)` a bearing's cosine-spread load over its half; `Grow.pressure(edge, p)` a pressure on a wall. Several load
  cases: `loads=[[...], [...]]`, the layout carries each.
- **`supports`**: where it is held: `Grow.fixed(at)`, `Grow.guided(at, along)` (a register face takes load across
  it only). Loads and supports may name a port (`at=self.port_name`), and its stated `load=` direction is checked to
  agree.
- **`margin`**: the safety factor on the material's allowables; each material's tension and compression allowables are
  read from its properties (grey iron is three times stronger in compression: the layout uses that).
- **`form`**: the form language (§5); `min_member` and `round` override the process's figures.
- **`objective`**: `"mass"` (default) or `"cost"` (mass times the material's price).

`Grow` is a feature like `Extrude`: its faces are `side` (the grown outline, drafted), `start`, `end`, `keep[i]` (each
kept region's faces) and its roles work with `machined()`, `Holes(...).through(...)` and `Fillet`. The bore is still cut
after it, as today. Its `how` (inspect) gives the layout: members, their forces and widths, the mass against the solid
envelope.

## 4. The layout

1. **Ground structure.** Nodes on a grid filling `space` (spacing from the space's size, refined near loads, supports
   and keeps), plus every load and support point. Candidate members join node pairs whose straight line stays inside
   `space`, outside `avoid`. A `form` may restrict their directions (boxy: 0, 45 and 90deg to the plane's axes).
2. **Least-weight layout.** Plastic least-volume truss layout as a linear programme (Dorn, Gomory and Greenberg 1964):
   member forces split into tension and compression parts, minimise the sum of length x force / allowable, subject to
   equilibrium at every free node for every load case. scipy's HiGHS, deterministic. Large spaces use member adding
   (Gilbert and Tyas 2003): solve on near members, add the violated ones, repeat.
3. **Sizing.** Each kept member's area is its force over its allowable (times `margin`); its width in the plane is
   area / thickness, never under `min_member` (the process's `min_wall`, cast 4mm). Compression members are also
   checked for buckling as plates of that width and thickness, and widened where needed.
4. **Clean-up.** Members under a fraction of the largest force are dropped and the layout re-solved on what is left
   (equilibrium must still hold). Near-parallel members a node apart merge.

The layout is pure Python (`aicad.core.grow_layout`), never imports OCP, and is cached by its brief's digest, as the
check cache keys checks.

## 5. Form languages

A form takes the sized layout (members with widths, keeps, the space) and draws the body's outline. Registered like
processes: the core ships three, a kit may add more (`Kit(forms=...)`).

| Form | Members | Joins and corners | Outline drawn as | Reads as |
| --- | --- | --- | --- | --- |
| `"soft"` (cast and mould default) | strips of their width | inside corners closed to the process's fillet x 2, outside rounded to the fillet | lines and arcs (exact: rebuilt from the offsets) | a modern casting |
| `"boxy"` | 0, 45, 90deg only, rectangular | inside corners the process's least fillet, outside sharp or chamfered | lines (and the few arcs the process needs) | a machined or fabricated bracket |
| `"smooth"` | tapered strips, widths varying along each member with its force | every join curvature-continuous | one periodic B-spline per loop (G2) | compound curves, no straight run |

The machined faces (`keep`, register sides, bolt seats) stay crisp in every form. Draft: the region is extruded along
the plane's normal; where that is the pull direction the side gets the process's draft as a taper; otherwise it is
`Draft`ed after.

## 5a. The process shapes the layout and the form, not only the lints

Daniel (2026-11-28): "the manufacturing process will also dictate shape too? casting vs extruding vs printing vs
subtractive milling". Yes: the process is the third input beside the loads and the form, and it acts **before** the
layout is solved, as constraints, not after as lints. Each process declares a `grow` hook on its `Process` (open core
§4.3: processes and their hooks are kit-declared, so a new process brings its own rules with no core edit). The hook
returns `GrowRules` read from the part's settings:

| Rule | Acts on | What it does |
| --- | --- | --- |
| `plane` | the brief | which planes a planar layout may lie in (an extrusion: only its cross-section; a casting: across its pull) |
| `directions` | the ground structure | member directions allowed (a printed part's overhang limit to its print direction; boxy's 0/45/90) |
| `min_member`, `min_gap` | sizing, clean-up | the thinnest member and the narrowest opening the process makes (a casting's wall; a nozzle's two lines; a cutter's diameter between pockets; a sheet's thickness between cut-outs) |
| `inside_r`, `outside_r` | the form | the least radius at an inside and an outside corner (a casting's fillet; a milling cutter's radius inside, any outside) |
| `taper` | the extrusion of the region | draft along the pull (cast, mould), none (extruded, sheet, printed) |
| `hollows` | the layout | whether a closed opening is free (printed, milled through, sheet), costs a core (cast: added to the cost objective) or is refused |
| `sizes` | sizing | discrete stock (a fabricated frame's catalogue sections, a sheet's gauges): member sizes snap up to them |
| `allowables` | the LP's costs | tension and compression allowables in the process's direction (printed layers weaker across; wood along and across its grain) |

The core ships rules for its own processes; the kits supply theirs:

| Process | What it does to the shape |
| --- | --- |
| `cast` | drafted sides, members no thinner than `min_wall`, inside corners rounded to the fillet, closed openings cost a core; compression-strong irons favour arches |
| `mould` | as cast, plus uniform wall and ribs at most 0.6 of the wall (the mould kit's `Rib` rule) |
| extruded profile (`cut` of an extrusion) | one constant cross-section: the layout lies in it; hollows cost a die |
| `fdm` (printed) | members within the overhang angle of the print direction, no taper, hollows free, organic forms cost nothing extra |
| `cnc` (milled) | inside corners at least the cutter's radius, pockets no deeper than its reach, floors flat: a pocketed plate with webs; boxy suits it |
| `sheet` | uniform thickness, the layout a cut outline: webs at least the thickness, corner radii at the kerf (bends come later) |
| `weld` (fabricated) | members straight stock sections snapped to the catalogue, joints at nodes |
| `wood` | members along the grain where they carry tension; across-grain allowables far lower |

So the same brief grown as a casting, a milled plate and a print gives three different, each right, bodies; the proofs
render all three for the engine mount.

**As landed (T4).** `Process.grow` is a `"module:function"` called as `(part, profile, plane)`, `plane` an
`aicad.process.GrowPlane` (its `u`, `v`, `n` in the part's own axes and the body's `thickness` where known); the one
reader is `aicad.process.grow_rules_of(part, profile, plane_normal, *, plane_u=None, thickness=None)` (u by
`Datum.frame`'s face-frame rule when not given; sheet and cut need the thickness). A process with no hook (`none`,
`turn`, `gear`, `wound`, `sewn`, `timber`, `board`, `sls`), or a material with no strength (`mechanical_of` None), is
`grow-process`. `GrowRules` gained `along` and `across`: an orthotropic material's strong direction in the plane and its
figures at right angles, a member between read by Hankinson's formula (`GrowRules.at`); the layout sizes each member
at its own angle. Wood (EN 338 classes along and across its declared grain) and a print with its direction in the
plane (across-layer strength along it) use them. Hooks: cast (`cast_rules`), mould (`mould_rules`), fdm (`fdm_grow`),
cnc (`cnc_rules`), sheet (`sheet_rules`), cut (`cut_rules`), wood (`wood_rules`). The tube process's hook
(`tube_rules`) refuses a grown body (`grow-process`): its members are drawn as solid strips, and a stocked OD read as a
solid width would overrate a tube many times over. Carry-over: tube sections (area, I and buckling of the OD and
wall) in the layout's sizing, the form and `grown_ok`, then the weldment's hook snapping to stocked tubes again.

## 5b. The answer belongs to the brief, not to the solver (Daniel, 2026-11-28)

Daniel: grown parts must keep "symmetry for force and strain distribution", radial as well as bilateral, and "holes
should remain holes instead of becoming oblong"; then: "this is more a symptom than a root cause". Agreed. The main
cap's underside came out a little off its centre line on a symmetric brief, and the printed mount's openings came out
as blobs. Neither is a missing rule. Both come from a pipeline whose answer depends on things the brief does not say:

- the ground structure's grid is laid on the space's bounding box along the plane's u and v, so a brief turned 30deg,
  or a radial one, gets a different (and unsymmetric) set of candidate members;
- near nodes merge "into the earlier one", so node order decides which survives;
- the least-volume LP is degenerate (many layouts have the same least volume), and dual simplex returns whichever
  vertex it reaches first; member adding and the 1% clean-up then amplify that pick;
- the form's offsets, tidy and smoothing work on point lists whose start and order are arbitrary;
- a hole was only an `avoid` (empty space) and a later cut, never an interface the brief states.

**The rule: the generator is equivariant.** Moving, turning or mirroring the brief moves, turns or mirrors the body,
to the drawing tolerance, and a brief invariant under any such map (a mirror, an n-fold rotation, both) gives a body
invariant under it, with no `symmetry=` argument. Symmetry is then a consequence, tested, not a feature declared.
How each stage gets there:

1. **Discretisation from the brief's own geometry.** Nodes are placed in the brief's frame, not the plane's: the
   boundary sampled by arc length from canonical starts (corners, then extreme points), the interior filled by a
   lattice aligned to the brief's principal axes (its inertia frame; a radial brief, whose inertia is isotropic, gets
   a polar lattice about its centre), merged by a rule independent of order (a cluster's centroid). The brief's own
   symmetry group is detected (as a check, not an input) and the node set is closed under it: nodes come in orbits.
2. **A unique optimum.** The LP's least volume is solved first; then, among layouts within 1e-9 of it, the one of
   least sum of squared member volumes (a strictly convex tie-break, HiGHS QP): unique, so it inherits every symmetry
   of the problem. Member adding adds whole orbits; clean-up drops whole orbits.
3. **Forms that do not care where a loop starts.** Loops are canonicalised before offsets and smoothing; spline fits
   are periodic with knots by arc length from a canonical start, so mirrored or rotated inputs give mapped outputs.
4. **Holes are interfaces.** `Grow.hole(centre, d, wall=)` states a hole: a round ring kept (wall from the process's
   min wall unless given) and its bore avoided, emitted as exact circles after the form, never smoothed or fitted, and
   then cut round. A generated opening between members is not a hole anyone asked for: under `min_gap` across or 4:1
   slender off its members' lines it is filled; the rest are drawn in the form's way.

**Checks.** Fuzz the property directly: a random brief, and the same brief moved, turned and mirrored, must give
bodies that map onto each other (symmetric difference under 0.5% of area); briefs built symmetric (mirror, C3, C4,
C6, D4) must give invariant bodies. `grown_ok` reports each declared hole's least ring wall and roundness, and the
body's departure from the brief's symmetry group (zero on a sound run). A brief symmetric in shape but not in load (one
torque direction) is not symmetric, and its body need not be: the `how` names the broken map.

**As landed (items 1 and 2, the layout).** `layout.brief_symmetry` finds the group (rotations and mirrors about the
space's centroid mapping the space, avoid, keeps, the supports' push cones, the set of load cases and the rules'
directions onto themselves), snapped to an exact C_n or D_n. The frame: a square lattice (C1, C2, C4) centred in the
frame-aligned box, a triangular one (C3, C6), a polar one for any other order (C5, C8, ...); its angle from a
mirror, else the principal axes, else the loads' second moment (where inertia is isotropic), else the farthest loads
or vertices, and the lattice laid at each of several angles nothing in the brief tells apart. Nodes are placed
tier by tier, each tier closed under the group and merged into cluster centroids. Two departures: the LP is solved over one variable per orbit of members (and of (case, member) pairs for
forces), with a symmetric 1e-6 jitter of each member's cost (a generic function of its ends in the frame), so the least
volume is exact to 1e-6, not 1e-9, and the least-squares tie-break runs only where that optimum still has a face; and
the QP is our own primal-dual interior point (`_qp`), since scipy's HiGHS QP returned NaN or cycled on these
programmes. A rule's fixed `directions` (or `along`) are equivariant only under the maps that keep them: the group
detection drops the others.

## 5c. Even stress on the outline: the shape follows the force flow (Daniel, 2026-11-29)

Daniel, on a generated main cap section with a kinked underside and a nodule on one side: "keep lines smooth or sharp
so that strain and forces [flow]... that nodule creates an uneven force distribution. Maybe we need a consistent
force flux." Cause: the forms draw the outline as a union of strips of the truss's member widths, so the outline has
kinks where members of different widths meet and blips where a small member survives; nothing reads how stress flows
through the drawn body. A truss's member is right in the middle and wrong at its joints.

**The rule: on every free edge the surface stress is even.** This is how trees and bones grow (Mattheck's constant
surface stress, CAO): a free outline under load is right when the stress along it is the same everywhere, so no notch
concentrates it and no lump idles. Free edges come out straight where a member is in plain tension or compression and
as smooth, gradually changing curves (tension-triangle / Baud-type fillets) where load turns, never kinked or lumpy.

1. **A plane-stress solve of the drawn section** (`kernel/grow/plane_fe.py`): the region meshed in triangles (quadratic,
   finer at the edges), each case's loads and supports as in the brief, keeps tied rigid, the material's modulus and
   its orthotropy (`GrowRules.at`). scipy sparse; pure numerics, no OCP. This is a 2D slice of roadmap step B, built
   so the solid FEA kit can reuse its element and load code.
2. **Shape the outline to even stress.** Move each free-edge point along its normal by (σ_edge - σ_target) / σ_target
   x a step, where σ_edge is the governing case's von Mises (or the process's own criterion: grey iron's tension and
   compression differ) and σ_target the allowable over the margin; then smooth the edge's curvature, re-mesh and
   re-solve, to a few percent. Keeps, holes (`Grow.hole`), the space's limits and avoids stay put; min wall and min gap
   bound the moves; the mirror and rotation of §5b are kept by moving orbits. The truss layout is the start, this pass
   the finish: it removes the nodule (low stress, it recedes) and fills the kink (high stress, it grows).
3. **The forms draw from the evened outline.** soft: tangent-continuous lines and arcs fitted to it; smooth: its G2
   spline; boxy: keeps its straight members and sharp outside corners where the stress allows a sharp corner (an
   outside corner carrying no stress), and only rounds inside corners to the evened radius. Lines are either straight
   or smoothly curving, and a sharp corner only where it is unloaded.

**Checks.** `grown_ok` gains the plane-stress read: the stress concentration on every free edge (peak over the edge's
mean), failing above 1.3 (the process may set it), and the least margin from the solved stress, not only the frame.
Tests: a plate with a hole and a fillet shoulder against Peterson's Kt within 5%; the evened cap's free-edge stress
within ±10% along the underside; fuzz: evening never moves a keep, hole or the space's limit, never breaks symmetry,
and never raises the peak stress.

## 6. Checks

- **`grown_ok`** (yielded by `Grow` itself, fast): the drawn body re-solved as a frame, each member's section measured
  from the region (the inscribed width along the member's line, times the thickness), with the structure kit's
  `BeamFrame`; every member's stress within allowable / margin; reports mass, the envelope's mass and each load case's
  least margin. It passes the same brief the layout used; a form that thins a member below its need (a boxy snap) fails
  here, naming it.
- Process lints run on the grown body as on any body: a grown cast part needs no inside-corner allow.
- Step B replaces `grown_ok`'s frame reading with the solid FEA kit's at heavy.

**As landed (T5 review fixes).** `grown_ok` reads the part's body as evaluated, never the cached region: the body is
sectioned parallel to the plane at the middles of four slices of its thickness (`check.body_sections`), so a hole, a
cut or a fillet after the `Grow` counts, and a drafted side's taper with it; each member's chord is the mean over those
sections, clipped to 1.5x its sized width each side of its line (`BAND`: a neighbouring member or a keep is not its
section; a hole through it leaves its two sides), its width the least over its middle. A member whose middle lies in a
keep is a tie inside that rigid body, not judged; a member cut through that the layout loads fails at a margin of 0.
Allowables, E and G are read along each member's line (`GrowRules.at`: wood across its grain, a print across its
layers); a compression member's margin is the lesser of strength and Euler buckling of the pin-ended strip about its
weaker axis, as the layout sizes it. Signed contacts ("u+" ...) are one-way ties that only push; a case they cannot
hold fails naming them. The plane's and the ports' frames are those the build read (`Built.drilled`, recorded by
`_apply_grow`). Under a taper the form draws every member and `min_member` `2 t tan(taper)` wider, so the far face holds
the sized widths (an opening only widens away from the plane, so `min_gap` holds at the near face as drawn); the body's
volume counts the taper (Simpson's rule over the near, middle and far sections), the envelope's is a square block. The
solve store keeps the layout whole (its reactions, which the layout's tests read) and its key covers
`core/grow_types.py`.

## 7. Proofs (the engine)

1. **The main bearing caps** (`model/block/main_cap.py`): grown from the bearing's peak load share, two bolts, the
   register. Their underside as cast; machined only at the joint, register sides, bolt seats and bore.
2. **The cam caps** (`model/head/cam_cap.py`): the same brief, aluminium, the valve springs' cam load.
3. **Engine mounts** (new: the engine has none): two brackets from the block's side to a stated car's mount points
   inside a stated envelope (Daniel's engine bay case), the engine's weight and torque reaction as loads, boxy and
   soft versions rendered side by side.
4. **The block's bulkheads** (A2): each bulkhead between bays grown in its plane from the main bearing's load to the
   head bolts' bosses and the skirt; the crankcase core becomes what the bulkheads leave.

5. A rocket stage's hull that is also its tank wall: a later blind test, set up by a separate thread once the
   generator lands.

Each proof's mass before and after, its margins and renders (iso, front) go in the outcome.

## 8. Tests

- Unit: the LP's known answers (a Michell cantilever's volume within 2% of the closed form; a two-bar truss exact).
- Fuzz (Hypothesis, `ci` and `fuzz` profiles), the invariants: the body lies inside `space` and outside `avoid`;
  contains every `keep`; is one piece joining every load and support; the layout is in equilibrium (residual under
  1e-6 of the load); no member under `min_member`; a boxy outline's straight edges are at 0, 45 or 90deg; the same
  brief gives the same body (determinism).
- `grown_ok` fails a hand-thinned member and passes the grown one.
- Each proof's part builds with no new allows; the engine's affected tests green.

## 9. Not in step A

3D members and their blends (step C with topology), solid FEA (step B), flow-shaped passages (step D), STEP-imported
envelopes (roadmap 4.3), and space left by an assembly in 3D (A2 gives its planar section only).
