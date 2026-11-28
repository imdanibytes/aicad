# Grown bodies (step A, planar): plan

Spec: `docs/superpowers/specs/2026-11-28-aicad-grown-bodies-design.md`. Branch `claude/project-thread-8hq6az`.
OCCT IDs 780-789. Tests while working: `uv run python tools/affected_tests.py --run`. Every task commits its own
Hypothesis fuzz tests (`ci` and `fuzz` profiles) for its invariants.

## Shared interfaces (fixed here so tasks can run apart)

All in plane coordinates (u, v), millimetres, newtons. Pure Python modules never import OCP or `aicad.kernel`.

```python
# src/aicad/core/grow_rules.py
@dataclass(frozen=True)
class GrowRules:
    min_member: float            # mm, the thinnest member width in the plane
    min_gap: float               # mm, the narrowest opening
    inside_r: float              # mm, least inside-corner radius (0: sharp allowed)
    outside_r: float             # mm, least outside-corner radius (0: sharp allowed)
    taper_deg: float             # draft on the extruded side, 0 for none
    directions: tuple | None     # allowed member angles in degrees mod 180 (None: any), tolerance 1deg
    hollows: str                 # "free" | "cost" | "refused": a closed opening
    hollow_cost: float           # mm^2-equivalent added to the objective per closed opening when "cost"
    sizes: tuple | None          # discrete widths (mm) members snap up to, or None
    tension: float               # MPa allowable before margin
    compression: float           # MPa allowable before margin

# src/aicad/core/grow_layout.py
@dataclass(frozen=True)
class Brief2D:
    space: list[list[tuple]]     # outer loop then hole loops, each [(u, v), ...] closed implicitly, mm
    keep: tuple                  # tuple of loops (each a list of (u, v))
    avoid: tuple                 # tuple of loops
    cases: tuple                 # load cases: each a tuple of (point (u, v), force (fu, fv))
    supports: tuple              # (point (u, v), fixes "uv" | "u" | "v")
    thickness: float             # mm
    margin: float
@dataclass(frozen=True)
class Member:
    a: tuple; b: tuple           # end points (u, v)
    force: float                 # N, the governing case's (tension +); `forces` per case
    forces: tuple
    width: float                 # mm in the plane (sized, >= rules.min_member, buckling checked)
@dataclass(frozen=True)
class Layout:
    members: tuple[Member, ...]
    volume: float                # mm^3 of members
    envelope_volume: float       # mm^3 of the space minus avoid, times thickness
    residual: float              # worst equilibrium residual over cases, N
def layout(brief: Brief2D, rules: GrowRules) -> Layout: ...

# src/aicad/core/grow_form.py
@dataclass(frozen=True)
class Loop:
    segments: tuple              # ("line", p0, p1) | ("arc", p0, p1, centre, ccw) | ("spline", points, periodic)
@dataclass(frozen=True)
class Region:
    outer: tuple[Loop, ...]      # one or more pieces' outer loops (one piece expected)
    holes: tuple[Loop, ...]
def draw(layout: Layout, brief: Brief2D, rules: GrowRules, form: str) -> Region: ...
FORMS: registry name -> callable, core "soft", "boxy", "smooth"; kits add via Kit(forms=...)
```

## Tasks

**T1. The layout (`grow_layout.py`, `grow_rules.py`).** Ground structure over `space` (grid spacing from the space's
size and `min_member`, refined near loads, supports and keeps; keep regions' boundaries sampled as nodes, a keep acts
rigid: its nodes tied), members only where the segment lies in space and out of avoid, filtered by `rules.directions`.
LP by `scipy.optimize.linprog(method="highs")`, tension and compression split, all cases at once (one member area
carries every case: the standard multi-case formulation with area variables). Member adding (Gilbert and Tyas) above
about 4,000 candidates. Sizing: area x margin / allowable, width = area / thickness, at least `min_member`, snapped to
`sizes`; compression members checked as plates for buckling (Euler on the member's length, width and thickness, E
from the material) and widened. Clean-up: drop members under 1% of the largest force, re-solve on the rest, merge
collinear chains through 2-member nodes. Errors: a load no member can carry inside space names the load. Tests:
two-bar truss exact; Michell cantilever within 2% of its closed-form volume; fuzz: equilibrium residual < 1e-6 of the
load, every member inside space and out of avoid, directions respected, deterministic, widths >= min_member.

**T2. The forms (`grow_form.py`).** From a layout: each member a strip of its width (soft and boxy) or tapered with its
force along it (smooth), unioned with keeps, intersected with space, minus avoid; then per form: soft closes inside
corners to max(2 x inside_r, ...) and rounds outside to outside_r, emitting exact lines and arcs (rebuild from the
offset geometry, not by fitting a polyline); boxy keeps members' rectangles, chamfers or sharp outside, inside_r at
inside corners, emits lines and arcs; smooth emits one periodic cubic B-spline per loop through points sampled on the
soft outline, smoothed (curvature continuous). Uses shapely (already a dependency through sectionproperties) for the
booleans, then rebuilds exact segments. Hollows: "refused" fills every closed opening; "cost" handled in T1's
objective. Fuzz: the region lies in space (to 0.01mm) and out of avoid, contains each keep, is one piece, holes at
least min_gap across, boxy's straight segments within 1deg of an allowed direction, no inside corner under inside_r.

**T3. The feature (`core/grow.py`, `kernel/grow_apply.py`, exports in `aicad/__init__`).** `Grow(plane, *, thickness,
space, keep=(), avoid=(), loads, supports, form=None, margin=3, objective="mass", min_member=None, round=None)` with
the brief helpers `Grow.boss(at, sketch)`, `Grow.ring(centre, inner, wall, span=)`, `Grow.force(at, (fu, fv))`,
`Grow.bearing(centre, r, total, toward=)` (cosine spread over the loaded half, at least 9 nodes),
`Grow.pressure(edge_points, p)`, `Grow.fixed(at)`, `Grow.guided(at, along)`; any `at` may be a port (its `load=`
direction must agree with the force within 10deg, else `grow-load-direction`). Sketch inputs resolved to plane loops.
The process's rules come from T4 (until T4 lands, cast's). The region becomes faces from its segments (lines, arcs,
splines) on the plane, extruded by thickness with `taper_deg`. Roles: `side`, `start`, `end`, `keep[i]` (the side
faces lying on keep i's boundary). `how` lists members, forces, widths and mass versus envelope. The layout is cached
by the brief's digest beside the build cache. Bad arguments raise `bad-feature-args` with the source line, as every
feature does. Tests: builds the probe's main cap; roles resolve; `Holes(...).through(self.g.start)` works; a cut after
it works; deterministic body volume.

**T4. Process rules (`Process.grow` hook, each kit).** `GrowRules` from the part's settings: cast (`[cast] min_wall`,
`fillet`, `draft`; hollows cost a core), mould (its min wall, rib rule), fdm (overhang directions to the print
direction when it lies in the plane, nozzle-based min member, hollows free, no taper), cnc (cutter radius from
`reach_of` as inside_r, outside any, no taper), sheet (thickness as min member and gap, kerf radius), weld (catalogue
section widths as `sizes`), wood (allowables along and across grain from the grain direction), the extruded profile
in `cut` (plane must be the cross-section). Allowables from `mechanical_of`. A process with no hook refuses `Grow`
naming it. Tests per process: the same brief gives bodies that pass that process's own lints.

**T5. `grown_ok`.** Yielded from the part's checks automatically (as a lint-like check of the feature): the drawn
region's members re-read (width along each member's line measured on the region) and re-solved with
`aicad.structure.frame.BeamFrame` for each case; stress within allowable / margin; reports mass, envelope mass, least
margin per case. Fails naming a member when a form or a hand edit thinned it. Tests: pass on grown, fail on a thinned
copy.

**T6. Proofs in the engine.** Main caps and cam caps grown (no blanket allows; underside as cast; machined only at the
joint, register sides, bolt seats, bore); the engine's affected checks green. New engine mounts: `model/mounts/` two
brackets from the block's side bosses to a stated bay's mount points inside a stated envelope, the engine's weight
(from `centre_of_mass` and mass) and peak torque reaction as cases; variants rendered: cast soft, cnc boxy, fdm smooth.
Renders to `/mnt/project-files/renders/grown-bodies/`, masses and margins tabled for the outcome.

**T7. Help and records.** `aicad help grow` (core topic), the kit help entries for each process's rules, spec Outcome,
roadmap and main spec §10, CLAUDE.md's done line. OCCT entries for any misbehaviour found (780-789).

**After:** final review, after-probe (an agent asked to grow a part from a brief, cold), merge to master (no PR),
renders of the router per CLAUDE.md, reply with the commit.

A2 (the block's bulkheads and `Grow.space_left`) follows as its own plan once T1-T7 land.
