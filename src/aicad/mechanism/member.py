"""Members (engine spec `docs/superpowers/specs/2026-11-14-aicad-mechanism-engine-design.md` §2.4, E4): a block
between two ports of different bodies with a shape and a force but no body of its own to place (a spring hooked
between two arms, a drag chain between its brackets).

    state = member.solve(MemberEnd(a_point, a_n), MemberEnd(b_point, b_n))
    state.shape          # its solid there, as primitives in the frame the ends are given in (`Bar`, `Hoop`)
    state.force_on_a     # the force it puts on its end a (N, a vector); force_on_b on b: equal and opposite
    state.length         # mm between the points it acts at
    state.limits         # each `Limit` read there: its name, whether it holds, measured and expected

The kernel turns `shape` into a solid (`kernel.member_body`): when it builds the member's owner (its ports as
placed) and at every pose of a sweep that moves either end (`mech.turns_ok`: the member re-solved, never a rigid
copy); `mech.springs_ok` reads `limits` and the forces at every pose; statics (E5) reads the forces.

A member's points move no faster than `(1 + 2 reach / length)` times its faster end (each point lies within `reach` of
the line between its ends, which turns at most the ends' relative speed over its length): the bisection's bound in a
sweep (`bound`).

Pure Python: never imports OCP or `aicad.kernel` (as the mechanism)."""
import math
from dataclasses import dataclass
from typing import Protocol, runtime_checkable

Vec = tuple  # (x, y, z), mm or N


@dataclass(frozen=True)
class MemberEnd:
    """A member's end as it reads it: the `point` it acts at (mm) and its port's `n` (a unit vector: a pin's axis)."""

    point: Vec
    n: Vec = (0.0, 0.0, 1.0)


@dataclass(frozen=True)
class Bar:
    """A round bar from `start` to `end` (mm) of `radius`: a coil's envelope; with a `bore` (its inside radius, mm,
    under `radius`) a tube, a compression spring's coils round what stands inside them (a valve's stem and guide,
    its rod: GitHub #90)."""

    start: Vec
    end: Vec
    radius: float
    bore: float = 0.0


@dataclass(frozen=True)
class Hoop:
    """A flat ring (a hook's loop of wire): centred on `centre`, its axis `normal`, from radius `inner` to `outer`,
    `thickness` thick along its axis (mm)."""

    centre: Vec
    normal: Vec
    inner: float
    outer: float
    thickness: float


@dataclass(frozen=True)
class Limit:
    """One limit a member reads at a pose: `name`, whether it holds (`ok`), `measured` and `expected` as text, a
    `fix` and a `note`."""

    name: str
    ok: bool
    measured: str
    expected: str
    fix: str = ""
    note: str = ""


@dataclass(frozen=True)
class MemberState:
    """A member solved between two ends: its `shape` (primitives), the forces on its ends (N vectors), its `length`
    (mm, between the points it acts at), the `limits` it reads there, `reach` (mm: the farthest any point of its shape
    lies from the line between its ends, past them along it included) and `notes`. `force` is its pull (+) or push (-)
    along the line, N. `seats` per end (a, b): the indices of `shape`'s items that sit on that end's part by design (a
    loop round its pin, a compression spring on its seat): a sweep and the overlap lint read only the rest against that
    part (a coil run through it is a finding)."""

    shape: tuple
    force_on_a: Vec
    force_on_b: Vec
    length: float
    limits: tuple = ()
    reach: float = 0.0
    force: float = 0.0
    notes: tuple = ()
    seats: tuple = ((), ())

    @property
    def ok(self) -> bool:
        return all(x.ok for x in self.limits)


@runtime_checkable
class MemberKind(Protocol):
    """What a member gives: `ends` (its two frame ports, a then b), `solve(a, b)`, its state between two `End`s, and
    `own_grams()`, its own mass (statics, E5: a spring's wire, not the coil's envelope it is drawn as), carried
    half by each end (its centre midway between them)."""

    @property
    def ends(self) -> tuple: ...

    def solve(self, a: MemberEnd, b: MemberEnd) -> MemberState: ...

    def own_grams(self) -> float: ...  # its own mass (g), which statics weighs: never its drawn envelope's (E5)


def is_member(part) -> bool:
    """Whether `part` is a member (its class gives `ends` and `solve`)."""
    return isinstance(part, MemberKind)


def line(a: MemberEnd, b: MemberEnd) -> tuple:
    """`(length, unit vector from a to b)`; the unit vector is +z at no length."""
    v = tuple(q - p for p, q in zip(a.point, b.point))
    size = math.sqrt(sum(c * c for c in v))
    return size, (tuple(c / size for c in v) if size > 1e-12 else (0.0, 0.0, 1.0))


def pulls(force: float, u: Vec) -> tuple:
    """`(force_on_a, force_on_b)` of a member pulling its ends together with `force` N along `u` (a to b; a push is
    negative): on a along +u, on b along -u, equal and opposite."""
    on_a = tuple(force * c + 0.0 for c in u)
    return on_a, tuple(-c + 0.0 for c in on_a)


def to_segment(p: Vec, a: Vec, b: Vec) -> float:
    """The distance from point `p` to the segment from `a` to `b` (mm)."""
    v = tuple(y - x for x, y in zip(a, b))
    size = sum(c * c for c in v)
    t = 0.0 if size < 1e-24 else max(0.0, min(1.0, sum((q - x) * c for q, x, c in zip(p, a, v)) / size))
    return math.dist(p, tuple(x + t * c for x, c in zip(a, v)))


def reach_of(shape, a: Vec, b: Vec) -> float:
    """The farthest any point of `shape` lies from the segment `a` to `b` (mm): a rod's within its radius of its
    axis, whose ends bound its distance (a segment's distance is convex along it), a ring's within its outer radius
    of its centre and half its thickness off its plane."""
    out = 0.0
    for item in shape:
        if isinstance(item, Bar):
            out = max(out, max(to_segment(p, a, b) for p in (item.start, item.end)) + item.radius)
        else:
            out = max(out, to_segment(item.centre, a, b) + math.hypot(item.outer, item.thickness / 2))
    return out


def bound(state: MemberState) -> float:
    """How many times its faster end's speed a member's points move at most: `1 + 2 reach / length` (the module
    docstring)."""
    return 1.0 + 2.0 * state.reach / max(state.length, 1e-9)
