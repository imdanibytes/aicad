"""A grown body (grown bodies spec §3): a part's body laid out from what it must do, then drawn in a form.

    self.plane = Datum.frame(normal="+x")
    self.body = Grow(self.plane, thickness=20 * mm,
                     space=Sketch.rect(96 * mm, 40 * mm).at(0 * mm, -20 * mm),
                     keep=[Grow.boss((38 * mm, -20 * mm), Sketch.rect(14 * mm, 40 * mm)), ...],
                     avoid=[Sketch.circle(27 * mm)],
                     loads=[Grow.bearing((0 * mm, 0 * mm), 27 * mm, 20.3 * kN, toward=(0, -1))],
                     supports=[Grow.fixed((38 * mm, -2 * mm)), Grow.guided((48 * mm, -20 * mm), "v"), ...],
                     form="soft", margin=3)

Everything lies in the plane's (u, v): a point is `(u, v)` (two lengths) or a port of the part (its frame's origin,
projected onto the plane), a sketch is placed in the plane by `.at(u, v)` (or `.at(u, v, turn=)`), a force is
`(fu, fv)`. The members are laid out (`aicad.kits.grown.kernel.layout`) and the region drawn in the form
(`aicad.kits.grown.kernel.form`); the kernel sweeps it `thickness` along the plane's normal, drafted by the process's taper
(narrower away from the plane). The process's rules (`aicad.process.grow_rules_of`, in the plane at the thickness) set
the thinnest member, the corner radii, the taper and the allowables; `min_member=` and `round=` override its thinnest
member and its corner radii.

Faces: `start` (on the plane), `end` (the far face), `side` (every grown side face), `keep[i]` (the side faces
lying on keep i's outline: a boss's flanks, a ring's bore) and `pocket` (a flanged body's pockets: `section=`, a thin
web with full-thickness rims along its edges, grown bodies spec §5d; a casting's and a moulding's default where the
mould draws its faces). Each `Grow` brings its own check, `grown_ok`
(`GrownOk`, `grown_checks`): each member's section read from the part's body as built (every feature after the
`Grow` included), the frame re-solved, and every member's strength and buckling held to the margin.

Pure Python: never imports OCP or `aicad.kernel`."""
import math
import re
from dataclasses import dataclass, field
from numbers import Real

from aicad.core.datums import frame_refs
from aicad.core.declaration import Declaration, Measured
from aicad.core.directions import DIRECTIONS
from aicad.core.features import refs_of_face
from aicad.core.graph import Feature, ModelError, Ref
from aicad.core.graph import bad_feature_args as _args
from aicad.core.grow_types import SECTIONS
from aicad.core.part import Port
from aicad.core.placement import SelfPlaced
from aicad.core.sketch import Sketch
from aicad.core.sketch_path import SketchPath
from aicad.core.units import Quantity, require, to_mm, value_text
from aicad.errors import UnknownRoleError, caller_source
from aicad.process import grow_rules_of, process_of, processes
from aicad.settings import keys, unchecked

OBJECTIVES = ("mass", "cost")
BEARING_NODES = 9  # the least nodes a bearing's load is spread over (cosine over its loaded half)
_PLANE_AXES = {"+u": (1.0, 0.0), "-u": (-1.0, 0.0), "+v": (0.0, 1.0), "-v": (0.0, -1.0), "u": (1.0, 0.0),
               "v": (0.0, 1.0)}


def _number(x) -> bool:
    return isinstance(x, Real) and not isinstance(x, bool) and math.isfinite(x)


def _at(value, what: str, source: str | None):
    """A point in the plane: `(u, v)` in mm, or a `Port` of the part (resolved by the kernel)."""
    if isinstance(value, Port):
        return value
    if isinstance(value, (tuple, list)) and len(value) == 2 and all(isinstance(c, Quantity) for c in value):
        return tuple(to_mm(c, f"{what} {axis}", source) + 0.0 for c, axis in zip(value, "uv"))
    raise _args(f"{what} is a point in the plane, (u, v) as two lengths like (10*mm, -5*mm), or a port of the part; "
                f"got {value_text(value)}", source)


def _direction(value, what: str, source: str | None) -> tuple:
    """A direction: `("plane", (du, dv))` for a unit (u, v) or `"+u"` ... `"-v"`, or `("part", (x, y, z))` for a
    direction in the part's axes (`"+x"` ... `"-z"`, or a 3-tuple), which the kernel projects onto the plane."""
    if isinstance(value, str) and value in _PLANE_AXES:
        return ("plane", _PLANE_AXES[value])
    if isinstance(value, str) and value in DIRECTIONS:
        return ("part", DIRECTIONS[value])
    if isinstance(value, str) and value in ("x", "y", "z"):
        return ("part", DIRECTIONS["+" + value])
    if isinstance(value, (tuple, list)) and len(value) in (2, 3) and all(_number(c) for c in value):
        n = math.sqrt(sum(float(c) ** 2 for c in value))
        if n > 0:
            unit = tuple(float(c) / n for c in value)
            return ("plane", unit) if len(value) == 2 else ("part", unit)
    raise _args(f"{what} is a direction in the plane, (du, dv) like (0, -1) or \"+u\" ... \"-v\", or one in the part's "
                f"axes, \"+x\" ... \"-z\" (it must lie in the plane); got {value_text(value)}", source)


def _length(value, what: str, source: str | None, *, positive: bool = True) -> float:
    x = to_mm(value, what, source)
    if positive and not x > 0:
        raise _args(f"{what} is more than 0mm, got {value_text(value)}", source)
    return x + 0.0


def _sketch(value, what: str, source: str | None) -> Sketch:
    """A closed sketch placed in the plane by `.at(u, v[, turn=])` or not at all."""
    if isinstance(value, SketchPath):
        raise value.not_closed(source)
    if not isinstance(value, Sketch):
        raise _args(f"{what} is a closed Sketch, like Sketch.rect(96*mm, 40*mm).at(0*mm, -20*mm), got "
                    f"{value_text(value)}", source)
    if value.kind == "text":
        raise _args(f"{what} is a closed outline, not lettering", source)
    p = value.placement
    if p is not None and (p.ref is not None or p.poses is not None or p.targets is not None or p.point is not None
                          or p.axes is not None or p.lift):
        raise _args(f"{what} is placed in the grown body's plane with .at(u, v) (and turn=) only, not .on(), "
                    f".at_each(), a lift or an axis", source)
    return value


@dataclass(frozen=True)
class GrowKeep:
    """A region a grown body keeps solid: `kind` "boss" (`sketch` at `at`), "ring" (`centre`, `inner` radius, `wall`,
    `span` (from, to) in degrees counter-clockwise from +u, None all round), "hole" (a stated hole: its finished bore
    `inner` radius about `at`, cast `stock` under it (0: cast to size), a whole ring `wall` thick round the finished
    bore, 0 the process's least member, its bore kept empty) or "sketch" (`sketch` as placed)."""

    kind: str
    at: object = None
    sketch: Sketch | None = None
    inner: float = 0.0
    wall: float = 0.0
    span: tuple | None = None
    stock: float = 0.0


@dataclass(frozen=True)
class GrowLoad:
    """A load on a grown body: `kind` "force" (`force` (fu, fv) N at `at`), "bearing" (`total` N over the half of
    the circle radius `r` about `at` facing `toward`, cosine spread over at least `BEARING_NODES` nodes) or
    "pressure" (`p` MPa on the edge through `points`, the body on their left)."""

    kind: str
    at: object = None
    force: tuple = (0.0, 0.0)
    r: float = 0.0
    total: float = 0.0
    toward: tuple = ("plane", (0.0, -1.0))
    nodes: int = BEARING_NODES
    points: tuple = ()
    p: float = 0.0
    source: str | None = field(default=None, compare=False, repr=False)


@dataclass(frozen=True)
class GrowSupport:
    """Where a grown body is held: `kind` "fixed" (held both ways in the plane at `at`), "guided" (free along
    `along`, held across it: a register face), "contact" (free along the face, pushing the body only the way
    `along` names, never pulling: a seat, a register side, a joint face) or "pin" (a pin of radius `r` in a bore
    about `at`: the body held from moving, free to turn about it)."""

    kind: str
    at: object = None
    along: tuple | None = None
    r: float = 0.0


@dataclass(frozen=True, eq=False, repr=False)
class KeepRef(Ref):
    """`grow.keep`: the side faces of every keep; `grow.keep[i]` those lying on keep i's outline."""

    def __getitem__(self, i) -> Ref:
        n = len(self.node.keeps)
        if isinstance(i, bool) or not isinstance(i, int) or not 0 <= i < n:
            raise UnknownRoleError(f"{self.node.path}.keep has {n} keep{'s' if n != 1 else ''}: keep[0] to "
                                   f"keep[{n - 1}], not keep[{value_text(i)}]" if n else
                                   f"{self.node.path} keeps nothing (keep=[]), so it has no keep[{value_text(i)}]",
                                   source=caller_source())
        return Ref(self.node, "keep", key=i, index=self.index)


class Grow(SelfPlaced, Feature):
    """A body grown in a plane from a brief (the module): `plane` (a datum, an origin or a flat face ref) whose (u,
    v) the brief is drawn in; `thickness` swept along its normal; `space` the closed sketch it may fill (hard);
    `keep` regions kept solid (`Grow.boss`, `Grow.ring`, `Grow.hole`, or a placed sketch); `avoid` sketches kept empty; `loads`
    (`Grow.force`, `Grow.bearing`, `Grow.pressure`): a list (one case) or a list of lists (cases); `supports`
    (`Grow.fixed`, `Grow.guided`, `Grow.contact`, `Grow.pin`); `form` the form language ("soft", "boxy", "smooth"; None the process's); `margin`
    the safety factor on the allowables; `objective` "mass" or "cost" (one material: the same layout); `min_member`
    and `round` override the process's thinnest member and its corner radii. `section` "flat" (the outline swept at
    the full thickness) or "flanged" (a thin web with full-thickness rims along every edge, an I in section, sized for
    least mass at the margin: grown bodies spec §5d); None the process's (flanged for a casting or a moulding whose
    faces the mould draws, else flat). Faces: `start`, `end`, `side`, `keep[i]`, and a flanged body's `pocket` (each
    pocket's walls and floor). Never a pattern: pattern a part holding it."""

    _place_instead = 'its plane places it; to repeat one, pattern a part holding it'
    ROLES = ("start", "end", "side", "keep", "pocket")
    applied_by = "aicad.kits.grown.kernel.apply:apply"
    inspected_by = "aicad.kits.grown.kernel.check:inspected"
    build_seconds = 120.0
    REFERENCE = (
        "a body grown from its brief in a plane (Datum.frame or a face): space a Sketch placed .at(u, v) it may "
        "fill; keep=[Grow.boss((u, v), sketch), Grow.ring((u, v), inner=, wall=, span=(a0, a1))] regions it must "
        "hold; avoid=[sketches] it stays out of; loads=[Grow.force(at, (fu, fv)), Grow.bearing(centre, r, total, "
        "toward=(du, dv)), Grow.pressure([p0, p1, ...], p)] or a list of such cases; supports=[Grow.fixed(at), "
        "Grow.guided(at, \"u\" or \"v\"), Grow.contact(at, \"+u\" ... \"-v\") (one-sided: a seat or "
        "register that only pushes)]; at is (u, v) or a port (its load= within 10deg of the force, else "
        "grow-load-direction); members laid out as a truss sized to margin= over the process's allowables "
        "(aicad.process.grow_rules_of), drawn form=\"soft\", \"boxy\" or \"smooth\" (None: soft) and swept "
        "thickness along the plane's n, its sides drafted by the process's taper; min_member= and round= override "
        "the process's; grown_ok checks it, each member's section read from the built body (holes and cuts "
        "after it included) and the frame re-solved, strength and buckling along each member's line; inspect "
        "shows its members and mass against its envelope's; never a pattern")

    def __init__(self, plane, *, thickness: Quantity, space: Sketch, keep: list = (), avoid: list = (),
                 loads: list, supports: list, form: str | None = None, margin: float = 3,
                 objective: str = "mass", min_member: Quantity | None = None, round: Quantity | None = None,
                 section: str | None = None):
        super().__init__()
        src = self._source

        refs = frame_refs(plane, "Grow plane", self)
        if len(refs) != 1:
            raise _args(f"Grow plane is one frame (a datum, an origin or a flat face), got {len(refs)}", src)
        self.plane = refs[0]
        self.thickness = _length(thickness, "Grow thickness", src)
        self.space = _sketch(space, "Grow space", src)
        if not isinstance(keep, (list, tuple)):
            raise _args(f"Grow keep is a list of Grow.boss(...), Grow.ring(...) or sketches, got {value_text(keep)}",
                        src)
        self.keeps = tuple(k if isinstance(k, GrowKeep) else GrowKeep("sketch", sketch=_sketch(k, f"Grow keep[{i}]",
                                                                                              src))
                           for i, k in enumerate(keep))
        if not isinstance(avoid, (list, tuple)):
            raise _args(f"Grow avoid is a list of sketches, got {value_text(avoid)}", src)
        self.avoid = tuple(_sketch(a, f"Grow avoid[{i}]", src) for i, a in enumerate(avoid))
        self.cases = _cases(loads, src)
        if not isinstance(supports, (list, tuple)) or not supports or not all(isinstance(s, GrowSupport)
                                                                              for s in supports):
            raise _args(f"Grow supports is a non-empty list of Grow.fixed(at), Grow.guided(at, along), "
                        f"Grow.contact(at, push) and Grow.pin(centre, r), got "
                        f"{value_text(supports)}", src)
        self.supports = tuple(supports)
        if form is not None and not isinstance(form, str):
            raise _args(f"Grow form is a form's name (\"soft\", \"boxy\", \"smooth\") or None, got {value_text(form)}",
                        src)
        self.form = form
        if not _number(margin) or not margin >= 1:
            raise _args(f"Grow margin is the safety factor on the allowables, a number of at least 1, got "
                        f"{value_text(margin)}", src)
        self.margin = float(margin)
        if objective not in OBJECTIVES:
            raise _args(f"Grow objective is \"mass\" or \"cost\", got {value_text(objective)}", src)
        self.objective = objective
        self.min_member = None if min_member is None else _length(min_member, "Grow min_member", src)
        self.round = None if round is None else _length(round, "Grow round", src, positive=False)
        if self.round is not None and self.round < 0:
            raise _args(f"Grow round is 0mm or more, got {value_text(round)}", src)
        if section is not None and section not in SECTIONS:
            raise _args(f"Grow section is \"flat\", \"flanged\" or None (the process's), got {value_text(section)}",
                        src)
        self.section = section

    def read_profile(self, profile) -> None:
        """The process's rules, which the layout is solved under: every setting of its own section (which of them its
        hook reads turns on the plane, not known before the evaluation), and what else the hook reads, asked for the
        rules in a plane of no matter."""
        process = processes().get(process_of(self.owner, profile, strict=False).value)
        if process is not None and process.settings is not None:
            settings = profile.settings(process.settings)
            for key in keys(type(settings)):
                if f"{process.settings}.{key}" not in unchecked(type(settings)):
                    getattr(settings, key)
        try:
            grow_rules_of(self.owner, profile, (0.0, 0.0, 1.0), thickness=self.thickness)
        except Exception:  # builtin-ok: the evaluation meets the same refusal, and says so at its place
            pass

    # --- the brief's helpers ---------------------------------------------------------------------------------

    @staticmethod
    def boss(at, sketch: Sketch) -> GrowKeep:
        """A region kept solid: `sketch` (unplaced) centred at `at` ((u, v) or a port): a bolt's column, a pad."""
        src = caller_source()
        made = _sketch(sketch, "Grow.boss sketch", src)
        if made.placement is not None:
            raise _args("Grow.boss sketch is placed by the boss's at: leave .at() off it", src)
        return GrowKeep("boss", at=_at(at, "Grow.boss at", src), sketch=made)

    @staticmethod
    def ring(centre, inner: Quantity, wall: Quantity, span: tuple | None = None) -> GrowKeep:
        """A ring kept solid round a bore: from radius `inner` to `inner + wall` about `centre`, over `span` (from,
        to) angles counter-clockwise from +u (None: all round, which joins its keep's ends at +u)."""
        src = caller_source()
        r = _length(inner, "Grow.ring inner", src)
        w = _length(wall, "Grow.ring wall", src)
        arc = None
        if span is not None:
            if not (isinstance(span, (tuple, list)) and len(span) == 2):
                raise _args(f"Grow.ring span is (from, to), two angles like (180*deg, 360*deg), got "
                            f"{value_text(span)}", src)
            a0, a1 = (float(require(a, "angle", "Grow.ring span", src).value) for a in span)
            if not 0 < a1 - a0 < 360:
                raise _args(f"Grow.ring span runs counter-clockwise from its first angle to its second, less than a "
                            f"full turn; got {a0:g}deg to {a1:g}deg", src)
            arc = (a0, a1)
        return GrowKeep("ring", at=_at(centre, "Grow.ring centre", src), inner=r, wall=w, span=arc)

    @staticmethod
    def hole(centre, d: Quantity, wall: Quantity | None = None, stock: Quantity | None = None) -> GrowKeep:
        """A hole the brief states (spec §5b item 4): a bore `d` across (its finished size) about `centre` kept
        empty, and a ring kept solid round it, `wall` thick at its thinnest after the process's taper (None: the
        process's least member, its min wall). The Grow cuts the bore itself: `stock=None` (or 0) casts it to size,
        `d`, and nothing more is needed; `stock=` leaves it `d - 2*stock` as cast, for the part's own
        `Holes(d, ...)` (its fit, its thread) to bore after, and the ring's wall is then held from the finished bore.
        The form draws the ring and the bore as exact circles (a drafted bore a cone, a machined one a cylinder) after
        its own smoothing, never fitted, so the hole stays round; `grown_ok` reads the ring's least wall, against the
        bore as built (a later cut that enlarges it counted), and its roundness."""
        src = caller_source()
        r = _length(d, "Grow.hole d", src) / 2
        w = 0.0 if wall is None else _length(wall, "Grow.hole wall", src)
        extra = 0.0 if stock is None else _length(stock, "Grow.hole stock", src, positive=False)
        if not 0 <= extra < r:
            raise _args(f"Grow.hole stock is 0mm or more and under the radius ({value_text(d)} / 2), got "
                        f"{value_text(stock)}", src)
        return GrowKeep("hole", at=_at(centre, "Grow.hole centre", src), inner=r, wall=w, stock=extra)

    @staticmethod
    def force(at, force: tuple) -> GrowLoad:
        """A point load `force` = (fu, fv), two forces (N), at `at`."""
        src = caller_source()
        if not (isinstance(force, (tuple, list)) and len(force) == 2):
            raise _args(f"Grow.force force is (fu, fv), two forces like (0*N, -500*N), got {value_text(force)}", src)
        f = tuple(float(require(c, "force", f"Grow.force f{axis}", src).value) for c, axis in zip(force, "uv"))
        if not math.hypot(*f) > 0:
            raise _args("Grow.force force is not zero", src)
        return GrowLoad("force", at=_at(at, "Grow.force at", src), force=f, source=src)

    @staticmethod
    def bearing(centre, r: Quantity, total: Quantity, *, toward, nodes: int = BEARING_NODES) -> GrowLoad:
        """A bearing's load: `total` (a force) pressed on the half of the circle radius `r` about `centre` that
        faces `toward`, spread as the cosine of the angle from `toward` over `nodes` points (at least 9), each
        pressing outward from the centre."""
        src = caller_source()
        radius = _length(r, "Grow.bearing r", src)
        f = float(require(total, "force", "Grow.bearing total", src).value)
        if not f > 0:
            raise _args(f"Grow.bearing total is more than 0N, got {value_text(total)}", src)
        if isinstance(nodes, bool) or not isinstance(nodes, int) or nodes < BEARING_NODES:
            raise _args(f"Grow.bearing nodes is a whole number, at least {BEARING_NODES}, got {value_text(nodes)}",
                        src)
        return GrowLoad("bearing", at=_at(centre, "Grow.bearing centre", src), r=radius, total=f,
                        toward=_direction(toward, "Grow.bearing toward", src), nodes=nodes, source=src)

    @staticmethod
    def pressure(edge_points: list, p: Quantity) -> GrowLoad:
        """A pressure `p` on the edge through `edge_points` ((u, v) each, at least 2), listed with the body on their
        left: it presses into the body, `p` times the thickness per length, shared to the points."""
        src = caller_source()
        if not isinstance(edge_points, (list, tuple)) or len(edge_points) < 2:
            raise _args(f"Grow.pressure edge_points is a list of at least 2 points (u, v), got "
                        f"{value_text(edge_points)}", src)
        pts = tuple(_at(q, f"Grow.pressure point {i}", src) for i, q in enumerate(edge_points))
        if any(isinstance(q, Port) for q in pts):
            raise _args("Grow.pressure edge_points are (u, v) points, not ports", src)
        if any(math.dist(a, b) <= 1e-9 for a, b in zip(pts, pts[1:])):
            raise _args("Grow.pressure edge_points has two points in a row at one place", src)
        value = float(require(p, "stress", "Grow.pressure p", src).value)
        if not value > 0:
            raise _args(f"Grow.pressure p is more than 0MPa, got {value_text(p)}", src)
        return GrowLoad("pressure", points=pts, p=value, source=src)

    @staticmethod
    def fixed(at) -> GrowSupport:
        """Held both ways in the plane at `at` (a bolt)."""
        return GrowSupport("fixed", at=_at(at, "Grow.fixed at", caller_source()))

    @staticmethod
    def pin(centre, r: Quantity) -> GrowSupport:
        """A pinned joint: a pin of radius `r` in the bore about `centre` (a `Grow.hole`'s, its radius `d/2`) holds
        the body from moving in the plane and leaves it free to turn about the pin. The pin bears on the bore, so the
        body is held there by four contacts on the circle radius `r`, at +u, +v, -u and -v of the centre, each
        pushing the body outward and never pulling (the ring round the bore is a rigid keep): a crank's pivot, a
        link's pin. Its load the other way round is `Grow.bearing(centre, r, total, toward=)`."""
        src = caller_source()
        return GrowSupport("pin", at=_at(centre, "Grow.pin centre", src), r=_length(r, "Grow.pin r", src))

    @staticmethod
    def guided(at, along) -> GrowSupport:
        """Held across `along` at `at`, free along it (a register face takes load across it only): `along` is the
        plane's "u" or "v", or a part axis lying along one of them."""
        src = caller_source()
        return GrowSupport("guided", at=_at(at, "Grow.guided at", src),
                           along=_direction(along, "Grow.guided along", src))

    @staticmethod
    def contact(at, push) -> GrowSupport:
        """A face at `at` that can only push the body toward `push` (the plane's "+u" ... "-v", or a part axis lying
        along one of them), free along the face and never pulling: a bolt head's seat, a register side, a joint
        face held closed. The layout uses it only where it pushes, and grown_ok's frame holds it by a one-way tie
        that only pushes (let go where it would pull; a case it cannot hold fails, naming it)."""
        src = caller_source()
        return GrowSupport("contact", at=_at(at, "Grow.contact at", src),
                           along=_direction(push, "Grow.contact push", src))

    # --- roles, inputs --------------------------------------------------------------------------------------

    def __getattr__(self, name: str):
        if name == "keep":
            return KeepRef(self, "keep")
        return super().__getattr__(name)

    def role_names(self) -> list[str]:
        return ["start", "end", "side", *(f"keep[{i}]" for i in range(len(self.keeps))), "pocket"]

    def role_ref(self, role: str, key: str) -> Ref:
        """`keep[i]`, or `side[k]`: region segment k's face, as its lints and `query` print it."""
        if role not in ("keep", "side"):
            raise UnknownRoleError(f"{self.path}.{role} takes no [...]: a key names one of a Grow's keep[i] or side[k]; "
                                   f"{self.path}.{role} names all its faces")
        if not re.fullmatch(r"\d+", key.strip()):
            raise UnknownRoleError(f"{self.path}.{role}[...] takes a whole number, as in {self.path}.{role}[0], got "
                                   f"{key!r}")
        return self.keep[int(key)] if role == "keep" else Ref(self, "side", key=int(key))

    def ports(self) -> list:
        """Every port the brief names, in order."""
        points = [k.at for k in self.keeps] + [x.at for case in self.cases for x in case] + \
                 [s.at for s in self.supports]
        out = []
        for p in points:
            if isinstance(p, Port) and p not in out:
                out.append(p)
        return out

    def inputs(self) -> list:
        out = []
        refs = [self.plane]
        for port in self.ports():
            if port.kind not in ("face", "datum", "frame"):
                raise ModelError(f"{port} is a {port.kind} port: a grown body's point is a face, datum or frame "
                                 "port", path=self.path, code="bad-feature-args", source=self._source)
            refs += frame_refs(port.ref, "port", self)
        for ref in refs:
            out.extend(refs_of_face(self, ref) if isinstance(ref, Ref) else [ref])
        return out


def _cases(loads, src) -> tuple:
    """`loads` as load cases: a list of loads is one case, a list of lists several."""
    if not isinstance(loads, (list, tuple)) or not loads:
        raise _args(f"Grow loads is a non-empty list of Grow.force/bearing/pressure (one case), or a list of such "
                    f"lists (cases), got {value_text(loads)}", src)
    cases = [loads] if all(isinstance(x, GrowLoad) for x in loads) else loads
    out = []
    for i, case in enumerate(cases):
        if not isinstance(case, (list, tuple)) or not case or not all(isinstance(x, GrowLoad) for x in case):
            raise _args(f"Grow loads case {i} is a non-empty list of Grow.force(...), Grow.bearing(...) and "
                        f"Grow.pressure(...), got {value_text(case)}", src)
        out.append(tuple(case))
    return tuple(out)


@dataclass(frozen=True, eq=False)
class GrownOk(Declaration):
    """A `Grow`'s own check (grown bodies spec §6), added to its part's checks automatically (`grown_checks`): the
    drawn region's members re-read (each one's width measured across the region along its line, times the
    thickness) and re-solved as a frame for each load case; every member's axial stress within the allowable over
    the margin. Measured by `aicad.kits.grown.kernel.check`."""

    measured_by = Measured("aicad.kits.grown.kernel.check:run_grown_ok")
    scope = "part"

    grow: object = None

    def default_name(self) -> str:
        return f"grown_ok({self.grow.name})"

    def facet_reads(self) -> tuple:
        """The part's `strength` and `modulus` at its temperature."""
        return (("strength", None), ("modulus", None))


def grown_checks(part) -> list:
    """A `GrownOk` for each `Grow` among `part`'s own features, in timeline order, sourced at its line: what the
    check run appends to the part's own `checks()`."""
    return [GrownOk(grow=f, source=f._source) for f in part.features if isinstance(f, Grow)]

