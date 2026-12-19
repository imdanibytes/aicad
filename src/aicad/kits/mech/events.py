"""Events (one motion state, W2 spec §2.5 "Events"; #83): where along a motion a part reaches a place, and "this
happens before that".

    clamp = mech.event("the clamp closes", self.plug_turn, self.inner.clamp_edge, along=n, reaches=0 * mm)
    fence = mech.event("the fence moves", self.plug_turn, self.inner.fence_edge, along=m, reaches=0 * mm)
    yield mech.before_ok(clamp, fence, margin=2 * deg)

`mech.event(name, motion, part, *, along, reaches)` is a value: the free coordinate's value (the motion's own, or its
tied family's root's: an event of a cam tied to a crank is read in crank degrees) at which `part`'s origin (or a
frame or datum port's), moved by the one motion state at that pose (`aicad.mechanism.Mech`), first reaches `reaches`
(mm) along `along` (a direction in the axes of the assembly whose `checks()` reads it: "+x", or a vector), from the
coordinate's low end up. `reaches` may instead be a frame or datum port (a housing's relief's ramp top): the event is
where the point first reaches that port's plane, along its normal (`along=` left out: the port's own normal), the
port read where the state puts it at each pose (a still part's where it is built), so the event reads the geometry
that places it, not a formula repeating it:

    clamp = mech.event("the clamp closes", self.plug_turn, self.inner.clamp_edge, reaches=self.housing.ramp_top) The kernel samples the range (`SAMPLES`) and bisects the first interval whose end has reached
it to `TOL` of the range (`aicad.kits.mech.kernel.events_measured`); a crossing in and back out between two samples is
not seen. An event reached already at the low end is read there, and said so.

`mech.before_ok(a, b, margin=0)`: event `a` happens before `b` by at least `margin` (in the coordinate's unit), both
on one free coordinate; it reports both values and the margin, and fails naming them, or naming an event that never
happens over the range. Each value is known to within half the bisection's width (an event already at the range's
start only that it is there or earlier): it passes only when `b - a` exceeds `margin` (strictly for 0) by the two
values' combined error, and where the gap lies within that error of `margin` it fails as too close to tell. Fast
alone: a point moved through the state, read exactly.

Pure Python: never imports OCP or `aicad.kernel`."""
import math
from dataclasses import dataclass

from aicad.checks import Declaration, Measured, declares
from aicad.core.graph import bad_check_args as _bad
from aicad.core.part import Part, Port
from aicad.core.units import Quantity, mm, value_text
from aicad.errors import caller_source
from aicad.kits.mech.checks import motion_of
from aicad.kits.mech.slide import AXES
from aicad.mechanism import Mech

SAMPLES = 360  # the samples over the range an event is first looked for at, both ends
TOL = 1e-6  # of the range: the bisection's width at the event


@dataclass(frozen=True, eq=False)
class Event:
    """`mech.event`'s value: `name`; `motion`, its root free coordinate's family read through `Mech`; `point`, a part
    (its origin) or a frame or datum port (its origin); `along`, a unit vector in the checking assembly's axes;
    `reaches` (mm); `plane`, a frame or datum port whose plane the point reaches instead (`reaches` then 0, `along`
    None for its own normal). `coordinate` the free coordinate it is read on (`Coordinate`)."""

    name: str
    motion: object
    point: object
    along: tuple | None
    reaches: float
    plane: object = None

    @property
    def mech(self) -> Mech:
        return Mech(None, (self.motion,))

    @property
    def coordinate(self):
        return self.mech.coordinates[0]

    def __repr__(self) -> str:
        return f"Event({self.name!r})"


def _along(along, source) -> tuple:
    if isinstance(along, str) and along in AXES:
        return AXES[along]
    if isinstance(along, (tuple, list)) and len(along) == 3 and all(
            isinstance(v, (int, float)) and not isinstance(v, bool) for v in along):
        n = math.sqrt(sum(float(v) ** 2 for v in along))
        if n > 1e-12:
            return tuple(float(v) / n for v in along)
    raise _bad(f"event along=: a direction, \"+x\" .. \"-z\" or a vector (x, y, z), got {value_text(along)}", source)


def event(name: str, motion, part, *, along=None, reaches) -> Event:
    """The value of `motion`'s free coordinate at which `part` (its origin; or a frame or datum port's origin) first
    reaches `reaches` (a length) along `along`, or the plane of `reaches` (a frame or datum port) along its normal or
    `along` (the module docstring). A value for `before_ok`, not a check."""
    source = caller_source()
    if not isinstance(name, str) or not name:
        raise _bad(f"event: its first argument is its name, got {value_text(name)}", source)
    motion = motion_of(motion, "event", source)
    kind = motion.kinematics() if hasattr(motion, "kinematics") and callable(motion.kinematics) else None
    if kind is None or not kind.posed or not kind.coordinates():
        raise _bad(f"event: a motion with a pose of its own (a slide, a swing, a linkage, a cam drive), got "
                   f"{value_text(motion)}", source)
    if not (isinstance(part, Part) or (isinstance(part, Port) and part.kind in ("frame", "datum"))):
        raise _bad(f"event: a part (its origin is read) or a frame or datum port, got {value_text(part)}", source)
    plane = None
    if isinstance(reaches, Port):
        if reaches.kind not in ("frame", "datum"):
            raise _bad(f"event reaches=: a length, or a frame or datum port whose plane the point reaches, got the "
                       f"{reaches.kind} port {value_text(reaches)}", source)
        plane, reaches = reaches, 0 * mm
    elif not isinstance(reaches, Quantity) or reaches.dim != "length":
        raise _bad(f"event reaches=: a length (0*mm), or a frame or datum port, got {value_text(reaches)}", source)
    elif along is None:
        raise _bad("event along=: the direction the point reaches a length along (\"+x\", or a vector); only a port's "
                   "plane (reaches=self.housing.ramp_top) has its own normal", source)
    mech = Mech(None, (motion,))
    if len(mech.coordinates) != 1:
        raise _bad(f"event: {value_text(motion)} moves {len(mech.coordinates)} free coordinates; an event is read "
                   f"along one", source)
    return Event(name, motion, part, None if along is None else _along(along, source), reaches.value, plane)


@dataclass(frozen=True, eq=False)
class Before(Declaration):
    """`mech.before_ok`'s declaration: event `a` happens at least `margin` (the coordinate's unit) before event `b`;
    measured by `aicad.kits.mech.kernel.events_measured` (both found by bisection, the module docstring)."""

    measured_by = Measured("aicad.kits.mech.kernel.events_measured:run_before")

    a: Event | None = None
    b: Event | None = None
    margin: float = 0.0

    def default_name(self) -> str:
        return f"{self.a.name} before {self.b.name}"

    def ports_read(self) -> tuple:
        """Its events' ports: each point given as a port, and each plane (`unused-port` counts them used)."""
        return tuple(p for e in (self.a, self.b) for p in (e.point, e.plane) if isinstance(p, Port))


@declares
def before_ok(a: Event, b: Event, margin=0, *, name: str | None = None) -> Before:
    """Event `a` (a `mech.event`) happens before event `b` by at least `margin` (an angle or a length, the
    coordinate's unit; 0 by default: strictly before), both read on one free coordinate (one motion, or one tied
    family), beyond the bisection's error (the module docstring: a gap within it of `margin` fails as too close to
    tell). Reports both values and the margin; fails naming them, or naming an event that never happens over the
    coordinate's range."""
    source = caller_source()
    for e in (a, b):
        if not isinstance(e, Event):
            raise _bad(f"before_ok: two events (mech.event(...)), got {value_text(e)}", source)
    ca, cb = a.mech, b.mech
    if ca.kinds[ca.root_of(0)].motion is not cb.kinds[cb.root_of(0)].motion:
        raise _bad(f"before_ok: {a.name!r} is read on {ca.coordinates[0].name} and {b.name!r} on "
                   f"{cb.coordinates[0].name}: two events compare along one free coordinate (one motion, or motions "
                   f"tied to one)", source)
    unit = ca.coordinates[0].unit
    if isinstance(margin, Quantity):
        dim = "angle" if unit == "deg" else "length"
        if margin.dim != dim:
            raise _bad(f"before_ok margin=: {'an' if dim == 'angle' else 'a'} {dim}, as {ca.coordinates[0].name} is "
                       f"in {unit}, got {value_text(margin)}", source)
        margin = margin.value
    elif margin != 0:
        raise _bad(f"before_ok margin=: an angle or a length in the coordinate's unit ({unit}), got "
                   f"{value_text(margin)}", source)
    if margin < 0:
        raise _bad(f"before_ok margin=: 0 or more, got {value_text(margin)}", source)
    return Before(a=a, b=b, margin=float(margin), name=name, source=source)


__all__ = ["Before", "Event", "before_ok", "event"]
