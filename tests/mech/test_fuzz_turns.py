"""Property-based fuzz of `mech.turns` over slides (D1 §4, G2b, A1, R1 §4, §7): random machines of axis-aligned
boxes and upright rods on one, two or three slides, square to each other or along one line, stacked (a slide's
stage carried by another's), with rides, `also=` pairs and a cutter allowed into a part (`allow=`); the same machine
moved and turned whole, built flat and as nested stages (each stage a sub-assembly, turned by any angle, its travel
exported up); a drag chain's loop; a lead-screw `Train` against its `Slide` twin.

The oracles:

- an analytic one (`_oracle`): every part keeps its axes, each slide moves its parts along one world axis, so a
  pair's relative offset over the slides' box of positions is a box, and its least signed separation over it is
  exact (per axis for two boxes; the rods' circles in plan): a pass is right when every pair the sweep must check
  stays at least `MARGIN` apart everywhere, a failure when one pair is `MARGIN` into another somewhere (a pair moved
  along a slide one of its parts rides on is swept on the kernel's lines only: its verdict is left open unless it is
  clear everywhere);
- metamorphic ones: a failure over any subset of the slides is a failure over all of them; the list's order never
  changes the verdict; moving and turning the whole machine (flat, or as a sub-assembly placed with `turn=` and
  `axis=`) changes nothing; the nested twin reads as the flat one; an `allow=` depth that passes passes deeper;
- a drag chain's loop against a post across its whole height (closed form: its bend at (L - pi*R + p)/2 from its
  fixed end, `tests/mech/test_r1_chains.py`), and a lead screw's stroke against the same carriage on a `Slide`.

`ci` runs a few examples of each (the builds are a few tenths of a second); the `fuzz` profile runs `FUZZ_EXAMPLES`
of each (`AICAD_FUZZ_TURNS` overrides it), e.g.

    uv run pytest -q -p no:randomly tests/mech/test_fuzz_turns.py --hypothesis-profile=fuzz -k oracle
"""
import itertools
import math
import os
import re
from dataclasses import dataclass

import pytest
from hypothesis import Phase, assume, event, given, note, settings
from hypothesis import strategies as st

from aicad import Assembly, Box, Cylinder, Datum, Length, Part, build, deg, mm
from aicad.kits import mech

FUZZ = settings.default.max_examples >= 1000
FUZZ_EXAMPLES = int(os.environ.get("AICAD_FUZZ_TURNS", "200"))


def examples(ci: int) -> settings:
    """`ci` examples under the `ci` profile; `FUZZ_EXAMPLES` under `fuzz`. No explain phase: it re-runs a failing
    build hundreds of times."""
    return settings(max_examples=FUZZ_EXAMPLES if FUZZ else ci,
                    phases=[p for p in Phase if p is not Phase.explain])


MARGIN = 0.3  # mm: a pair closer to touching than this anywhere is left to the kernel (no oracle)
AXES = {"+x": (1, 0, 0), "-x": (-1, 0, 0), "+y": (0, 1, 0), "-y": (0, -1, 0), "+z": (0, 0, 1), "-z": (0, 0, -1)}


# --- the parts -------------------------------------------------------------------------------------------------------


class Blk(Part):
    """A box `sx` x `sy` x `sz`, centred on its origin in plan, z 0 to `sz`."""

    process = "cnc"
    material = "aluminium_6061"
    sx: Length = 10 * mm
    sy: Length = 10 * mm
    sz: Length = 10 * mm

    def build(self):
        self.body = Box(self.sx, self.sy, self.sz)


class Rod(Part):
    """An upright rod of radius `r`, z 0 to `h`, its tip at its foot pointing down (a cutter: `turns(allow=)`)."""

    process = "cnc"
    material = "steel"
    r: Length = 3 * mm
    h: Length = 10 * mm

    def build(self):
        self.body = Cylinder(self.r, self.h)
        self.tip_frame = Datum.frame(at=(0 * mm, 0 * mm, 0 * mm), normal="-z")
        self.port("tip", self.tip_frame)


# --- the machine, as data --------------------------------------------------------------------------------------------


@dataclass(frozen=True)
class Shape:
    """A box (`size` sx, sy, sz) or a rod (`size` r, h), its origin at `at` (world, as built: centred in plan, its
    foot at z)."""

    kind: str
    size: tuple
    at: tuple

    def centre(self) -> tuple:
        h = self.size[2] if self.kind == "box" else self.size[1]
        return (self.at[0], self.at[1], self.at[2] + h / 2)

    def half(self) -> tuple:
        """Half its extent along x, y, z (a rod's plan radius in x and y)."""
        if self.kind == "box":
            return tuple(s / 2 for s in self.size)
        return (self.size[0], self.size[0], self.size[1] / 2)

    def make(self) -> Part:
        if self.kind == "box":
            return Blk(sx=self.size[0] * mm, sy=self.size[1] * mm, sz=self.size[2] * mm)
        return Rod(r=self.size[0] * mm, h=self.size[1] * mm)


@dataclass(frozen=True)
class Stage:
    """A slide: its `car` (a shape's index) along `axis` over (`lo`, `hi`), built at `at`; `extras` carried with it,
    with every stage stacked on it (`parent` its stage's index, -1 the machine); `rail` a part of the stage the car
    rides on (`rides=`) when `ride`, else still with the stage."""

    parent: int
    axis: str
    lo: int
    hi: int
    at: int
    car: int
    rail: int | None
    extras: tuple
    ride: bool


@dataclass(frozen=True)
class Spec:
    shapes: tuple
    stages: tuple
    still: tuple  # the machine's own still shapes

    def ancestors(self, k: int) -> tuple:
        out = []
        while self.stages[k].parent >= 0:
            k = self.stages[k].parent
            out.append(k)
        return tuple(out)

    def own(self, k: int) -> tuple:
        """The shapes of stage k (not its sub-stages'): its car, rail and extras."""
        s = self.stages[k]
        return (s.car, *(() if s.rail is None else (s.rail,)), *s.extras)

    def movers(self, i: int) -> frozenset:
        """The slides that move shape i: a car's or an extra's own and its stage's ancestors; a rail's ancestors."""
        for k, s in enumerate(self.stages):
            if i == s.rail:
                return frozenset(self.ancestors(k))
            if i == s.car or i in s.extras:
                return frozenset((k, *self.ancestors(k)))
        return frozenset()

    def carried(self, k: int) -> tuple:
        """Every shape slide k moves but its car."""
        return tuple(i for i in range(len(self.shapes)) if k in self.movers(i) and i != self.stages[k].car)

    def rides(self, k: int) -> tuple:
        s = self.stages[k]
        return (s.rail,) if s.ride and s.rail is not None else ()

    def children(self, k: int) -> tuple:
        return tuple(j for j, s in enumerate(self.stages) if s.parent == k)


# --- the oracle ------------------------------------------------------------------------------------------------------


def _dist0(lo: float, hi: float) -> float:
    """The distance from 0 to [lo, hi]."""
    return max(0.0, lo, -hi)


def offsets(spec: Spec, i: int, j: int, slides, sink: float = 0.0) -> tuple[list, list]:
    """`(lo, hi)`: the range of shape j's centre less shape i's along x, y and z over every position of `slides`
    (indices of `spec.stages`), shape j sunk `sink` along -z."""
    ca, cb = spec.shapes[i].centre(), spec.shapes[j].centre()
    lo = [cb[n] - ca[n] for n in range(3)]
    lo[2] -= sink
    hi = list(lo)
    ma, mb = spec.movers(i), spec.movers(j)
    for k in slides:
        c = (k in mb) - (k in ma)
        if not c:
            continue
        s = spec.stages[k]
        v = AXES[s.axis]
        for n in range(3):
            if v[n]:
                ends = sorted((c * v[n] * (s.lo - s.at), c * v[n] * (s.hi - s.at)))
                lo[n] += ends[0]
                hi[n] += ends[1]
    return lo, hi


def separation(spec: Spec, i: int, j: int, slides, sink: float = 0.0) -> float:
    """The least signed separation of shapes i and j (gap > 0, overlap < 0; an overlap's depth a lower bound on its
    size) over every position of `slides` (indices of `spec.stages`); shape j sunk `sink` along -z (an allowed cutter's
    part, as the kernel measures it)."""
    a, b = spec.shapes[i], spec.shapes[j]
    lo, hi = offsets(spec, i, j, slides, sink)
    ha, hb = a.half(), b.half()
    gaps = [_dist0(lo[n], hi[n]) for n in range(3)]
    z = gaps[2] - ha[2] - hb[2]
    if a.kind == "box" and b.kind == "box":
        return max(z, *(gaps[n] - ha[n] - hb[n] for n in range(2)))
    if a.kind == "rod" and b.kind == "rod":
        d = math.hypot(gaps[0], gaps[1])
        r = a.size[0] + b.size[0]
        return max(z, d - r if d > 0 else -r)
    box, rod = (a, b) if a.kind == "box" else (b, a)
    hx, hy = box.half()[:2]
    d = math.hypot(max(0.0, gaps[0] - hx), max(0.0, gaps[1] - hy))
    r = rod.size[0]
    return max(z, d - r if d > 0 else -r)


def pairs_checked(spec: Spec, slides, also=()) -> tuple[list, list]:
    """`(exact, lined)`: the pairs `turns(self, slides)` sweeps over the whole box of the slides that move them apart
    (exact), and those swept along some of them on lines of the slides they ride along (`_Grid.skip`). A pair that
    rides on every slide moving it apart is never swept; `also=` pairs are swept along every one."""
    asked = {frozenset(p) for p in also}
    exact, lined = [], []
    for i, j in itertools.combinations(range(len(spec.shapes)), 2):
        mi, mj = spec.movers(i) & set(slides), spec.movers(j) & set(slides)
        rel = mi ^ mj
        if not rel:
            continue
        if frozenset((i, j)) in asked:
            exact.append((i, j))
            continue
        riding = {k for k in rel if (i in spec.rides(k) and k in mj) or (j in spec.rides(k) and k in mi)}
        if not riding:
            exact.append((i, j))
        elif riding != rel:
            lined.append((i, j))
    return exact, lined


def _oracle(spec: Spec, slides, also=(), allow=None) -> str | None:
    """"pass" or "fail" when the geometry decides it with `MARGIN` to spare, else None. `allow` (cutter, part,
    depth): that pair measured with the part sunk `depth` along the cutter's tip (-z)."""
    exact, lined = pairs_checked(spec, slides, also)

    def sep(i, j):
        if allow is not None and {i, j} == {allow[0], allow[1]}:
            return separation(spec, allow[0], allow[1], slides, sink=allow[2])
        return separation(spec, i, j, slides)

    seps = [sep(i, j) for i, j in exact]
    if any(s <= -MARGIN for s in seps):
        return "fail"
    if all(s >= MARGIN for s in seps) and all(sep(i, j) >= MARGIN for i, j in lined):
        return "pass"
    return None


# --- the machine, built ----------------------------------------------------------------------------------------------


def _turn(v: tuple, angle: float) -> tuple:
    c, s = math.cos(math.radians(angle)), math.sin(math.radians(angle))
    return (c * v[0] - s * v[1], s * v[0] + c * v[1], v[2])


def _q(v: float):
    return round(v, 9) * mm


class Flat(Assembly):
    """`spec` built in one assembly, moved `move` (x, y, z) and turned `turn` degrees about +z whole; its slides
    exported as `s<k>` and its parts as `p<i>`. `lists`: (name, slide indices, also, allow) for each `turns` it yields
    (a list of one: the slide alone)."""

    spec = None
    move = (0, 0, 0)
    turn = 0.0
    lists = ()

    def build(self):
        for i, shape in enumerate(self.spec.shapes):
            x, y, z = _turn(shape.at, self.turn)
            part = shape.make().at(_q(x + self.move[0]), _q(y + self.move[1]), _q(z + self.move[2]),
                                   turn=self.turn * deg)
            setattr(self, f"p{i}", part)
            self.port(f"p{i}", part)
        self.slides = []
        for k, s in enumerate(self.spec.stages):
            p = lambda i: getattr(self, f"p{i}")  # noqa: E731
            slide = mech.Slide(p(s.car), along=_turn(AXES[s.axis], self.turn), range=(s.lo * mm, s.hi * mm),
                               at=s.at * mm, carried=[p(i) for i in self.spec.carried(k)],
                               rides=[p(i) for i in self.spec.rides(k)])
            self.slides.append(slide)
            self.port(f"s{k}", slide)

    def checks(self):
        yield from turns_checks(self, self.lists, lambda k: self.slides[k], lambda i: getattr(self, f"p{i}"))


def turns_checks(assembly, lists, slide, part):
    for name, ks, also, allow in lists:
        motions = [slide(k) for k in ks]
        kwargs = {}
        if also:
            kwargs["also"] = [(part(i), part(j)) for i, j in also]
        if allow is not None:
            kwargs["allow"] = [(part(allow[0]), part(allow[1]), allow[2] * mm)]
        yield mech.turns(assembly, motions[0] if len(motions) == 1 else motions, name=name, **kwargs)


class Wrapped(Assembly):
    """A `Flat` (no checks of its own) placed at `move`, turned `turn` about `axis` (None: +z), swept from here
    through its exports."""

    spec = None
    move = (0, 0, 0)
    turn = 0.0
    axis = None
    lists = ()

    def build(self):
        inner = type("Inner", (Flat,), {"spec": self.spec, "lists": ()})
        kwargs = {} if self.axis is None else {"axis": self.axis}
        self.m = inner().at(*(v * mm for v in self.move), turn=self.turn * deg, **kwargs)

    def checks(self):
        yield from turns_checks(self, self.lists, lambda k: getattr(self.m, f"s{k}"),
                                lambda i: getattr(self.m, f"p{i}"))


def _stage_frames(spec: Spec, places) -> list:
    """Each stage's world frame (origin, turn about +z) from `places` [(offset in its parent's frame, turn)]."""
    frames = []
    for k, s in enumerate(spec.stages):
        o0, t0 = ((0.0, 0.0, 0.0), 0.0) if s.parent < 0 else frames[s.parent]
        off, turn = places[k]
        d = _turn(off, t0)
        frames.append(((o0[0] + d[0], o0[1] + d[1], o0[2] + d[2]), t0 + turn))
    return frames


def _local(world: tuple, frame) -> tuple:
    (ox, oy, oz), turn = frame
    return _turn((world[0] - ox, world[1] - oy, world[2] - oz), -turn)


def nested(spec: Spec, places, lists) -> Assembly:
    """`spec` built as nested stages: stage k a sub-assembly placed in its parent's at `places[k]` (offset, turn),
    holding its car, rail and extras (each turned back to the world's axes) and its sub-stages, its slide along the
    world axis read in its own axes, exported as `travel` and each sub-stage's as `t<j>` (its parts as `p<i>`); the
    machine's still shapes at the top. The same world geometry as `Flat`."""
    frames = _stage_frames(spec, places)
    root = ((0.0, 0.0, 0.0), 0.0)

    def place(shape: Shape, frame) -> Part:
        x, y, z = _local(shape.at, frame)
        return shape.make().at(_q(x), _q(y), _q(z), turn=-frame[1] * deg)

    def stage_class(k: int):
        s = spec.stages[k]
        subs = {j: stage_class(j) for j in spec.children(k)}

        def build(self):
            for i in spec.own(k):
                setattr(self, f"p{i}", place(spec.shapes[i], frames[k]))
                self.port(f"p{i}", getattr(self, f"p{i}"))
            for j, cls in subs.items():
                off, turn = places[j]
                setattr(self, f"s{j}", cls().at(*(_q(v) for v in off), turn=turn * deg))
            carried = [getattr(self, f"p{i}") for i in s.extras] + [getattr(self, f"s{j}") for j in subs]
            self.slide = mech.Slide(self.__dict__[f"p{s.car}"], along=_turn(AXES[s.axis], -frames[k][1]),
                                    range=(s.lo * mm, s.hi * mm), at=s.at * mm, carried=carried,
                                    rides=[getattr(self, f"p{i}") for i in spec.rides(k)])
            self.port("travel", self.slide)
            for j in subs:
                sub = getattr(self, f"s{j}")
                for q in _subtree(spec, j):
                    self.port(f"t{q}", sub.travel if q == j else getattr(sub, f"t{q}"))
                    for i in spec.own(q):
                        self.port(f"p{i}", getattr(sub, f"p{i}"))

        return type(f"Stage{k}", (Assembly,), {"build": build})

    tops = {k: stage_class(k) for k, s in enumerate(spec.stages) if s.parent < 0}

    def build(self):
        for i in spec.still:
            setattr(self, f"p{i}", place(spec.shapes[i], root))
        for k, cls in tops.items():
            off, turn = places[k]
            setattr(self, f"s{k}", cls().at(*(_q(v) for v in off), turn=turn * deg))

    def slide(self, q):
        top = next(k for k in tops if q in _subtree(spec, k))
        sub = getattr(self, f"s{top}")
        return sub.travel if q == top else getattr(sub, f"t{q}")

    def part(self, i):
        if i in spec.still:
            return getattr(self, f"p{i}")
        top = next(k for k in tops if i in [x for q in _subtree(spec, k) for x in spec.own(q)])
        return getattr(getattr(self, f"s{top}"), f"p{i}")

    def checks(self):
        yield from turns_checks(self, lists, lambda q: slide(self, q), lambda i: part(self, i))

    return type("Nested", (Assembly,), {"build": build, "checks": checks})()


def _subtree(spec: Spec, k: int) -> tuple:
    return (k, *(q for j in spec.children(k) for q in _subtree(spec, j)))


LAST: dict = {}  # name -> the last `verdicts` build's check (its location and message)


def verdicts(assembly) -> dict:
    """Each turns check's verdict by name: "pass", "fail", or ("refused", code, message); the checks in `LAST`."""
    result = build(assembly)
    LAST.clear()
    LAST.update((c.name, c) for c in reversed(result.checks))
    assert not [d for d in result.diagnostics if d.level == "error"], [d.message for d in result.diagnostics]
    out = {}
    for c in result.checks:
        if c.name in out:
            continue
        out[c.name] = c.status if c.code is None else ("refused", c.code, c.message)
        note(f"{c.name}: {c.status} {c.code} {c.message[:300]}")
    return out


def flat(spec: Spec, lists, **kwargs) -> Assembly:
    return type("Machine", (Flat,), {"spec": spec, "lists": tuple(lists), **kwargs})()


# --- the strategies --------------------------------------------------------------------------------------------------

coord = st.integers(-25, 25)


@st.composite
def shapes(draw, rods=True):
    if rods and draw(st.booleans()):
        return Shape("rod", (draw(st.integers(1, 6)), draw(st.integers(2, 24))),
                     (draw(coord), draw(coord), draw(st.integers(-15, 25))))
    return Shape("box", tuple(draw(st.integers(2, 18)) for _ in range(3)),
                 (draw(coord), draw(coord), draw(st.integers(-15, 25))))


@st.composite
def specs(draw, n=st.integers(1, 3), rods=True, rides=True):
    count = draw(n)
    items: list[Shape] = []

    def add(shape) -> int:
        items.append(shape)
        return len(items) - 1

    stages = []
    for k in range(count):
        parent = draw(st.integers(-1, k - 1))
        lo = draw(st.integers(-20, 0))
        hi = draw(st.integers(lo + 1, 20))
        at = draw(st.integers(lo, hi))
        car = add(draw(shapes(rods)))
        rail = add(draw(shapes(False))) if rides and draw(st.booleans()) else None
        extras = tuple(add(draw(shapes(rods))) for _ in range(draw(st.integers(0, 1))))
        stages.append(Stage(parent, draw(st.sampled_from(sorted(AXES))), lo, hi, at, car, rail, extras,
                            rail is not None and draw(st.booleans())))
    still = tuple(add(draw(shapes(rods))) for _ in range(draw(st.integers(1, 2))))
    return Spec(tuple(items), tuple(stages), still)


def _moving_pairs(spec: Spec) -> list:
    return [(i, j) for i, j in itertools.combinations(range(len(spec.shapes)), 2)
            if spec.movers(i) ^ spec.movers(j)]


@st.composite
def checked_specs(draw, rods=True):
    """A spec with an `also=` (0 to 2 pairs that move apart) and an `allow=` (a rod into another part, or None)."""
    spec = draw(specs(rods=rods))
    pairs = _moving_pairs(spec)
    also = tuple(draw(st.lists(st.sampled_from(pairs), max_size=2, unique=True))) if pairs else ()
    allow = None
    cutters = [(i, j) for i, j in pairs for i, j in ((i, j), (j, i)) if spec.shapes[i].kind == "rod"]
    if cutters and draw(st.booleans()):
        i, j = draw(st.sampled_from(cutters))
        allow = (i, j, draw(st.integers(1, 8)))
    return spec, also, allow


def _all(spec: Spec) -> tuple:
    return tuple(range(len(spec.stages)))


def _ok(v) -> bool:
    """A verdict, not a refusal."""
    return v in ("pass", "fail")


REFUSALS = ("give each axis once",  # M7's fix (r1-final-review): not reachable from these specs, listed for the fix
            "along one line")  # carry-over 9: stacked slides along one line with a ride are refused in a box


def _refusal_known(v) -> bool:
    return isinstance(v, tuple) and v[1] == "bad-check-args" and any(w in v[2] for w in REFUSALS)


# --- the properties --------------------------------------------------------------------------------------------------


@examples(25)
@given(checked_specs())
def test_turns_matches_the_analytic_oracle(case):
    """A pass leaves every pair it must check apart at every position of the slides' box; a failure is a real
    overlap; also= and allow= as the kernel reads them."""
    spec, also, allow = case
    note(repr(case))
    v = verdicts(flat(spec, [("t", _all(spec), also, allow)]))["t"]
    if not _ok(v):
        event(f"{len(spec.stages)} slides: {_label(v)}")
        assert _refusal_known(v), v
        return
    expected = _oracle(spec, _all(spec), also, allow)
    event(f"{len(spec.stages)} slides: {v}, oracle {expected}")
    if expected is not None:
        assert v == expected, (v, expected)


@examples(8)
@given(specs(n=st.integers(2, 3)))
def test_a_failure_over_some_slides_is_a_failure_over_all_and_order_never_matters(spec):
    note(repr(spec))
    every = _all(spec)
    subsets = [s for r in range(1, len(every)) for s in itertools.combinations(every, r)]
    orders = list(itertools.permutations(every))
    lists = [(f"sub{n}", s, (), None) for n, s in enumerate(subsets)]
    lists += [(f"order{n}", o, (), None) for n, o in enumerate(orders)]
    got = verdicts(flat(spec, lists))
    first = got["order0"]
    alike = {o: got[f"order{n}"] for n, o in enumerate(orders)}
    # a refusal too: never of one order alone (but ORDER_BUG: carry-over 9's refusal of slides along one line with a
    # ride is raised only when its class is swept before a failing one, so other orders fail instead)
    assert all(_same(first, v) or _order_bug(first, v) for v in alike.values()), alike
    if any(not _ok(v) for v in alike.values()) and any(_ok(v) for v in alike.values()):
        event(f"{len(every)} slides: ORDER_BUG (refused in one order, a verdict in another)")
        assume(False)
    if not _ok(first):
        event(f"{len(every)} slides: {_label(first)}")
    assume(_ok(first))
    full = {first}
    [whole] = full
    event(f"{len(every)} slides: {whole}")
    failed = [s for n, s in enumerate(subsets) if got[f"sub{n}"] == "fail"]
    assert whole == "fail" or not failed, f"{failed} fail, all {every} pass"


def _order_bug(a, b) -> bool:
    """ORDER_BUG (`test_the_one_line_refusal_never_depends_on_the_lists_order`): one order refused for slides along
    one line with a ride, another a collision."""
    return {_ok(a), _ok(b)} == {True, False} and "fail" in (a, b) and _refusal_known(b if _ok(a) else a)


@pytest.mark.xfail(strict=True, reason="ORDER_BUG: _grouped_sweep's refusal of slides along one line with a ride "
                                       "(kernel/measure.py:2949) is raised only when that class of pairs is swept "
                                       "before one that fails, so [x, a, b] is refused and [a, x, b] fails")
def test_the_one_line_refusal_never_depends_on_the_lists_order():
    """Fuzz minimal repro: x (+x, riding on a rail) carries a and b, each on a +x slide of its own, all overlapping
    as built: [x, a, b] is refused (bad-check-args: "carriage and a slide along one line, and a and rail ride on one
    of them"), [a, x, b] fails ("g.carriage and g.a touch or overlap")."""
    box = Shape("box", (2, 2, 2), (0, 0, 0))
    spec = Spec((box, Shape("box", (2, 2, 2), (0, 0, -2)), box, box),
                (Stage(-1, "+x", 0, 1, 0, 0, 1, (), True), Stage(0, "+x", 0, 1, 0, 2, None, (), False),
                 Stage(0, "+x", 0, 1, 0, 3, None, (), False)), ())
    got = verdicts(flat(spec, [("xab", (0, 1, 2), (), None), ("axb", (1, 0, 2), (), None)]))
    assert _same(got["xab"], got["axb"]), got


turns_ = st.one_of(st.sampled_from([0.0, 90.0, 180.0, 270.0]), st.integers(0, 3599).map(lambda t: t / 10))


@examples(6)
@given(checked_specs(), st.tuples(coord, coord, coord), turns_,
       st.sampled_from([None, "+x", "-x", "+y", "-y", "+z", "-z"]))
def test_moving_and_turning_the_whole_machine_changes_nothing(case, move, turn, axis):
    """The machine built flat moved and turned about +z, and placed whole as a sub-assembly (moved, turned about any
    axis) and swept from above through its exports, reads as built where it is."""
    spec, also, allow = case
    lists = [("t", _all(spec), also, allow)]
    if len(spec.stages) > 1:
        lists.append(("r", tuple(reversed(_all(spec))), also, allow))
    here = verdicts(flat(spec, lists))
    there = verdicts(flat(spec, lists, move=move, turn=turn))
    wrapped = verdicts(type("W", (Wrapped,), {"spec": spec, "lists": tuple(lists), "move": move, "turn": turn,
                                              "axis": axis})())
    event(f"{len(spec.stages)} slides: {_label(here['t'])}")
    for name in here:
        assert _same(here[name], there[name]), (name, here[name], there[name])
        assert _same(here[name], wrapped[name]), (name, here[name], wrapped[name])


def _label(v) -> str:
    return v if _ok(v) else f"refused: {v[2][:90]}"


def _same(a, b) -> bool:
    """Two verdicts alike: both pass, both fail, or both refused with one code."""
    return a == b if _ok(a) or _ok(b) else a[:2] == b[:2]


@examples(10)
@given(st.data())
def test_the_nested_twin_reads_as_the_flat_one(data):
    """Each stage a sub-assembly (its slide exported and re-exported up, A1), placed anywhere in its parent and turned
    by any angle about +z, its parts turned back to the world's axes: the same verdicts as the flat build."""
    spec, also, allow = data.draw(checked_specs())
    places = [(data.draw(st.tuples(coord, coord, coord)), data.draw(turns_)) for _ in spec.stages]
    lists = [("t", _all(spec), also, allow)]
    if len(spec.stages) > 1:
        lists.append(("r", tuple(reversed(_all(spec))), (), None))
        lists.append(("one", (len(spec.stages) - 1,), (), None))
    want = verdicts(flat(spec, lists))
    where = {name: (c.location, _positions(c.message)) for name, c in LAST.items()}
    got = verdicts(nested(spec, places, lists))
    event(f"{len(spec.stages)} slides: {_label(want['t'])}")
    for name in want:
        assert _same(want[name], got[name]), (name, want[name], got[name])
    if all(turn % 90 == 0 for _, turn in places):  # square frames: the same boxes, so the same lines and samples
        for name in want:
            if want[name] == "fail":
                loc, at = where[name]
                c = LAST[name]
                assert _positions(c.message) == pytest.approx(at, abs=1e-6), (name, c.message)
                assert c.location == pytest.approx(loc, abs=1e-6), (name, c.location, loc)


def _positions(message: str) -> list[float]:
    """The slides' positions a failing sweep names first: "at p0 at 3mm, p2 at -1.5mm, ..." -> [3, -1.5]."""
    head = message.split(" touch or overlap")[0]
    return [float(v) for v in re.findall(r" at (-?[\d.]+)mm", head)]


@st.composite
def cutting(draw):
    """A cutter (a rod: a stage's car or extra, made one if none is) and a board (a box) the slides move apart, the
    cutter lifted where it is built if need be so its top stays over the board's at every position (the domain where
    sinking the board along the tip can only part them): `(spec, cutter, board)`."""
    spec = draw(specs(rods=True, rides=False))
    shapes_ = list(spec.shapes)
    movable = [i for i in range(len(shapes_)) if spec.movers(i)]
    cutter = draw(st.sampled_from(movable))
    if shapes_[cutter].kind != "rod":
        shapes_[cutter] = Shape("rod", (draw(st.integers(1, 6)), draw(st.integers(2, 24))), shapes_[cutter].at)
    boxes = [i for i, sh in enumerate(shapes_) if sh.kind == "box" and spec.movers(i) ^ spec.movers(cutter)]
    assume(boxes)
    board = draw(st.sampled_from(boxes))
    spec = Spec(tuple(shapes_), spec.stages, spec.still)
    lo, _ = offsets(spec, board, cutter, _all(spec))  # the cutter's centre less the board's
    rod, box = spec.shapes[cutter], spec.shapes[board]
    short = box.size[2] / 2 - (lo[2] + rod.size[1] / 2)  # how far its top comes under the board's
    if short >= 0:
        x, y, z = rod.at
        shapes_[cutter] = Shape("rod", rod.size, (x, y, z + math.floor(short) + 1))
        spec = Spec(tuple(shapes_), spec.stages, spec.still)
    return spec, cutter, board


@examples(10)
@given(cutting(), st.integers(1, 10), st.integers(1, 10))
def test_an_allowed_depth_that_passes_passes_deeper(case, depth, more):
    """allow=(cutter, board, d) passes => (cutter, board, d') passes for d' > d (a cutter whose top stays over the
    board: sinking the board along its tip only parts them)."""
    spec, cutter, board = case
    lists = [("d", _all(spec), (), (cutter, board, depth)), ("e", _all(spec), (), (cutter, board, depth + more))]
    got = verdicts(flat(spec, lists))
    event(f"{len(spec.stages)} slides: {_label(got['d'])} then {_label(got['e'])}")
    assert got["d"] != "pass" or got["e"] == "pass", got
    for name, d in (("d", depth), ("e", depth + more)):
        want = _oracle(spec, _all(spec), (), (cutter, board, d))
        if want is not None and _ok(got[name]):
            assert got[name] == want, (name, got[name], want)


# --- a drag chain's loop ---------------------------------------------------------------------------------------------

LIFT = -9.65  # the chain's lower run's pitch line on z = 0 (as tests/mech/test_r1_chains.py places it)
CHAIN_L = 320.0  # IGUS_08_20_R38 on a 300mm stroke: 300/2 + 160, up to whole 20mm links
CHAIN_R = 38.0
CHAIN_OUT = 47.65  # the bend's outer radius: R + outer height / 2


def chain_reach(p: float) -> tuple[float, float]:
    """The chain's x extent with its moving end at p (from its fixed end at x 0, mid-stroke): from min(0, p) (its
    upper run back to the moving end; its end 0.01 short of its port) to its bend's outer edge."""
    return min(0.0, p) + 0.01, (CHAIN_L - math.pi * CHAIN_R + p) / 2 + CHAIN_OUT


class Run(Assembly):
    """A carriage on a slide along +x over (`lo`, `hi`) built at `start`, its 300mm drag chain's fixed end at x 0 and
    its moving end at `start`; a post `w` wide across x at `post_x`, its whole height and width across the chain's; all of it
    moved `move` and turned `turn` about +z."""

    lo = -150
    hi = 150
    start = 0  # where it is built (not `at`: Part.at)
    post_x = 300
    w = 10
    move = (0, 0, 0)
    turn = 0.0
    nest = False

    def place(self, part, x, y, z):
        px, py, pz = _turn((x, y, z), self.turn)
        return part.at(_q(px + self.move[0]), _q(py + self.move[1]), _q(pz + self.move[2]), turn=self.turn * deg)

    def build(self):
        from aicad.parts import DragChain

        self.chain = self.place(DragChain("IGUS_08_20_R38", stroke=300 * mm, position=self.start * mm), 0, 0, LIFT)
        self.carriage = self.place(Blk(sx=40 * mm, sy=60 * mm, sz=10 * mm), self.start, 0, 200)
        self.post = self.place(Blk(sx=self.w * mm, sy=60 * mm, sz=140 * mm), self.post_x, 0, -30)
        self.slide = mech.Slide(self.carriage, along=_turn((1, 0, 0), self.turn), range=(self.lo * mm, self.hi * mm),
                                at=self.start * mm, chains=[self.chain])
        self.port("travel", self.slide)
        for name in ("chain", "carriage", "post"):
            self.port(name, getattr(self, name))

    def checks(self):
        if not self.nest:
            yield mech.turns(self, self.slide, name="t")


class RunAbove(Assembly):
    """A `Run` placed at `move` turned `turn` about `axis`, swept from here through its export."""

    run = None
    move = (0, 0, 0)
    turn = 0.0
    axis = None

    def build(self):
        kwargs = {} if self.axis is None else {"axis": self.axis}
        self.r = self.run().at(*(v * mm for v in self.move), turn=self.turn * deg, **kwargs)

    def checks(self):
        yield mech.turns(self, self.r.travel, name="t")


@st.composite
def runs(draw):
    lo = draw(st.integers(-150, 140))
    hi = draw(st.integers(lo + 10, 150))
    at = draw(st.integers(lo, hi))
    w = draw(st.integers(2, 30))
    post_x = draw(st.one_of(st.integers(-200, -20), st.integers(140, 260)))
    return dict(lo=lo, hi=hi, start=at, post_x=post_x, w=w)


@examples(3)
@given(runs(), st.tuples(coord, coord, coord), turns_, st.sampled_from([None, "+x", "-y", "-z"]))
def test_a_drag_chains_loop_meets_a_post_where_its_bend_reaches(run, move, turn, axis):
    """The loop rolls at half the carriage's travel: it meets a post across its whole height and width exactly when
    its x extent over the range (`chain_reach`) meets the post's; the same moved and turned whole, and swept from an
    assembly above it."""
    x0, _ = chain_reach(run["lo"])
    _, x1 = chain_reach(run["hi"])
    p0, p1 = run["post_x"] - run["w"] / 2, run["post_x"] + run["w"] / 2
    sep = max(p0 - x1, x0 - p1)
    assume(abs(sep) >= 0.5)
    want = "pass" if sep > 0 else "fail"
    here = verdicts(type("R", (Run,), run)())["t"]
    there = verdicts(type("R", (Run,), {**run, "move": move, "turn": turn})())["t"]
    above = verdicts(type("A", (RunAbove,), {"run": type("R", (Run,), {**run, "nest": True}), "move": move,
                                             "turn": turn, "axis": axis})())["t"]
    event(f"chain: {want}")
    assert (here, there, above) == (want, want, want), (sep, here, there, above)


# --- a lead screw's stroke and its slide twin ------------------------------------------------------------------------


@examples(4)
@given(st.integers(5, 60), st.integers(-40, 40), st.integers(-20, 20), st.integers(10, 110))
def test_a_lead_screws_stroke_reads_as_its_slide(stroke, tx, ty, tz):
    """turns(self, train, over=s) of a lead-screw stage and turns(self, slide) of its carriage over (0, s), a tab
    anywhere about the carriage's path: one verdict."""
    from tests.mech.test_lead_screw import Stand, Tab

    class Twin(Stand):
        def build(self):
            super().build()
            self.stop = Tab().at(tx * mm, ty * mm, tz * mm)

        def checks(self):
            lead = mech.LeadScrewPair(self.screw, self.nut)
            train = mech.Train([(lead, self.screw, self.nut)],
                               carried=[(self.carriage, self.nut), (self.bearings, self.nut)], rides=[self.rods])
            yield mech.turns(self, train, over=stroke * mm, name="train")
            yield mech.turns(self, mech.Slide(self.carriage, along="+z", range=(0 * mm, stroke * mm),
                                              carried=[self.bearings, self.nut], rides=[self.rods, self.screw]),
                             name="slide")

    got = verdicts(Twin())
    event(f"lead screw: {got['slide']}")
    assert got["train"] == got["slide"], got
