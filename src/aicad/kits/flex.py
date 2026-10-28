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
            flex.make(self, m, travel=self.travel)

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
that, shear counts and the model does not hold). The leaf is the feature `self.<name>`, and the kit allows
`thin-wall` on it when it is straight, as printed (it is thin by design: `flex.checks` reads it; a bent leaf's sides
are B-splines, which the lint does not read). The leaf runs `EMBED` into each body past its edge.

**The drive.** `m.drive(body, at=, along=, travel=(lo, hi), force=None)`: an actuator moves `body`'s point `at` along
the unit `along`, from `lo` to `hi` (the rest pose, 0, between them: the part is printed, and stress-free, at 0).
`force=` the actuator's available force (N; a `Sourced` value names where it comes from), which `flex drive` checks.
Printing the part in the middle of its travel halves each leaf's peak stress for the same stroke.

**Jaws.** `m.jaw(name, body, at=, closing=)`: two jaws, each a body's point and the unit direction it closes along.
`flex.checks(self, grip=[w, ...])` solves the drive's closing end with an object `w` wide between them: each jaw
stops where it meets the object, and the drive goes on to its end, pressing them on it.

**Poses.** `flex.make(self, m, travel=t)` solves the mechanism at the drive's travel `t` (`aicad.structure.flexure`:
co-rotational beams, so a leaf bends as an elastica, and every body moves where the leaves let it) and builds it
there: each body moved and turned, each leaf its bent centreline offset either side (B-spline sides, its roots
turned with their bodies). So a param that sets `travel` renders the mechanism open, closed or anywhere between, and
`aicad render -o travel=...` shows it; the print is the rest pose. `--field stress` (or `deflection`) colours the
leaves by the solve at that travel, and `--animate travel=LO:HI --field stress` plays it opening and closing
(`aicad.kernel.fields`).

**Checks** (`flex.checks(self, cycles=1e5, grip=(), safety=None)`, `aicad.kernel.flexures`): over the drive's travel
(each end, and each grip):
- `flex stress`: each leaf's peak surface stress, its roots' Kt (`aicad.flex_rules.kt_root`) counted, under the
  printed material's short-load allowable along the layers (across them for a leaf whose length runs along the print
  direction; `aicad help structure`);
- `flex fatigue`: the stress range at each surface point between the travel's two ends, as a fully reversed amplitude
  by Goodman's line, under the material's S-N strength at `cycles` over 2 (printed PETG: Kim and Huang 2021; another
  material, or a life past the data's longest, warns `flex-fatigue`);
- `flex buckling`: each leaf's compression under half its Euler load (held square at both ends);
- `flex print`: each leaf's depth along the print direction (its length along it fails: bent across its layers;
  lying flat warns `flex-layers`), its thickness at least two whole extrusion lines at `[fdm] nozzle` (a part-line
  width warns `flex-layers` too), a sharp root warns `flex-root`, and every two pieces not joined at least
  `flex_rules.MIN_GAP` (or the nozzle) apart at rest, or they fuse on the bed;
- `flex clearance`: no two pieces not joined touch anywhere along the travel (`SAMPLES` poses) or in a grip;
- `flex drive`: the force the actuator must give along the travel and in each grip, under its `force=`; and the
  jaws' gap over the travel and each grip's force, reported.

**Probes** (`flex.probes(self, leaves=None)`, simulation mode: `aicad.sim`): in the part's `probes()`, the pose's
readings: the drive's force, the jaws' gap, and each leaf's peak stress and strain, so `aicad sim --sweep
travel=...` plots them over the drive's travel.

Not modelled: leaves of varying thickness, notch hinges (a leaf with roots stands in), out-of-plane loads and twist,
contact between bodies beyond the jaws' grip, creep and stress relaxation in a held grip, and the drive's own guide (a
body the drive moves is held only along `along` and by the leaves).

Pure Python: never imports OCP or `aicad.kernel`."""
import dataclasses
import math
from dataclasses import dataclass

from aicad.cards._core import Sourced
from aicad.checks import Declaration, Measured, declares
from aicad.core.features import Extrude
from aicad.core.graph import ModelError
from aicad.core.part import Part, _recording
from aicad.core.placement import Placement
from aicad.core.sketch import Sketch
from aicad.core.units import MPa, N, Quantity, deg, mm, require, to_mm, value_text
from aicad.errors import caller_source
from aicad.structure import flexure as fx

__all__ = ["Design", "FlexCheck", "Mechanism", "checks", "design_of", "flex_text", "make", "pieces", "probes"]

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
            or not all(isinstance(c, (int, float)) and not isinstance(c, bool) and math.isfinite(c) for c in v)):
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
    """A leaf as declared: from body `a` at `start` to body `b` at `end` (mm), `t` thick, `root` its fillets' radius."""

    name: str
    a: str
    b: str
    start: tuple
    end: tuple
    t: float
    root: float
    source: str | None = None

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


@dataclass(frozen=True)
class Drive:
    body: str
    at: tuple
    along: tuple
    lo: float
    hi: float
    force: float | None
    force_text: str | None
    source: str | None = None


@dataclass(frozen=True)
class Jaw:
    name: str
    body: str
    at: tuple
    closing: tuple
    source: str | None = None


@dataclass(frozen=True)
class Design:
    """A mechanism as `flex.make` froze it: its `depth` (mm), bodies, leaves, drive and jaws."""

    depth: float
    bodies: tuple
    leaves: tuple
    drive: Drive
    jaws: tuple

    def body(self, name: str) -> FlexBody:
        return next(b for b in self.bodies if b.name == name)

    def leaf(self, name: str) -> FlexLeaf:
        return next(x for x in self.leaves if x.name == name)

    def model(self, e: float = NOMINAL_E) -> fx.Model:
        """The solver's model at modulus `e` (MPa): each body's reference the mean of the points on it."""
        on: dict = {b.name: [] for b in self.bodies}
        for x in self.leaves:
            a, b = x.free
            on[x.a].append(a)
            on[x.b].append(b)
        on[self.drive.body].append(self.drive.at)
        for j in self.jaws:
            on[j.body].append(j.at)
        bodies = tuple(fx.Body(b.name, (sum(p[0] for p in on[b.name]) / len(on[b.name]),
                                        sum(p[1] for p in on[b.name]) / len(on[b.name])) if on[b.name] else (0.0, 0.0),
                               b.ground) for b in self.bodies)
        leaves = tuple(fx.Leaf(x.name, x.a, x.b, *x.free, x.t, self.depth, e) for x in self.leaves)
        return fx.Model(bodies, leaves, fx.Push(self.drive.body, self.drive.at, self.drive.along))

    def jaw_gap(self, state: "fx.State | None", model: fx.Model) -> float | None:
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
        self.drive_: Drive | None = None
        self.jaws: list = []

    def _names(self) -> set:
        return {b.name for b in self.bodies} | {x.name for x in self.leaves} | {j.name for j in self.jaws}

    def _fresh(self, name, what: str) -> str:
        if not isinstance(name, str) or not name.isidentifier() or name.startswith("_"):
            raise _bad(f"a {what}'s name is a plain identifier, like 'arm_r', got {value_text(name)}")
        if name in self._names():
            raise _bad(f"{name!r} is already a body, leaf or jaw of this mechanism")
        return name

    def _body(self, name, what: str) -> FlexBody:
        found = next((b for b in self.bodies if b.name == name), None)
        if found is None:
            names = ", ".join(b.name for b in self.bodies) or "none yet"
            raise _bad(f"{what} {value_text(name)} is not a body of this mechanism (bodies: {names}): declare it "
                       f"with m.body() first")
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

    def leaf(self, name: str, a: str, b: str, *, start, end, t: Quantity, root: Quantity = 1 * mm) -> None:
        """A leaf `t` thick from body `a` at `start` to body `b` at `end`, with root fillets of radius `root`."""
        name = self._fresh(name, "leaf")
        self._body(a, f"leaf {name!r}'s body a")
        self._body(b, f"leaf {name!r}'s body b")
        if a == b:
            raise _bad(f"leaf {name!r} joins body {a!r} to itself")
        p, q = _point(start, f"leaf {name!r} start"), _point(end, f"leaf {name!r} end")
        thick, r = to_mm(t, f"leaf {name!r} t"), to_mm(root, f"leaf {name!r} root")
        if thick <= 0 or r < 0:
            raise _bad(f"leaf {name!r}: t must be positive and root zero or more, got t {value_text(t)}, root "
                       f"{value_text(root)}")
        free = math.dist(p, q) - 2 * r
        if free < SLENDER * thick:
            raise _bad(f"leaf {name!r} bends over {free:.3g}mm (its length {math.dist(p, q):.3g}mm less its two "
                       f"{r:g}mm roots), under {SLENDER:g} x its {thick:g}mm thickness: too short to read as a beam; "
                       f"lengthen it or thin it", )
        self.leaves.append(FlexLeaf(name, a, b, p, q, thick, r, caller_source()))

    def drive(self, body: str, *, at, along, travel, force: Quantity | None = None) -> None:
        """An actuator moving `body`'s point `at` along `along`, over `travel` = (lo, hi), `force` available."""
        if self.drive_ is not None:
            raise _bad("this mechanism already has its drive: one actuator moves it")
        found = self._body(body, "the drive's body")
        if found.ground:
            raise _bad(f"the drive moves {body!r}, the ground: it cannot move")
        p, d = _point(at, "drive at"), _unit(along, "drive along")
        if not isinstance(travel, (tuple, list)) or len(travel) != 2:
            raise _bad(f"drive travel is (lo, hi), lengths with the rest pose 0 between them, got {value_text(travel)}")
        lo, hi = to_mm(travel[0], "drive travel lo"), to_mm(travel[1], "drive travel hi")
        if not lo <= 0 <= hi or lo == hi:
            raise _bad(f"drive travel ({lo:g}mm, {hi:g}mm) must run from at most 0 to at least 0, not both 0: the "
                       f"part is printed at rest, 0")
        f = text = None
        if force is not None:
            f = require(force, "force", "drive force").value
            if f <= 0:
                raise _bad(f"drive force is the actuator's available force, positive, got {value_text(force)}")
            src = getattr(force, "source", None) if isinstance(force, Sourced) else None
            text = f"{f:.3g}N" + (f" ({src.title}: {src.where})" if src is not None else "")
        self.drive_ = Drive(body, p, d, lo, hi, f, text, caller_source())

    def jaw(self, name: str, body: str, *, at, closing) -> None:
        """A jaw: `body`'s point `at`, closing along `closing`."""
        name = self._fresh(name, "jaw")
        self._body(body, f"jaw {name!r}'s body")
        if len(self.jaws) == 2:
            raise _bad("a mechanism grips with two jaws")
        self.jaws.append(Jaw(name, body, _point(at, f"jaw {name!r} at"), _unit(closing, f"jaw {name!r} closing"),
                             caller_source()))

    def freeze(self) -> Design:
        if self.drive_ is None:
            raise _bad("the mechanism has no drive: m.drive(body, at=, along=, travel=) says what moves it")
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
        return Design(self.depth, tuple(self.bodies), tuple(self.leaves), self.drive_, tuple(self.jaws))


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


def leaf_outline(x: FlexLeaf, ma: tuple, mb: tuple, nodes=None) -> list:
    """The leaf's outline as path steps `[("line", p) | ("arc", p, centre, ccw) | ("spline", pts, t0, t1)]` from its
    first point (the first step's `p`, a ("start", p)): its roots moved by their bodies' motions `ma`, `mb`, its
    sides straight (`nodes` None) or offset from its bent centreline `nodes` ((x, y, rotation) each, from the solve)."""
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

    A = lambda p: _apply(ma, p)  # noqa: E731
    B = lambda p: _apply(mb, p)  # noqa: E731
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


def motions(design: Design, state: "fx.State | None", model: fx.Model) -> dict:
    """Each body's motion (tx, ty, turn rad) in `state` (None: at rest, none)."""
    if state is None:
        return {b.name: (0.0, 0.0, 0.0) for b in design.bodies}
    return {b.name: state.transform(model.body(b.name)) for b in design.bodies}


def pieces(design: Design, state: "fx.State | None", model: fx.Model) -> dict:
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


def solve_at(design: Design, travel: float, e: float = NOMINAL_E, stops: tuple = ()) -> "fx.State | None":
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


def _order(design: Design) -> list:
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


def make(part: Part, mechanism: Mechanism, *, travel: Quantity = 0 * mm) -> Design:
    """Builds `mechanism` in `part` (inside its `build()`) at the drive's `travel`: each body `self.<name>`, each cut
    `self.<body>_cut_<k>`, each leaf `self.<name>` (with `thin-wall` allowed on it). Returns the frozen design, which
    `flex.checks` reads."""
    source = caller_source()
    if not isinstance(part, Part) or _recording.get() is not part:
        raise _bad("flex.make(self, m, travel=...) builds the mechanism in the part being built: call it in its "
                   "build()", source)
    if not isinstance(mechanism, Mechanism):
        raise _bad(f"flex.make takes a flex.Mechanism, got {value_text(mechanism)}", source)
    design = mechanism.freeze()
    t = to_mm(travel, "flex.make travel", source)
    d = design.drive
    if not d.lo - 1e-9 <= t <= d.hi + 1e-9:
        raise _bad(f"travel {t:g}mm is outside the drive's travel ({d.lo:g}mm, {d.hi:g}mm)", source)
    model = design.model()
    try:
        state = solve_at(design, t)
    except fx.SolveError as err:
        raise ModelError(f"the mechanism cannot be solved at a travel of {t:g}mm: {err}", code="feature-failed",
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
            if nodes is None:  # straight: the thin-wall lint reads its flat sides (a bent leaf's are B-splines)
                part.allow("thin-wall", on=feature, reason=f"flexure leaf {x.name}, {x.t:g}mm thick by design: "
                                                           f"flex.checks reads its stress, fatigue, buckling and print")
    for b in design.bodies:
        for k, s in enumerate(b.cuts):
            setattr(part, f"{b.name}_cut_{k}", Extrude(_moved(s, moves[b.name], design.depth), cut=True))
    object.__setattr__(part, "_flex", design)
    object.__setattr__(part, "_flex_travel", t)  # the pose built, which `probes` and `render --field` read
    return design


def design_of(part) -> Design | None:
    """The design `flex.make` built in `part`, None if it built none."""
    return part.__dict__.get("_flex")


# --- the checks ---------------------------------------------------------------------------------------------------

KINDS = ("stress", "fatigue", "buckling", "print", "clearance", "drive")


@dataclass(frozen=True)
class FlexCheck(Declaration):
    """One of the flex kit's checks of the part's mechanism (`aicad.kernel.flexures`): `kind` one of `KINDS`, the
    life in `cycles`, the `grip` widths (mm) and the static safety factor `safety` (None: the material's short-load
    one)."""

    measured_by = Measured("aicad.kernel.flexures:run")

    kind: str = "stress"
    cycles: float = 1e5
    grip: tuple = ()
    safety: float | None = None

    def default_name(self) -> str:
        return f"flex {self.kind}"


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
    """Simulation mode's readings of the mechanism `flex.make` built in `part`, at the travel it was built at (its
    pose), solved at the printed material's modulus as the checks are: the `drive force` (N, the actuator's push
    along its direction; negative, a pull), the jaws' `jaw gap` (mm, with two jaws), and for each leaf (or
    those named in `leaves`) its peak surface `stress` (MPa, its roots' Kt counted, as `flex stress` reads it) and
    `strain` (%, that stress over the modulus: the material read as linear). In the part's `probes()`:
    `yield from flex.probes(self)`; swept with `aicad sim parts/x.py --sweep travel=-2mm..2mm`."""
    from aicad import flex_rules as rules
    from aicad.process import mechanical_of
    from aicad.profile import active_profile
    from aicad.sim import probe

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
    material, data = mechanical_of(part, active_profile())
    if data is None:
        raise ModelError(f"flex.probes: aicad has no stiffness for {material!r}: give the part a printed material it "
                         f"has (aicad help materials)", code="bad-probe", source=source)
    e = data.e.value
    travel = part.__dict__.get("_flex_travel", 0.0)
    model = design.model(e)
    state = solve_at(design, travel, e)
    out = [probe("drive force", (0.0 if state is None else state.force) * N)]
    gap = design.jaw_gap(state, model)
    if gap is not None:
        out.append(probe("jaw gap", gap * mm))
    for x in design.leaves:
        if x.name not in chosen:
            continue
        stress = 0.0 if state is None else rules.peak_stress(state.leaves[x.name].fibres, rules.kt_root(x.t, x.root))[0]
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
        "  m.drive(\"arm\", at=(x, y), along=(1, 0), travel=(-4*mm, 4*mm), force=12*N)",
        "      the actuator: a body's point moved along a direction, the rest pose 0 within the travel",
        "  m.jaw(\"jaw_l\", \"arm_l\", at=(x, y), closing=(1, 0))   two jaws, for grip=",
        "  flex.make(self, m, travel=self.travel)   builds it at that travel (a Length param: the pose)",
        "  yield from flex.checks(self, cycles=1e5, grip=[20*mm])",
        "",
        "The solve: each leaf a chain of co-rotational beams (an elastica: large deflection, its stretch, and the",
        "bodies' turns), the drive a held travel whose reaction is the actuator's force. Printed at rest (0): a",
        "travel either side of it halves the peak stress for the same stroke.",
        "",
        "Checks over the travel's two ends and each grip: flex stress (with the roots' Kt, under the short-load",
        "allowable along the layers), flex fatigue (the range by Goodman, under the S-N strength at cycles over 2;",
        "printed PETG only: Kim and Huang 2021), flex buckling (compression under half the Euler load), flex print",
        "(the leaf's depth along the print direction, two whole lines thick, the gaps at rest), flex clearance (no",
        "two pieces touch along the travel) and flex drive (the force needed under force=; the jaws' gap and grip).",
        "Warnings: flex-fatigue (no S-N data, or past it), flex-layers (a leaf lying flat or not whole lines),",
        "flex-root (a sharp root).",
    ])
