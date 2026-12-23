"""GitHub #73: a part in the way held pressed into the coil spring it rests on while another part goes on past it
(a valve spring compressor holding a retainer down while its collets go in). `pressed` is a build order's way out
past such a part (`states.verify` and `build_order.try_off` try it once no straight or two-leg way is clear)."""
from dataclasses import dataclass

from aicad.core.part_fields import optional
from aicad.core.vec import dot as _dot
from aicad.kernel.common import bnd_box as _box
from aicad.kernel.connections import _round_faces
from aicad.kernel.measure import _extrema
from aicad.kernel.envelope import _tube
from aicad.kernel.states import LIFT_BACK, STEP, _Body, _moved, _span, _sweep, _two_legs

PRESS_TOUCH = 0.1  # mm: a part this close to a spring's tube rests on it (its seat on the spring's end)
PRESS_MIN = 1.0  # mm: a press shorter than this frees nothing past what it stands in


@dataclass(frozen=True)
class Press:
    """A part held pressed into a spring while another comes off past it (GitHub #73: a valve spring compressor holds
    the retainer down while the collets come out): the pressed body's `key`, the spring's `spring`, the world way it
    is pressed `along` (into the spring) and how far (`mm`)."""

    key: str
    spring: str
    along: tuple
    mm: float


def spring_ends(body: _Body) -> tuple | None:
    """`(origin, axis, inner, outer, length, squeeze)` of a compression spring's body (a part that gives `shortest`, its
    shortest working length: `mech.CoilSpring`, `mech.SpringBetween`) where it stands, world: read off the tube a
    sweep reads it as (`kernel.envelope`, a member's own body), `squeeze` how much shorter it goes; None for any other
    body."""
    part = getattr(body.unit, "part", None)
    shortest = None if part is None else optional(part, "shortest")  # no part: the desk
    if shortest is None:
        return None
    walls = _round_faces(body.shape)
    o, a, _, (lo, hi), _ = walls[0]
    radii = [r for _, _, r, _, _ in walls]
    origin = tuple(float(c) for c in o + lo * a)
    return origin, tuple(float(c) for c in a), min(radii), max(radii), hi - lo, max(hi - lo - shortest, 0.0)


def rests_on_spring(body: _Body, spring: _Body, ends) -> tuple | None:
    """The world way `body` presses into `spring` (`ends`, `_spring_ends`), when it rests on one end of it (its box
    across that end, the rest of it beyond the spring's middle, and its shape within `PRESS_TOUCH` of the tube): a
    retainer on a valve spring's top is pressed down it. None: it rests on neither end (a stem through the coils, the
    pocket the spring stands in is no press: `pressed` sweeps that and finds it held)."""
    origin, a, _, _, length, _ = ends
    s0 = _dot(origin, a)
    s1 = s0 + length
    lo, hi = _span([body], a)
    if hi >= s1 - PRESS_TOUCH and lo < s1 and lo > s0 + length / 2:
        way = tuple(-c for c in a)
    elif lo <= s0 + PRESS_TOUCH and hi > s0 and hi < s0 + length / 2:
        way = a
    else:
        return None
    dist = _extrema(body.shape, spring.shape)
    if not dist.IsDone() or dist.Value() > PRESS_TOUCH:
        return None
    return way


def pressed(mine: list, others: list, tried: list, plans: list, met: set):
    """A way out where no straight one is clear, with one of the parts in its way pressed into the spring it rests on
    (GitHub #73): `(Press, d, length, lift)`, else None. Each obstacle the straight sweeps met (`tried`'s `(d, (where,
    mover, obstacle))`) that rests on a spring's end (`rests_on_spring`) is swept into the spring as far as the
    spring squeezes (to its `shortest` working length) or until it meets anything but the spring, the
    spring's tube shortened by as much; then each of `plans`' ways (`(d, length, past, along)`) is swept again past it
    there, then in two legs (`_two_legs`: `lift` its `(d1, mm)`, else None). A valve's collets come out of its stem's
    groove with the retainer pressed down its spring, off their cone (the bench's valve spring compressor), and up out
    of the spring's pocket once clear of the stem (two legs); a pressed part that leaves the way no clearer frees
    nothing. `met`: the keys of what these tries ran into are added to it."""
    springs = [(b, e) for b in others if (e := spring_ends(b)) is not None]
    if not springs:
        return None
    seen = set()
    for _, (_, _, o) in tried:
        if o.key is None or o.key in seen:
            continue
        seen.add(o.key)
        for spring, ends in springs:
            if spring is o or spring.box.IsOut(o.box):
                continue
            way = rests_on_spring(o, spring, ends)
            if way is None:
                continue
            origin, a, inner, outer, length, squeeze = ends
            if squeeze < PRESS_MIN:
                continue
            rest = [b for b in others if b is not o and b is not spring]
            hit = _sweep([o], [*rest, *mine], way, squeeze)
            if hit is not None:
                met.add(hit[2].key)
            press = squeeze if hit is None else hit[0] - STEP - LIFT_BACK
            if press < PRESS_MIN:
                continue
            down = _moved(o, way, press)
            start = origin if _dot(way, a) < 0 else tuple(p + press * c for p, c in zip(origin, a))
            shape = _tube(start, a, inner, outer, length - press)
            short = _Body(spring.key, spring.unit, shape, _box(shape), start=spring.start)
            held = Press(o.key, spring.key, tuple(float(c) for c in way), float(press))
            again = []
            for d, run, past, _ in plans:
                there = [down if b is o else short if b is spring else b for b in past]
                hit = _sweep(mine, there, d, run)
                if hit is None:
                    return held, d, run, None
                met.add(hit[2].key)
                again.append((d, hit))
            scene = [down if b is o else short if b is spring else b for b in others]
            two = _two_legs(mine, scene, again, [p[0] for p in plans], met)
            if two is not None:
                d1, lift, d, run = two
                return held, d, run, (d1, lift)
    return None


__all__ = ["Press", "pressed", "rests_on_spring", "spring_ends"]
