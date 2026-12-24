"""The flexure kit: a one-piece compliant mechanism, rigid bodies joined by thin leaves that bend instead of turning on
joints, laid out in the part's xy plane and extruded along its z (the print direction, so every leaf bends in its
layers); built in any pose of its drive, and the checks that read it.

    from aicad.kits import flex

    class Fingers(Part):
        process = "fdm"
        material = "petg"
        travel: Length = 0 * mm  # the drive's travel this body is built at: its pose

        def build(self):
            m = flex.Mechanism(depth=10 * mm)
            m.body("base", Sketch.rect(110 * mm, 20 * mm).at(0 * mm, -10 * mm), ground=True)
            m.body("arm", Sketch.rect(8 * mm, 60 * mm).at(30 * mm, 80 * mm))
            m.leaf("hinge", "base", "arm", start=(30 * mm, 0 * mm), end=(30 * mm, 50 * mm), t=0.8 * mm)
            m.drive("arm", at=(30 * mm, 100 * mm), along=(1, 0), travel=(-4 * mm, 4 * mm))
            flex.make(self, m, pose=self.travel)

        def checks(self):
            yield from flex.checks(self, cycles=1e5)

**Bodies.** `m.body(name, *sketches, ground=False, cuts=())`: a rigid body, the union of its sketches, each placed in
the part's xy with `.at(x, y, turn=)` (or not at all), extruded `depth` from z = 0. One body is the `ground`, held
still (the part's mounting). `cuts=` are sketches cut through the body, moving with it (a slot a pin drives). Each
body is the feature `self.<name>` (`self.<name>_<k>` for its k-th sketch past the first), so later features may build
on it: a ground body's holes, say.

**Leaves.** `m.leaf(name, a, b, start=, end=, t=, root=1mm)`: a straight leaf `t` thick in the plane (and `depth`
deep) from body `a` at `start` to body `b` at `end`, each end on its body's straight edge, square to it. `root` is the
radius of the fillets where it meets each body (0: sharp); the fillets are drawn with the bodies and stiffen the
leaf's ends, so the leaf bends over its length less two roots, which must leave at least 5 thicknesses (a beam: below
that, shear counts and the model does not hold). `t=(t_ends, t_middle)` tapers it, linearly from each end's thickness
to its middle's (a leaf thinner in the middle spreads the bend of a guide whose moment is largest at its ends): each
beam element is solved at its own section, its stress read at each node's, its print and buckling at its thinnest.
The leaf is the feature `self.<name>`, and the kit allows `thin-wall` on it as printed (it is thin by design:
`flex.checks` reads it; a bent leaf's sides are B-splines, which the lint does not read). The leaf runs `EMBED` into
each body past its edge.

**Notch hinges.** `m.notch(name, a, b, at=, along=, t=, r=, shape="circular")`: a hinge cut by two notches between
bodies `a` and `b`, its neck `t` thick at `at`, its axis along `along` (from a to b); `r` a circular notch's radius,
or `(along, across)` an elliptical one's semi-axes (`shape="elliptical"`). It runs from `at − r·along` (on a's edge)
to `at + r·along` (on b's), `t + 2r` wide there, so each body's edge must be that wide. Solved as a leaf of varying
section following the notch's profile (its rotational stiffness Paros and Weisbord's closed form, tests), its bending
stress at every node times the notch's Kt (`flex_rules.kt_notch`, at the ellipse's radius of curvature at the neck for
an elliptical one); drawn with the notch's arcs as printed, and offset from its solved centreline when bent.

**The drive** (one per mechanism):
- `m.drive(body, at=, along=, travel=(lo, hi), force=None)`: an actuator moves `body`'s point `at` along the unit
  `along`, from `lo` to `hi` (the rest pose, 0, between them: the part is printed, and stress-free, at 0). `force=`
  the actuator's available force (N; a `Sourced` value names where it comes from), which `flex drive` checks.
- `m.drive(body, at=, along=, load=(lo, hi))`: a force-controlled actuator (a cylinder, a solenoid, a spring) gives a
  force along `along` there; the travel is the solve's result, which `flex drive` reports. The pose is a `Force`.
- `m.crank(body, centre=, pin=, slot=None, turn=(lo, hi), torque=None)`: a crank (a servo's horn) turning about
  `centre` on the ground, counter-clockwise about the part's z, its pin at `pin` at rest riding in a slot of `body`
  along `slot` (a Scotch yoke: the pin held on the slot's line through the body, the slot turning with it), or pinned
  to the body there (`slot=None`). The pose is an `Angle` within 90deg of rest; the solve gives the torque the crank
  must give, which `flex drive` checks against `torque=` (a `Torque`).
Printing the part in the middle of its travel halves each leaf's peak stress for the same stroke.

**Guides and hard stops.** `m.guide(body, at=, along=)`: a ground pin (in the frame the part mounts to) in a slot of
`body` along `along` through `at`, holding that point on the slot's line, frictionless; its side force is reported.
Two guides on one body at points apart along their slots hold its turn too. `m.stop(name, body, at=, along=, gap=,
against=None)`: a hard stop: `body`'s point `at` may close along `along` by `gap` before it meets the ground (or body
`against`), then it is held there, solved as a contact (inactive while open, an active constraint whose force pushes
once closed). It limits travel (a body bottoming), and its force is reported and probed. `flex clearance` lets its two
pieces touch while it is closed, and fails them if they stand apart then (its gap is not theirs).

**Jaws.** `m.jaw(name, body, at=, closing=)`: two jaws, each a body's point and the unit direction it closes along.
`flex.checks(self, grip=[w, ...])` solves the drive's closing end with an object `w` wide between them: each jaw
stops where it meets the object, and the drive goes on to its end, pressing them on it, or stalls when it reaches its
`force=` or `torque=`.

**Poses.** `flex.make(self, m, pose=p)` (`travel=` the older name of the same keyword) solves the mechanism at the
drive's pose `p`, a `Length` for a travel drive, an `Angle` for a crank, a `Force` for a load
(`aicad.kits.flex.flexure`: co-rotational beams, so a leaf bends as an elastica, and every body moves where the leaves
let it), and builds it there: each body moved and turned, each leaf its bent centreline offset either side (B-spline
sides, its roots turned with their bodies). So a param that sets the pose renders the mechanism open, closed or
anywhere between, and `aicad render -o turn=...` shows it; the print is the rest pose. A load's pose depends on the
material's modulus, so it is solved at the part's; a travel's or a crank's shape does not. `--field stress` (or
`deflection`) colours the leaves by the solve at that pose, and `--animate travel=LO:HI --field stress` plays it
opening and closing (`aicad.kits.flex.kernel.flex_fields`).

**Checks** (`flex.checks(self, cycles=1e5, grip=(), safety=None)`, `aicad.kits.flex.kernel.flexures`): over the drive's range
(each end, and each grip), the guides and stops in every solve:
- `flex stress`: each leaf's peak surface stress, its roots' Kt (`aicad.kits.flex.flex_rules.kt_root`) or its notch's
  (`kt_notch`) counted, under the printed material's short-load allowable along the layers (across them for a leaf
  whose length runs along the print direction; `aicad help structure`);
- `flex fatigue`: the stress range at each surface point between the travel's two ends, as a fully reversed amplitude
  by Goodman's line, under the material's S-N strength at `cycles` over 2 (printed PETG: Kim and Huang 2021; another
  material, or a life past the data's longest, warns `flex-fatigue`);
- `flex buckling`: each leaf's compression under half its Euler load (held square at both ends; a varying leaf's at
  its thinnest section, `flex_rules.NOTCH_BUCKLING`);
- `flex print`: each leaf's depth along the print direction (its length along it fails: bent across its layers;
  lying flat warns `flex-layers`), its thickness (its thinnest) at least two whole extrusion lines at `[fdm] nozzle`
  (a part-line width warns `flex-layers` too), a sharp root warns `flex-root`, and every two pieces not joined at
  least `flex_rules.MIN_GAP` (or the nozzle) apart at rest, or they fuse on the bed;
- `flex clearance`: no two pieces not joined touch anywhere along the travel (`SAMPLES` poses) or in a grip, but a
  closed stop's two;
- `flex drive`: the force or torque the actuator must give along its range and in each grip, under its `force=` or
  `torque=` (a load's: the travel its force reaches); the jaws' gap over the range and each grip's force, each guide's
  side force and each stop's force or the gap it has left, reported.

**Probes** (`flex.probes(self, leaves=None)`, simulation mode: `aicad.sim`): in the part's `probes()`, the pose's
readings: the drive's force (a crank's torque; a load's travel), the jaws' gap, each stop's and guide's force, and
each leaf's peak stress and strain, so `aicad sim --sweep turn=...` plots them over the drive's range.

Not modelled: out-of-plane loads and twist, friction (at the guides, slots, stops and jaws), a stop's own compliance
(it is rigid), shear in a short notch (Euler-Bernoulli throughout, as Paros and Weisbord's form is), creep and stress
relaxation in a held grip.

Pure Python: never imports OCP or `aicad.kernel`."""
import dataclasses
import math
from dataclasses import dataclass

from aicad.analysis.facets import Reader
from aicad.cards._core import Sourced
from aicad.checks import Declaration, Measured, declares
from aicad.core.features import Extrude
from aicad.core.graph import ModelError
from aicad.core.part import Part, _recording
from aicad.core.placement import Placement
from aicad.core.sketch import Sketch
from aicad.core.units import MPa, N, Quantity, is_number, mm, require, to_mm, value_text
from aicad.errors import caller_source
from aicad.kit import Kit, register
from aicad.kits.flex import flexure as fx

__all__ = ["FlexDesign", "FlexCheck", "Mechanism", "checks", "design_of", "flex_text", "make", "pieces", "probes"]

EMBED = 0.5  # mm: a leaf runs this far into each body past its edge, so the two fuse
NOMINAL_E = 1000.0  # MPa: the build's solve (a displacement drive's shape does not depend on the modulus)
SLENDER = 5.0  # a leaf's free length at least this many thicknesses (a beam)
SAMPLES = 8  # poses along the travel the clearance check reads


def _bad(message: str, source=None) -> ModelError:
    return ModelError(message, code="bad-feature-args", source=source or caller_source())


def _point(p, what: str) -> tuple:
    if not isinstance(p, (tuple, list)) or len(p) != 2:
        raise _bad(f"{what} is a point (x, y) of lengths, like (10*mm, 0*mm), got {value_text(p)}")
    return (to_mm(p[0], f"{what} x"), to_mm(p[1], f"{what} y"))


def _unit(v, what: str) -> tuple:
    if (not isinstance(v, (tuple, list)) or len(v) != 2
            or not all(is_number(c) for c in v)):
        raise _bad(f"{what} is a direction (x, y) of plain numbers, like (0, -1), got {value_text(v)}")
    n = math.hypot(*v)
    if n < 1e-9:
        raise _bad(f"{what} {value_text(v)} has no direction")
    return (v[0] / n, v[1] / n)


@dataclass(frozen=True)
class FlexBody:
    name: str
    sketches: tuple
    ground: bool
    cuts: tuple
    source: str | None = None


@dataclass(frozen=True)
class FlexLeaf:
    """A leaf as declared: from body `a` at `start` to body `b` at `end` (mm), `t` thick, `root` its fillets' radius.
    A tapered leaf is `t` thick at its middle and `t_end` at its two ends (linear between); a notch hinge (`notch`:
    (shape, semi-axis along it, semi-axis across it)) is `t` thick at its neck, its sides the notch's two arcs."""

    name: str
    a: str
    b: str
    start: tuple
    end: tuple
    t: float
    root: float
    source: str | None = None
    t_end: float | None = None
    notch: tuple | None = None

    @property
    def u(self) -> tuple:
        d = math.dist(self.start, self.end)
        return ((self.end[0] - self.start[0]) / d, (self.end[1] - self.start[1]) / d)

    @property
    def free(self) -> tuple:
        """The ends of the stretch that bends: its roots taken off each end."""
        ux, uy = self.u
        r = self.root
        return ((self.start[0] + r * ux, self.start[1] + r * uy), (self.end[0] - r * ux, self.end[1] - r * uy))

    @property
    def free_length(self) -> float:
        return math.dist(*self.free)

    @property
    def varying(self) -> bool:
        return self.t_end is not None or self.notch is not None

    @property
    def end_t(self) -> float:
        """Its thickness where it meets its bodies (a notch's blank, t + 2 x its depth)."""
        if self.notch is not None:
            return self.t + 2 * self.notch[2]
        return self.t if self.t_end is None else self.t_end

    @property
    def thinnest(self) -> float:
        return min(self.t, self.end_t)

    def thickness(self, s: float) -> float:
        """Its thickness (mm) at `s`, 0 at its free stretch's end a to 1 at end b."""
        if self.notch is not None:
            across = self.notch[2]
            x = min(1.0, abs(2 * s - 1))
            return self.t + 2 * across * (1 - math.sqrt(max(0.0, 1 - x * x)))
        if self.t_end is None:
            return self.t
        return self.t_end + (self.t - self.t_end) * (1 - abs(2 * s - 1))

    @property
    def kt(self) -> float:
        """Its governing stress concentration: a notch's at its neck, else its roots' (`aicad.kits.flex.flex_rules`)."""
        from aicad.kits.flex import flex_rules as rules

        if self.notch is not None:
            return rules.kt_notch(self.t, rules.notch_rho(*self.notch))
        return rules.kt_root(self.end_t, self.root)

    def kts(self) -> tuple:
        """Each solver node's Kt: a notch's at every node (its neck governs), a root's at the two end nodes."""
        n = fx.ELEMENTS + 1
        if self.notch is not None:
            return (self.kt,) * n
        return tuple(self.kt if k in (0, n - 1) else 1.0 for k in range(n))

    def solver_leaf(self, depth: float, e: float) -> fx.Leaf:
        a, b = self.free
        if not self.varying:
            return fx.Leaf(self.name, self.a, self.b, a, b, self.t, depth, e)
        return fx.varying_leaf(self.name, self.a, self.b, a, b, self.thickness, depth, e)


@dataclass(frozen=True)
class FlexDrive:
    """The mechanism's actuator: `kind` "travel" (a point moved along `along` over (`lo`, `hi`) mm), "turn" (a crank
    about `centre`, its pin at `at` riding in the body's `slot` or pinned, over (`lo`, `hi`) rad) or "load" (a force
    along `along` at `at`, over (`lo`, `hi`) N). `force` is what the actuator has (N for a travel, N·mm for a crank's
    torque; None unchecked)."""

    body: str
    at: tuple
    along: tuple
    lo: float
    hi: float
    force: float | None
    force_text: str | None
    source: str | None = None
    kind: str = "travel"
    centre: tuple | None = None
    slot: tuple | None = None

    def text(self, v: float, spec: str = "+g") -> str:
        """A value of the drive's pose in its unit: `+2.4mm`, `+14deg`, `+5N`."""
        if self.kind == "turn":
            return f"{math.degrees(v):{spec}}deg"
        return f"{v:{spec}}{'N' if self.kind == 'load' else 'mm'}"

    def effort_text(self, f: float) -> str:
        """The actuator's effort in its unit: a force (N) or a crank's torque (N·m)."""
        return f"{f / 1000:.3g}N·m" if self.kind == "turn" else f"{f:.3g}N"

    def solver(self):
        if self.kind == "turn":
            return fx.Crank(self.body, self.centre, self.at, self.slot)
        if self.kind == "load":
            return fx.FlexLoad(self.body, self.at, self.along)
        return fx.FlexPush(self.body, self.at, self.along)


@dataclass(frozen=True)
class Jaw:
    name: str
    body: str
    at: tuple
    closing: tuple
    source: str | None = None


@dataclass(frozen=True)
class FlexGuide:
    """A ground pin in a slot of `body` along `along` through `at` (rest): it holds that point on the line."""

    body: str
    at: tuple
    along: tuple
    source: str | None = None


@dataclass(frozen=True)
class HardStop:
    """A hard stop: `body`'s point `at` closes along `along` by at most `gap` (mm) toward the ground (`against` None)
    or toward body `against`."""

    name: str
    body: str
    at: tuple
    along: tuple
    gap: float
    against: str | None = None
    source: str | None = None


@dataclass(frozen=True)
class FlexDesign:
    """A mechanism as `flex.make` froze it: its `depth` (mm), bodies, leaves (notch hinges among them), drive, jaws,
    guides and hard stops."""

    depth: float
    bodies: tuple
    leaves: tuple
    drive: FlexDrive
    jaws: tuple
    guides: tuple = ()
    stops: tuple = ()

    def body(self, name: str) -> FlexBody:
        return next(b for b in self.bodies if b.name == name)

    def leaf(self, name: str) -> FlexLeaf:
        return next(x for x in self.leaves if x.name == name)

    @property
    def ground(self) -> str:
        return next(b.name for b in self.bodies if b.ground)

    def model(self, e: float = NOMINAL_E) -> fx.FlexModel:
        """The solver's model at modulus `e` (MPa): each body's reference the mean of the points on it."""
        on: dict = {b.name: [] for b in self.bodies}
        for x in self.leaves:
            a, b = x.free
            on[x.a].append(a)
            on[x.b].append(b)
        on[self.drive.body].append(self.drive.at)
        for j in self.jaws:
            on[j.body].append(j.at)
        for g in self.guides:
            on[g.body].append(g.at)
        for s in self.stops:
            on[s.body].append(s.at)
        bodies = tuple(fx.RigidBody(b.name, (sum(p[0] for p in on[b.name]) / len(on[b.name]),
                                        sum(p[1] for p in on[b.name]) / len(on[b.name])) if on[b.name] else (0.0, 0.0),
                               b.ground) for b in self.bodies)
        leaves = tuple(x.solver_leaf(self.depth, e) for x in self.leaves)
        guides = tuple(fx.SlotGuide(g.body, g.at, g.along) for g in self.guides)
        contacts = tuple(fx.HardContact(s.name, s.body, s.at, s.along, s.gap, s.against) for s in self.stops)
        return fx.FlexModel(bodies, leaves, self.drive.solver(), guides, contacts)

    def jaw_gap(self, state: "fx.FlexState | None", model: fx.FlexModel) -> float | None:
        """The distance between the two jaws' points in `state` (None: at rest); None without two jaws."""
        if len(self.jaws) != 2:
            return None
        pts = [j.at if state is None else state.point(model.body(j.body), j.at) for j in self.jaws]
        return math.dist(*pts)


class Mechanism:
    """The builder a part's `build()` declares its mechanism with (module docstring); `flex.make` builds it."""

    def __init__(self, depth: Quantity):
        self.depth = to_mm(depth, "Mechanism depth")
        if self.depth <= 0:
            raise _bad(f"Mechanism depth must be positive, got {value_text(depth)}")
        self.bodies: list = []
        self.leaves: list = []
        self.drive_: FlexDrive | None = None
        self.jaws: list = []
        self.guides: list = []
        self.stops: list = []

    def _names(self) -> set:
        return ({b.name for b in self.bodies} | {x.name for x in self.leaves} | {j.name for j in self.jaws}
                | {s.name for s in self.stops})

    def _fresh(self, name, what: str) -> str:
        if not isinstance(name, str) or not name.isidentifier() or name.startswith("_"):
            raise _bad(f"a {what}'s name is a plain identifier, like 'arm_r', got {value_text(name)}")
        if name in self._names():
            raise _bad(f"{name!r} is already a body, leaf, jaw or stop of this mechanism")
        return name

    def _body(self, name, what: str) -> FlexBody:
        found = next((b for b in self.bodies if b.name == name), None)
        if found is None:
            names = ", ".join(b.name for b in self.bodies) or "none yet"
            raise _bad(f"{what} {value_text(name)} is not a body of this mechanism (bodies: {names}): declare it "
                       f"with m.body() first")
        return found

    def _moving(self, name, what: str) -> FlexBody:
        found = self._body(name, what)
        if found.ground:
            raise _bad(f"{what} is {name!r}, the ground: it cannot move")
        return found

    def body(self, name: str, *sketches, ground: bool = False, cuts=()) -> None:
        """A rigid body: the union of `sketches` (placed with `.at(x, y, turn=)` or not at all), `ground` held."""
        name = self._fresh(name, "body")
        if not sketches:
            raise _bad(f"body {name!r} needs at least one Sketch, its outline")
        for s in (*sketches, *cuts):
            if not isinstance(s, Sketch):
                raise _bad(f"body {name!r}: an outline or a cut is a Sketch, got {value_text(s)}")
            _placement(s, name)
        if ground and any(b.ground for b in self.bodies):
            raise _bad(f"body {name!r}: {next(b.name for b in self.bodies if b.ground)!r} is already the ground; a "
                       f"mechanism holds one body still")
        self.bodies.append(FlexBody(name, tuple(sketches), bool(ground), tuple(cuts), caller_source()))

    def _ends(self, name: str, a: str, b: str):
        self._body(a, f"leaf {name!r}'s body a")
        self._body(b, f"leaf {name!r}'s body b")
        if a == b:
            raise _bad(f"leaf {name!r} joins body {a!r} to itself")

    def leaf(self, name: str, a: str, b: str, *, start, end, t, root: Quantity = 1 * mm) -> None:
        """A leaf `t` thick from body `a` at `start` to body `b` at `end`, with root fillets of radius `root`; `t` =
        (t_ends, t_middle) tapers it, linearly from each end to its middle."""
        name = self._fresh(name, "leaf")
        self._ends(name, a, b)
        p, q = _point(start, f"leaf {name!r} start"), _point(end, f"leaf {name!r} end")
        t_end = None
        if isinstance(t, (tuple, list)):
            if len(t) != 2:
                raise _bad(f"leaf {name!r} t is a thickness, or (t_ends, t_middle) for a taper, got {value_text(t)}")
            t_end, thick = to_mm(t[0], f"leaf {name!r} t_ends"), to_mm(t[1], f"leaf {name!r} t_middle")
            if t_end <= 0:
                raise _bad(f"leaf {name!r}: its ends' thickness must be positive, got {value_text(t[0])}")
            if t_end == thick:
                t_end = None
        else:
            thick = to_mm(t, f"leaf {name!r} t")
        r = to_mm(root, f"leaf {name!r} root")
        if thick <= 0 or r < 0:
            raise _bad(f"leaf {name!r}: t must be positive and root zero or more, got t {value_text(t)}, root "
                       f"{value_text(root)}")
        free = math.dist(p, q) - 2 * r
        widest = max(thick, t_end or thick)
        if free < SLENDER * widest:
            raise _bad(f"leaf {name!r} bends over {free:.3g}mm (its length {math.dist(p, q):.3g}mm less its two "
                       f"{r:g}mm roots), under {SLENDER:g} x its {widest:g}mm thickness: too short to read as a beam; "
                       f"lengthen it or thin it", )
        self.leaves.append(FlexLeaf(name, a, b, p, q, thick, r, caller_source(), t_end=t_end))

    def notch(self, name: str, a: str, b: str, *, at, along, t: Quantity, r, shape: str = "circular") -> None:
        """A notch hinge between bodies `a` and `b`: its neck `t` thick at `at`, its axis along `along` (from a to
        b); `r` a circular notch's radius, or (along, across) an elliptical one's semi-axes. It runs from
        `at − r_along·along` (on a's edge) to `at + r_along·along` (on b's), `t + 2·r_across` wide there."""
        name = self._fresh(name, "notch")
        self._ends(name, a, b)
        c, u = _point(at, f"notch {name!r} at"), _unit(along, f"notch {name!r} along")
        neck = to_mm(t, f"notch {name!r} t")
        if shape not in ("circular", "elliptical"):
            raise _bad(f"notch {name!r} shape is 'circular' or 'elliptical', got {value_text(shape)}")
        if shape == "circular":
            if isinstance(r, (tuple, list)):
                raise _bad(f"notch {name!r}: a circular notch's r is one radius; give shape='elliptical' for "
                           f"(along, across) semi-axes")
            ra = rb = to_mm(r, f"notch {name!r} r")
        else:
            if not isinstance(r, (tuple, list)) or len(r) != 2:
                raise _bad(f"notch {name!r}: an elliptical notch's r is its semi-axes (along, across), like "
                           f"(6*mm, 3*mm), got {value_text(r)}")
            ra, rb = to_mm(r[0], f"notch {name!r} r along"), to_mm(r[1], f"notch {name!r} r across")
        if neck <= 0 or ra <= 0 or rb <= 0:
            raise _bad(f"notch {name!r}: t and r must be positive, got t {value_text(t)}, r {value_text(r)}")
        if ra < neck:
            raise _bad(f"notch {name!r}: its {ra:g}mm half-length is under its {neck:g}mm neck (t/r over 1, past the "
                       f"Kt fit's range and short for a beam): make r larger or the neck thinner")
        p = (c[0] - ra * u[0], c[1] - ra * u[1])
        q = (c[0] + ra * u[0], c[1] + ra * u[1])
        self.leaves.append(FlexLeaf(name, a, b, p, q, neck, 0.0, caller_source(), notch=(shape, ra, rb)))

    def _one_drive(self):
        if self.drive_ is not None:
            raise _bad("this mechanism already has its drive: one actuator moves it (a drive or a crank)")

    def drive(self, body: str, *, at, along, travel=None, force: Quantity | None = None, load=None) -> None:
        """An actuator moving `body`'s point `at` along `along`, over `travel` = (lo, hi), `force` available; or
        giving a force over `load` = (lo, hi) there, the travel the result."""
        self._one_drive()
        self._moving(body, "the drive's body")
        p, d = _point(at, "drive at"), _unit(along, "drive along")
        if (travel is None) == (load is None):
            raise _bad("m.drive takes travel=(lo, hi) (lengths: the actuator sets where the point is) or load=(lo, hi) "
                       "(forces: it sets the push, the travel the result), one of them")
        if load is not None:
            if force is not None:
                raise _bad("drive force= is what a travel-driven actuator has; a load= drive gives its force, so "
                           "leave force= out")
            lo, hi = _range(load, "drive load", lambda v, w: require(v, "force", w).value, "N", "forces")
            self.drive_ = FlexDrive(body, p, d, lo, hi, None, None, caller_source(), kind="load")
            return
        lo, hi = _range(travel, "drive travel", to_mm, "mm", "lengths")
        f = text = None
        if force is not None:
            f = require(force, "force", "drive force").value
            if f <= 0:
                raise _bad(f"drive force is the actuator's available force, positive, got {value_text(force)}")
            text = f"{f:.3g}N" + _source_text(force)
        self.drive_ = FlexDrive(body, p, d, lo, hi, f, text, caller_source())

    def crank(self, body: str, *, centre, pin, slot=None, turn, torque: Quantity | None = None) -> None:
        """A crank turning about `centre` (on the ground) over `turn` = (lo, hi) angles (counter-clockwise about the
        part's z), its pin at `pin` at rest riding in a slot of `body` along `slot` (a Scotch yoke), or pinned to
        `body` there (`slot` None); `torque` the actuator's available torque."""
        self._one_drive()
        self._moving(body, "the crank's body")
        c, p = _point(centre, "crank centre"), _point(pin, "crank pin")
        if math.dist(c, p) < 1e-6:
            raise _bad("crank pin is on its centre: the pin stands off the centre by the crank's radius")
        s = None if slot is None else _unit(slot, "crank slot")
        lo, hi = _range(turn, "crank turn", lambda v, w: math.radians(require(v, "angle", w).value), "deg",
                        "angles", scale=math.degrees)
        if max(abs(lo), abs(hi)) >= math.pi / 2:
            raise _bad("crank turn must stay within 90deg either way of rest: a slot's pin past it reverses")
        f = text = None
        if torque is not None:
            f = require(torque, "torque", "crank torque").value * 1000  # N·m -> N·mm
            if f <= 0:
                raise _bad(f"crank torque is the actuator's available torque, positive, got {value_text(torque)}")
            text = f"{f / 1000:.3g}N·m" + _source_text(torque)
        r = math.dist(c, p)
        self.drive_ = FlexDrive(body, p, ((p[1] - c[1]) / r, -(p[0] - c[0]) / r), lo, hi, f, text, caller_source(),
                            kind="turn", centre=c, slot=s)

    def guide(self, body: str, *, at, along) -> None:
        """A guide: a ground pin in a slot of `body` along `along` through `at` (rest), holding that point on the
        line (frictionless; the slot turns with the body)."""
        self._moving(body, "the guide's body")
        self.guides.append(FlexGuide(body, _point(at, "guide at"), _unit(along, "guide along"), caller_source()))

    def stop(self, name: str, body: str, *, at, along, gap: Quantity, against: str | None = None) -> None:
        """A hard stop: `body`'s point `at` closes along `along` by at most `gap` before it meets the ground
        (`against` None) or body `against`."""
        name = self._fresh(name, "stop")
        self._moving(body, f"stop {name!r}'s body")
        if against is not None:
            self._body(against, f"stop {name!r} against")
            if against == body:
                raise _bad(f"stop {name!r} stops body {body!r} against itself")
            if self._body(against, "").ground:
                against = None
        g = to_mm(gap, f"stop {name!r} gap")
        if g <= 0:
            raise _bad(f"stop {name!r} gap must be positive (it is open as printed), got {value_text(gap)}")
        self.stops.append(HardStop(name, body, _point(at, f"stop {name!r} at"), _unit(along, f"stop {name!r} along"),
                                   g, against, caller_source()))

    def jaw(self, name: str, body: str, *, at, closing) -> None:
        """A jaw: `body`'s point `at`, closing along `closing`."""
        name = self._fresh(name, "jaw")
        self._body(body, f"jaw {name!r}'s body")
        if len(self.jaws) == 2:
            raise _bad("a mechanism grips with two jaws")
        self.jaws.append(Jaw(name, body, _point(at, f"jaw {name!r} at"), _unit(closing, f"jaw {name!r} closing"),
                             caller_source()))

    def freeze(self) -> FlexDesign:
        if self.drive_ is None:
            raise _bad("the mechanism has no drive: m.drive(body, at=, along=, travel=) or m.crank(body, centre=, "
                       "pin=, turn=) says what moves it")
        if not any(b.ground for b in self.bodies):
            raise _bad("the mechanism has no ground: give one body ground=True, the one it is mounted by")
        if not self.leaves:
            raise _bad("the mechanism has no leaves: m.leaf() joins its bodies")
        if len(self.jaws) == 1:
            raise _bad("a mechanism grips with two jaws, or none: add the other m.jaw()")
        joined = {self.bodies[[b.ground for b in self.bodies].index(True)].name}
        grown = True
        while grown:
            grown = False
            for x in self.leaves:
                if (x.a in joined) != (x.b in joined):
                    joined |= {x.a, x.b}
                    grown = True
        loose = [b.name for b in self.bodies if b.name not in joined]
        if loose:
            raise _bad(f"bodies {', '.join(loose)} are joined to the ground by no leaf: a one-piece mechanism is one "
                       f"piece")
        return FlexDesign(self.depth, tuple(self.bodies), tuple(self.leaves), self.drive_, tuple(self.jaws),
                      tuple(self.guides), tuple(self.stops))


def _source_text(q) -> str:
    src = getattr(q, "source", None) if isinstance(q, Sourced) else None
    return f" ({src.title}: {src.where})" if src is not None else ""


def _range(pair, what: str, conv, unit: str, kinds: str, scale=lambda v: v) -> tuple:
    """`(lo, hi)` of a drive's range: two quantities with the rest pose, 0, between them."""
    if not isinstance(pair, (tuple, list)) or len(pair) != 2:
        raise _bad(f"{what} is (lo, hi), {kinds} with the rest pose 0 between them, got {value_text(pair)}")
    lo, hi = conv(pair[0], f"{what} lo"), conv(pair[1], f"{what} hi")
    if not lo <= 0 <= hi or lo == hi:
        raise _bad(f"{what} ({scale(lo):g}{unit}, {scale(hi):g}{unit}) must run from at most 0 to at least 0, not "
                   f"both 0: the part is printed at rest, 0")
    return lo, hi


def _placement(s: Sketch, body: str) -> tuple:
    """`(x, y, turn deg)` of a body's sketch, placed at the owner's origin or with `.at(x, y, turn=)`."""
    p = s.placement
    if p is None:
        return (0.0, 0.0, 0.0)
    if (p.ref is not None or p.poses is not None or p.targets is not None or p.point is not None or p.axes is not None
            or p.lift):
        raise _bad(f"body {body!r}: a flexure's sketch is placed in the part's xy with .at(x, y, turn=) only (no "
                   f"face, pattern, lift or axis): the kit extrudes and moves it")
    return (p.offset[0], p.offset[1], p.turn)


def _moved(s: Sketch, motion: tuple, lift: float = 0.0) -> Sketch:
    """Sketch `s` moved by `motion` = (tx, ty, turn rad): p' = R·p + t, after its own placement; raised `lift`."""
    ox, oy, own = _placement(s, "")
    tx, ty, th = motion
    c, sn = math.cos(th), math.sin(th)
    at = (c * ox - sn * oy + tx, sn * ox + c * oy + ty)
    return dataclasses.replace(s, placement=Placement(None, at, lift, own + math.degrees(th), caller_source()))


def _apply(motion: tuple, p) -> tuple:
    tx, ty, th = motion
    c, s = math.cos(th), math.sin(th)
    return (c * p[0] - s * p[1] + tx, s * p[0] + c * p[1] + ty)


def _q(p) -> tuple:
    return (p[0] * mm, p[1] * mm)


def _ccw(a, b, centre) -> bool:
    return bool((a[0] - centre[0]) * (b[1] - centre[1]) - (a[1] - centre[1]) * (b[0] - centre[0]) > 0)


OUTLINE_SAMPLES = 24  # points along each side of a varying leaf's outline


def _centreline(x: FlexLeaf, nodes, s: float) -> tuple:
    """`(point, unit tangent)` of the leaf's free stretch at `s` (0..1): straight at rest (`nodes` None), else the
    cubic Hermite through the solved nodes' places and turns."""
    a, b = x.free
    ux, uy = x.u
    if nodes is None:
        return (a[0] + (b[0] - a[0]) * s, a[1] + (b[1] - a[1]) * s), (ux, uy)
    n = len(nodes) - 1
    j = min(int(s * n), n - 1)
    xi = s * n - j
    beta = math.atan2(uy, ux)
    l0 = math.dist(a, b) / n
    p0, p1 = nodes[j], nodes[j + 1]
    t0 = (math.cos(beta + p0[2]) * l0, math.sin(beta + p0[2]) * l0)
    t1 = (math.cos(beta + p1[2]) * l0, math.sin(beta + p1[2]) * l0)
    h00, h10, h01, h11 = 2 * xi ** 3 - 3 * xi ** 2 + 1, xi ** 3 - 2 * xi ** 2 + xi, -2 * xi ** 3 + 3 * xi ** 2, \
        xi ** 3 - xi ** 2
    d00, d10, d01, d11 = 6 * xi ** 2 - 6 * xi, 3 * xi ** 2 - 4 * xi + 1, -6 * xi ** 2 + 6 * xi, 3 * xi ** 2 - 2 * xi
    pt = tuple(h00 * p0[k] + h10 * t0[k] + h01 * p1[k] + h11 * t1[k] for k in (0, 1))
    tan = tuple(d00 * p0[k] + d10 * t0[k] + d01 * p1[k] + d11 * t1[k] for k in (0, 1))
    m = math.hypot(*tan)
    return pt, (tan[0] / m, tan[1] / m)


def _side_point(x: FlexLeaf, nodes, s: float, sign: int) -> tuple:
    (px, py), (tx, ty) = _centreline(x, nodes, s)
    h = x.thickness(s) / 2
    return (px - sign * h * ty, py + sign * h * tx)


def _varying_side(x: FlexLeaf, nodes, sign: int) -> tuple:
    """A varying leaf's side `sign` (+1 left, −1 right) from end a to end b: its points and end tangents. A notch's
    samples crowd toward its ends, where its arcs turn square to the axis."""
    if x.notch is not None:
        ss = [0.5 - 0.5 * math.cos(math.pi * k / OUTLINE_SAMPLES) for k in range(OUTLINE_SAMPLES + 1)]
    elif nodes is None:
        ss = [0.0, 0.5, 1.0]
    else:
        ss = [k / OUTLINE_SAMPLES for k in range(OUTLINE_SAMPLES + 1)]
    pts = [_side_point(x, nodes, s, sign) for s in ss]
    d = 1e-6

    def unit(p, q):
        m = math.dist(p, q)
        return ((q[0] - p[0]) / m, (q[1] - p[1]) / m)

    t0 = unit(_side_point(x, nodes, 0.0, sign), _side_point(x, nodes, d, sign))
    t1 = unit(_side_point(x, nodes, 1 - d, sign), _side_point(x, nodes, 1.0, sign))
    return pts, t0, t1


def _varying_outline(x: FlexLeaf, ma: tuple, mb: tuple, nodes) -> list:
    """`leaf_outline` for a tapered leaf or a notch hinge: its sides follow its thickness (a circular notch's two
    arcs at rest; else lines at rest for a taper, or splines through points along the bent centreline offset by the
    thickness there)."""
    ux, uy = x.u
    nx, ny = -uy, ux
    h, r = x.end_t / 2, x.root
    w = h + r
    a, b = x.start, x.end

    def at(base, du, dn):
        return (base[0] + du * ux + dn * nx, base[1] + du * uy + dn * ny)

    A = lambda p: _apply(ma, p)
    B = lambda p: _apply(mb, p)
    steps = []

    def side(sign, first, last):
        """The side from the point `first` (already reached) to `last`, as steps."""
        if x.notch is not None and x.notch[0] == "circular" and nodes is None:
            rad = x.notch[1]
            mid = ((x.free[0][0] + x.free[1][0]) / 2, (x.free[0][1] + x.free[1][1]) / 2)
            neck = (mid[0] + sign * x.t / 2 * nx, mid[1] + sign * x.t / 2 * ny)
            centre = (mid[0] + sign * (x.t / 2 + rad) * nx, mid[1] + sign * (x.t / 2 + rad) * ny)
            return [("arc", neck, centre, _ccw(first, neck, centre)), ("arc", last, centre, _ccw(neck, last, centre))]
        pts, t0, t1 = _varying_side(x, nodes, sign)
        if nodes is None and x.notch is None:
            return [("line", p) for p in pts[1:-1]] + [("line", last)]
        if sign < 0:
            pts, t0, t1 = list(reversed(pts)), (-t1[0], -t1[1]), (-t0[0], -t0[1])
        return [("spline", [*pts[1:-1], last], t0, t1)]

    if r > 0:
        steps.append(("start", A(at(a, -EMBED, w))))
        steps.append(("line", A(at(a, 0, w))))
        c = A(at(a, r, w))
        steps.append(("arc", A(at(a, r, h)), c, _ccw(A(at(a, 0, w)), A(at(a, r, h)), c)))
    else:
        steps.append(("start", A(at(a, -EMBED, h))))
        steps.append(("line", A(at(a, 0, h))))
    steps += side(+1, A(at(a, r, h)), B(at(b, -r, h)))
    if r > 0:
        c = B(at(b, -r, w))
        steps.append(("arc", B(at(b, 0, w)), c, _ccw(B(at(b, -r, h)), B(at(b, 0, w)), c)))
        steps.append(("line", B(at(b, EMBED, w))))
        steps.append(("line", B(at(b, EMBED, -w))))
        steps.append(("line", B(at(b, 0, -w))))
        c = B(at(b, -r, -w))
        steps.append(("arc", B(at(b, -r, -h)), c, _ccw(B(at(b, 0, -w)), B(at(b, -r, -h)), c)))
    else:
        steps.append(("line", B(at(b, EMBED, h))))
        steps.append(("line", B(at(b, EMBED, -h))))
        steps.append(("line", B(at(b, 0, -h))))
    steps += side(-1, B(at(b, -r, -h)), A(at(a, r, -h)))
    if r > 0:
        c = A(at(a, r, -w))
        steps.append(("arc", A(at(a, 0, -w)), c, _ccw(A(at(a, r, -h)), A(at(a, 0, -w)), c)))
        steps.append(("line", A(at(a, -EMBED, -w))))
    else:
        steps.append(("line", A(at(a, -EMBED, -h))))
    return steps


def leaf_outline(x: FlexLeaf, ma: tuple, mb: tuple, nodes=None) -> list:
    """The leaf's outline as path steps `[("line", p) | ("arc", p, centre, ccw) | ("spline", pts, t0, t1)]` from its
    first point (the first step's `p`, a ("start", p)): its roots moved by their bodies' motions `ma`, `mb`, its
    sides straight (`nodes` None) or offset from its bent centreline `nodes` ((x, y, rotation) each, from the solve);
    a tapered leaf's or a notch's sides following its thickness (`_varying_outline`)."""
    if x.varying:
        return _varying_outline(x, ma, mb, nodes)
    ux, uy = x.u
    nx, ny = -uy, ux
    h, r, w = x.t / 2, x.root, x.t / 2 + x.root
    a, b = x.start, x.end

    def at(base, du, dn):
        return (base[0] + du * ux + dn * nx, base[1] + du * uy + dn * ny)

    def side(sign):
        """The side `sign` (+1 left, −1 right) from end a to end b: points, start tangent and end tangent."""
        if nodes is None:
            return None
        beta = math.atan2(uy, ux)
        pts = [(px - sign * h * math.sin(beta + th), py + sign * h * math.cos(beta + th)) for px, py, th in nodes]
        t0 = (math.cos(beta + nodes[0][2]), math.sin(beta + nodes[0][2]))
        t1 = (math.cos(beta + nodes[-1][2]), math.sin(beta + nodes[-1][2]))
        return pts, t0, t1

    A = lambda p: _apply(ma, p)
    B = lambda p: _apply(mb, p)
    steps = []
    left, right = side(+1), side(-1)
    if r > 0:
        steps.append(("start", A(at(a, -EMBED, w))))
        steps.append(("line", A(at(a, 0, w))))
        c = A(at(a, r, w))
        steps.append(("arc", A(at(a, r, h)), c, _ccw(A(at(a, 0, w)), A(at(a, r, h)), c)))
    else:
        steps.append(("start", A(at(a, -EMBED, h))))
    if left is None:
        steps.append(("line", B(at(b, -r, h))))
    else:
        pts, t0, t1 = left
        steps.append(("spline", [B(at(b, -r, h)) if k == len(pts) - 1 else p for k, p in enumerate(pts)][1:], t0, t1))
    if r > 0:
        c = B(at(b, -r, w))
        steps.append(("arc", B(at(b, 0, w)), c, _ccw(B(at(b, -r, h)), B(at(b, 0, w)), c)))
        steps.append(("line", B(at(b, EMBED, w))))
        steps.append(("line", B(at(b, EMBED, -w))))
        steps.append(("line", B(at(b, 0, -w))))
        c = B(at(b, -r, -w))
        steps.append(("arc", B(at(b, -r, -h)), c, _ccw(B(at(b, 0, -w)), B(at(b, -r, -h)), c)))
    else:
        steps.append(("line", B(at(b, EMBED, h))))
        steps.append(("line", B(at(b, EMBED, -h))))
        steps.append(("line", B(at(b, 0, -h))))
    if right is None:
        steps.append(("line", A(at(a, r, -h))))
    else:
        pts, t0, t1 = right
        back = list(reversed(pts))
        back[-1] = A(at(a, r, -h))
        steps.append(("spline", back[1:], (-t1[0], -t1[1]), (-t0[0], -t0[1])))
    if r > 0:
        c = A(at(a, r, -w))
        steps.append(("arc", A(at(a, 0, -w)), c, _ccw(A(at(a, r, -h)), A(at(a, 0, -w)), c)))
        steps.append(("line", A(at(a, -EMBED, -w))))
    else:
        steps.append(("line", A(at(a, -EMBED, -h))))
    return steps


def leaf_sketch(x: FlexLeaf, ma: tuple, mb: tuple, nodes=None) -> Sketch:
    """The leaf's outline (`leaf_outline`) as a `Sketch.path` in the part's xy."""
    steps = leaf_outline(x, ma, mb, nodes)
    path = Sketch.path(start=_q(steps[0][1]))
    for step in steps[1:]:
        if step[0] == "line":
            path = path.line_to(_q(step[1]))
        elif step[0] == "arc":
            path = path.arc_to(_q(step[1]), center=_q(step[2]), ccw=step[3])
        else:
            path = path.spline_through([_q(p) for p in step[1]], start_tangent=step[2], end_tangent=step[3])
    return path.close()


def motions(design: FlexDesign, state: "fx.FlexState | None", model: fx.FlexModel) -> dict:
    """Each body's motion (tx, ty, turn rad) in `state` (None: at rest, none)."""
    if state is None:
        return {b.name: (0.0, 0.0, 0.0) for b in design.bodies}
    return {b.name: state.transform(model.body(b.name)) for b in design.bodies}


def pieces(design: FlexDesign, state: "fx.FlexState | None", model: fx.FlexModel) -> dict:
    """`{name: (kind, [sketches], joined)}`: each body's outline sketches and each leaf's, moved to `state` (None: at
    rest), and the pieces each is joined to (a leaf to its two bodies), for the clearance checks. Cuts are left out."""
    moves = motions(design, state, model)
    out = {}
    for b in design.bodies:
        out[b.name] = ("body", [_moved(s, moves[b.name]) for s in b.sketches], set())
    for x in design.leaves:
        nodes = None if state is None else [tuple(n) for n in state.leaves[x.name].nodes]
        out[x.name] = ("leaf", [leaf_sketch(x, moves[x.a], moves[x.b], nodes)], {x.a, x.b})
        out[x.a][2].add(x.name)
        out[x.b][2].add(x.name)
    return out


def solve_at(design: FlexDesign, travel: float, e: float = NOMINAL_E, stops: tuple = ()) -> "fx.FlexState | None":
    """The state at the drive's `travel` (None at 0 with no stops: the rest pose)."""
    if travel == 0 and not stops:
        return None
    return fx.solve(design.model(e), travel, stops=stops)


def _box(s: Sketch) -> tuple:
    """A sketch's box in the part's xy (x0, y0, x1, y1), from its own spans turned by its placement."""
    u0, u1 = s.span("v")
    v0, v1 = s.span("u")
    ox, oy, turn = _placement(s, "")
    c, sn = math.cos(math.radians(turn)), math.sin(math.radians(turn))
    pts = [(ox + c * u - sn * v, oy + sn * u + c * v) for u in (u0, u1) for v in (v0, v1)]
    return (min(p[0] for p in pts), min(p[1] for p in pts), max(p[0] for p in pts), max(p[1] for p in pts))


def _near(box: tuple, other: tuple, pad: float = EMBED) -> bool:
    return not (box[2] + pad < other[0] or other[2] + pad < box[0]
                or box[3] + pad < other[1] or other[3] + pad < box[1])


def _order(design: FlexDesign) -> list:
    """`[(kind, name, sketch indices)]`: the order the features join the body (each must touch what is built): the
    ground's sketches, then outward from it by leaf, each leaf then the body at its far end, a body's sketches nearest
    the leaf that reaches it first (by box), each then touching one placed before it."""
    def body_steps(b, at):
        boxes = [_box(s) for s in b.sketches]
        hit = (at[0] - EMBED, at[1] - EMBED, at[0] + EMBED, at[1] + EMBED) if at is not None else boxes[0]
        done, left = [], list(range(len(boxes)))
        placed = [hit]
        while left:
            k = next((k for k in left if any(_near(boxes[k], p) for p in placed)), left[0])
            left.remove(k)
            done.append(k)
            placed.append(boxes[k])
        return done

    ground = next(b for b in design.bodies if b.ground)
    out, reached, used = [("body", ground.name, body_steps(ground, None))], {ground.name}, set()
    grown = True
    while grown:
        grown = False
        for x in design.leaves:
            if x.name in used or (x.a in reached) == (x.b in reached):
                if x.name not in used and x.a in reached and x.b in reached:
                    out.append(("leaf", x.name, None))
                    used.add(x.name)
                continue
            out.append(("leaf", x.name, None))
            used.add(x.name)
            far, at = (x.b, x.end) if x.a in reached else (x.a, x.start)
            out.append(("body", far, body_steps(design.body(far), at)))
            reached.add(far)
            grown = True
    return out


_POSE = {"travel": ("length", "a Length", "mm"), "turn": ("angle", "an Angle", "deg"), "load": ("force", "a Force", "N")}


def pose_value(drive: FlexDrive, pose, what: str = "flex.make pose", source=None) -> float:
    """A pose quantity as the drive's value: a length (mm) for a travel, an angle (rad) for a crank, a force (N)
    for a load."""
    dim, kind, unit = _POSE[drive.kind]
    if isinstance(pose, Quantity) and pose.dim != dim:
        raise _bad(f"{what} is {kind} for this mechanism's {'crank' if drive.kind == 'turn' else 'drive'} "
                   f"(its range is in {unit}), got {value_text(pose)}", source)
    if isinstance(pose, (int, float)) and not isinstance(pose, bool) and pose == 0:
        return 0.0
    v = require(pose, dim, what, source).value
    return math.radians(v) if drive.kind == "turn" else float(v)


def material_modulus(part, source=None) -> float:
    """The part's printed material's modulus (MPa), refused when aicad has none."""
    from aicad.process import mechanical_at
    from aicad.profile import active_profile

    material, data = mechanical_at(part, active_profile())
    if data is None:
        raise ModelError(f"the flex kit: aicad has no stiffness for {material!r}, which a load= drive's pose needs: "
                         f"give the part a printed material it has (aicad help materials)", code="feature-failed",
                         source=source)
    return data.e.value


def make(part: Part, mechanism: Mechanism, *, pose=None, travel=None) -> FlexDesign:
    """Builds `mechanism` in `part` (inside its `build()`) at the drive's `pose` (a Length for a travel drive, an
    Angle for a crank, a Force for a load drive; `travel=` is the same keyword's older name): each body
    `self.<name>`, each cut `self.<body>_cut_<k>`, each leaf and notch `self.<name>` (with `thin-wall` allowed on it).
    Returns the frozen design, which `flex.checks` reads."""
    source = caller_source()
    if not isinstance(part, Part) or _recording.get() is not part:
        raise _bad("flex.make(self, m, pose=...) builds the mechanism in the part being built: call it in its "
                   "build()", source)
    if not isinstance(mechanism, Mechanism):
        raise _bad(f"flex.make takes a flex.Mechanism, got {value_text(mechanism)}", source)
    if pose is not None and travel is not None:
        raise _bad("flex.make takes pose= (or its older name travel=), not both", source)
    design = mechanism.freeze()
    d = design.drive
    given = pose if pose is not None else travel
    t = 0.0 if given is None else pose_value(d, given, "flex.make pose", source)
    if not d.lo - 1e-9 <= t <= d.hi + 1e-9:
        raise _bad(f"pose {d.text(t)} is outside the drive's travel ({d.text(d.lo, 'g')}, {d.text(d.hi, 'g')})",
                   source)
    e = material_modulus(part, source) if d.kind == "load" else NOMINAL_E  # a load's pose depends on the modulus
    model = design.model(e)
    try:
        state = solve_at(design, t, e)
    except fx.SolveError as err:
        raise ModelError(f"the mechanism cannot be solved at {d.text(t)}: {err}", code="feature-failed",
                         source=source) from err
    moves = motions(design, state, model)
    depth = design.depth * mm
    for kind, name, extra in _order(design):
        if kind == "body":
            b = design.body(name)
            for k in extra:
                s = b.sketches[k]
                setattr(part, b.name if k == 0 else f"{b.name}_{k}", Extrude(_moved(s, moves[b.name]), depth))
        else:
            x = design.leaf(name)
            nodes = None if state is None else [tuple(n) for n in state.leaves[x.name].nodes]
            feature = Extrude(leaf_sketch(x, moves[x.a], moves[x.b], nodes), depth)
            setattr(part, x.name, feature)
            part.allow("thin-wall", on=feature, reason=f"flexure {'notch' if x.notch else 'leaf'} {x.name}, "
                                                       f"{x.thinnest:g}mm thick by design: flex.checks reads its "
                                                       f"stress, fatigue, buckling and print")
    for b in design.bodies:
        for k, s in enumerate(b.cuts):
            setattr(part, f"{b.name}_cut_{k}", Extrude(_moved(s, moves[b.name], design.depth), cut=True))
    object.__setattr__(part, "_flex", design)
    object.__setattr__(part, "_flex_travel", t)  # the pose built (the drive's value), which `probes` and `render --field` read
    return design


def design_of(part) -> FlexDesign | None:
    """The design `flex.make` built in `part`, None if it built none."""
    return part.__dict__.get("_flex")


# --- the checks ---------------------------------------------------------------------------------------------------

KINDS = ("stress", "fatigue", "buckling", "print", "clearance", "drive")


@dataclass(frozen=True)
class FlexCheck(Declaration):
    """One of the flex kit's checks of the part's mechanism (`aicad.kits.flex.kernel.flexures`): `kind` one of `KINDS`, the
    life in `cycles`, the `grip` widths (mm) and the static safety factor `safety` (None: the material's short-load
    one)."""

    measured_by = Measured("aicad.kits.flex.kernel.flexures:run")
    scope = "part"

    kind: str = "stress"
    cycles: float = 1e5
    grip: tuple = ()
    safety: float | None = None

    def default_name(self) -> str:
        return f"flex {self.kind}"

    def facet_reads(self) -> tuple:
        """The part's `strength` and `modulus` at its temperature."""
        return (("strength", None), ("modulus", None))


@declares(many=True)
def checks(part, *, cycles: float = 1e5, grip=(), safety: float | None = None) -> tuple:
    """The flex kit's six checks of the mechanism `flex.make` built in `part` (module docstring). In the part's
    `checks()`: `yield from flex.checks(self, cycles=1e5, grip=[20*mm])`."""
    source = caller_source()
    if not isinstance(part, Part) or design_of(part) is None:
        raise ModelError(f"flex.checks takes the part whose build() called flex.make (self), got {value_text(part)}",
                         code="bad-check-args", source=source)
    if not isinstance(cycles, (int, float)) or isinstance(cycles, bool) or not cycles >= 1:
        raise ModelError(f"flex.checks cycles is the life to check, a number of at least 1, got "
                         f"{value_text(cycles)}", code="bad-check-args", source=source)
    widths = tuple(to_mm(w, "flex.checks grip", source) for w in grip)
    design = design_of(part)
    if widths and len(design.jaws) != 2:
        raise ModelError("flex.checks grip= needs the mechanism's two jaws (m.jaw)", code="bad-check-args",
                         source=source)
    if safety is not None and (not isinstance(safety, (int, float)) or safety < 1):
        raise ModelError(f"flex.checks safety is a factor of at least 1, got {value_text(safety)}",
                         code="bad-check-args", source=source)
    return tuple(FlexCheck(kind, float(cycles), widths, safety, source=source) for kind in KINDS)


def probes(part, *, leaves=None) -> tuple:
    """Simulation mode's readings of the mechanism `flex.make` built in `part`, at the pose it was built at, solved
    at the printed material's modulus as the checks are: the actuator's effort (`drive force`, N, its push along its
    direction, negative a pull; a crank's `crank torque`, N·m, counter-clockwise), a load drive's `drive travel` (mm,
    the travel its force reaches), the jaws' `jaw gap` (mm, with two jaws), each hard stop's `<name> force` (N, 0
    while open), each guide's `<body> guide force` (N, the pin's sideways push), and for each leaf (or those named in
    `leaves`) its peak surface `stress` (MPa, its roots' or notch's Kt counted, as `flex stress` reads it) and `strain`
    (%, that stress over the modulus: the material read as linear). In the part's `probes()`:
    `yield from flex.probes(self)`; swept with `aicad sim parts/x.py --sweep travel=-2mm..2mm` (or the crank's
    `turn=-14deg..14deg`, a load's `push=0N..5N`)."""
    from aicad.kits.flex import flex_rules as rules
    from aicad.process import mechanical_at
    from aicad.profile import active_profile
    from aicad.core.probes import probe

    source = caller_source()
    design = design_of(part) if isinstance(part, Part) else None
    if design is None:
        raise ModelError(f"flex.probes takes the part whose build() called flex.make (self), got {value_text(part)}",
                         code="bad-probe", source=source)
    names = [x.name for x in design.leaves]
    chosen = names if leaves is None else list(leaves)
    unknown = [n for n in chosen if n not in names]
    if unknown:
        raise ModelError(f"flex.probes leaves: no leaf {', '.join(map(repr, unknown))} (leaves: {', '.join(names)})",
                         code="bad-probe", source=source)
    material, data = mechanical_at(part, active_profile())
    if data is None:
        raise ModelError(f"flex.probes: aicad has no stiffness for {material!r}: give the part a printed material it "
                         f"has (aicad help materials)", code="bad-probe", source=source)
    e = data.e.value
    travel = part.__dict__.get("_flex_travel", 0.0)
    model = design.model(e)
    state = solve_at(design, travel, e)
    d = design.drive
    effort = 0.0 if state is None else state.force
    if d.kind == "turn":
        out = [probe("crank torque", effort * N * mm)]
    else:
        out = [probe("drive force", effort * N)]
    if d.kind == "load":
        out.append(probe("drive travel", (0.0 if state is None else state.moved) * mm))
    gap = design.jaw_gap(state, model)
    if gap is not None:
        out.append(probe("jaw gap", gap * mm))
    for s in design.stops:
        out.append(probe(f"{s.name} force", (0.0 if state is None else state.contacts[s.name]) * N))
    seen: dict = {}
    for k, g in enumerate(design.guides):
        seen[g.body] = seen.get(g.body, 0) + 1
        label = f"{g.body} guide{'' if seen[g.body] == 1 else seen[g.body]} force"
        out.append(probe(label, (0.0 if state is None else state.guide_forces[k]) * N))
    for x in design.leaves:
        if x.name not in chosen:
            continue
        stress = 0.0 if state is None else rules.peak_stress(state.leaves[x.name].fibres, x.kts())[0]
        out.append(probe(f"{x.name} stress", stress * MPa))
        out.append(probe(f"{x.name} strain", stress / e * 100, unit="%"))
    return tuple(dataclasses.replace(p, source=source) for p in out)


def flex_text() -> str:
    """`aicad help flex` (MCP aicad://reference/flex): the flexure kit."""
    return "\n".join([
        "The flexure kit: a one-piece compliant mechanism whose bodies are joined by leaves that bend.",
        "",
        "  from aicad.kits import flex  (a kit: not in from aicad import ...)",
        "  m = flex.Mechanism(depth=10*mm)                 the mechanism lies in the part's xy, extruded along z",
        "  m.body(\"base\", Sketch.rect(...).at(x, y), ground=True)   the one body held still",
        "  m.body(\"arm\", sketch, ..., cuts=[slot])          a rigid body: its sketches' union; cuts move with it",
        "  m.leaf(\"h\", \"base\", \"arm\", start=(x, y), end=(x, y), t=0.8*mm, root=1*mm)",
        "      a leaf from body a's edge to body b's, square to both; root fillets drawn with the bodies",
        "      t=(1.2*mm, 0.8*mm): tapered, its ends' thickness to its middle's",
        "  m.notch(\"n\", \"base\", \"arm\", at=(x, y), along=(0, 1), t=0.9*mm, r=4*mm)   a circular notch hinge",
        "      r=(6*mm, 3*mm), shape=\"elliptical\": an elliptical one (semi-axes along it, across it)",
        "  one drive:",
        "  m.drive(\"arm\", at=(x, y), along=(1, 0), travel=(-4*mm, 4*mm), force=12*N)   a point moved (a Length pose)",
        "  m.drive(\"arm\", at=(x, y), along=(1, 0), load=(0*N, 5*N))   a force given, the travel the result (a Force)",
        "  m.crank(\"shuttle\", centre=(x, y), pin=(x, y), slot=(1, 0), turn=(-14*deg, 14*deg), torque=0.09*N*m)",
        "      a servo's horn: its pin in the body's slot (a Scotch yoke), or pinned (slot=None); an Angle pose",
        "  m.guide(\"shuttle\", at=(x, y), along=(0, 1))   a ground pin in the body's slot: holds it across",
        "  m.stop(\"end\", \"shuttle\", at=(x, y), along=(0, -1), gap=3*mm, against=None)   a hard stop (contact)",
        "  m.jaw(\"jaw_l\", \"arm_l\", at=(x, y), closing=(1, 0))   two jaws, for grip=",
        "  flex.make(self, m, pose=self.turn)   builds it at that pose (a param: render -o turn=..., sim --sweep)",
        "  yield from flex.checks(self, cycles=1e5, grip=[20*mm])",
        "  yield from flex.probes(self)   in probes(): the drive's force or torque, jaw gap, stops, guides, leaves",
        "",
        "The solve: each leaf a chain of co-rotational beams (an elastica: large deflection, its stretch, and the",
        "bodies' turns), each element at its own section for a taper or a notch; the drive a held travel or turn whose",
        "reaction is the actuator's force or torque, or a given force; guides held constraints; stops contacts in an",
        "active set (open, or closed and pushing). Printed at rest (0): a range either side halves the peak stress.",
        "",
        "Checks over the drive's two ends and each grip: flex stress (with the roots' or notch's Kt, under the",
        "short-load allowable along the layers), flex fatigue (the range by Goodman, under the S-N strength at cycles",
        "over 2; printed PETG only: Kim and Huang 2021), flex buckling (compression under half the Euler load, a",
        "varying leaf's at its thinnest), flex print (the leaf's depth along the print direction, two whole lines",
        "thick at its thinnest, the gaps at rest), flex clearance (no two pieces touch along the travel, but a closed",
        "stop's) and flex drive (the force or torque needed under force= or torque=, a load's travel; the jaws' gap and",
        "grip, the guides' and stops' forces).",
        "Warnings: flex-fatigue (no S-N data, or past it), flex-layers (a leaf lying flat or not whole lines),",
        "flex-root (a sharp root).",
    ])

# the kit's declaration (`aicad.kit`): found by `aicad/builtin_kits/flex.kit`
KIT = register(Kit(
    name="flex", module=__name__, part_fields=("aicad.kits.flex.kernel.flex_fields:span",),
    summary="one-piece compliant mechanisms: leaves that bend, poses, stress, fatigue and print checks",
    # its checks' warnings (`flex.kernel.flexures`): a leaf's life unknown or past its S-N data, a leaf lying flat or not
    # whole extrusion lines thick, a leaf meeting its body with no root fillet
    warnings=("flex-fatigue", "flex-layers", "flex-root"),
    readers=(Reader("flex.checks", ("strength[part]", "modulus[part]"), "a leaf's strength and stiffness at its part's "
                    "temperature", ("aicad.kits.flex.kernel.flexures", "aicad.kits.flex.kernel.flex_fields")),)))
