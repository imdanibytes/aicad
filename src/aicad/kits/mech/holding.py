"""What holds a linkage at its ends, how flat it folds, and how well it moves (mechanisms round two): a linkage's
`Catch`es checked to seat and swept clear (`holds`), its folded size measured on a pose (`folds`) and its
transmission angle read over the range (`transmission`). Pure Python: the kernel measures `Folds`
(`aicad.kits.mech.kernel.linkage_checks`) and the sweeps (`RigidSweep`).

    lk = mech.Linkage(..., catches=[
        mech.Catch("open stop", self.seat, (412, 425), self.rear, at=0 * deg, normal=(0, -1),
                   parts=[(self.seat.pad_l, self.rear), (self.seat.pad_r, self.rear)]),
        mech.Catch("fold clip", self.front, (300, 120), self.rear, at=FOLD * deg,
                   parts=[(self.front.clip_l, self.rear), (self.front.clip_r, self.rear)])])
    yield from mech.catches_ok(self, lk)                       # each catch seats, is swept clear, holds its way
    yield mech.folds_ok(self, lk, at=FOLD * deg, thickness=130 * mm)
    yield mech.transmission_ok(lk, "d", between=("c", "b"), least=30 * deg)

**`catches_ok(self, lk)`**, for each of the linkage's catches:
- **seats:** at the catch's drive angle every pair of its `parts` stands closer than its `gap` and does not touch (a
  sweep of one step whose pairs must stay engaged: `RigidSweep(engaged=)`);
- **clear:** the pairs swept apart, continuous, over the range but the `engage` either side of the catch (where a
  stop closes, or a snap's jaws ride over what they grip): what `turns` leaves to it (a `rides` pair is never swept);
- **holds:** a stop (a catch with a `normal`) stands at an end of the range, and turning the drive into the range
  opens it (link `b`'s point at the stop moves off `a` along the normal): the way it holds is the way the range
  is closed. A latch holds both ways by its shape (a snap clip, a detent): said, its detent force not modelled.

**`folds_ok(self, lk, at=, thickness=, length=None, width=None)`** (`Folds`): every body of the assembly, its links
moved to drive `at` (default the end of the range farthest from the build pose), meshed and seen along the plane's
normal; the bundle's `thickness` is the least width of its outline in the plane (the convex hull's, by rotating
calipers: across the folded frame, whichever way it lies), its `length` the extent square to that, its `width` the
extent along the normal. Each given limit is checked; the built pose's size is said beside it.

**`transmission_ok(lk, pin, between=(p, q), least=40deg)`**: at pin `pin` the angle between the lines to pins `p` and
`q` (each on one of the two links `pin` joins: a binary link's other pin), read at `STEPS` samples over the range
as its distance from a toggle (0 a lock, 90deg best), the least checked against `least`."""
import math
from dataclasses import dataclass

from aicad.checks import Declaration, Measured, RigidSweep, declares, short_name
from aicad.core.units import Quantity, deg, mm, value_text
from aicad.errors import caller_source
from aicad.kits.mech.checks import LINKAGE_FIX
from aicad.mechanism.moving import leaf_parts, named_moving, own_axis
from aicad.kits.mech.linkage import Linkage, LinkageError, _deg, _mm, _rot
from aicad.checks import check_of
from aicad.kits.mech.sweep_build import linkage_sweep

STEPS = 90  # samples of the range `transmission` reads
NUDGE = 0.25  # deg (or mm, a slide's drive): how far into the range a stop is moved to see it open


def _bad(message: str, source) -> LinkageError:
    return LinkageError(message, source=source)


def _linkage(lk, what: str, source) -> Linkage:
    if not isinstance(lk, Linkage):
        raise _bad(f"{what} takes a mech.Linkage, got {value_text(lk)}", source)
    return lk


def _pairs(catch) -> tuple:
    return tuple((a, b) for x, y in catch.parts for a in leaf_parts((x,)) for b in leaf_parts((y,)))


def _opens(lk: Linkage, catch) -> float:
    """How fast a stop opens as the drive moves from it into the range, mm per unit of the drive (a degree, or a mm of a
    slide's) along its normal (positive: it opens)."""
    into = 1.0 if abs(catch.at - lk.lo) <= abs(catch.at - lk.hi) else -1.0
    step = min(NUDGE, (lk.hi - lk.lo) / 4)
    p = lk.point(catch.a, catch.pa, catch.at)
    u, v, f = lk.pose(catch.b, catch.at)
    q = _rot(-math.radians(f), (p[0] - u, p[1] - v))  # the point of b at the stop, in b's own frame
    there = catch.at + into * step
    pa, pb = lk.point(catch.a, catch.pa, there), lk.point(catch.b, q, there)
    n = _rot(math.radians(lk.pose(catch.a, there)[2]), catch.normal)
    return ((pb[0] - pa[0]) * n[0] + (pb[1] - pa[1]) * n[1]) / step


@declares(many=True)
def catches_ok(assembly, lk, *, steps=None) -> tuple:
    """Each catch of `lk` seats, is swept clear but where it engages, and holds its way (the module docstring). In
    the assembly's `checks()`: `yield from mech.catches_ok(self, lk)`."""
    source = caller_source()
    lk = _linkage(lk, "holds", source)
    if not lk.catches:
        raise _bad(f"holds: linkage {lk.name} has no catches: give Linkage(catches=[mech.Catch(...)]) for what holds "
                   f"it at its ends", source)
    named_moving(assembly, tuple(lk.moving) + (lk.ground,), "linkage", source, motion=lk)
    out = []
    for c in lk.catches:
        for x, y in c.parts:
            if len(leaf_parts((x,))) != 1 or len(leaf_parts((y,))) != 1:
                raise _bad(f"Catch {c.name}: ({short_name(x)}, {short_name(y)}) is a pair of assemblies or patterns; "
                           f"name the two parts that meet (the pad and the leg it bears on), so each pair is checked "
                           f"to seat", c.source)
        pairs = _pairs(c)
        label = f"{c.name} ({c.kind} at {lk.name} {lk.text(c.at)})"
        fix = (f"the {c.kind} does not seat at {lk.text(c.at)}: move its parts so they meet there within {c.gap:g}mm, "
               f"not touching")
        out.append(RigidSweep(steps=((lk.label(round(c.at, 6)), lk.moves(c.at)),), pairs=pairs,
                              engaged=tuple(c.gap * mm for _ in pairs), fix=LINKAGE_FIX, apart_fix=fix,
                              source=c.source, named=own_axis(assembly, lk), name=f"{label}: seats"))
        lo, hi = lk.lo, lk.hi
        spans = [(lo, c.at - c.engage), (c.at + c.engage, hi)]
        spans = [(a, b) for a, b in spans if b - a > 1e-6]
        for a, b in spans:
            out.append(linkage_sweep(assembly, lk, pairs, max(a, lo), min(b, hi), steps, c.source,
                                     f"{label}: clear from {max(a, lo):.4g} to {min(b, hi):.4g}{lk.unit}"))
        if c.normal is None:
            out.append(check_of(f"{label}: holds", True, "both ways", "both ways",
                                note="a latch holds both ways by its shape; its detent's force (what it takes to "
                                     "open by hand) is not modelled"))
            continue
        if not (abs(c.at - lo) < 1e-6 or abs(c.at - hi) < 1e-6):
            out.append(check_of(f"{label}: holds", False, f"at {lk.text(c.at)}", f"at {lo:g} or {lk.text(hi)}",
                                fix="a stop holds one way, so it ends the range: put it at an end (range=), or make "
                                    "it a latch (no normal=)"))
            continue
        rate = _opens(lk, c)
        out.append(check_of(f"{label}: holds", rate > 0, f"opens {rate:.3g}mm/{lk.unit} into the range",
                            "> 0 (the range on its open side)",
                            fix=None if rate > 0 else (f"moving into the range closes it: {short_name(c.a)} pushes "
                                                       f"{short_name(c.b)} the other way; flip normal= or put the stop "
                                                       f"at the other end")))
    return tuple(out)


@declares
def transmission_ok(lk, pin, *, between, least=40 * deg, name: str | None = None):
    """The least transmission angle at `pin` over the range (the module docstring), checked against `least`."""
    source = caller_source()
    lk = _linkage(lk, "transmission", source)
    p = lk._pin(pin)
    if not isinstance(between, (tuple, list)) or len(between) != 2:
        raise _bad("transmission between is (the pin across one link, the pin across the other), two pin names", source)
    q, r = (lk._pin(x) for x in between)
    links = {id(p.a), id(p.b)}
    for other in (q, r):
        if not ({id(other.a), id(other.b)} & links) or other is p:
            raise _bad(f"transmission: pin {other.name} is on neither of the links pin {p.name} joins", source)
    floor = _deg(least, "transmission least", source)
    worst = (180.0, lk.lo)
    for k in range(STEPS + 1):
        a = lk.lo + (lk.hi - lk.lo) * k / STEPS
        o, x, y = lk.pin_point(p, a), lk.pin_point(q, a), lk.pin_point(r, a)
        u, w = (x[0] - o[0], x[1] - o[1]), (y[0] - o[0], y[1] - o[1])
        c = (u[0] * w[0] + u[1] * w[1]) / max(math.hypot(*u) * math.hypot(*w), 1e-12)
        mu = math.degrees(math.acos(max(-1.0, min(1.0, c))))
        mu = min(mu, 180.0 - mu)
        if mu < worst[0]:
            worst = (mu, a)
    label = name or f"transmission({lk.name}) at {p.name}"
    return check_of(label, worst[0] >= floor, Quantity(round(worst[0], 3), "angle"), f">= {floor:g}deg",
                    note=f"least at {lk.name} {worst[1]:.3g}{lk.unit}, between pins {q.name} and {r.name}",
                    fix=None if worst[0] >= floor else ("it nears a toggle: move the pins (Linkage.synthesise ranks by "
                                                        "this angle)"))


@dataclass(frozen=True, eq=False)
class Folds(Declaration):
    """`folds`' declaration (the module docstring): the units' `moves` at the pose (`(part, Planar)` each, drive `at`
    in its unit, `pose` its label), the plane's `origin` and `axes` (u, v, n: the assembly's), and the limits (mm, None: not
    checked)."""

    measured_by = Measured("aicad.kits.mech.kernel.linkage_checks:run_folds")
    scope = "assembly"

    moves: tuple = ()
    at: float = 0.0
    pose: str = ""
    origin: tuple = (0.0, 0.0, 0.0)
    axes: tuple = ()
    thickness: float | None = None
    length: float | None = None
    width: float | None = None

    def default_name(self) -> str:
        return "folds"


@declares
def folds_ok(assembly, lk, *, at=None, thickness=None, length=None, width=None, name: str | None = None) -> Folds:
    """How flat `lk` folds at drive `at` (the module docstring)."""
    source = caller_source()
    lk = _linkage(lk, "folds", source)
    named_moving(assembly, tuple(lk.moving) + (lk.ground,), "linkage", source, motion=lk)
    a = (lk.hi if abs(lk.hi - lk.at) >= abs(lk.lo - lk.at) else lk.lo) if at is None else lk.coordinate(at, "folds at", source)
    if not lk.lo - 1e-9 <= a <= lk.hi + 1e-9:
        raise _bad(f"folds at {lk.text(a)} lies outside the range {lk.text(lk.lo)} to {lk.text(lk.hi)}", source)
    limits = [None if v is None else _mm(v, f"folds {w}", source) for w, v in
              (("thickness", thickness), ("length", length), ("width", width))]
    if all(v is None for v in limits):
        raise _bad("folds needs a limit to check: thickness= (across the folded frame), length= or width=", source)
    return Folds(moves=lk.moves(a), at=a, pose=lk.label(round(a, 6)), origin=lk.origin, axes=(lk.u, lk.v, lk.n),
                 thickness=limits[0], length=limits[1], width=limits[2], name=name or f"folds({lk.name})",
                 source=source)
