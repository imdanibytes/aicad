"""`gdt.stack_ok` measured: the relations and tolerances of the built tree as `zones` conditions, and the answer in the
design's own words."""
import math
from dataclasses import dataclass

import numpy as np

from aicad.checks import FAIL, PASS
from aicad.core.graph import ModelError
from aicad.core.iso286 import num, signed
from aicad.core.units import Bound, mm
from aicad.kernel.measure.base import check_result
from aicad.kits.gdt import LOCATES, TURNS, WORDS, tolerances
from aicad.kits.gdt.kernel.toleranced import Surfaces
from aicad.kits.gdt.zones import Jammed, Loose, Mate, Stacked, Wanted, Zone, aimed, packs, stacked, unfilled

APART = 0.001  # mm: two mated surfaces drawn further apart than this are not together
SHOWN = 6  # the tolerances a message lists
HELD = {"press": "fixed", "bonded": "fixed", "slides": "play", "turns": "play"}  # how a relation holds two rounds


def _bad(message: str, path, code: str = "stack-loose") -> ModelError:
    return ModelError(message, path=path, code=code)


def _overlap(a, b) -> tuple:
    """The two ends, on `a`'s axis, of the length two rounds share."""
    axis, at = np.array(a.axis), np.array(a.points[0])
    spans = [sorted(float((np.array(p) - at) @ axis) for p in s.points) for s in (a, b)]
    lo, hi = max(s[0] for s in spans), min(s[1] for s in spans)
    return () if hi - lo <= APART else tuple(tuple(at + t * axis) for t in (lo, hi))


def _off(a, b) -> np.ndarray:
    """From `a`'s axis square across to `b`'s."""
    axis, d = np.array(a.axis), np.array(b.points[0]) - np.array(a.points[0])
    return d - (d @ axis) * axis


def _mate(related, found: Surfaces) -> Mate:
    r = related.relation
    a, b = found.of(r.a), found.of(r.b)
    name = f"{r.kind} {r.a} on {r.b}"
    if a.kind != b.kind:
        raise _bad(f"{r} relates a flat to a round: they meet on no surface", str(r.a))
    if a.kind == "plane":
        apart = (np.array(b.points).mean(axis=0) - np.array(a.points).mean(axis=0)) @ np.array(a.axis)
        if abs(np.dot(a.axis, b.axis)) < 1 - 1e-9 or abs(apart) > APART:
            raise _bad(f"{r.a} and {r.b} are related as {r.kind}, but they are drawn {num(abs(apart), 3)}mm apart or not "
                       f"parallel", str(r.a))
        return Mate(name, "seat", a, b)
    if abs(np.dot(a.axis, b.axis)) < 1 - 1e-9 or np.linalg.norm(_off(a, b)) > APART:
        raise _bad(f"{r.a} and {r.b} are related as {r.kind}, but they are not on one axis", str(r.a))
    points = _overlap(a, b)
    if not points:
        raise _bad(f"{r.a} and {r.b} are related as {r.kind}, but they share no length of their axis", str(r.a))
    kind = HELD.get(r.kind, "fixed")
    if kind == "play":
        hole, shaft = (a, b) if a.inner else (b, a)
        least = 2 * (hole.radius - shaft.radius) + (hole.size or (0, 0))[1] - (shaft.size or (0, 0))[0]
        if least < -1e-9:
            raise _bad(f"{shaft.name} can be {num(-least)}mm larger than {hole.name}, which it {r.kind} in: loosen the fit, "
                       f"or relate them as press", str(r.a), "stack-jammed")
    return Mate(name, kind, a, b, points)


def _words(tol, part) -> str:
    to = f" to {'|'.join(tol.to)}" if tol.to else ""
    return f"{tol.target} {WORDS[tol.kind]} {num(tol.t)}{to}"


def conditions(node, near) -> tuple:
    """`(zones, mates, surfaces, reached)`: the tolerances and mates of the parts `near`'s part is held to, through any
    number of relations."""
    found = Surfaces(node)
    links = [r for r in node.relations() if not r.found and r.kind != "thread"]
    reached, grew = {id(found.leaf(near).part)}, True
    while grew:
        grew = False
        for r in links:
            ends = {id(r.a), id(r.b)}
            if ends & reached and not ends <= reached:
                reached |= ends
                grew = True
    mates = [_mate(r, found) for r in links if id(r.a) in reached]
    zones = []
    for key in sorted(reached & set(found.leaves), key=lambda k: found.leaves[k].part.path):
        part = found.leaves[key].part
        marks, tols = tolerances(part)
        for t in tols:
            if t.kind in (*LOCATES, *TURNS):
                to = tuple(tuple(found.of(marks[letter].target) for letter in d.split("-")) for d in t.to)
                zones += [Zone(_words(t, part), on, t.t, to, t.kind in TURNS, t.mmc, t.shift)
                          for on in found.every(t.target)]
    return zones, mates, found, reached


@dataclass(frozen=True)
class StackRead:
    """A stack-up read: `nominal`, the `Stacked` changes from it, and whether it is an `offset` between two rounds drawn
    on one axis (0 at best: only its largest value means anything)."""

    nominal: float
    stack: Stacked
    offset: bool = False


def _wanted(a, b) -> tuple:
    """`(nominal, Wanted, offset)`: the dimension from `a` to `b`."""
    if a.kind != b.kind:
        raise _bad("a stack-up runs between two flats or two rounds", a.name, "bad-check-args")
    if abs(np.dot(a.axis, b.axis)) < 1 - 1e-9:
        raise _bad(f"{a.name} and {b.name} are not parallel, so no one distance is between them", a.name, "bad-check-args")
    if a.kind == "plane":
        n = np.array(a.axis)
        gap = float((np.array(b.points[0]) - np.array(a.points[0])) @ n)
        if gap < -APART:
            n, gap = -n, -gap
        small = min((a, b), key=lambda s: float(np.ptp(np.array(s.points), axis=0).max()))
        return gap, Wanted(a, b, tuple(n), small.points), False
    off, points = _off(a, b), _overlap(a, b) or min((a, b), key=lambda s: math.dist(*s.points)).points
    if np.linalg.norm(off) > APART:
        return float(np.linalg.norm(off)), Wanted(a, b, tuple(off / np.linalg.norm(off)), points), False
    return 0.0, Wanted(a, b, tuple(np.cross(a.axis, np.eye(3)[int(np.argmin(np.abs(a.axis)))])), points), True


def read(node, a, b) -> StackRead:
    """The stack-up from `a` to `b` on `node`'s tree."""
    zones, mates, found, reached = conditions(node, a)
    sa, sb = found.of(a), found.of(b)
    if id(found.leaf(b).part) not in reached:
        raise _bad(f"no relation joins {found.leaf(a).part.path} to {found.leaf(b).part.path}, through any part: say how "
                   f"each is held, relate(self.cap.flange.bottom, self.housing.face, \"rests\")", node.part.path)
    nominal, wanted, offset = _wanted(sa, sb)
    try:
        stack = stacked(zones, mates, aimed(zones, mates, wanted) if offset else wanted)
    except Loose as err:
        raise _bad(f"nothing holds {', '.join(err.surfaces[:SHOWN])}: give each a tolerance to its part's datums "
                   f"(gdt.position, gdt.profile), or relate it to what it sits on", node.part.path) from None
    except Jammed as err:
        raise _bad(f"these mates cannot all be met: {'; '.join(err.mates)}: one part is held twice the same way, so "
                   f"give one of them play", node.part.path, "stack-jammed") from None
    return StackRead(nominal, stack, offset)


def shares_text(stack: Stacked, places: int = 4) -> str:
    """`housing.seat position 0.02 to A|B ±0.01; ...`, the largest first."""
    said = [f"{n} {signed(hi, places)}/{signed(lo, places)}" for n, lo, hi in stack.shares[:SHOWN]]
    left = stack.shares[SHOWN:]
    if left:
        said.append(f"{len(left)} more {signed(sum(h for _, _, h in left), places)}/"
                    f"{signed(sum(lo for _, lo, _ in left), places)}")
    return "; ".join(said)


def run(node, decl, call):
    try:
        got = read(node, decl.a, decl.b)
    except ModelError as err:
        return check_result(node, decl, FAIL, err.message, code=err.code)
    s = got.stack
    ends = {"worst": (s.least.change, s.most.change), "likely": s.likely}
    low, high = (got.nominal + x for x in ends[decl.how])
    if got.offset:
        low, said = 0.0, f"up to {num(high)}mm off centre"
    else:
        said = f"{num(low)} to {num(high)}mm ({num(got.nominal)} as drawn)"
    if decl.filled:
        return _filled(node, decl, low, high, f"{decl.label} leaves room for {said}, {{}}; from {shares_text(s)}")
    limits = [Bound(op, v) for op, v in ((">=", decl.at_least), ("<=", decl.at_most)) if v is not None]
    ok = (decl.at_least is None or low >= decl.at_least.value - 1e-6) and \
         (decl.at_most is None or high <= decl.at_most.value + 1e-6)
    other = "likely" if decl.how == "worst" else "worst"
    o_low, o_high = (got.nominal + x for x in ends[other])
    also = f"{'99.73%' if other == 'likely' else 'at worst'} {num(0.0 if got.offset else o_low)} to {num(o_high)}mm"
    expected = limits[0] if len(limits) == 1 else " and ".join(map(str, limits))
    text = f"{decl.label} is {said}, {also}; from {shares_text(s)}"
    if ok:
        return check_result(node, decl, PASS, text, high * mm, expected)
    return check_result(node, decl, FAIL, f"{text}; expected {expected}: tighten the largest of these, or shorten the path",
                   high * mm, expected, code="stack-up")


def _filled(node, decl, low: float, high: float, text: str):
    """The verdict where a shim takes up the room, `low` to `high`: `text` says where that comes from."""
    least, most = decl.at_least.value, decl.at_most.value
    made = packs(decl.filled)
    gaps = unfilled(low, high, least, most, made)
    expected = f"{num(least)} to {num(most)}mm left beside a pack of shims"
    if not gaps:
        used = [t for t in made if t + least <= high and t + most >= low]
        return check_result(node, decl, PASS, text.format(f"which packs of {num(used[0])} to {num(used[-1])}mm fill to {expected}"),
                       high * mm, expected)
    said = ", ".join(f"{num(a)} to {num(b)}mm" for a, b in gaps[:SHOWN])
    return check_result(node, decl, FAIL, f"{text.format(f'and no pack of up to three of {chr(44).join(map(num, decl.filled))}mm fills a room of {said}')}; "
                                     f"expected {expected}: leave more room, allow a wider range, or stock thinner shims",
                   high * mm, expected, code="stack-up")
